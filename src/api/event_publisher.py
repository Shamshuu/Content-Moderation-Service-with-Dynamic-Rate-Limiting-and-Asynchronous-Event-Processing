"""
Event Publisher for Redis Pub/Sub
Publishes content submission events to Redis channel
"""
import json
import logging
import redis
from .config import settings

logger = logging.getLogger(__name__)


class EventPublisher:
    """
    Publisher for content moderation events using Redis Pub/Sub.
    """
    
    def __init__(self):
        """Initialize Redis connection for publishing events"""
        try:
            self.redis_client = redis.from_url(
                settings.REDIS_URL,
                decode_responses=True
            )
            # Test connection
            self.redis_client.ping()
            logger.info(f"Event publisher connected to Redis: {settings.REDIS_URL}")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {str(e)}")
            raise
    
    def publish_content_submitted(self, event_data: dict) -> None:
        """
        Publish a ContentSubmitted event to Redis channel.
        
        Args:
            event_data: Dictionary containing contentId, text, and userId
        """
        try:
            event_payload = {
                "eventType": "ContentSubmitted",
                "data": event_data
            }
            
            message = json.dumps(event_payload)
            
            # Publish to Redis channel
            subscribers = self.redis_client.publish(
                settings.REDIS_CHANNEL,
                message
            )
            
            logger.info(
                f"Published ContentSubmitted event - ContentID: {event_data['contentId']}, "
                f"Subscribers: {subscribers}"
            )
            
        except Exception as e:
            logger.error(f"Failed to publish event: {str(e)}")
            raise
    
    def close(self):
        """Close Redis connection"""
        try:
            self.redis_client.close()
            logger.info("Event publisher connection closed")
        except Exception as e:
            logger.error(f"Error closing Redis connection: {str(e)}")
