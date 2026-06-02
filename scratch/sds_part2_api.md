# Jarvis OS — System Design Specification
## Part 2: API Contract Specification

This document details the RESTful API endpoints and WebSocket channels for Jarvis OS v1.0.

### Base URL
`/api/v1`

### 1. Authentication Endpoints

#### `POST /auth/login`
- **Description**: Authenticate user and issue JWT token.
- **Request Body**:
  ```json
  {
    "username": "user",
    "password": "password123"
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "access_token": "jwt_token_here",
    "token_type": "bearer",
    "expires_in": 3600
  }
  ```
- **Auth Required**: No

#### `POST /auth/logout`
- **Description**: Invalidate current user session/token.
- **Response (200 OK)**:
  ```json
  { "message": "Successfully logged out" }
  ```
- **Auth Required**: Yes

### 2. Goals Endpoints

#### `POST /goals`
- **Description**: Create a new goal from natural language input.
- **Request Body**:
  ```json
  {
    "instruction": "Find me a backend developer internship for Summer 2026."
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "id": "goal-uuid-1234",
    "title": "Find backend developer internship Summer 2026",
    "status": "created",
    "created_at": "2026-06-02T18:00:00Z"
  }
  ```
- **Auth Required**: Yes

#### `GET /goals/{id}/timeline`
- **Description**: Retrieve the chronological goal timeline showing historical progress events.
- **Response (200 OK)**:
  ```json
  [
    {
      "id": "event-uuid-1",
      "goal_id": "goal-uuid-1234",
      "event_type": "goal.created",
      "description": "Goal created by user",
      "timestamp": "2026-06-02T18:00:00Z"
    },
    {
      "id": "event-uuid-2",
      "goal_id": "goal-uuid-1234",
      "event_type": "task.completed",
      "description": "Completed task: Generate baseline resume",
      "timestamp": "2026-06-02T18:05:00Z"
    }
  ]
  ```
- **Auth Required**: Yes

[Rest of the API Contract is integrated into the final SDS document...]
