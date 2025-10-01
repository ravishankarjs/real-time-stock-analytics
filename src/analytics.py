"""
Analytics Module - Calculates technical indicators for stock data
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from collections import deque
from datetime import datetime
import redis
from loguru import logger

from src.config import config


class StockAnalytics:
    """Calculates technical indicators and analytics for stock data"""
    
    def __init__(self):
        """Initialize analytics with price history buffers"""
        # Store recent prices for each stock (for moving averages)
        self.price_history: Dict[str, deque] = {}
        self.max_history = 100  # Keep last 100 prices for calculations
        
        # Redis client for fetching historical data
        self.redis_client = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            db=config.REDIS_DB,
            decode_responses=True
        )
        
        logger.info("Analytics module initialized")
    
    def _get_price_history(self, symbol: str) -> deque:
        """Get or create price history for a symbol"""
        if symbol not in self.price_history:
            self.price_history[symbol] = deque(maxlen=self.max_history)
        return self.price_history[symbol]
    
    def _calculate_sma(self, prices: List[float], window: int) -> Optional[float]:
        """
        Calculate Simple Moving Average
        
        Args:
            prices: List of prices
            window: Window size for SMA
            
        Returns:
            SMA value or None if insufficient data
        """
        if len(prices) < window:
            return None
        return np.mean(prices[-window:])
    
    def _calculate_ema(self, prices: List[float], window: int) -> Optional[float]:
        """
        Calculate Exponential Moving Average
        
        Args:
            prices: List of prices
            window: Window size for EMA
            
        Returns:
            EMA value or None if insufficient data
        """
        if len(prices) < window:
            return None
        
        df = pd.DataFrame({'price': prices})
        ema = df['price'].ewm(span=window, adjust=False).mean()
        return float(ema.iloc[-1])
    
    def _calculate_rsi(self, prices: List[float], period: int = 14) -> Optional[float]:
        """
        Calculate Relative Strength Index
        
        Args:
            prices: List of prices
            period: RSI period (default 14)
            
        Returns:
            RSI value (0-100) or None if insufficient data
        """
        if len(prices) < period + 1:
            return None
        
        # Calculate price changes
        deltas = np.diff(prices)
        
        # Separate gains and losses
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        
        # Calculate average gains and losses
        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        return float(rsi)
    
    def _calculate_bollinger_bands(
        self, 
        prices: List[float], 
        window: int = 20, 
        num_std: int = 2
    ) -> Optional[Dict[str, float]]:
        """
        Calculate Bollinger Bands
        
        Args:
            prices: List of prices
            window: Window size for moving average
            num_std: Number of standard deviations
            
        Returns:
            Dictionary with upper, middle, and lower bands or None
        """
        if len(prices) < window:
            return None
        
        recent_prices = prices[-window:]
        sma = np.mean(recent_prices)
        std = np.std(recent_prices)
        
        return {
            'bb_upper': float(sma + (num_std * std)),
            'bb_middle': float(sma),
            'bb_lower': float(sma - (num_std * std))
        }
    
    def _calculate_macd(self, prices: List[float]) -> Optional[Dict[str, float]]:
        """
        Calculate MACD (Moving Average Convergence Divergence)
        
        Args:
            prices: List of prices
            
        Returns:
            Dictionary with MACD line, signal line, and histogram or None
        """
        if len(prices) < 26:
            return None
        
        # Calculate EMAs
        ema_12 = self._calculate_ema(prices, 12)
        ema_26 = self._calculate_ema(prices, 26)
        
        if ema_12 is None or ema_26 is None:
            return None
        
        macd_line = ema_12 - ema_26
        
        # For signal line, we'd need MACD history
        # Simplified: use 9-period EMA of price as approximation
        signal_line = self._calculate_ema(prices, 9)
        
        if signal_line is None:
            return None
        
        histogram = macd_line - (signal_line - ema_26)
        
        return {
            'macd': float(macd_line),
            'macd_signal': float(signal_line - ema_26),
            'macd_histogram': float(histogram)
        }
    
    def _calculate_volatility(self, prices: List[float]) -> Optional[float]:
        """
        Calculate price volatility (standard deviation)
        
        Args:
            prices: List of prices
            
        Returns:
            Volatility percentage or None
        """
        if len(prices) < 2:
            return None
        
        returns = np.diff(prices) / prices[:-1]
        volatility = np.std(returns) * 100  # As percentage
        
        return float(volatility)
    
    def _calculate_momentum(self, prices: List[float], period: int = 10) -> Optional[float]:
        """
        Calculate price momentum
        
        Args:
            prices: List of prices
            period: Look-back period
            
        Returns:
            Momentum percentage or None
        """
        if len(prices) < period + 1:
            return None
        
        momentum = ((prices[-1] - prices[-(period+1)]) / prices[-(period+1)]) * 100
        return float(momentum)
    
    def calculate_indicators(self, symbol: str, data: Dict) -> Dict:
        """
        Calculate all technical indicators for a stock
        
        Args:
            symbol: Stock ticker symbol
            data: Current stock data
            
        Returns:
            Dictionary with calculated indicators
        """
        # Update price history
        price_history = self._get_price_history(symbol)
        price_history.append(data['price'])
        
        prices = list(price_history)
        indicators = {}
        
        # Calculate Simple Moving Averages
        for window in config.SMA_WINDOWS:
            sma = self._calculate_sma(prices, window)
            if sma is not None:
                indicators[f'sma_{window}'] = round(sma, 2)
        
        # Calculate Exponential Moving Averages
        for window in config.EMA_WINDOWS:
            ema = self._calculate_ema(prices, window)
            if ema is not None:
                indicators[f'ema_{window}'] = round(ema, 2)
        
        # Calculate RSI
        rsi = self._calculate_rsi(prices, config.RSI_PERIOD)
        if rsi is not None:
            indicators['rsi'] = round(rsi, 2)
        
        # Calculate Bollinger Bands
        bb = self._calculate_bollinger_bands(
            prices, 
            config.BOLLINGER_PERIOD, 
            config.BOLLINGER_STD
        )
        if bb:
            indicators.update({k: round(v, 2) for k, v in bb.items()})
        
        # Calculate MACD
        macd = self._calculate_macd(prices)
        if macd:
            indicators.update({k: round(v, 2) for k, v in macd.items()})
        
        # Calculate Volatility
        volatility = self._calculate_volatility(prices)
        if volatility is not None:
            indicators['volatility'] = round(volatility, 2)
        
        # Calculate Momentum
        momentum = self._calculate_momentum(prices, 10)
        if momentum is not None:
            indicators['momentum_10'] = round(momentum, 2)
        
        # Calculate price change percentage
        if len(prices) >= 2:
            price_change = ((prices[-1] - prices[-2]) / prices[-2]) * 100
            indicators['price_change_pct'] = round(price_change, 2)
        
        # Add metadata
        indicators['data_points'] = len(prices)
        indicators['calculated_at'] = datetime.now().isoformat()
        
        logger.debug(f"Calculated {len(indicators)} indicators for {symbol}")
        
        return indicators
    
    def get_trading_signals(self, symbol: str, indicators: Dict) -> Dict[str, str]:
        """
        Generate trading signals based on indicators
        
        Args:
            symbol: Stock ticker symbol
            indicators: Calculated indicators
            
        Returns:
            Dictionary with trading signals
        """
        signals = {}
        
        # RSI signals
        if 'rsi' in indicators:
            if indicators['rsi'] < 30:
                signals['rsi_signal'] = 'OVERSOLD'
            elif indicators['rsi'] > 70:
                signals['rsi_signal'] = 'OVERBOUGHT'
            else:
                signals['rsi_signal'] = 'NEUTRAL'
        
        # Moving average crossover
        if 'sma_5' in indicators and 'sma_20' in indicators:
            if indicators['sma_5'] > indicators['sma_20']:
                signals['ma_signal'] = 'BULLISH'
            else:
                signals['ma_signal'] = 'BEARISH'
        
        # MACD signals
        if 'macd_histogram' in indicators:
            if indicators['macd_histogram'] > 0:
                signals['macd_signal'] = 'BULLISH'
            else:
                signals['macd_signal'] = 'BEARISH'
        
        # Bollinger Bands signals
        if all(k in indicators for k in ['bb_upper', 'bb_lower']):
            price_history = self._get_price_history(symbol)
            if price_history:
                current_price = list(price_history)[-1]
                if current_price > indicators['bb_upper']:
                    signals['bb_signal'] = 'OVERBOUGHT'
                elif current_price < indicators['bb_lower']:
                    signals['bb_signal'] = 'OVERSOLD'
                else:
                    signals['bb_signal'] = 'NEUTRAL'
        
        return signals