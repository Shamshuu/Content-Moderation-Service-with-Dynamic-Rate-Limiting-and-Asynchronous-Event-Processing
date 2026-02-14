"""
Database connection and initialization
"""
import psycopg2
from psycopg2 import pool
import logging
from .config import settings

logger = logging.getLogger(__name__)

# Connection pool
connection_pool = None


def init_db():
    """Initialize database connection pool"""
    global connection_pool
    
    try:
        connection_pool = psycopg2.pool.SimpleConnectionPool(
            1,  # minconn
            10,  # maxconn
            settings.DATABASE_URL
        )
        logger.info("Database connection pool initialized")
    except Exception as e:
        logger.error(f"Failed to initialize database connection pool: {str(e)}")
        raise


def get_db():
    """
    Get a database connection from the pool.
    
    Yields:
        Database connection
    """
    global connection_pool
    
    if connection_pool is None:
        init_db()
    
    conn = connection_pool.getconn()
    try:
        yield conn
    finally:
        connection_pool.putconn(conn)
