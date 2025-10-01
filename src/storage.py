"""
Storage Module - Manages data persistence in Redis and SQLite
"""
import sqlite3
import json
import redis
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from loguru import logger
import os

from src.config import config


class StorageManager:
    """Manages dual storage: Redis for caching, SQLite for persistence"""
    
    def __init__(self):
        """Initialize storage connections"""
        # Redis connection for real-time cache
        self.redis_client = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            db=config.REDIS_DB,
            decode_responses=True
        )
        
        # SQLite connection for historical data
        self.db_path = config.DATABASE_PATH
        self._init_database()
        
        logger.info("Storage manager initialized")
    
    def _init_database(self):
        """Initialize SQLite database with schema"""
        # Ensure directory exists
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create stock_data table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stock_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                timestamp DATETIME NOT NULL,
                price REAL NOT NULL,
                open REAL,
                high REAL,
                low REAL,
                volume INTEGER,
                market_cap INTEGER,
                sma_5 REAL,
                sma_10 REAL,
                sma_20 REAL,
                ema_12 REAL,
                ema_26 REAL,
                rsi REAL,
                bb_upper REAL,
                bb_middle REAL,
                bb_lower REAL,
                macd REAL,
                macd_signal REAL,
                macd_histogram REAL,
                volatility REAL,
                momentum_10 REAL,
                price_change_pct REAL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create indexes for faster queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_symbol_timestamp 
            ON stock_data(symbol, timestamp DESC)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp 
            ON stock_data(timestamp DESC)
        """)
        
        conn.commit()
        conn.close()
        
        logger.info(f"Database initialized at {self.db_path}")
    
    def cache_stock_data(self, symbol: str, data: Dict) -> bool:
        """
        Cache stock data in Redis for real-time access
        
        Args:
            symbol: Stock ticker symbol
            data: Stock data with analytics
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Store latest data as hash
            key = f"stock:{symbol}:latest"
            self.redis_client.hset(
                key,
                mapping={k: str(v) for k, v in data.items()}
            )
            
            # Set expiration (1 hour)
            self.redis_client.expire(key, 3600)
            
            # Add to time-series sorted set (for charts)
            ts_key = f"stock:{symbol}:timeseries"
            timestamp = datetime.fromisoformat(data['timestamp']).timestamp()
            
            # Store as JSON in sorted set
            self.redis_client.zadd(
                ts_key,
                {json.dumps(data): timestamp}
            )
            
            # Keep only last 1000 points
            self.redis_client.zremrangebyrank(ts_key, 0, -1001)
            
            # Set expiration for time-series
            self.redis_client.expire(ts_key, 7200)  # 2 hours
            
            return True
            
        except Exception as e:
            logger.error(f"Error caching data for {symbol}: {str(e)}")
            return False
    
    def get_cached_stock_data(self, symbol: str) -> Optional[Dict]:
        """
        Get latest cached stock data from Redis
        
        Args:
            symbol: Stock ticker symbol
            
        Returns:
            Dictionary of stock data or None
        """
        try:
            key = f"stock:{symbol}:latest"
            data = self.redis_client.hgetall(key)
            
            if not data:
                return None
            
            # Convert types
            parsed_data = {}
            for k, v in data.items():
                try:
                    # Try to convert to float
                    if '.' in v or 'e' in v.lower():
                        parsed_data[k] = float(v)
                    elif v.isdigit() or (v.startswith('-') and v[1:].isdigit()):
                        parsed_data[k] = int(v)
                    else:
                        parsed_data[k] = v
                except (ValueError, AttributeError):
                    parsed_data[k] = v
            
            return parsed_data
            
        except Exception as e:
            logger.error(f"Error getting cached data for {symbol}: {str(e)}")
            return None
    
    def get_time_series(self, symbol: str, limit: int = 100) -> List[Dict]:
        """
        Get time-series data from Redis cache
        
        Args:
            symbol: Stock ticker symbol
            limit: Maximum number of points to return
            
        Returns:
            List of stock data dictionaries
        """
        try:
            ts_key = f"stock:{symbol}:timeseries"
            
            # Get last N entries
            data = self.redis_client.zrange(
                ts_key,
                -limit,
                -1,
                withscores=False
            )
            
            # Parse JSON
            result = []
            for item in data:
                try:
                    result.append(json.loads(item))
                except json.JSONDecodeError:
                    continue
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting time series for {symbol}: {str(e)}")
            return []
    
    def store_stock_data(self, data: Dict) -> bool:
        """
        Store stock data in SQLite database
        
        Args:
            data: Stock data with analytics
            
        Returns:
            True if successful, False otherwise
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Prepare data for insertion
            cursor.execute("""
                INSERT INTO stock_data (
                    symbol, timestamp, price, open, high, low, volume, market_cap,
                    sma_5, sma_10, sma_20, ema_12, ema_26, rsi,
                    bb_upper, bb_middle, bb_lower,
                    macd, macd_signal, macd_histogram,
                    volatility, momentum_10, price_change_pct
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data.get('symbol'),
                data.get('timestamp'),
                data.get('price'),
                data.get('open'),
                data.get('high'),
                data.get('low'),
                data.get('volume'),
                data.get('market_cap'),
                data.get('sma_5'),
                data.get('sma_10'),
                data.get('sma_20'),
                data.get('ema_12'),
                data.get('ema_26'),
                data.get('rsi'),
                data.get('bb_upper'),
                data.get('bb_middle'),
                data.get('bb_lower'),
                data.get('macd'),
                data.get('macd_signal'),
                data.get('macd_histogram'),
                data.get('volatility'),
                data.get('momentum_10'),
                data.get('price_change_pct')
            ))
            
            conn.commit()
            conn.close()
            
            return True
            
        except Exception as e:
            logger.error(f"Error storing data in database: {str(e)}")
            return False
    
    def get_historical_data(
        self, 
        symbol: str, 
        hours: int = 24,
        limit: int = 1000
    ) -> List[Dict]:
        """
        Get historical data from SQLite database
        
        Args:
            symbol: Stock ticker symbol
            hours: Number of hours to look back
            limit: Maximum number of records
            
        Returns:
            List of stock data dictionaries
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row  # Return rows as dictionaries
            cursor = conn.cursor()
            
            cutoff_time = datetime.now() - timedelta(hours=hours)
            
            cursor.execute("""
                SELECT * FROM stock_data
                WHERE symbol = ? AND timestamp >= ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (symbol, cutoff_time.isoformat(), limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            # Convert to list of dictionaries
            result = [dict(row) for row in rows]
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting historical data for {symbol}: {str(e)}")
            return []
    
    def get_all_symbols(self) -> List[str]:
        """
        Get list of all symbols in database
        
        Returns:
            List of stock symbols
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT DISTINCT symbol FROM stock_data
                ORDER BY symbol
            """)
            
            symbols = [row[0] for row in cursor.fetchall()]
            conn.close()
            
            return symbols
            
        except Exception as e:
            logger.error(f"Error getting symbols: {str(e)}")
            return []
    
    def get_statistics(self, symbol: str) -> Optional[Dict]:
        """
        Get statistics for a stock symbol
        
        Args:
            symbol: Stock ticker symbol
            
        Returns:
            Dictionary with statistics or None
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    COUNT(*) as data_points,
                    MIN(price) as min_price,
                    MAX(price) as max_price,
                    AVG(price) as avg_price,
                    MIN(timestamp) as first_timestamp,
                    MAX(timestamp) as last_timestamp
                FROM stock_data
                WHERE symbol = ?
            """, (symbol,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'data_points': row[0],
                    'min_price': row[1],
                    'max_price': row[2],
                    'avg_price': row[3],
                    'first_timestamp': row[4],
                    'last_timestamp': row[5]
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting statistics for {symbol}: {str(e)}")
            return None
    
    def cleanup_old_data(self, days: int = 7) -> int:
        """
        Remove data older than specified days
        
        Args:
            days: Number of days to keep
            
        Returns:
            Number of rows deleted
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cutoff_time = datetime.now() - timedelta(days=days)
            
            cursor.execute("""
                DELETE FROM stock_data
                WHERE timestamp < ?
            """, (cutoff_time.isoformat(),))
            
            deleted = cursor.rowcount
            conn.commit()
            conn.close()
            
            logger.info(f"Cleaned up {deleted} old records")
            return deleted
            
        except Exception as e:
            logger.error(f"Error cleaning up old data: {str(e)}")
            return 0
    
    def close(self):
        """Close all connections"""
        try:
            self.redis_client.close()
            logger.info("Storage connections closed")
        except Exception as e:
            logger.error(f"Error closing connections: {str(e)}")