# Jarvis OS — System Design Specification (SDS)
**Version**: 1.0  
**Status**: Ready for Implementation  
**Target Architecture**: PostgreSQL, Redis, FastAPI, Next.js, Qdrant, Celery  

---

## 1. Core Architecture & Jarvis Core Topology

Jarvis OS is structured around a centralized core system (**Jarvis Core**) that acts as the coordinator of state, policy, automation, and memory, while execution targets (Agents, UI, Webhook triggers) are pluggable.

```
                  ┌──────────────────────────────────────────┐
                  │            Web UI Dashboard /            │
                  │             Telegram Interface           │
                  └────────────────────┬─────────────────────┘
                                       │ WebSocket / HTTP
                                       ▼
                  ┌──────────────────────────────────────────┐
                  │               FastAPI API                │
                  └────────────────────┬─────────────────────┘
                                       │ Event Bus / PubSub
                                       ▼
    ┌──────────────────────────────────────────────────────────────────────┐
    │                            JARVIS CORE                               │
    │                                                                      │
    │  ┌──────────────────┐  ┌──────────────────┐  ┌────────────────────┐  │
    │  │   Goal Engine    │  │   Task Engine    │  │ World State Engine │  │
    │  └──────────────────┘  └──────────────────┘  └────────────────────┘  │
    │  ┌──────────────────┐  ┌──────────────────┐  ┌────────────────────┐  │
    │  │  Policy Engine   │  │  Memory Engine   │  │  Approval Engine   │  │
    │  └──────────────────┘  └──────────────────┘  └────────────────────┘  │
    └──────────────────────────────────┬───────────────────────────────────┘
                                       │ Redis / Celery Task Queue
                                       ▼
                  ┌──────────────────────────────────────────┐
                  │          Celery Swarm Workers            │
                  │  (Planner, Research, Execution, Verify)  │
                  └────────────────────┬─────────────────────┘
                                       │ Playwright / APIs
                                       ▼
                  ┌──────────────────────────────────────────┐
                  │             Target Systems               │
                  │     (Web Browser, OS Filesystem, APIs)   │
                  └──────────────────────────────────────────┘
```

---

## 2. Complete Database Schema Specification

### 2.1 Enum Types
```sql
CREATE TYPE goal_status AS ENUM ('created', 'planning', 'active', 'paused', 'verifying', 'completed', 'failed', 'archived');
CREATE TYPE task_status AS ENUM ('queued', 'assigned', 'running', 'verifying', 'completed', 'failed', 'cancelled');
CREATE TYPE task_priority AS ENUM ('critical', 'high', 'medium', 'low');
CREATE TYPE agent_status AS ENUM ('idle', 'running', 'paused', 'failed', 'terminated');
CREATE TYPE risk_level AS ENUM ('low', 'medium', 'high', 'critical');
CREATE TYPE approval_status AS ENUM ('pending', 'approved', 'denied', 'expired');
CREATE TYPE workflow_status AS ENUM ('active', 'paused', 'disabled');
CREATE TYPE trigger_type AS ENUM ('event', 'schedule', 'condition', 'manual', 'webhook');
CREATE TYPE finding_category AS ENUM ('job', 'hackathon', 'news', 'security', 'custom');
```

### 2.2 Table Specifications

```mermaid
erDiagram
    users ||--o{ goals : "owns"
    users ||--o{ agent_instances : "runs"
    goals ||--o{ tasks : "has"
    goals ||--o{ goal_events : "emits"
    tasks ||--o{ task_dependencies : "depends"
    tasks ||--o{ task_events : "logs"
    tasks ||--o{ agent_runs : "runs_under"
    agent_definitions ||--o{ agent_instances : "defines"
    agent_instances ||--o{ agent_runs : "executes"
    workflows ||--o{ workflow_runs : "spawns"
    workflow_runs ||--o{ workflow_step_runs : "contains"
    monitors ||--o{ monitor_findings : "produces"
    approvals ||--o{ actions : "controls"
```

#### 2.2.1 `users`
- **Description**: Central user account storage.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Unique user identifier |
  | `username` | VARCHAR(100) | No | | Unique username |
  | `email` | VARCHAR(255) | No | | Unique user email address |
  | `password_hash` | VARCHAR(255) | No | | Hashed representation of account password |
  | `created_at` | TIMESTAMPTZ | No | `NOW()` | Creation timestamp |

#### 2.2.2 `goals`
- **Description**: Objectives created by user request.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Goal identifier |
  | `user_id` | UUID (FK) | No | | Reference to owning user |
  | `title` | VARCHAR(255) | No | | Name of the goal |
  | `description` | TEXT | Yes | | Extra details / constraints |
  | `status` | goal_status | No | `'created'` | Current state in lifecycle |
  | `created_at` | TIMESTAMPTZ | No | `NOW()` | Creation timestamp |

#### 2.2.3 `goal_events`
- **Description**: Goal Progress Timeline tracking.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Event ID |
  | `goal_id` | UUID (FK) | No | | Reference to parent goal |
  | `event_type` | VARCHAR(100) | No | | Type of update (e.g. `'milestone_reached'`) |
  | `description` | TEXT | No | | Description of progress |
  | `metadata` | JSONB | No | `'{}'` | Contextual snapshot |
  | `timestamp` | TIMESTAMPTZ | No | `NOW()` | Log time |

#### 2.2.4 `tasks`
- **Description**: Individual executable tasks decomposed from a goal.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Task ID |
  | `goal_id` | UUID (FK) | No | | Associated goal |
  | `title` | VARCHAR(255) | No | | Name |
  | `description` | TEXT | Yes | | Specific steps |
  | `status` | task_status | No | `'queued'` | Lifecycle status |
  | `priority` | task_priority | No | `'medium'` | Scheduling priority |
  | `created_at` | TIMESTAMPTZ | No | `NOW()` | Log time |

#### 2.2.5 `task_dependencies`
- **Description**: Dependency DAG mapping.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Row ID |
  | `task_id` | UUID (FK) | No | | Target task |
  | `depends_on_task_id` | UUID (FK) | No | | Task that must complete first |

#### 2.2.6 `task_events`
- **Description**: Micro-logs of task execution events.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Row ID |
  | `task_id` | UUID (FK) | No | | Ref to task |
  | `event_name` | VARCHAR(100) | No | | Name of step (e.g., `'started'`) |
  | `payload` | JSONB | Yes | | Logging fields |
  | `timestamp` | TIMESTAMPTZ | No | `NOW()` | Time of event |

#### 2.2.7 `agent_definitions`
- **Description**: Defines available specialized agents.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Registration ID |
  | `name` | VARCHAR(100) | No | | Unique name of agent type |
  | `system_prompt` | TEXT | No | | Foundation system instruction |
  | `llm_config` | JSONB | No | `'{}'` | Model selection and hyperparameters |

#### 2.2.8 `agent_instances`
- **Description**: Currently initialized agent processes in the swarm.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Instance ID |
  | `agent_definition_id` | UUID (FK) | No | | Reference to base agent spec |
  | `status` | agent_status | No | `'idle'` | Current status |
  | `current_goal_id` | UUID (FK) | Yes | | Current goal working on |
  | `last_heartbeat` | TIMESTAMPTZ | No | `NOW()` | Last active pulse |

#### 2.2.9 `agent_runs`
- **Description**: Tracks execution history of task invocations by agents.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Run ID |
  | `agent_instance_id` | UUID (FK) | No | | Invoked agent |
  | `task_id` | UUID (FK) | No | | Target task |
  | `started_at` | TIMESTAMPTZ | No | `NOW()` | Start time |
  | `ended_at` | TIMESTAMPTZ | Yes | | End time |
  | `status` | task_status | No | `'running'` | Execution status |
  | `input_json` | JSONB | No | `'{}'` | Input parameters |
  | `output_json` | JSONB | No | `'{}'` | Output parameters / tool returns |

#### 2.2.10 `world_state`
- **Description**: The real-time ground truth representation of reality (World State Engine).
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Record ID |
  | `entity_type` | VARCHAR(100) | No | | E.g. `'goal'`, `'browser_tab'`, `'job_application'` |
  | `entity_id` | VARCHAR(100) | No | | Resource identifier |
  | `current_state` | JSONB | No | `'{}'` | Actual state payload |
  | `updated_at` | TIMESTAMPTZ | No | `NOW()` | Mutation timestamp |

#### 2.2.11 `policies`
- **Description**: Stored user policy constraints.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Policy group ID |
  | `name` | VARCHAR(255) | No | | Policy group name |
  | `is_active` | BOOLEAN | No | `true` | Enabled flag |

#### 2.2.12 `policy_rules`
- **Description**: Machine-readable rules checked by the Policy Engine before executing tool actions.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Rule ID |
  | `policy_id` | UUID (FK) | No | | Reference to parent group |
  | `trigger_pattern` | VARCHAR(255) | No | | Regexp/pattern (e.g. `'action.email.*'`) |
  | `rule_condition` | JSONB | No | `'{}'` | Rule condition logic |
  | `action_to_take` | VARCHAR(50) | No | `'require_approval'` | E.g., `'deny'`, `'allow'`, `'require_approval'` |

#### 2.2.13 `approvals`
- **Description**: Intercepted action items waiting for human confirmation.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Verification record |
  | `action_name` | VARCHAR(255) | No | | Tool or endpoint target name |
  | `action_payload` | JSONB | No | | Parameter payload to execute |
  | `risk_level` | risk_level | No | `'medium'` | Calculated risk score |
  | `requested_by_agent_id` | UUID (FK) | No | | Agent requesting execution |
  | `status` | approval_status | No | `'pending'` | Decision status |
  | `resolved_by` | UUID (FK) | Yes | | User who approved |
  | `resolved_at` | TIMESTAMPTZ | Yes | | Timestamp of decision |

#### 2.2.14 `episodic_memories`
- **Description**: Record of unique events, task executions, and actions.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Memory identifier |
  | `event` | TEXT | No | | Description of what occurred |
  | `goal_id` | UUID (FK) | Yes | | Goal context |
  | `task_id` | UUID (FK) | Yes | | Task context |
  | `outcome` | VARCHAR(100) | No | | Description of success/failure |
  | `timestamp` | TIMESTAMPTZ | No | `NOW()` | Time occurred |

#### 2.2.15 `semantic_memories`
- **Description**: Stored facts, entities, contacts, and metadata discovered.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Memory ID |
  | `category` | VARCHAR(100) | No | | Category label (e.g. `'company'`) |
  | `key` | VARCHAR(255) | No | | Search index lookup key |
  | `value` | JSONB | No | | Fact details |
  | `confidence` | FLOAT | No | `1.0` | Accuracy weight |

#### 2.2.16 `procedural_memories`
- **Description**: Successful execution procedures mapped from user tasks.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Procedure ID |
  | `name` | VARCHAR(255) | No | | Procedure label |
  | `steps` | JSONB | No | | Sequential tasks JSON |
  | `success_rate` | FLOAT | No | `1.0` | Execution score tracking |
  | `last_used` | TIMESTAMPTZ | Yes | | Timestamp of last execution |

#### 2.2.17 `preference_memories`
- **Description**: Learnt user constraints, preferences, and details.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | ID |
  | `category` | VARCHAR(100) | No | | E.g. `'work_relocation'`, `'email_format'` |
  | `preferences` | JSONB | No | | Preferences configuration |

#### 2.2.18 `workflows`
- **Description**: Automation routines configured by user.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Workflow ID |
  | `name` | VARCHAR(255) | No | | Workflow identifier |
  | `trigger_configuration` | JSONB | No | | Trigger schemas |
  | `status` | workflow_status | No | `'active'` | Enable status |

#### 2.2.19 `workflow_runs`
- **Description**: History of custom automation workflow execution.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Execution ID |
  | `workflow_id` | UUID (FK) | No | | Ref to parent workflow |
  | `started_at` | TIMESTAMPTZ | No | `NOW()` | Start timestamp |
  | `status` | VARCHAR(50) | No | | Lifecycle status |

#### 2.2.20 `workflow_step_runs`
- **Description**: Tracks steps within a workflow execution.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Run ID |
  | `workflow_run_id` | UUID (FK) | No | | Parent run |
  | `step_name` | VARCHAR(150) | No | | Name of step |
  | `output_payload` | JSONB | Yes | | Outputs of run |

#### 2.2.21 `monitors`
- **Description**: Scheduled agents querying background resources.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Monitor ID |
  | `name` | VARCHAR(255) | No | | Unique monitor name |
  | `category` | monitor_type | No | | Query targets |
  | `query_config` | JSONB | No | | Configurations (e.g. interval) |

#### 2.2.22 `monitor_findings`
- **Description**: Discoveries from background queries (internships, hackathons, news).
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Discovery ID |
  | `monitor_id` | UUID (FK) | No | | Sourced monitor |
  | `title` | VARCHAR(255) | No | | Heading |
  | `content` | JSONB | No | | Custom details (e.g., job info) |
  | `is_resolved` | BOOLEAN | No | `false` | Action taken flag |
  | `created_at` | TIMESTAMPTZ | No | `NOW()` | Discovered timestamp |

#### 2.2.23 `notifications`
- **Description**: Updates pushed to user channels.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Push identifier |
  | `title` | VARCHAR(255) | No | | Alert subject |
  | `message` | TEXT | No | | Alert body |
  | `is_read` | BOOLEAN | No | `false` | Read flag |
  | `created_at` | TIMESTAMPTZ | No | `NOW()` | Timestamp |

#### 2.2.24 `tool_calls`
- **Description**: Tracing logs for agent interactions with underlying tools.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Tracking record |
  | `agent_run_id` | UUID (FK) | No | | Sourced agent execution |
  | `tool_name` | VARCHAR(100) | No | | play_write_click, file_write |
  | `arguments` | JSONB | No | | Input payloads |
  | `response` | TEXT | Yes | | Tool response |
  | `timestamp` | TIMESTAMPTZ | No | `NOW()` | Invocation time |

#### 2.2.25 `audit_logs`
- **Description**: System logs recording security mutations.
- **Schema**:
  | Column | Type | Nullable | Default | Description |
  | --- | --- | --- | --- | --- |
  | `id` | UUID (PK) | No | `gen_random_uuid()` | Trace record |
  | `user_id` | UUID (FK) | Yes | | Request user context |
  | `action_description` | TEXT | No | | Logging string |
  | `ip_address` | VARCHAR(45) | Yes | | Client host address |
  | `timestamp` | TIMESTAMPTZ | No | `NOW()` | Action timestamp |

---

## 3. World State Engine Schema
The World State acts as the global telemetry cache. Updates are written through mutations via the event bus.

### Example Database Record
```json
{
  "entity_type": "job_opportunity_tracker",
  "entity_id": "internship-tracking-summer-2026",
  "current_state": {
    "goal": "Get backend developer internship",
    "applications_submitted": 23,
    "interviews": 2,
    "offers": 0,
    "last_applied_company": "Acme Corp",
    "pending_follow_ups": 3
  },
  "updated_at": "2026-06-02T18:41:49Z"
}
```

---

## 4. Hybrid SQL/Vector Memory Architecture

Memory queries cross-reference SQL primary tables and Qdrant collections using vector search.

```
                          ┌───────────────────────────┐
                          │    Query/Search Request   │
                          └─────────────┬─────────────┘
                                        │
                         ┌──────────────┴──────────────┐
                         ▼                             ▼
              ┌────────────────────┐         ┌────────────────────┐
              │ Qdrant Vector DB   │         │    PostgreSQL DB   │
              │ (Semantic Matches) │         │ (Metadata Filters) │
              └──────────┬─────────┘         └─────────┬──────────┘
                         │                             │
                         └──────────────┬──────────────┘
                                        ▼
                          ┌───────────────────────────┐
                          │   Cross-Referenced Match  │
                          │   (Entity UUID Lookup)    │
                          └───────────────────────────┘
```

### 4.1 Qdrant Vector Collection Specifications

#### Collection: `episodic_memories`
- **Dimension**: 768 (Cosine Distance)
- **Payload Schema**:
  ```json
  {
    "memory_id": "UUID string mapping directly to PostgreSQL episodic_memories.id",
    "event": "Submitted job application to Acme Corp using Playwright Browser",
    "timestamp": 1780424509,
    "goal_id": "goal-uuid-1234",
    "task_id": "task-uuid-5678",
    "outcome": "success",
    "tags": ["job_application", "playwright", "acme_corp"]
  }
  ```

#### Collection: `semantic_memories`
- **Dimension**: 768 (Cosine Distance)
- **Payload Schema**:
  ```json
  {
    "memory_id": "UUID string mapping to PostgreSQL semantic_memories.id",
    "category": "contact",
    "key": "john_doe_recruiter",
    "value_summary": "John Doe, Principal Recruiter at Acme Corp. Email: john@acme.com",
    "confidence": 0.95
  }
  ```

#### Collection: `procedural_memories`
- **Dimension**: 768 (Cosine Distance)
- **Payload Schema**:
  ```json
  {
    "memory_id": "UUID string mapping to PostgreSQL procedural_memories.id",
    "name": "LinkedIn Job Application Flow",
    "steps_summary": "Navigate to job url -> Click Easy Apply -> Upload Resume -> Submit",
    "success_rate": 0.88
  }
  ```

#### Collection: `preference_memories`
- **Dimension**: 768 (Cosine Distance)
- **Payload Schema**:
  ```json
  {
    "memory_id": "UUID string mapping to PostgreSQL preference_memories.id",
    "category": "geographic_constraints",
    "preferences_summary": "Prefers Remote or Hybrid options. Explicitly rejects relocation to NYC."
  }
  ```

---

## 5. Event-Driven Architecture (Redis Pub/Sub Bus)

All inter-agent communication and state synchronizations proceed asynchronously via Redis channels.

### 5.1 Event Schemas

#### Channel: `jarvis.goal.created`
- **Payload**:
  ```json
  {
    "event_id": "uuid-9999",
    "event_type": "jarvis.goal.created",
    "goal_id": "goal-uuid-1234",
    "user_id": "user-uuid-1",
    "instruction": "Find summer internship",
    "timestamp": "2026-06-02T18:41:49Z"
  }
  ```

#### Channel: `jarvis.task.completed`
- **Payload**:
  ```json
  {
    "event_id": "uuid-8888",
    "event_type": "jarvis.task.completed",
    "goal_id": "goal-uuid-1234",
    "task_id": "task-uuid-5678",
    "agent_instance_id": "agent-uuid-7777",
    "result": {
      "resume_path": "/shared/resumes/resume_v1.pdf"
    },
    "timestamp": "2026-06-02T18:41:49Z"
  }
  ```

---

## 6. API Specification (50+ REST & WS Endpoints)

FastAPI routes are fully defined as follows:

### 6.1 Goal & Task Routes
- `POST /api/v1/goals` - Initiates goal creation.
- `GET /api/v1/goals` - List user goals.
- `GET /api/v1/goals/{id}` - Details of a specific goal.
- `DELETE /api/v1/goals/{id}` - Archives/deletes a goal.
- `GET /api/v1/goals/{id}/timeline` - Chronological logs of goal progression (Goal Timeline).
- `POST /api/v1/tasks` - Creates custom task.
- `GET /api/v1/tasks` - Get list of active tasks.
- `GET /api/v1/tasks/{id}` - Fetch single task detail.
- `PUT /api/v1/tasks/{id}` - Mutate task status or assignment details.

### 6.2 Agent Swarm Routes
- `GET /api/v1/agents` - Returns definition list of agents.
- `GET /api/v1/agents/instances` - Currently running agents in memory.
- `GET /api/v1/agents/{id}` - Details of agent config.
- `POST /api/v1/agents/{id}/execute` - Triggers task execution.
- `GET /api/v1/agents/{id}/logs` - Returns raw execution logs.

### 6.3 Memory & Knowledge Search
- `POST /api/v1/memory` - Stores a memory record.
- `GET /api/v1/memory/search` - Triggers vector search in Qdrant + DB joining.
- `DELETE /api/v1/memory/{id}` - Invalidates/deletes a memory record.

### 6.4 Automation Workflows
- `POST /api/v1/workflows` - Creates workflow.
- `GET /api/v1/workflows` - Lists automations.
- `POST /api/v1/workflows/{id}/execute` - Manually triggers a workflow execution.

### 6.5 Monitors & Findings
- `POST /api/v1/monitors` - Configures background scraping/queries.
- `GET /api/v1/monitors` - Lists active watch tasks.
- `GET /api/v1/monitors/findings` - Returns list of job opportunities or hackathons discovered.

### 6.6 Security & Approval Engine
- `GET /api/v1/approvals` - List pending action authorizations.
- `POST /api/v1/approvals/{id}/resolve` - Authorize or Deny execution.

### 6.7 WebSocket System Stream
- `WS /api/v1/ws` - Connect to the global real-time event pipeline. Sends `task.progress`, `world_state.changed`, and `notifications`.

---

## 7. Frontend Component Architecture (Next.js 14 App Router)

```
app/
├── layout.tsx              # Core app context: WebSocket, React Query, Auth providers
├── page.tsx                # Home: Dashboard overview / Status Widget / Telemetry
├── goals/
│   ├── page.tsx            # Active goals list
│   └── [id]/
│       └── page.tsx        # Goal details / Progress timeline component / Kanban Taskboard
├── agents/
│   └── page.tsx            # Swarm orchestrator visualization
├── memory/
│   └── page.tsx            # Memory Search/Explorer Console
├── workflows/
│   └── page.tsx            # Workflow editor / Drag-and-drop triggers
├── monitoring/
│   └── page.tsx            # Monitor findings explorer (Job feeds / Hackathons)
├── approvals/
│   └── page.tsx            # Human-in-the-loop pending approval logs
└── settings/
    └── page.tsx            # Global system variables / Keys / Policy management
```

### State Management & WS Architecture
- **React Query** (`@tanstack/react-query`) handles caching and synchronization of REST data.
- Global WebSocket events are caught in a root context provider (`WebSocketProvider.tsx`) which updates local components (and displays toast alerts) dynamically on events like `task.progress` and `notifications`.

---

## 8. Queue & Celery Worker Topology

```
   ┌────────────────────────────────────────────────────────┐
   │                       REDIS Broker                     │
   └───────┬─────────────────┬──────────────────┬───────────┘
           │                 │                  │
           ▼                 ▼                  ▼
    ┌──────────────┐  ┌──────────────┐  ┌───────────────┐
    │   critical   │  │     high     │  │    default    │
    │    Queue     │  │    Queue     │  │     Queue     │
    └──────┬───────┘  └──────┬───────┘  └───────┬───────┘
           │                 │                  │
           ▼                 ▼                  ▼
   ┌───────────────┐ ┌───────────────┐  ┌───────────────┐
   │ Security/     │ │ Planner/      │  │ Research/     │
   │ Approval      │ │ Execution     │  │ Monitor       │
   │ Worker        │ │ Worker        │  │ Worker        │
   └───────────────┘ └───────────────┘  └───────────────┘
```

### 8.1 Queue Definitions
- **`critical`**: Task intercepting, safety policy validations, approval requests.
- **`high`**: Goal decomposition (Planner Agent), code execution loops.
- **`default`**: Playwright browser scraping, research searches.
- **`low`**: Vector DB indexing, semantic database cleanups.

---

## 9. Deployment Topology & Docker Configuration

All services are orchestrated in isolated Docker networks. Nginx controls entry routes, pointing incoming requests to either Next.js or FastAPI backend containers.

```
                  ┌──────────────────────────────┐
                  │           Internet           │
                  └──────────────┬───────────────┘
                                 │
                                 ▼
                  ┌──────────────────────────────┐
                  │            Nginx             │
                  └──────────────┬───────────────┘
                                 │
                 ┌───────────────┴───────────────┐
                 │                               │
                 ▼                               ▼
     ┌───────────────────────┐       ┌───────────────────────┐
     │  Next.js (Frontend)   │       │   FastAPI (Backend)   │
     │      Port 3000        │       │      Port 8000        │
     └───────────────────────┘       └───────────┬───────────┘
                                                 │
                   ┌─────────────────────────────┼─────────────────────────────┐
                   │                             │                             │
                   ▼                             ▼                             ▼
       ┌───────────────────────┐     ┌───────────────────────┐     ┌───────────────────────┐
       │      PostgreSQL       │     │         Redis         │     │        Qdrant         │
       │      Port 5432        │     │       Port 6379       │     │       Port 6333       │
       └───────────────────────┘     └───────────┬───────────┘     └───────────────────────┘
                                                 │
                                                 ▼
                                     ┌───────────────────────┐
                                     │     Celery Swarm      │
                                     │        Workers        │
                                     └───────────────────────┘
```

---

## 10. Security Model & Approval Engine

The Approval Engine halts any tool action flagged by the Policy Engine (e.g. `Playwright.SubmitJobApplication`, `Filesystem.Delete`).

### Operational Flow:
1. **Request Interception**: Agent tries to write to target system.
2. **Policy Evaluation**: Policy Engine parses database `policy_rules`.
3. **Execution Block**: If criteria match (e.g. risk score > low), action execution locks.
4. **Approval Creation**: Action parameter JSON and tracing correlation ID are stored in `approvals` table, marked as `pending`.
5. **Real-time Alert**: FastAPI triggers a WebSocket update to frontend (`approval.pending`).
6. **Resolution**: User hits `/approvals/{id}/resolve` (Approve/Deny). Approved entries resume execution, denied entries throw a safety exception back to the executing Agent.
