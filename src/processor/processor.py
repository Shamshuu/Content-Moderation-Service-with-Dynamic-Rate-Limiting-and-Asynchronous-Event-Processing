"""
Moderation Processor Service
Consumes events from Redis and processes content moderation
"""
import json
import logging
import time
import random
import signal
import sys
from datetime import datetime

import redis
import psycopg2
from config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ModerationProcessor:
    """
    Moderation processor that consumes events and performs content moderation.
    """
    
    def __init__(self):
        """Initialize Redis and database connections"""
        self.running = True
        self.redis_client = None
        self.db_conn = None
        self.pubsub = None
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.running = False
    
    def connect(self):
        """Establish connections to Redis and database"""
        try:
            # Connect to Redis
            self.redis_client = redis.from_url(
                settings.REDIS_URL,
                decode_responses=True
            )
            self.redis_client.ping()
            logger.info(f"Connected to Redis: {settings.REDIS_URL}")
            
            # Subscribe to channel
            self.pubsub = self.redis_client.pubsub()
            self.pubsub.subscribe(settings.REDIS_CHANNEL)
            logger.info(f"Subscribed to channel: {settings.REDIS_CHANNEL}")
            
            # Connect to database
            self.db_conn = psycopg2.connect(settings.DATABASE_URL)
            logger.info("Connected to database")
            
        except Exception as e:
            logger.error(f"Failed to establish connections: {str(e)}")
            raise
    
    def moderate_content(self, content_text: str) -> str:
        """
        Perform content moderation logic.
        
        This is a mock implementation that:
        1. Checks for the keyword 'badword' and rejects if found
        2. Otherwise randomly approves/rejects (80% approval rate)
        
        Args:
            content_text: The text content to moderate
            
        Returns:
            Moderation status: 'APPROVED' or 'REJECTED'
        """
        # Check for banned keywords
        banned_keywords = ['badword', 'spam', 'abuse', 'offensive']
        
        content_lower = content_text.lower()
        for keyword in banned_keywords:
            if keyword in content_lower:
                logger.info(f"Content rejected due to keyword: {keyword}")
                return 'REJECTED'
        
        # Random moderation (80% approval rate)
        if random.random() < 0.8:
            return 'APPROVED'
        else:
            return 'REJECTED'
    
    def process_event(self, event_data: dict):
        """
        Process a ContentSubmitted event.
        
        Args:
            event_data: Event payload containing contentId, text, and userId
        """
        try:
            content_id = event_data.get('contentId')
            text = event_data.get('text')
            user_id = event_data.get('userId')
            
            if not all([content_id, text, user_id]):
                logger.error(f"Invalid event data: {event_data}")
                return
            
            logger.info(f"Processing moderation - ContentID: {content_id}, UserID: {user_id}")
            
            # Perform moderation
            moderation_status = self.moderate_content(text)
            moderated_at = datetime.utcnow()
            
            logger.info(f"Moderation result - ContentID: {content_id}, Status: {moderation_status}")
            
            # Update database with moderation result
            cursor = self.db_conn.cursor()
            try:
                cursor.execute(
                    """
                    UPDATE moderation_results
                    SET status = %s, moderated_at = %s
                    WHERE content_id = %s
                    """,
                    (moderation_status, moderated_at, content_id)
                )
                
                self.db_conn.commit()
                logger.info(f"Database updated - ContentID: {content_id}")
                
            except Exception as db_error:
                self.db_conn.rollback()
                logger.error(f"Database error: {str(db_error)}")
            finally:
                cursor.close()
                
        except Exception as e:
            logger.error(f"Error processing event: {str(e)}")
    
    def run(self):
        """
        Main processing loop.
        Continuously listens for events and processes them.
        """
        logger.info("Moderation processor started, waiting for events...")
        
        try:
            for message in self.pubsub.listen():
                if not self.running:
                    logger.info("Shutdown signal received, stopping...")
                    break
                
                if message['type'] == 'message':
                    try:
                        # Parse event payload
                        event = json.loads(message['data'])
                        
                        if event.get('eventType') == 'ContentSubmitted':
                            self.process_event(event.get('data', {}))
                        else:
                            logger.warning(f"Unknown event type: {event.get('eventType')}")
                            
                    except json.JSONDecodeError as e:
                        logger.error(f"Failed to parse message: {str(e)}")
                    except Exception as e:
                        logger.error(f"Error handling message: {str(e)}")
                        
        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received, shutting down...")
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {str(e)}")
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Cleanup connections on shutdown"""
        logger.info("Cleaning up connections...")
        
        if self.pubsub:
            try:
                self.pubsub.unsubscribe()
                self.pubsub.close()
                logger.info("Redis pubsub closed")
            except Exception as e:
                logger.error(f"Error closing pubsub: {str(e)}")
        
        if self.redis_client:
            try:
                self.redis_client.close()
                logger.info("Redis connection closed")
            except Exception as e:
                logger.error(f"Error closing Redis: {str(e)}")
        
        if self.db_conn:
            try:
                self.db_conn.close()
                logger.info("Database connection closed")
            except Exception as e:
                logger.error(f"Error closing database: {str(e)}")


def main():
    """Main entry point"""
    logger.info("Starting Moderation Processor Service...")
    
    processor = ModerationProcessor()
    
    # Retry connection with exponential backoff
    max_retries = 5
    retry_delay = 2
    
    for attempt in range(max_retries):
        try:
            processor.connect()
            break
        except Exception as e:
            if attempt < max_retries - 1:
                logger.warning(f"Connection attempt {attempt + 1} failed, retrying in {retry_delay}s...")
                time.sleep(retry_delay)
                retry_delay *= 2
            else:
                logger.error("Max connection retries reached, exiting...")
                sys.exit(1)
    
    # Start processing
    processor.run()
    
    logger.info("Moderation Processor Service stopped")


if __name__ == "__main__":
    main()
