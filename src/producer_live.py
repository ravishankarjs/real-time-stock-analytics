"""
Data Producer Service - Fetches live stock data and publishes to Redis Stream
"""
import json
import time
import redis
import yfinance as yf
from datetime import datetime
from typing import Dict, List, Optional
from loguru import logger
import sys

from src.config import config
from src.mock_data import MockStockData


class StockDataProducer:
    """Fetches stock data and publishes to Redis Stream"""
    
    def __init__(self):
        """Initialize producer with Redis connection"""
        self.redis_client = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            db=config.REDIS_DB,
            decode_responses=True
        )
        self.stocks = config.get_stocks()
        self.stream_name = config.REDIS_STREAM_NAME
        
        # Add mock data generator
        self.mock_generator = MockStockData()
        self.use_mock_data = False  # Will auto-enable on API failures
        
        # Configure logging...
        
        # Configure logging
        logger.remove()
        logger.add(
            sys.stdout,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
            level=config.LOG_LEVEL
        )
        logger.add(
            config.LOG_PATH,
            rotation="500 MB",
            retention="10 days",
            level=config.LOG_LEVEL
        )
        
        logger.info(f"Producer initialized for stocks: {', '.join(self.stocks)}")
    
    def fetch_stock_data(self, symbol: str) -> Optional[Dict]:
        """
        Fetch real-time stock data for a given symbol
        
        Args:
            symbol: Stock ticker symbol (e.g., 'AAPL')
            
        Returns:
            Dictionary containing stock data or None if fetch fails
        """
        # Use mock data if enabled
        if self.use_mock_data:
            return self.mock_generator.generate_stock_data(symbol)
        
        try:
            ticker = yf.Ticker(symbol)
            
            # Try real-time data first (1-minute intervals)
            hist = ticker.history(period="1d", interval="1m")
            
            # If empty (market closed), use recent hourly data
            if hist.empty:
                logger.info(f"Market closed, fetching hourly data for {symbol}")
                hist = ticker.history(period="5d", interval="1h")
            
            # If still empty, use daily data
            if hist.empty:
                logger.info(f"Fetching daily data for {symbol}")
                hist = ticker.history(period="1mo", interval="1d")
            
            if hist.empty:
                logger.warning(f"yfinance API failed for {symbol}, switching to mock data")
                #self.use_mock_data = True
                #return self.mock_generator.generate_stock_data(symbol)
            
            # Get the latest data point
            latest = hist.iloc[-1]
            
            # Get additional info with error handling
            try:
                info = ticker.info
            except:
                info = {}
            
            stock_data = {
                "symbol": symbol,
                "timestamp": datetime.now().isoformat(),
                "price": float(latest['Close']),
                "open": float(latest['Open']),
                "high": float(latest['High']),
                "low": float(latest['Low']),
                "volume": int(latest['Volume']),
                "market_cap": info.get('marketCap', 0),
                "currency": info.get('currency', 'USD'),
                "exchange": info.get('exchange', 'NASDAQ')
            }
            
            logger.debug(f"Fetched data for {symbol}: ${stock_data['price']:.2f}")
            return stock_data
            
        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {str(e)}, using mock data")
            self.use_mock_data = True
            return self.mock_generator.generate_stock_data(symbol)
    
    def publish_to_stream(self, data: Dict) -> bool:
        """
        Publish stock data to Redis Stream
        
        Args:
            data: Stock data dictionary
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Convert all values to strings for Redis
            message = {k: str(v) for k, v in data.items()}
            
            # Add to stream
            message_id = self.redis_client.xadd(
                self.stream_name,
                message,
                maxlen=10000  # Keep last 10k messages
            )
            
            logger.debug(f"Published {data['symbol']} to stream: {message_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error publishing to stream: {str(e)}")
            return False
    
    def health_check(self) -> bool:
        """Check if Redis connection is healthy"""
        try:
            self.redis_client.ping()
            return True
        except Exception as e:
            logger.error(f"Redis health check failed: {str(e)}")
            return False
    
    def run(self):
        """Main producer loop"""
        logger.info("Starting producer service...")
        
        # Initial health check
        if not self.health_check():
            logger.error("Redis connection failed. Exiting.")
            return
        
        consecutive_errors = 0
        max_errors = 10
        
        try:
            while True:
                cycle_start = time.time()
                success_count = 0
                
                # Fetch and publish data for each stock
                for symbol in self.stocks:
                    try:
                        data = self.fetch_stock_data(symbol)
                        
                        if data:
                            if self.publish_to_stream(data):
                                success_count += 1
                                consecutive_errors = 0
                            else:
                                consecutive_errors += 1
                        else:
                            consecutive_errors += 1
                            
                    except Exception as e:
                        logger.error(f"Error processing {symbol}: {str(e)}")
                        consecutive_errors += 1
                
                # Log cycle summary
                cycle_time = time.time() - cycle_start
                logger.info(
                    f"Cycle complete: {success_count}/{len(self.stocks)} stocks published "
                    f"in {cycle_time:.2f}s"
                )
                
                # Check for too many consecutive errors
                if consecutive_errors >= max_errors:
                    logger.critical(
                        f"Too many consecutive errors ({consecutive_errors}). "
                        "Stopping producer."
                    )
                    break
                
                # Wait before next cycle
                sleep_time = max(0, config.FETCH_INTERVAL - cycle_time)
                if sleep_time > 0:
                    time.sleep(sleep_time)
                    
        except KeyboardInterrupt:
            logger.info("Producer stopped by user")
        except Exception as e:
            logger.critical(f"Fatal error in producer: {str(e)}")
        finally:
            logger.info("Producer service shutting down...")
            self.redis_client.close()


def main():
    """Entry point for the producer service"""
    producer = StockDataProducer()
    producer.run()


if __name__ == "__main__":
    main()