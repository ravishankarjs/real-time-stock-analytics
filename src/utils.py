"""
Utility Functions - Helper methods for the stock analytics pipeline
"""
import time
import functools
from typing import Callable, Any, Optional
from datetime import datetime, timedelta
from loguru import logger
import redis
import json


def retry_on_failure(max_retries: int = 3, delay: int = 5):
    """
    Decorator to retry a function on failure
    
    Args:
        max_retries: Maximum number of retry attempts
        delay: Delay between retries in seconds
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1:
                        logger.error(
                            f"Function {func.__name__} failed after {max_retries} attempts: {str(e)}"
                        )
                        raise
                    logger.warning(
                        f"Function {func.__name__} failed (attempt {attempt + 1}/{max_retries}): {str(e)}. "
                        f"Retrying in {delay} seconds..."
                    )
                    time.sleep(delay)
            return None
        return wrapper
    return decorator


def timing_decorator(func: Callable) -> Callable:
    """
    Decorator to measure function execution time
    
    Args:
        func: Function to measure
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs) -> Any:
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        execution_time = end_time - start_time
        
        logger.debug(
            f"Function {func.__name__} executed in {execution_time:.4f} seconds"
        )
        return result
    return wrapper


def validate_stock_symbol(symbol: str) -> bool:
    """
    Validate stock ticker symbol format
    
    Args:
        symbol: Stock ticker symbol
        
    Returns:
        True if valid, False otherwise
    """
    if not symbol:
        return False
    
    # Basic validation: 1-5 uppercase letters
    if not symbol.isalpha():
        return False
    
    if not symbol.isupper():
        return False
    
    if len(symbol) < 1 or len(symbol) > 5:
        return False
    
    return True


def format_large_number(num: int) -> str:
    """
    Format large numbers with K, M, B suffixes
    
    Args:
        num: Number to format
        
    Returns:
        Formatted string
    """
    if num >= 1_000_000_000:
        return f"${num / 1_000_000_000:.2f}B"
    elif num >= 1_000_000:
        return f"${num / 1_000_000:.2f}M"
    elif num >= 1_000:
        return f"${num / 1_000:.2f}K"
    else:
        return f"${num:.2f}"


def calculate_percentage_change(old_value: float, new_value: float) -> float:
    """
    Calculate percentage change between two values
    
    Args:
        old_value: Original value
        new_value: New value
        
    Returns:
        Percentage change
    """
    if old_value == 0:
        return 0.0
    
    return ((new_value - old_value) / old_value) * 100


def is_market_open() -> bool:
    """
    Check if US stock market is currently open
    (Simplified - doesn't account for holidays)
    
    Returns:
        True if market is open, False otherwise
    """
    now = datetime.now()
    
    # Check if weekday (Monday=0, Sunday=6)
    if now.weekday() >= 5:  # Saturday or Sunday
        return False
    
    # Market hours: 9:30 AM - 4:00 PM EST
    market_open = now.replace(hour=9, minute=30, second=0, microsecond=0)
    market_close = now.replace(hour=16, minute=0, second=0, microsecond=0)
    
    return market_open <= now <= market_close


def get_time_until_market_open() -> Optional[timedelta]:
    """
    Calculate time until market opens
    
    Returns:
        Timedelta until market open, or None if market is open
    """
    if is_market_open():
        return None
    
    now = datetime.now()
    
    # If it's weekend, calculate until Monday 9:30 AM
    if now.weekday() >= 5:
        days_until_monday = (7 - now.weekday()) % 7
        if days_until_monday == 0:
            days_until_monday = 1
        next_open = now + timedelta(days=days_until_monday)
        next_open = next_open.replace(hour=9, minute=30, second=0, microsecond=0)
    else:
        # Same day or next day
        next_open = now.replace(hour=9, minute=30, second=0, microsecond=0)
        if now.hour >= 16:  # After market close
            next_open += timedelta(days=1)
    
    return next_open - now


def sanitize_data(data: dict) -> dict:
    """
    Sanitize data dictionary by removing None values and converting types
    
    Args:
        data: Dictionary to sanitize
        
    Returns:
        Sanitized dictionary
    """
    sanitized = {}
    
    for key, value in data.items():
        if value is None:
            continue
        
        # Convert to appropriate type
        if isinstance(value, (int, float)):
            sanitized[key] = value
        elif isinstance(value, str):
            sanitized[key] = value.strip()
        elif isinstance(value, datetime):
            sanitized[key] = value.isoformat()
        else:
            sanitized[key] = str(value)
    
    return sanitized


def get_redis_info(redis_client: redis.Redis) -> dict:
    """
    Get Redis server information
    
    Args:
        redis_client: Redis client instance
        
    Returns:
        Dictionary with Redis info
    """
    try:
        info = redis_client.info()
        return {
            'version': info.get('redis_version'),
            'uptime_days': info.get('uptime_in_days'),
            'connected_clients': info.get('connected_clients'),
            'used_memory_human': info.get('used_memory_human'),
            'total_commands_processed': info.get('total_commands_processed')
        }
    except Exception as e:
        logger.error(f"Error getting Redis info: {str(e)}")
        return {}


def calculate_moving_average(values: list, window: int) -> Optional[float]:
    """
    Calculate simple moving average
    
    Args:
        values: List of numeric values
        window: Window size
        
    Returns:
        Moving average or None if insufficient data
    """
    if len(values) < window:
        return None
    
    return sum(values[-window:]) / window


def detect_price_spike(
    current_price: float, 
    historical_prices: list, 
    threshold: float = 5.0
) -> bool:
    """
    Detect if current price is a spike compared to recent history
    
    Args:
        current_price: Current price
        historical_prices: List of recent prices
        threshold: Threshold percentage for spike detection
        
    Returns:
        True if spike detected, False otherwise
    """
    if len(historical_prices) < 5:
        return False
    
    avg_price = sum(historical_prices[-5:]) / 5
    change_pct = abs(((current_price - avg_price) / avg_price) * 100)
    
    return change_pct > threshold


def format_timestamp(timestamp: str, format_str: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    Format ISO timestamp to readable string
    
    Args:
        timestamp: ISO format timestamp string
        format_str: Desired format string
        
    Returns:
        Formatted timestamp string
    """
    try:
        dt = datetime.fromisoformat(timestamp)
        return dt.strftime(format_str)
    except Exception as e:
        logger.error(f"Error formatting timestamp: {str(e)}")
        return timestamp


def create_alert_message(symbol: str, price: float, indicator: str, value: float) -> str:
    """
    Create formatted alert message
    
    Args:
        symbol: Stock symbol
        price: Current price
        indicator: Indicator name
        value: Indicator value
        
    Returns:
        Formatted alert message
    """
    return f"🚨 ALERT: {symbol} @ ${price:.2f} | {indicator}: {value:.2f}"


def batch_process(items: list, batch_size: int = 10):
    """
    Generator to process items in batches
    
    Args:
        items: List of items to process
        batch_size: Size of each batch
        
    Yields:
        Batches of items
    """
    for i in range(0, len(items), batch_size):
        yield items[i:i + batch_size]


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """
    Safely divide two numbers, returning default if denominator is zero
    
    Args:
        numerator: Numerator
        denominator: Denominator
        default: Default value if division fails
        
    Returns:
        Division result or default
    """
    if denominator == 0:
        return default
    return numerator / denominator


def get_cache_key(prefix: str, *args) -> str:
    """
    Generate cache key from prefix and arguments
    
    Args:
        prefix: Key prefix
        *args: Additional key components
        
    Returns:
        Cache key string
    """
    parts = [prefix] + [str(arg) for arg in args]
    return ":".join(parts)


def log_system_metrics(redis_client: redis.Redis, storage_stats: dict):
    """
    Log system metrics for monitoring
    
    Args:
        redis_client: Redis client
        storage_stats: Storage statistics
    """
    redis_info = get_redis_info(redis_client)
    
    logger.info(
        f"System Metrics - "
        f"Redis Memory: {redis_info.get('used_memory_human', 'N/A')}, "
        f"Connected Clients: {redis_info.get('connected_clients', 'N/A')}, "
        f"Storage: {storage_stats.get('total_records', 0)} records"
    )


def health_check_all_services(redis_client: redis.Redis) -> dict:
    """
    Perform health check on all services
    
    Args:
        redis_client: Redis client
        
    Returns:
        Dictionary with health status of each service
    """
    health = {
        'redis': False,
        'stream_exists': False,
        'timestamp': datetime.now().isoformat()
    }
    
    try:
        # Check Redis connection
        redis_client.ping()
        health['redis'] = True
        
        # Check if stream exists
        stream_info = redis_client.xinfo_stream('stock_prices')
        health['stream_exists'] = True
        health['stream_length'] = stream_info['length']
        
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
    
    return health