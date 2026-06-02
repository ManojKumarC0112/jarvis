# Jarvis OS — System Design Specification
## Part 1: Database Schema Specification

### 1. Complete Database ERD

```mermaid
erDiagram
    users ||--o{ goals : "creates"
    users ||--o{ agent_instances : "deploys"
    users ||--o{ workflows : "defines"
    users ||--o{ monitors : "configures"
    users ||--o{ notifications : "receives"
    users ||--o{ audit_logs : "triggers"

    goals ||--o{ tasks : "decomposes into"
    goals ||--o{ goal_events : "records progress in"
    goals ||--o{ agent_instances : "assigned to"

    tasks ||--o{ task_dependencies : "is source of"
    tasks ||--o{ task_dependencies : "is target of"
    tasks ||--o{ actions : "executes"

    agent_definitions ||--o{ agent_instances : "instantiates"
    agent_instances ||--o{ agent_messages : "sends"
    agent_instances ||--o{ agent_messages : "receives"
    agent_instances ||--o{ agent_logs : "records activity in"
    agent_instances ||--o{ actions : "performs"

    world_state ||--o{ world_state_entries : "contains"
    
    policies ||--o{ policy_rules : "comprises"
    policy_rules ||--o{ approval_requests : "triggers"
    approval_requests ||--o{ approval_decisions : "resolved by"

    memories ||--o{ memory_tags : "categorized by"
    tags ||--o{ memory_tags : "associates with"

    workflows ||--o{ workflow_steps : "contains"
    workflows ||--o{ workflow_triggers : "triggered by"
    workflows ||--o{ workflow_runs : "executes as"
    workflow_runs ||--o{ workflow_step_runs : "runs steps"

    monitors ||--o{ monitor_runs : "executes as"
    monitor_runs ||--o{ monitor_findings : "discovers"

    actions ||--o{ action_proofs : "produces"
```

### 2. Enum Types (PostgreSQL ENUM)

```sql
CREATE TYPE goal_status AS ENUM ('created', 'planning', 'active', 'paused', 'verifying', 'completed', 'failed', 'archived');
CREATE TYPE task_status AS ENUM ('queued', 'assigned', 'running', 'verifying', 'completed', 'failed', 'cancelled');
CREATE TYPE task_priority AS ENUM ('critical', 'high', 'medium', 'low');
CREATE TYPE agent_status AS ENUM ('idle', 'running', 'paused', 'failed', 'terminated');
CREATE TYPE memory_type AS ENUM ('episodic', 'semantic', 'procedural', 'preference');
CREATE TYPE notification_priority AS ENUM ('critical', 'high', 'medium', 'low');
CREATE TYPE notification_status AS ENUM ('pending', 'sent', 'delivered', 'failed');
CREATE TYPE approval_status AS ENUM ('pending', 'approved', 'denied', 'expired');
CREATE TYPE monitor_type AS ENUM ('job', 'hackathon', 'news', 'research', 'custom');
CREATE TYPE action_type AS ENUM ('browser', 'desktop', 'filesystem', 'api', 'email', 'telegram');
CREATE TYPE risk_level AS ENUM ('low', 'medium', 'high', 'critical');
CREATE TYPE workflow_status AS ENUM ('active', 'paused', 'disabled');
CREATE TYPE trigger_type AS ENUM ('event', 'schedule', 'condition', 'manual', 'webhook');
```

### 3. Table Specifications

#### 3.1 `users`
- **Description**: Stores user credentials and configurations.
- **Columns**:
  - `id` (UUID, PK, Default: `gen_random_uuid()`)
  - `username` (VARCHAR(50), Unique, Nullable: False)
  - `email` (VARCHAR(255), Unique, Nullable: False)
  - `password_hash` (VARCHAR(255), Nullable: False)
  - `created_at` (TIMESTAMPTZ, Default: `NOW()`)
  - `updated_at` (TIMESTAMPTZ, Default: `NOW()`)

#### 3.2 `goals`
- **Description**: High-level, long-term objectives defined by the user.
- **Columns**:
  - `id` (UUID, PK, Default: `gen_random_uuid()`)
  - `user_id` (UUID, FK -> `users.id`, Nullable: False)
  - `title` (VARCHAR(255), Nullable: False)
  - `description` (TEXT, Nullable: True)
  - `status` (goal_status, Default: `'created'`)
  - `created_at` (TIMESTAMPTZ, Default: `NOW()`)
  - `updated_at` (TIMESTAMPTZ, Default: `NOW()`)

#### 3.3 `tasks`
- **Description**: Atomic, actionable steps decomposed from goals.
- **Columns**:
  - `id` (UUID, PK, Default: `gen_random_uuid()`)
  - `goal_id` (UUID, FK -> `goals.id`, Nullable: False)
  - `title` (VARCHAR(255), Nullable: False)
  - `description` (TEXT, Nullable: True)
  - `status` (task_status, Default: `'queued'`)
  - `priority` (task_priority, Default: `'medium'`)
  - `assigned_agent_id` (UUID, Nullable: True)
  - `created_at` (TIMESTAMPTZ, Default: `NOW()`)
  - `updated_at` (TIMESTAMPTZ, Default: `NOW()`)

#### 3.4 `task_dependencies`
- **Description**: DAG edges between tasks determining order of execution.
- **Columns**:
  - `id` (UUID, PK, Default: `gen_random_uuid()`)
  - `dependent_task_id` (UUID, FK -> `tasks.id`, Nullable: False)
  - `dependency_task_id` (UUID, FK -> `tasks.id`, Nullable: False)

#### 3.5 `goal_events`
- **Description**: Chronological progress events tracking achievements on goals (Goal Timeline).
- **Columns**:
  - `id` (UUID, PK, Default: `gen_random_uuid()`)
  - `goal_id` (UUID, FK -> `goals.id`, Nullable: False)
  - `event_type` (VARCHAR(100), Nullable: False)
  - `description` (TEXT, Nullable: False)
  - `metadata` (JSONB, Default: `'{}'`)
  - `timestamp` (TIMESTAMPTZ, Default: `NOW()`)

[Remaining tables are listed in the full assembled SDS file...]
