# Architecture Documentation

## System Architecture

### Overview

The Content Moderation Service implements a microservices architecture with event-driven asynchronous processing. This design prioritizes scalability, resilience, and separation of concerns.

### Architectural Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                          Client Layer                                │
│                    (Web, Mobile, External APIs)                      │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ HTTP/REST
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                          API Gateway                                 │
│                         (Port 8000)                                  │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  FastAPI Application                                         │  │
│  │  • Rate Limiting Middleware (Token Bucket)                   │  │
│  │  • Request Validation                                        │  │
│  │  • Error Handling                                            │  │
│  │  • Logging & Observability                                   │  │
│  └──────────────────────────────────────────────────────────────┘  │
└─────────────┬──────────────────────────┬─────────────────────────────┘
              │                          │
              │ Write                    │ Publish Event
              ▼                          ▼
┌─────────────────────────┐   ┌──────────────────────────┐
│   PostgreSQL Database   │   │    Redis Pub/Sub         │
│   (Port 5432)          │   │    (Port 6379)           │
│                         │   │                          │
│  Tables:                │   │  Channel:                │
│  • content              │   │  content-moderation-     │
│  • moderation_results   │   │  events                  │
└─────────────────────────┘   └──────────┬───────────────┘
              ▲                          │
              │                          │ Subscribe
              │ Read/Write               ▼
              │               ┌──────────────────────────┐
              └───────────────│  Moderation Processor    │
                              │  (Background Worker)     │
                              │                          │
                              │  • Event Consumer        │
                              │  • Moderation Logic      │
                              │  • Database Updates      │
                              └──────────────────────────┘
```

## Design Decisions

### 1. Microservices Architecture

**Decision**: Split the system into separate API and Processor services.

**Rationale**:
- **Scalability**: Services can be scaled independently based on load
- **Resilience**: Failure in one service doesn't bring down the entire system
- **Maintainability**: Easier to develop, test, and deploy individual components
- **Separation of Concerns**: API handles user-facing operations, processor handles background work

**Trade-offs**:
- ✅ Better scalability and fault isolation
- ✅ Easier to scale processor workers independently
- ❌ More complex deployment and orchestration
- ❌ Distributed system complexity

### 2. Event-Driven Architecture with Redis Pub/Sub

**Decision**: Use Redis Pub/Sub for asynchronous communication between services.

**Rationale**:
- **Decoupling**: API and processor are loosely coupled
- **Responsiveness**: API responds immediately without waiting for moderation
- **Simplicity**: Redis Pub/Sub is lightweight and easy to set up
- **Real-time**: Low latency message delivery

**Trade-offs**:
- ✅ Fast, lightweight messaging
- ✅ Simple to implement and understand
- ❌ No built-in message persistence (messages lost if no subscribers)
- ❌ Limited to simple pub/sub patterns

**Alternative Considered**: RabbitMQ/Kafka
- Would provide better guarantees and message persistence
- Overkill for this use case
- More complex to set up and maintain

### 3. Token Bucket Rate Limiting

**Decision**: Implement Token Bucket algorithm for rate limiting.

**Rationale**:
- **Burst Traffic**: Allows controlled burst traffic while maintaining average rate
- **User Fairness**: Per-user buckets ensure fair resource allocation
- **Simplicity**: Easy to implement and understand
- **Configurability**: Rates can be adjusted via environment variables

**Algorithm Details**:
- Each user gets an independent bucket
- Bucket fills at constant rate (tokens per interval)
- Bucket has maximum capacity (allows bursts)
- Each request consumes one token
- Request rejected if no tokens available

**Trade-offs**:
- ✅ Simple and effective
- ✅ Handles burst traffic well
- ❌ In-memory implementation (doesn't work across multiple API instances)
- ❌ State lost on service restart

**Production Enhancement**: Use Redis-based distributed rate limiter for multi-instance deployments.

### 4. PostgreSQL as Primary Database

**Decision**: Use PostgreSQL for persistent storage.

**Rationale**:
- **ACID Compliance**: Strong consistency guarantees
- **Relational Model**: Natural fit for content-moderation relationship
- **Foreign Keys**: Enforce referential integrity
- **Mature**: Well-tested, reliable, excellent tooling
- **Extensions**: UUID generation, advanced indexing

**Schema Design**:
```sql
content (id, user_id, text, created_at)
    ↓ (one-to-one)
moderation_results (content_id, status, moderated_at)
```

**Trade-offs**:
- ✅ Strong consistency and reliability
- ✅ ACID transactions
- ✅ Rich query capabilities
- ❌ Harder to scale horizontally than NoSQL
- ❌ Schema migrations required for changes

**Alternative Considered**: MongoDB
- Would offer better horizontal scalability
- Schema flexibility not needed for this use case
- PostgreSQL chosen for stronger guarantees

### 5. FastAPI Framework

**Decision**: Use FastAPI for the API service.

**Rationale**:
- **Performance**: High performance async framework
- **Type Safety**: Pydantic models with automatic validation
- **Documentation**: Auto-generated OpenAPI/Swagger docs
- **Modern**: Built on modern Python standards (asyncio, type hints)
- **Developer Experience**: Excellent DX with automatic validation and serialization

**Trade-offs**:
- ✅ Excellent performance
- ✅ Automatic API documentation
- ✅ Built-in validation
- ❌ Python-specific (not as widely adopted as Node.js/Express)

### 6. Docker Containerization

**Decision**: Fully containerize all services with Docker Compose.

**Rationale**:
- **Consistency**: Same environment across dev, test, and production
- **Isolation**: Services run in isolated containers
- **Portability**: Easy to deploy anywhere Docker runs
- **Development**: Simple one-command setup
- **Orchestration**: Docker Compose for local development, can migrate to Kubernetes for production

**Trade-offs**:
- ✅ Easy deployment and consistency
- ✅ Environment isolation
- ✅ One-command setup
- ❌ Requires Docker knowledge
- ❌ Resource overhead of containers

## Data Flow

### Content Submission Flow

```
1. Client → API: POST /api/v1/content/submit
2. API: Rate limit check (Token Bucket)
   ├─ If rate limited → Return 429
   └─ If allowed → Continue
3. API: Validate input (Pydantic)
   ├─ If invalid → Return 400/422
   └─ If valid → Continue
4. API: Generate UUID content ID
5. API: Write to database (content + moderation_results with PENDING)
6. API: Publish event to Redis (contentId, text, userId)
7. API → Client: Return 202 with contentId
8. Processor: Consume event from Redis
9. Processor: Perform moderation logic
10. Processor: Update moderation_results (status, moderatedAt)
```

### Status Retrieval Flow

```
1. Client → API: GET /api/v1/content/{contentId}/status
2. API: Validate UUID format
3. API: Query database for content_id
   ├─ If not found → Return 404
   └─ If found → Continue
4. API: Read status and moderatedAt
5. API → Client: Return 200 with status data
```

## Scalability Considerations

### Current Design (Single Instance)
- API: Single container
- Processor: Single container
- Database: Single instance
- Redis: Single instance

### Production Scaling Strategy

**Horizontal Scaling**:
- **API Service**: 
  - Scale to N instances behind load balancer
  - Implement distributed rate limiting with Redis
  - Session affinity not required (stateless)

- **Processor Service**:
  - Scale to M worker instances
  - Each subscribes to same Redis channel
  - Work is distributed naturally via pub/sub
  - Consider Redis Streams for better work distribution

**Database Scaling**:
- Read replicas for status queries
- Connection pooling (already implemented)
- Potential sharding by user_id for write scaling

**Redis Scaling**:
- Redis Cluster for high availability
- Separate instances for rate limiting and messaging

**Infrastructure**:
```
Load Balancer
    ↓
API Service (N instances) → Redis Cluster
    ↓                          ↓
PostgreSQL (Primary)    Processor (M workers)
    ↓
PostgreSQL (Replicas)
```

## Security Architecture

### Current Implementation
- Input validation (Pydantic)
- SQL injection prevention (parameterized queries)
- Rate limiting (abuse prevention)

### Production Enhancements
1. **Authentication**: API keys, JWT tokens, OAuth2
2. **Encryption**: TLS/HTTPS for all communications
3. **Data Protection**: Encryption at rest for database
4. **Audit Logging**: Track all content submissions and moderations
5. **Rate Limiting**: Distributed rate limiter with Redis
6. **Network Security**: Private networks, firewalls, VPCs
7. **Secrets Management**: HashiCorp Vault, AWS Secrets Manager
8. **DDoS Protection**: CloudFlare, AWS Shield

## Monitoring & Observability

### Current Implementation
- Structured logging (timestamp, level, service, message)
- Health check endpoints

### Production Enhancements
1. **Metrics**: Prometheus + Grafana
   - Request rate, latency, error rate
   - Rate limiting triggers
   - Queue depth, processing time
   - Database connection pool usage

2. **Logging**: ELK Stack (Elasticsearch, Logstash, Kibana)
   - Centralized log aggregation
   - Log correlation across services
   - Advanced search and analytics

3. **Tracing**: Jaeger or Zipkin
   - Distributed tracing across services
   - Request flow visualization
   - Performance bottleneck identification

4. **Alerting**: PagerDuty, OpsGenie
   - Service down alerts
   - High error rate alerts
   - Queue backup alerts
   - Database connection failures

## Disaster Recovery

### Backup Strategy
- Database: Automated daily backups with point-in-time recovery
- Redis: Persistence enabled (RDB + AOF)
- Configuration: Version controlled in Git

### High Availability
- Multi-AZ deployment for all services
- Database replication with automatic failover
- Redis Sentinel for automatic failover
- Load balancer health checks

## Cost Optimization

### Resource Allocation
- API: Auto-scaling based on CPU/memory
- Processor: Scale based on queue depth
- Database: Right-sized instance, scale on demand
- Redis: Shared instance for rate limiting and messaging

### Efficiency Measures
- Connection pooling (reduces database connections)
- Batch processing in processor (process multiple events)
- Caching frequent queries (Redis cache layer)
- Compression for data transfer

## Future Enhancements

1. **Machine Learning Integration**
   - Replace mock moderation with ML models
   - Confidence scores for manual review threshold
   - Continuous model training pipeline

2. **Advanced Workflow**
   - Human review queue for low-confidence results
   - Appeal process for rejected content
   - Multi-stage moderation pipeline

3. **Analytics**
   - Dashboard for moderation metrics
   - Content trends analysis
   - User behavior patterns

4. **API Enhancements**
   - Webhooks for moderation completion
   - Batch submission endpoint
   - Real-time status updates via WebSockets

5. **Performance**
   - GraphQL API for flexible queries
   - CDN for static content
   - Edge computing for global distribution

## Technology Stack Summary

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| API Framework | FastAPI | High performance, automatic validation, OpenAPI docs |
| Programming Language | Python 3.11 | Excellent ecosystem, readability, productivity |
| Database | PostgreSQL 13 | ACID compliance, reliability, rich features |
| Message Queue | Redis 6 | Lightweight, fast, simple pub/sub |
| Containerization | Docker | Consistency, portability, isolation |
| Orchestration | Docker Compose | Simple multi-container setup |
| Testing | Pytest | Comprehensive, fixtures, parametrization |
| Validation | Pydantic | Type safety, automatic validation |
| Database Driver | psycopg2 | Mature, well-tested PostgreSQL driver |
| HTTP Client | Uvicorn | High-performance ASGI server |

---

**Document Version**: 1.0  
**Last Updated**: February 10, 2026
