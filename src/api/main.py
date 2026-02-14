#!/usr/bin/env python3
"""
API Service Entry Point
Starts the FastAPI application with Uvicorn
"""
import uvicorn
import sys
import os

# Add src directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from api.config import settings

if __name__ == "__main__":
    uvicorn.run(
        "api.app:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=False,
        log_level="info"
    )
