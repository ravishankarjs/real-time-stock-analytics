"""
tests/test_utils.py - Unit tests for utility functions
"""
import pytest
from datetime import datetime
from unittest.mock import Mock

from src.utils import (
    validate_stock_symbol,
    format_large_number,
    calculate_percentage_change,
    is_market_open,
    sanitize_data,
    calculate_moving_average,
    detect_price_spike,
    safe_divide
)


class TestUtils:
    """Test suite for utility functions"""
    
    def test_validate_stock_symbol_valid(self):
        """Test valid stock symbols"""
        assert validate_stock_symbol('AAPL') is True
        assert validate_stock_symbol('GOOGL') is True
        assert validate_stock_symbol('MSFT') is True
    
    def test_validate_stock_symbol_invalid(self):
        """Test invalid stock symbols"""
        assert validate_stock_symbol('') is False
        assert validate_stock_symbol('aapl') is False
        assert validate_stock_symbol('TOOLONG') is False
        assert validate_stock_symbol('123') is False
    
    def test_format_large_number(self):
        """Test number formatting"""
        assert format_large_number(1500000000) == "$1.50B"
        assert format_large_number(2500000) == "$2.50M"
        assert format_large_number(3500) == "$3.50K"
        assert format_large_number(50) == "$50.00"
    
    def test_calculate_percentage_change(self):
        """Test percentage change calculation"""
        assert calculate_percentage_change(100, 110) == 10.0
        assert calculate_percentage_change(100, 90) == -10.0
        assert calculate_percentage_change(0, 100) == 0.0
    
    def test_sanitize_data(self):
        """Test data sanitization"""
        test_data = {
            'symbol': 'AAPL',
            'price': 150.50,
            'volume': None,
            'timestamp': datetime.now()
        }
        
        sanitized = sanitize_data(test_data)
        
        assert 'symbol' in sanitized
        assert 'price' in sanitized
        assert 'volume' not in sanitized  # None values removed
        assert isinstance(sanitized['timestamp'], str)
    
    def test_calculate_moving_average(self):
        """Test moving average calculation"""
        values = [100, 102, 104, 106, 108]
        ma = calculate_moving_average(values, 3)
        
        assert ma is not None
        assert abs(ma - 106.0) < 0.01  # (104 + 106 + 108) / 3
    
    def test_calculate_moving_average_insufficient_data(self):
        """Test MA with insufficient data"""
        values = [100, 102]
        ma = calculate_moving_average(values, 5)
        
        assert ma is None
    
    def test_detect_price_spike_yes(self):
        """Test spike detection - spike present"""
        current = 120.0
        historical = [100, 101, 100, 99, 101]
        
        is_spike = detect_price_spike(current, historical, threshold=5.0)
        assert is_spike is True
    
    def test_detect_price_spike_no(self):
        """Test spike detection - no spike"""
        current = 102.0
        historical = [100, 101, 100, 99, 101]
        
        is_spike = detect_price_spike(current, historical, threshold=5.0)
        assert is_spike is False
    
    def test_safe_divide_normal(self):
        """Test safe division with normal values"""
        result = safe_divide(10, 2)
        assert result == 5.0
    
    def test_safe_divide_by_zero(self):
        """Test safe division by zero"""
        result = safe_divide(10, 0, default=0.0)
        assert result == 0.0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])