"""
Token Bucket Rate Limiter Implementation

The Token Bucket algorithm maintains a bucket of tokens for each user.
Tokens are added at a fixed rate. Each request consumes a token.
If no tokens are available, the request is rate-limited.
"""
import time
import threading
from typing import Dict
import logging

logger = logging.getLogger(__name__)


class TokenBucket:
    """
    Token bucket for rate limiting individual users.
    
    Attributes:
        capacity: Maximum number of tokens the bucket can hold
        tokens: Current number of tokens in the bucket
        fill_rate: Number of tokens added per second
        last_update: Timestamp of last token refill
    """
    
    def __init__(self, tokens_per_interval: int, interval_seconds: int, capacity: int):
        """
        Initialize a token bucket.
        
        Args:
            tokens_per_interval: Number of tokens to add per interval
            interval_seconds: Time interval in seconds
            capacity: Maximum bucket capacity
        """
        self.capacity = capacity
        self.tokens = float(capacity)  # Start with full bucket
        self.fill_rate = tokens_per_interval / interval_seconds  # Tokens per second
        self.last_update = time.time()
        self.lock = threading.Lock()
    
    def consume(self, tokens: int = 1) -> bool:
        """
        Attempt to consume tokens from the bucket.
        
        Args:
            tokens: Number of tokens to consume
            
        Returns:
            True if tokens were consumed, False if not enough tokens available
        """
        with self.lock:
            now = time.time()
            
            # Calculate time elapsed and refill tokens
            elapsed = now - self.last_update
            self.tokens = min(
                self.capacity,
                self.tokens + elapsed * self.fill_rate
            )
            self.last_update = now
            
            # Check if enough tokens are available
            if self.tokens >= tokens:
                self.tokens -= tokens
                return True
            
            return False


class TokenBucketRateLimiter:
    """
    Rate limiter using token bucket algorithm for multiple users.
    
    Maintains separate token buckets for each user ID.
    """
    
    def __init__(
        self,
        tokens_per_interval: int,
        interval_seconds: int,
        bucket_capacity: int
    ):
        """
        Initialize the rate limiter.
        
        Args:
            tokens_per_interval: Number of requests allowed per interval
            interval_seconds: Time interval in seconds
            bucket_capacity: Maximum burst capacity
        """
        self.tokens_per_interval = tokens_per_interval
        self.interval_seconds = interval_seconds
        self.bucket_capacity = bucket_capacity
        self.buckets: Dict[str, TokenBucket] = {}
        self.buckets_lock = threading.Lock()
        
        logger.info(
            f"Rate limiter initialized: {tokens_per_interval} requests per "
            f"{interval_seconds}s, capacity: {bucket_capacity}"
        )
    
    def _get_bucket(self, user_id: str) -> TokenBucket:
        """
        Get or create a token bucket for a user.
        
        Args:
            user_id: User identifier
            
        Returns:
            TokenBucket instance for the user
        """
        with self.buckets_lock:
            if user_id not in self.buckets:
                self.buckets[user_id] = TokenBucket(
                    self.tokens_per_interval,
                    self.interval_seconds,
                    self.bucket_capacity
                )
                logger.debug(f"Created new token bucket for user: {user_id}")
            
            return self.buckets[user_id]
    
    def is_rate_limited(self, user_id: str) -> bool:
        """
        Check if a user is rate limited.
        
        Args:
            user_id: User identifier
            
        Returns:
            True if rate limited, False otherwise
        """
        bucket = self._get_bucket(user_id)
        
        # Try to consume one token
        allowed = bucket.consume(1)
        
        if not allowed:
            logger.info(f"Rate limit triggered for user: {user_id}")
        
        return not allowed
    
    def get_bucket_status(self, user_id: str) -> dict:
        """
        Get current bucket status for a user (for testing/debugging).
        
        Args:
            user_id: User identifier
            
        Returns:
            Dictionary with bucket status information
        """
        bucket = self._get_bucket(user_id)
        
        with bucket.lock:
            return {
                "user_id": user_id,
                "tokens": bucket.tokens,
                "capacity": bucket.capacity,
                "fill_rate": bucket.fill_rate
            }
