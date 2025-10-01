"""
Mock data generator for demo purposes when yfinance API is unavailable
"""
import random
from datetime import datetime
from typing import Dict

class MockStockData:
    """Generate realistic mock stock data"""
    
    def __init__(self):
        # Base prices for each stock
        self.base_prices = {
            'AAPL': 178.50,
            'GOOGL': 141.20,
            'MSFT': 378.90,
            'TSLA': 242.80,
            'AMZN': 145.30
        }
        
        # Current prices (will fluctuate)
        self.current_prices = self.base_prices.copy()
    
    def generate_stock_data(self, symbol: str) -> Dict:
        """
        Generate mock stock data with realistic price movements
        
        Args:
            symbol: Stock ticker symbol
            
        Returns:
            Dictionary with stock data
        """
        if symbol not in self.current_prices:
            return None
        
        # Get current price
        current_price = self.current_prices[symbol]
        
        # Generate realistic price movement (-0.5% to +0.5%)
        change_pct = random.uniform(-0.005, 0.005)
        new_price = current_price * (1 + change_pct)
        
        # Keep price within reasonable bounds
        base = self.base_prices[symbol]
        if new_price < base * 0.95:
            new_price = base * 0.95
        elif new_price > base * 1.05:
            new_price = base * 1.05
        
        # Update current price
        self.current_prices[symbol] = new_price
        
        # Generate OHLC data
        open_price = current_price
        high_price = max(open_price, new_price) * random.uniform(1.0, 1.002)
        low_price = min(open_price, new_price) * random.uniform(0.998, 1.0)
        
        # Generate volume
        base_volume = 1000000
        volume = int(base_volume * random.uniform(0.8, 1.2))
        
        # Market cap
        market_caps = {
            'AAPL': 2800000000000,
            'GOOGL': 1800000000000,
            'MSFT': 2900000000000,
            'TSLA': 750000000000,
            'AMZN': 1500000000000
        }
        
        return {
            "symbol": symbol,
            "timestamp": datetime.now().isoformat(),
            "price": round(new_price, 2),
            "open": round(open_price, 2),
            "high": round(high_price, 2),
            "low": round(low_price, 2),
            "volume": volume,
            "market_cap": market_caps.get(symbol, 1000000000000),
            "currency": "USD",
            "exchange": "NASDAQ"
        }