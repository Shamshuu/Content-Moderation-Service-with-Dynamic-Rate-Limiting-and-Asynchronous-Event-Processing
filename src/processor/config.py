"""
Configuration for Moderation Processor Service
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
    
    # Redis channel for events
    REDIS_CHANNEL: str = os.getenv("REDIS_CHANNEL", "content-moderation-events")
    
    class Config:
        env_file = ".env"


settings = Settings()
