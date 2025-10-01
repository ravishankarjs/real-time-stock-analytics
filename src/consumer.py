"""
Stream Consumer Service - Processes stock data and calculates analytics
"""
import json
import time
import redis
from typing import Dict, List, Optional
from datetime import datetime
from loguru import logger
import sys

from src.config import config
from src.analytics import StockAnalytics
from src.storage import StorageManager


class StreamConsumer:
    """Consumes stock data from Redis Stream and processes it"""
    
    def __init__(self):
        """Initialize consumer with Redis connection and analytics"""
        self.redis_client = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            db=config.REDIS_DB,
            decode_responses=True
        )
        
        self.stream_name = config.REDIS_STREAM_NAME
        self.group_name = config.REDIS_CONSUMER_GROUP
        self.consumer_name = config.REDIS_CONSUMER_NAME
        
        # Initialize analytics and storage
        self.analytics = StockAnalytics()
        self.storage = StorageManager()
        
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
        
        # Create consumer group if it doesn't exist
        self._setup_consumer_group()
        
        logger.info("Consumer initialized")
    
    def _setup_consumer_group(self):
        """Create consumer group if it doesn't exist"""
        try:
            self.redis_client.xgroup_create(
                self.stream_name,
                self.group_name,
                id='0',
                mkstream=True
            )
            logger.info(f"Created consumer group: {self.group_name}")
        except redis.ResponseError as e:
            if "BUSYGROUP" in str(e):
                logger.info(f"Consumer group {self.group_name} already exists")
            else:
                raise
    
    def parse_message(self, message: Dict) -> Optional[Dict]:
        """
        Parse message from Redis Stream
        
        Args:
            message: Raw message from stream
            
        Returns:
            Parsed stock data dictionary or None if parsing fails
        """
        try:
            data = {
                'symbol': message['symbol'],
                'timestamp': message['timestamp'],
                'price': float(message['price']),
                'open': float(message['open']),
                'high': float(message['high']),
                'low': float(message['low']),
                'volume': int(message['volume']),
                'market_cap': int(message.get('market_cap', 0)),
                'currency': message.get('currency', 'USD'),
                'exchange': message.get('exchange', 'NASDAQ')
            }
            return data
        except (KeyError, ValueError) as e:
            logger.error(f"Error parsing message: {str(e)}")
            return None
    
    def process_message(self, data: Dict) -> bool:
        """
        Process stock data with analytics calculations
        
        Args:
            data: Parsed stock data
            
        Returns:
            True if processing successful, False otherwise
        """
        try:
            symbol = data['symbol']
            
            # Calculate analytics
            analytics_data = self.analytics.calculate_indicators(symbol, data)
            
            # Combine original data with analytics
            processed_data = {**data, **analytics_data}
            
            # Store in cache (Redis) for real-time access
            self.storage.cache_stock_data(symbol, processed_data)
            
            # Store in database (SQLite) for historical analysis
            self.storage.store_stock_data(processed_data)
            
            logger.debug(
                f"Processed {symbol}: ${data['price']:.2f} "
                f"(SMA20: {analytics_data.get('sma_20', 0):.2f})"
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Error processing message: {str(e)}")
            return False
    
    def acknowledge_message(self, message_id: str) -> bool:
        """
        Acknowledge processed message
        
        Args:
            message_id: ID of the message to acknowledge
            
        Returns:
            True if acknowledgment successful
        """
        try:
            self.redis_client.xack(
                self.stream_name,
                self.group_name,
                message_id
            )
            return True
        except Exception as e:
            logger.error(f"Error acknowledging message: {str(e)}")
            return False
    
    def get_pending_messages(self) -> int:
        """Get count of pending messages in the stream"""
        try:
            pending = self.redis_client.xpending(
                self.stream_name,
                self.group_name
            )
            return pending['pending']
        except Exception:
            return 0
    
    def run(self):
        """Main consumer loop"""
        logger.info("Starting consumer service...")
        
        processed_count = 0
        error_count = 0
        last_log_time = time.time()
        
        try:
            while True:
                try:
                    # Read messages from stream
                    messages = self.redis_client.xreadgroup(
                        self.group_name,
                        self.consumer_name,
                        {self.stream_name: '>'},
                        count=10,  # Process up to 10 messages at a time
                        block=1000  # Block for 1 second if no messages
                    )
                    
                    if not messages:
                        # No new messages
                        continue
                    
                    # Process each message
                    for stream, message_list in messages:
                        for message_id, message_data in message_list:
                            # Parse message
                            parsed_data = self.parse_message(message_data)
                            
                            if parsed_data:
                                # Process the data
                                if self.process_message(parsed_data):
                                    # Acknowledge successful processing
                                    self.acknowledge_message(message_id)
                                    processed_count += 1
                                else:
                                    error_count += 1
                            else:
                                error_count += 1
                                # Acknowledge anyway to prevent reprocessing bad data
                                self.acknowledge_message(message_id)
                    
                    # Log statistics every 10 seconds
                    current_time = time.time()
                    if current_time - last_log_time >= 10:
                        pending = self.get_pending_messages()
                        logger.info(
                            f"Stats: Processed={processed_count}, "
                            f"Errors={error_count}, "
                            f"Pending={pending}"
                        )
                        last_log_time = current_time
                        
                except redis.RedisError as e:
                    logger.error(f"Redis error: {str(e)}")
                    time.sleep(5)  # Wait before retrying
                    error_count += 1
                    
        except KeyboardInterrupt:
            logger.info("Consumer stopped by user")
        except Exception as e:
            logger.critical(f"Fatal error in consumer: {str(e)}")
        finally:
            logger.info(
                f"Consumer shutting down. "
                f"Total processed: {processed_count}, Errors: {error_count}"
            )
            self.redis_client.close()
            self.storage.close()


def main():
    """Entry point for the consumer service"""
    consumer = StreamConsumer()
    consumer.run()


if __name__ == "__main__":
    main()