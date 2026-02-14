"""
Unit Tests for Token Bucket Rate Limiter
"""
import pytest
import time
from src.api.rate_limiter import TokenBucket, TokenBucketRateLimiter


class TestTokenBucket:
    """Test cases for TokenBucket class"""
    
    def test_initial_bucket_full(self):
        """Test that bucket starts with full capacity"""
        bucket = TokenBucket(tokens_per_interval=10, interval_seconds=60, capacity=10)
        assert bucket.tokens == 10
        assert bucket.capacity == 10
    
    def test_consume_token_success(self):
        """Test successful token consumption"""
        bucket = TokenBucket(tokens_per_interval=10, interval_seconds=60, capacity=10)
        
        # Should be able to consume tokens
        assert bucket.consume(1) is True
        assert bucket.consume(1) is True
    
    def test_consume_all_tokens(self):
        """Test consuming all available tokens"""
        bucket = TokenBucket(tokens_per_interval=5, interval_seconds=60, capacity=5)
        
        # Consume all tokens
        for i in range(5):
            assert bucket.consume(1) is True
        
        # Next consumption should fail
        assert bucket.consume(1) is False
    
    def test_token_refill(self):
        """Test that tokens refill over time"""
        # 10 tokens per 1 second (very fast refill for testing)
        bucket = TokenBucket(tokens_per_interval=10, interval_seconds=1, capacity=10)
        
        # Consume all tokens
        for i in range(10):
            bucket.consume(1)
        
        # Should fail immediately
        assert bucket.consume(1) is False
        
        # Wait for refill (0.2 seconds = 2 tokens)
        time.sleep(0.2)
        
        # Should have at least 1 token now
        assert bucket.consume(1) is True
    
    def test_bucket_capacity_limit(self):
        """Test that tokens don't exceed capacity"""
        bucket = TokenBucket(tokens_per_interval=10, interval_seconds=1, capacity=5)
        
        # Wait longer than needed to fill
        time.sleep(2)
        
        # Should still only have capacity amount
        for i in range(5):
            assert bucket.consume(1) is True
        
        # Next should fail
        assert bucket.consume(1) is False


class TestTokenBucketRateLimiter:
    """Test cases for TokenBucketRateLimiter class"""
    
    def test_different_users_independent_limits(self):
        """Test that different users have independent rate limits"""
        limiter = TokenBucketRateLimiter(
            tokens_per_interval=2,
            interval_seconds=60,
            bucket_capacity=2
        )
        
        # User1 consumes all tokens
        assert limiter.is_rate_limited("user1") is False
        assert limiter.is_rate_limited("user1") is False
        assert limiter.is_rate_limited("user1") is True
        
        # User2 should still have tokens
        assert limiter.is_rate_limited("user2") is False
        assert limiter.is_rate_limited("user2") is False
    
    def test_rate_limiting_threshold(self):
        """Test that rate limiting kicks in at correct threshold"""
        limiter = TokenBucketRateLimiter(
            tokens_per_interval=3,
            interval_seconds=60,
            bucket_capacity=3
        )
        
        user_id = "test_user"
        
        # First 3 requests should pass
        for i in range(3):
            assert limiter.is_rate_limited(user_id) is False, f"Request {i+1} should not be rate limited"
        
        # 4th request should be rate limited
        assert limiter.is_rate_limited(user_id) is True
    
    def test_get_bucket_status(self):
        """Test bucket status retrieval"""
        limiter = TokenBucketRateLimiter(
            tokens_per_interval=5,
            interval_seconds=60,
            bucket_capacity=10
        )
        
        user_id = "status_test_user"
        
        # Get initial status
        status = limiter.get_bucket_status(user_id)
        assert status["user_id"] == user_id
        assert status["capacity"] == 10
        assert status["tokens"] == 10
        
        # Consume a token
        limiter.is_rate_limited(user_id)
        
        # Check updated status
        status = limiter.get_bucket_status(user_id)
        assert status["tokens"] == 9


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
