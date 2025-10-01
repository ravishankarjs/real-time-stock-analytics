"""
tests/test_producer.py - Unit tests for producer service
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.producer import StockDataProducer
from src.config import config


class TestStockDataProducer:
    """Test suite for StockDataProducer"""
    
    @pytest.fixture
    def producer(self):
        """Create producer instance for testing"""
        with patch('src.producer.redis.Redis'):
            return StockDataProducer()
    
    def test_producer_initialization(self, producer):
        """Test producer initializes correctly"""
        assert producer is not None
        assert producer.stocks == config.get_stocks()
        assert producer.stream_name == config.REDIS_STREAM_NAME
    
    @patch('src.producer.yf.Ticker')
    def test_fetch_stock_data_success(self, mock_ticker, producer):
        """Test successful stock data fetch"""
        # Mock yfinance response
        mock_hist = MagicMock()
        mock_hist.empty = False
        mock_hist.iloc = [
            {
                'Close': 150.50,
                'Open': 149.00,
                'High': 151.00,
                'Low': 148.50,
                'Volume': 1000000
            }
        ]
        
        mock_info = {
            'marketCap': 2000000000,
            'currency': 'USD',
            'exchange': 'NASDAQ'
        }
        
        mock_ticker_instance = Mock()
        mock_ticker_instance.history.return_value = mock_hist
        mock_ticker_instance.info = mock_info
        mock_ticker.return_value = mock_ticker_instance
        
        # Fetch data
        data = producer.fetch_stock_data('AAPL')
        
        # Assertions
        assert data is not None
        assert data['symbol'] == 'AAPL'
        assert data['price'] == 150.50
        assert data['volume'] == 1000000
        assert 'timestamp' in data
    
    @patch('src.producer.yf.Ticker')
    def test_fetch_stock_data_empty_history(self, mock_ticker, producer):
        """Test fetch with empty history"""
        mock_hist = MagicMock()
        mock_hist.empty = True
        
        mock_ticker_instance = Mock()
        mock_ticker_instance.history.return_value = mock_hist
        mock_ticker.return_value = mock_ticker_instance
        
        data = producer.fetch_stock_data('INVALID')
        assert data is None
    
    @patch('src.producer.yf.Ticker')
    def test_fetch_stock_data_exception(self, mock_ticker, producer):
        """Test fetch with exception"""
        mock_ticker.side_effect = Exception("API Error")
        
        data = producer.fetch_stock_data('AAPL')
        assert data is None
    
    def test_publish_to_stream_success(self, producer):
        """Test successful publish to Redis stream"""
        mock_redis = Mock()
        mock_redis.xadd.return_value = b'1234567890-0'
        producer.redis_client = mock_redis
        
        test_data = {
            'symbol': 'AAPL',
            'price': 150.50,
            'timestamp': datetime.now().isoformat()
        }
        
        result = producer.publish_to_stream(test_data)
        
        assert result is True
        mock_redis.xadd.assert_called_once()
    
    def test_publish_to_stream_failure(self, producer):
        """Test publish failure"""
        mock_redis = Mock()
        mock_redis.xadd.side_effect = Exception("Redis error")
        producer.redis_client = mock_redis
        
        test_data = {'symbol': 'AAPL', 'price': 150.50}
        result = producer.publish_to_stream(test_data)
        
        assert result is False
    
    def test_health_check_success(self, producer):
        """Test successful health check"""
        mock_redis = Mock()
        mock_redis.ping.return_value = True
        producer.redis_client = mock_redis
        
        assert producer.health_check() is True
    
    def test_health_check_failure(self, producer):
        """Test failed health check"""
        mock_redis = Mock()
        mock_redis.ping.side_effect = Exception("Connection error")
        producer.redis_client = mock_redis
        
        assert producer.health_check() is False