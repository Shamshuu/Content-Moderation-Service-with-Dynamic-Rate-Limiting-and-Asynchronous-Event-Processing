# Content Moderation Service with Dynamic Rate Limiting and Asynchronous Event Processing

A robust backend service for content moderation that demonstrates proficiency in building resilient and scalable APIs with dynamic rate limiting, event-driven architecture, and asynchronous processing.

## 🏗️ Architecture Overview

This project implements a microservices architecture with the following components:

- **API Service**: RESTful API built with FastAPI for content submission and status retrieval
- **Moderation Processor**: Asynchronous worker service for content moderation
- **PostgreSQL Database**: Persistent storage for content and moderation results
- **Redis**: Message queue for event-driven communication between services

### Architecture Diagram

```
┌─────────────┐         ┌──────────────┐         ┌─────────────────┐
│   Client    │────────▶│  API Service │────────▶│    PostgreSQL   │
└─────────────┘         │  (FastAPI)   │         │    Database     │
                        └──────┬───────┘         └─────────────────┘
                               │
                               │ Publish Event
                               ▼
                        ┌──────────────┐
                        │    Redis     │
                        │  (Pub/Sub)   │
                        └──────┬───────┘
                               │
                               │ Subscribe
                               ▼
                        ┌──────────────┐         ┌─────────────────┐
                        │  Moderation  │────────▶│    PostgreSQL   │
                        │  Processor   │         │    Database     │
                        └──────────────┘         └─────────────────┘
```

## ✨ Features

- **Dynamic Rate Limiting**: Token Bucket algorithm with configurable per-user limits
- **Event-Driven Architecture**: Asynchronous processing using Redis Pub/Sub
- **RESTful API**: Clean API design with comprehensive error handling
- **Persistent Storage**: PostgreSQL database with proper schema design
- **Containerization**: Fully dockerized application with Docker Compose
- **Comprehensive Testing**: Unit and integration tests
- **Health Checks**: All services include health check endpoints
- **Observability**: Structured logging throughout the application

## 🚀 Quick Start

### Prerequisites

- Docker and Docker Compose installed
- Git

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/Shamshuu/Content-Moderation-Service-with-Dynamic-Rate-Limiting-and-Asynchronous-Event-Processing
   cd Content-Moderation-Service-with-Dynamic-Rate-Limiting-and-Asynchronous-Event-Processing
   ```

2. **Start all services with Docker Compose**
   ```bash
   docker-compose up --build
   ```

   This single command will:
   - Build the API and Processor services
   - Start PostgreSQL database
   - Start Redis message queue
   - Initialize database schema
   - Start all services with health checks

3. **Verify services are running**
   ```bash
   # Check API health
   curl http://localhost:8000/health
   
   # Expected response: {"status":"healthy","service":"api"}
   ```

## 📚 API Documentation

### Base URL
```
http://localhost:8000
```

### Endpoints

#### 1. Submit Content for Moderation

**POST** `/api/v1/content/submit`

Submit content for moderation. Rate limited to 5 requests per minute per user (configurable).

**Request Body:**
```json
{
  "text": "Content to moderate",
  "userId": "user123"
}
```

**Response (202 Accepted):**
```json
{
  "contentId": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Error Responses:**
- `400 Bad Request`: Invalid input (empty text or userId)
- `429 Too Many Requests`: Rate limit exceeded
- `500 Internal Server Error`: Server error

**Example:**
```bash
curl -X POST http://localhost:8000/api/v1/content/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "This is my content", "userId": "user123"}'
```

#### 2. Get Content Status

**GET** `/api/v1/content/{contentId}/status`

Retrieve the moderation status of submitted content.

**Response (200 OK):**
```json
{
  "contentId": "550e8400-e29b-41d4-a716-446655440000",
  "status": "APPROVED",
  "moderatedAt": "2024-02-10T12:34:56.789Z"
}
```

**Status Values:**
- `PENDING`: Content is awaiting moderation
- `APPROVED`: Content passed moderation
- `REJECTED`: Content failed moderation

**Error Responses:**
- `404 Not Found`: Content ID does not exist

**Example:**
```bash
curl http://localhost:8000/api/v1/content/550e8400-e29b-41d4-a716-446655440000/status
```

#### 3. Health Check

**GET** `/health`

Check API service health status.

**Response (200 OK):**
```json
{
  "status": "healthy",
  "service": "api"
}
```

## 🔧 Configuration

All configuration is managed through environment variables. See [.env.example](.env.example) for available options.

### Key Configuration Options

| Variable | Description | Default |
|----------|-------------|---------|
| `RATE_LIMIT_PER_MINUTE` | Number of requests allowed per user per minute | 5 |
| `RATE_LIMIT_BUCKET_CAPACITY` | Maximum burst capacity for rate limiter | 10 |
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://user:password@database:5432/moderation_db` |
| `REDIS_URL` | Redis connection string | `redis://redis:6379/0` |
| `REDIS_CHANNEL` | Redis Pub/Sub channel name | `content-moderation-events` |

### Customizing Configuration

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` with your values

3. Restart services:
   ```bash
   docker-compose down
   docker-compose up
   ```

## 🧪 Testing

### Running Unit Tests

Unit tests cover rate limiting logic and moderation algorithms.

```bash
# Install test dependencies
pip install -r tests/requirements.txt

# Run unit tests
pytest tests/unit/ -v
```

### Running Integration Tests

Integration tests verify the complete flow from submission to moderation.

**Prerequisites**: Services must be running via Docker Compose.

```bash
# Start services
docker-compose up -d

# Run integration tests
pytest tests/integration/ -v
```

### Test Coverage

- **Unit Tests**:
  - Token Bucket rate limiter functionality
  - Content moderation logic
  - Edge cases and error handling

- **Integration Tests**:
  - End-to-end content submission flow
  - Asynchronous moderation processing
  - Rate limiting enforcement
  - Status retrieval
  - Input validation
  - Error scenarios

## 📊 Rate Limiting Details

### Token Bucket Algorithm

The service implements the Token Bucket algorithm for rate limiting:

- Each user has an independent token bucket
- Tokens are added at a constant rate (configurable)
- Each request consumes one token
- If no tokens are available, the request is rejected with `429 Too Many Requests`
- Supports burst traffic up to the bucket capacity

**Example Behavior** (5 requests/minute, capacity 10):
- User starts with 10 tokens (full bucket)
- Can make 10 rapid requests initially
- After consuming all tokens, must wait for refill
- Tokens refill at rate of 5 per minute (1 every 12 seconds)

## 🎯 Content Moderation Logic

The moderation processor implements the following rules:

1. **Keyword Detection**: Content containing banned keywords is automatically rejected
   - Banned keywords: `badword`, `spam`, `abuse`, `offensive`
   - Case-insensitive matching

2. **Random Moderation**: Clean content is randomly approved/rejected
   - 80% approval rate
   - 20% rejection rate

This is a mock implementation. In production, you would integrate:
- Machine learning models
- Third-party moderation APIs
- Human review workflows

## 🏗️ Project Structure

```
.
├── docker/
│   └── init.sql                 # Database schema initialization
├── src/
│   ├── api/
│   │   ├── app.py              # FastAPI application
│   │   ├── config.py           # Configuration management
│   │   ├── database.py         # Database connection
│   │   ├── event_publisher.py # Redis event publisher
│   │   ├── rate_limiter.py    # Rate limiting implementation
│   │   ├── main.py            # API entry point
│   │   ├── Dockerfile         # API service Dockerfile
│   │   └── requirements.txt   # API dependencies
│   └── processor/
│       ├── processor.py       # Moderation processor
│       ├── config.py          # Processor configuration
│       ├── Dockerfile         # Processor Dockerfile
│       └── requirements.txt   # Processor dependencies
├── tests/
│   ├── unit/
│   │   ├── test_rate_limiter.py
│   │   └── test_moderation.py
│   ├── integration/
│   │   └── test_api_flow.py
│   └── requirements.txt
├── docker-compose.yml          # Service orchestration
├── .env.example               # Environment variables template
├── .gitignore
└── README.md
```

## 🔍 Database Schema

### Content Table
```sql
CREATE TABLE content (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id VARCHAR(255) NOT NULL,
    text TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

### Moderation Results Table
```sql
CREATE TABLE moderation_results (
    content_id UUID PRIMARY KEY REFERENCES content(id) ON DELETE CASCADE,
    status VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    moderated_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT chk_status CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED'))
);
```

## 🐛 Troubleshooting

### Services won't start

```bash
# Check service logs
docker-compose logs api
docker-compose logs processor
docker-compose logs database
docker-compose logs redis

# Restart services
docker-compose restart
```

### Database connection errors

```bash
# Ensure database is healthy
docker-compose ps

# Check database logs
docker-compose logs database

# Recreate database
docker-compose down -v
docker-compose up
```

### Rate limiting not working

```bash
# Check API logs for rate limit events
docker-compose logs api | grep "Rate limit"

# Verify configuration
docker-compose exec api env | grep RATE_LIMIT
```

## 📈 Performance Considerations

- **Rate Limiting**: In-memory token buckets (would use Redis in production for distributed rate limiting)
- **Database**: Connection pooling enabled (1-10 connections)
- **Message Queue**: Redis Pub/Sub for lightweight event distribution
- **Async Processing**: Moderation runs independently of API requests

## 🔐 Security Considerations

Current implementation includes:
- Input validation for all endpoints
- SQL injection prevention (parameterized queries)
- Rate limiting to prevent abuse

**Production enhancements** would include:
- API key authentication
- HTTPS/TLS encryption
- Request signing
- Content encryption at rest
- Audit logging

## 🚦 Health Checks

All services implement health checks for container orchestration:

- **API**: HTTP endpoint `/health`
- **Processor**: Process existence check
- **Database**: PostgreSQL `pg_isready`
- **Redis**: `redis-cli ping`

## 📝 Logging

Structured logging is implemented across all services:

```
2024-02-10 12:34:56 - api.app - INFO - Processing content submission - ContentID: 123, UserID: user1
2024-02-10 12:34:56 - api.rate_limiter - INFO - Rate limit triggered for user: user1
2024-02-10 12:34:57 - processor - INFO - Moderation result - ContentID: 123, Status: APPROVED
```

## 🛠️ Development

### Running Locally Without Docker

**API Service:**
```bash
cd src/api
pip install -r requirements.txt
export DATABASE_URL="postgresql://user:password@localhost:5432/moderation_db"
export REDIS_URL="redis://localhost:6379/0"
python main.py
```

**Processor Service:**
```bash
cd src/processor
pip install -r requirements.txt
export DATABASE_URL="postgresql://user:password@localhost:5432/moderation_db"
export REDIS_URL="redis://localhost:6379/0"
python processor.py
```

### Code Quality

```bash
# Format code
black src/

# Lint code
flake8 src/

# Type checking
mypy src/
```