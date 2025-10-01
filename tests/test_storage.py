"""
tests/test_storage.py - Unit tests for storage module
"""
import pytest
import tempfile
import os
from unittest.mock import Mock, patch
from datetime import datetime

from src.storage import StorageManager


class TestStorageManager:
    """Test suite for StorageManager"""
    
    @pytest.fixture
    def temp_db(self):
        """Create temporary database for testing"""
        fd, path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        yield path
        os.unlink(path)
    
    @pytest.fixture
    def storage(self, temp_db):
        """Create storage manager with temp database"""
        with patch('src.storage.config.DATABASE_PATH', temp_db):
            with patch('src.storage.redis.Redis'):
                return StorageManager()
    
    def test_storage_initialization(self, storage):
        """Test storage manager initializes correctly"""
        assert storage is not None
        assert storage.redis_client is not None
    
    def test_cache_stock_data(self, storage):
        """Test caching data in Redis"""
        mock_redis = Mock()
        storage.redis_client = mock_redis
        
        test_data = {
            'symbol': 'AAPL',
            'price': 150.50,
            'timestamp': datetime.now().isoformat(),
            'volume': 1000000
        }
        
        result = storage.cache_stock_data('AAPL', test_data)
        
        assert result is True
        assert mock_redis.hset.called
        assert mock_redis.expire.called
        assert mock_redis.zadd.called
    
    def test_get_cached_stock_data(self, storage):
        """Test retrieving cached data"""
        mock_redis = Mock()
        mock_redis.hgetall.return_value = {
            'symbol': 'AAPL',
            'price': '150.50',
            'volume': '1000000'
        }
        storage.redis_client = mock_redis
        
        data = storage.get_cached_stock_data('AAPL')
        
        assert data is not None
        assert data['symbol'] == 'AAPL'
        assert data['price'] == 150.50
        assert data['volume'] == 1000000
    
    def test_store_stock_data(self, storage):
        """Test storing data in SQLite"""
        test_data = {
            'symbol': 'AAPL',
            'timestamp': datetime.now().isoformat(),
            'price': 150.50,
            'open': 149.00,
            'high': 151.00,
            'low': 148.50,
            'volume': 1000000,
            'market_cap': 2000000000,
            'sma_20': 148.00,
            'rsi': 65.5
        }
        
        result = storage.store_stock_data(test_data)
        assert result is True
    
    def test_get_historical_data(self, storage):
        """Test retrieving historical data"""
        # First store some data
        test_data = {
            'symbol': 'AAPL',
            'timestamp': datetime.now().isoformat(),
            'price': 150.50,
            'open': 149.00,
            'high': 151.00,
            'low': 148.50,
            'volume': 1000000,
            'market_cap': 2000000000
        }
        storage.store_stock_data(test_data)
        
        # Then retrieve it
        data = storage.get_historical_data('AAPL', hours=24)
        
        assert isinstance(data, list)
        if len(data) > 0:
            assert data[0]['symbol'] == 'AAPL'
    
    def test_get_statistics(self, storage):
        """Test getting statistics"""
        # Store test data
        for price in [100, 110, 120, 115, 125]:
            test_data = {
                'symbol': 'TEST',
                'timestamp': datetime.now().isoformat(),
                'price': price,
                'open': price - 1,
                'high': price + 1,
                'low': price - 2,
                'volume': 1000000,
                'market_cap': 2000000000
            }
            storage.store_stock_data(test_data)
        
        stats = storage.get_statistics('TEST')
        
        assert stats is not None
        assert stats['data_points'] == 5
        assert stats['min_price'] == 100
        assert stats['max_price'] == 125
    
    def test_cleanup_old_data(self, storage):
        """Test cleaning up old data"""
        deleted = storage.cleanup_old_data(days=30)
        assert deleted >= 0