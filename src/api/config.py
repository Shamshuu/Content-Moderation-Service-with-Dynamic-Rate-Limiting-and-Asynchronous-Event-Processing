"""
Configuration management using environment variables
"""
import os
from pydantic import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Database configuration
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://user:password@database:5432/moderation_db"
    )
    
    # Redis configuration
    REDIS_URL: str = os.getenv(
        "REDIS_URL",
        "redis://redis:6379/0"
    )
    
    # Rate limiting configuration
    RATE_LIMIT_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "5"))
    RATE_LIMIT_BUCKET_CAPACITY: int = int(os.getenv("RATE_LIMIT_BUCKET_CAPACITY", "10"))
    
    # Redis channel for events
    REDIS_CHANNEL: str = os.getenv("REDIS_CHANNEL", "content-moderation-events")
    
    # API configuration
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    
    class Config:
        env_file = ".env"


settings = Settings()
