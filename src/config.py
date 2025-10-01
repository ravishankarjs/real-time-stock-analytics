"""
Configuration management for the Real-Time Stock Analytics Pipeline
"""
import os
from typing import List
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration"""
    
    # Redis Configuration
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    REDIS_DB = int(os.getenv("REDIS_DB", 0))
    REDIS_STREAM_NAME = "stock_prices"
    REDIS_CONSUMER_GROUP = "analytics_group"
    REDIS_CONSUMER_NAME = "consumer_1"
    
    # Stock Configuration
    DEFAULT_STOCKS = ["AAPL", "GOOGL", "MSFT", "TSLA", "AMZN"]
    FETCH_INTERVAL = 2  # seconds between API calls
    
    # Database Configuration
    DATABASE_PATH = "data/stocks.db"
    
    # Analytics Configuration
    SMA_WINDOWS = [5, 10, 20]  # Simple Moving Average windows
    EMA_WINDOWS = [12, 26]     # Exponential Moving Average windows
    RSI_PERIOD = 14            # Relative Strength Index period
    BOLLINGER_PERIOD = 20      # Bollinger Bands period
    BOLLINGER_STD = 2          # Bollinger Bands standard deviations
    
    # Dashboard Configuration
    DASHBOARD_REFRESH_INTERVAL = 2000  # milliseconds
    MAX_CHART_POINTS = 500  # Maximum points to display on charts
    
    # Logging Configuration
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_PATH = "logs/app.log"
    
    # API Configuration
    MAX_RETRIES = 3
    RETRY_DELAY = 5  # seconds
    API_TIMEOUT = 10  # seconds
    
    @classmethod
    def get_stocks(cls) -> List[str]:
        """Get list of stocks to track"""
        stocks_env = os.getenv("STOCKS")
        if stocks_env:
            return [s.strip().upper() for s in stocks_env.split(",")]
        return cls.DEFAULT_STOCKS
    
    @classmethod
    def validate(cls) -> bool:
        """Validate configuration"""
        try:
            # Check if data directory exists
            os.makedirs(os.path.dirname(cls.DATABASE_PATH), exist_ok=True)
            os.makedirs(os.path.dirname(cls.LOG_PATH), exist_ok=True)
            return True
        except Exception as e:
            print(f"Configuration validation failed: {e}")
            return False


# Create singleton instance
config = Config()