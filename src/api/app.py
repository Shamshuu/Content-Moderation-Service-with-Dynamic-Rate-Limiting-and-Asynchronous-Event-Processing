"""
Content Moderation API Service
Main FastAPI application with rate limiting and event publishing
"""
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator
from typing import Optional
import uuid
import logging
from datetime import datetime

from .database import get_db, init_db
from .rate_limiter import TokenBucketRateLimiter
from .event_publisher import EventPublisher
from .config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Content Moderation API",
    description="API for content submission and moderation status retrieval",
    version="1.0.0"
)

# Initialize components
rate_limiter = TokenBucketRateLimiter(
    tokens_per_interval=settings.RATE_LIMIT_PER_MINUTE,
    interval_seconds=60,
    bucket_capacity=settings.RATE_LIMIT_BUCKET_CAPACITY
)
event_publisher = EventPublisher()


# Request/Response Models
class ContentSubmissionRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Content text to moderate")
    userId: str = Field(..., min_length=1, description="User ID submitting the content")
    
    @validator('text')
    def text_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('text must not be empty')
        return v
    
    @validator('userId')
    def user_id_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('userId must not be empty')
        return v


class ContentSubmissionResponse(BaseModel):
    contentId: str = Field(..., description="Unique identifier for the submitted content")


class ContentStatusResponse(BaseModel):
    contentId: str
    status: str = Field(..., description="Moderation status: PENDING, APPROVED, or REJECTED")
    moderatedAt: Optional[str] = None


class ErrorResponse(BaseModel):
    error: str
    message: str


# Health check endpoint
@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint for container orchestration"""
    return {"status": "healthy", "service": "api"}


# API Endpoints
@app.post(
    "/api/v1/content/submit",
    response_model=ContentSubmissionResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        202: {"description": "Content accepted for moderation"},
        400: {"description": "Invalid input", "model": ErrorResponse},
        429: {"description": "Rate limit exceeded", "model": ErrorResponse},
        500: {"description": "Internal server error", "model": ErrorResponse}
    },
    tags=["Content Moderation"]
)
async def submit_content(request: ContentSubmissionRequest):
    """
    Submit content for moderation.
    
    This endpoint accepts content submissions and applies per-user rate limiting.
    If accepted, the content is queued for asynchronous moderation processing.
    """
    try:
        # Apply rate limiting
        if rate_limiter.is_rate_limited(request.userId):
            logger.warning(f"Rate limit exceeded for user: {request.userId}")
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error": "RateLimitExceeded",
                    "message": f"Rate limit of {settings.RATE_LIMIT_PER_MINUTE} requests per minute exceeded. Please try again later."
                }
            )
        
        # Generate unique content ID
        content_id = str(uuid.uuid4())
        logger.info(f"Processing content submission - ContentID: {content_id}, UserID: {request.userId}")
        
        # Store content in database with PENDING status
        db = next(get_db())
        try:
            cursor = db.cursor()
            
            # Insert content
            cursor.execute(
                """
                INSERT INTO content (id, user_id, text, created_at)
                VALUES (%s, %s, %s, %s)
                """,
                (content_id, request.userId, request.text, datetime.utcnow())
            )
            
            # Insert initial moderation result with PENDING status
            cursor.execute(
                """
                INSERT INTO moderation_results (content_id, status)
                VALUES (%s, %s)
                """,
                (content_id, 'PENDING')
            )
            
            db.commit()
            logger.info(f"Content stored in database - ContentID: {content_id}")
            
        except Exception as db_error:
            db.rollback()
            logger.error(f"Database error: {str(db_error)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={
                    "error": "DatabaseError",
                    "message": "Failed to store content"
                }
            )
        finally:
            cursor.close()
        
        # Publish event to message queue
        event_payload = {
            "contentId": content_id,
            "text": request.text,
            "userId": request.userId
        }
        
        try:
            event_publisher.publish_content_submitted(event_payload)
            logger.info(f"ContentSubmitted event published - ContentID: {content_id}")
        except Exception as pub_error:
            logger.error(f"Failed to publish event: {str(pub_error)}")
            # Note: Content is already saved, so we log but don't fail the request
        
        return ContentSubmissionResponse(contentId=content_id)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in submit_content: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "InternalServerError",
                "message": "An unexpected error occurred while processing your request"
            }
        )


@app.get(
    "/api/v1/content/{contentId}/status",
    response_model=ContentStatusResponse,
    responses={
        200: {"description": "Content status retrieved successfully"},
        404: {"description": "Content not found", "model": ErrorResponse},
        500: {"description": "Internal server error", "model": ErrorResponse}
    },
    tags=["Content Moderation"]
)
async def get_content_status(contentId: str):
    """
    Retrieve the moderation status of submitted content.
    
    Returns the current moderation status (PENDING, APPROVED, or REJECTED)
    for the specified content ID.
    """
    try:
        # Validate UUID format
        try:
            uuid.UUID(contentId)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error": "NotFound",
                    "message": f"Content with ID {contentId} not found"
                }
            )
        
        logger.info(f"Retrieving status for ContentID: {contentId}")
        
        # Query database for content status
        db = next(get_db())
        try:
            cursor = db.cursor()
            cursor.execute(
                """
                SELECT mr.status, mr.moderated_at
                FROM moderation_results mr
                WHERE mr.content_id = %s
                """,
                (contentId,)
            )
            
            result = cursor.fetchone()
            cursor.close()
            
            if not result:
                logger.warning(f"Content not found - ContentID: {contentId}")
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail={
                        "error": "NotFound",
                        "message": f"Content with ID {contentId} not found"
                    }
                )
            
            status_value, moderated_at = result
            
            response = {
                "contentId": contentId,
                "status": status_value
            }
            
            if moderated_at:
                response["moderatedAt"] = moderated_at.isoformat()
            
            logger.info(f"Status retrieved - ContentID: {contentId}, Status: {status_value}")
            return ContentStatusResponse(**response)
            
        except HTTPException:
            raise
        except Exception as db_error:
            logger.error(f"Database error: {str(db_error)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={
                    "error": "DatabaseError",
                    "message": "Failed to retrieve content status"
                }
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in get_content_status: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "InternalServerError",
                "message": "An unexpected error occurred while processing your request"
            }
        )


# Custom exception handler for better error responses
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Custom handler to format HTTP exceptions consistently"""
    if isinstance(exc.detail, dict):
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.detail
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "Error",
            "message": str(exc.detail)
        }
    )


@app.on_event("startup")
async def startup_event():
    """Initialize database connection on startup"""
    logger.info("Starting API service...")
    init_db()
    logger.info("Database initialized")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down API service...")
    event_publisher.close()
    logger.info("API service shutdown complete")
