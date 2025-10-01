"""
tests/test_analytics.py - Unit tests for analytics module
"""
import pytest
import numpy as np
from unittest.mock import Mock, patch
from collections import deque

from src.analytics import StockAnalytics


class TestStockAnalytics:
    """Test suite for StockAnalytics"""
    
    @pytest.fixture
    def analytics(self):
        """Create analytics instance for testing"""
        with patch('src.analytics.redis.Redis'):
            return StockAnalytics()
    
    def test_analytics_initialization(self, analytics):
        """Test analytics initializes correctly"""
        assert analytics is not None
        assert isinstance(analytics.price_history, dict)
        assert analytics.max_history == 100
    
    def test_calculate_sma_sufficient_data(self, analytics):
        """Test SMA calculation with sufficient data"""
        prices = [100, 102, 101, 103, 105]
        sma = analytics._calculate_sma(prices, 5)
        
        expected = np.mean(prices)
        assert sma is not None
        assert abs(sma - expected) < 0.01
    
    def test_calculate_sma_insufficient_data(self, analytics):
        """Test SMA with insufficient data"""
        prices = [100, 102, 101]
        sma = analytics._calculate_sma(prices, 5)
        
        assert sma is None
    
    def test_calculate_ema_sufficient_data(self, analytics):
        """Test EMA calculation with sufficient data"""
        prices = [100, 102, 101, 103, 105, 104, 106, 108, 107, 109, 110, 112]
        ema = analytics._calculate_ema(prices, 12)
        
        assert ema is not None
        assert isinstance(ema, float)
        assert ema > 0
    
    def test_calculate_rsi_sufficient_data(self, analytics):
        """Test RSI calculation"""
        # Create price series with clear uptrend
        prices = list(range(100, 120))
        rsi = analytics._calculate_rsi(prices, 14)
        
        assert rsi is not None
        assert 0 <= rsi <= 100
        assert rsi > 50  # Should be high due to uptrend
    
    def test_calculate_rsi_insufficient_data(self, analytics):
        """Test RSI with insufficient data"""
        prices = [100, 101, 102]
        rsi = analytics._calculate_rsi(prices, 14)
        
        assert rsi is None
    
    def test_calculate_bollinger_bands(self, analytics):
        """Test Bollinger Bands calculation"""
        prices = [100 + i for i in range(25)]
        bb = analytics._calculate_bollinger_bands(prices, 20, 2)
        
        assert bb is not None
        assert 'bb_upper' in bb
        assert 'bb_middle' in bb
        assert 'bb_lower' in bb
        assert bb['bb_upper'] > bb['bb_middle'] > bb['bb_lower']
    
    def test_calculate_macd(self, analytics):
        """Test MACD calculation"""
        prices = [100 + i * 0.5 for i in range(30)]
        macd = analytics._calculate_macd(prices)
        
        assert macd is not None
        assert 'macd' in macd
        assert 'macd_signal' in macd
        assert 'macd_histogram' in macd
    
    def test_calculate_volatility(self, analytics):
        """Test volatility calculation"""
        prices = [100, 102, 98, 103, 97, 105]
        volatility = analytics._calculate_volatility(prices)
        
        assert volatility is not None
        assert volatility > 0
    
    def test_calculate_momentum(self, analytics):
        """Test momentum calculation"""
        prices = [100, 102, 104, 106, 108, 110, 112, 114, 116, 118, 120]
        momentum = analytics._calculate_momentum(prices, 10)
        
        assert momentum is not None
        assert momentum > 0  # Positive momentum for uptrend
    
    def test_calculate_indicators_integration(self, analytics):
        """Test full indicator calculation"""
        symbol = 'TEST'
        data = {
            'symbol': symbol,
            'price': 150.0,
            'timestamp': '2025-01-01T12:00:00'
        }
        
        # Add some price history
        analytics.price_history[symbol] = deque([145, 146, 147, 148, 149], maxlen=100)
        
        indicators = analytics.calculate_indicators(symbol, data)
        
        assert isinstance(indicators, dict)
        assert 'data_points' in indicators
        assert 'calculated_at' in indicators
        assert indicators['data_points'] == 6  # 5 previous + 1 current
    
    def test_get_trading_signals_oversold(self, analytics):
        """Test trading signal for oversold condition"""
        indicators = {'rsi': 25}
        signals = analytics.get_trading_signals('TEST', indicators)
        
        assert signals['rsi_signal'] == 'OVERSOLD'
    
    def test_get_trading_signals_overbought(self, analytics):
        """Test trading signal for overbought condition"""
        indicators = {'rsi': 75}
        signals = analytics.get_trading_signals('TEST', indicators)
        
        assert signals['rsi_signal'] == 'OVERBOUGHT'
    
    def test_get_trading_signals_bullish_ma(self, analytics):
        """Test bullish MA crossover signal"""
        indicators = {'sma_5': 150, 'sma_20': 145}
        signals = analytics.get_trading_signals('TEST', indicators)
        
        assert signals['ma_signal'] == 'BULLISH'
    
    def test_get_trading_signals_bearish_ma(self, analytics):
        """Test bearish MA crossover signal"""
        indicators = {'sma_5': 145, 'sma_20': 150}
        signals = analytics.get_trading_signals('TEST', indicators)
        
        assert signals['ma_signal'] == 'BEARISH'