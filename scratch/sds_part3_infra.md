# Jarvis OS — System Design Specification
## Part 3: Infrastructure and Runtime Specification

This document outlines the layout of auxiliary systems, runtime environments, and inter-agent communication channels.

### 1. Qdrant Vector Memory Schema
Vector database schema for storing long-term memory embeddings (Gemini embedding size: 768 dimensions).

#### `episodic_memories`
- **Distance**: Cosine
- **Payload Schema**:
  ```json
  {
    "memory_id": "uuid",
    "event": "Executed task to extract internships",
    "timestamp": "2026-06-02T18:00:00Z",
    "goal_id": "goal-uuid-1",
    "task_id": "task-uuid-1",
    "outcome": "success",
    "tags": ["internships", "jobs"]
  }
  ```

### 2. Redis Message Bus & Queues
- **Celery Queues**:
  - `jarvis:queue:critical`: High priority approvals, system failures.
  - `jarvis:queue:high`: Task planning, execution agents.
  - `jarvis:queue:default`: Research engines, data parsing.
  - `jarvis:queue:low`: Memory cleanup, database archiving.
- **Pub/Sub Channels**:
  - `jarvis:agent:broadcast`
  - `jarvis:agent:{agent_type}:{instance_id}`

### 3. Docker Compose Runtime Environment

```yaml
version: '3.8'
services:
  jarvis-api:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://postgres:postgres@postgres:5432/jarvis
      - REDIS_URL=redis://redis:6379/0
      - QDRANT_URL=http://qdrant:6333
    depends_on:
      - postgres
      - redis
      - qdrant

  postgres:
    image: postgres:16
    environment:
      - POSTGRES_DB=jarvis
      - POSTGRES_PASSWORD=postgres
    ports:
      - "5432:5432"

  redis:
    image: redis:7
    ports:
      - "6379:6379"

  qdrant:
    image: qdrant/qdrant
    ports:
      - "6333:6333"
```
