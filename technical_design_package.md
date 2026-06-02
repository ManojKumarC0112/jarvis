# Jarvis OS — Technical Design Package (TDP)
**Version**: 1.0  
**Status**: Ready for Code Generation  
**Target Platform**: Python 3.11+, FastAPI, Pydantic v2, PostgreSQL 16, Redis 7, Qdrant  

---

## 1. Agent SDK Specification

Every agent within the swarm inherits from `BaseAgent`. This maintains structural safety, unified logging, trace propagation, and policy execution.

```python
from abc import ABC, abstractmethod
from typing import Dict, Any, List
from uuid import UUID
import pydantic

class AgentContext(pydantic.BaseModel):
    agent_instance_id: UUID
    current_goal_id: UUID
    current_task_id: UUID
    trace_id: str
    correlation_id: str

class AgentEvent(pydantic.BaseModel):
    event_type: str
    sender_id: UUID
    payload: Dict[str, Any]
    trace_id: str

class BaseAgent(ABC):
    def __init__(self, context: AgentContext):
        self.context = context

    @abstractmethod
    async def plan(self, instruction: str) -> List[Dict[str, Any]]:
        """Decomposes an instruction into tasks."""
        pass

    @abstractmethod
    async def execute(self, task_id: UUID, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Executes a specific task using available tools."""
        pass

    @abstractmethod
    async def verify(self, task_id: UUID, execution_result: Dict[str, Any]) -> bool:
        """Verifies if the execution met the task requirements."""
        pass

    @abstractmethod
    async def remember(self, content: str, tags: List[str]) -> UUID:
        """Saves episodic or semantic memories to memory systems."""
        pass

    @abstractmethod
    async def emit_event(self, channel: str, event: AgentEvent) -> None:
        """Publishes an event to the Redis Event Bus."""
        pass
```

### Agent State Transitions
Agents cycle through states defined by the `agent_status` PostgreSQL enum:
`idle` ──(assign task)──> `running` ──(error/failure)──> `failed` ──(recovery/restart)──> `idle`

---

## 2. Tool Execution Framework

Agents must not call automation tools directly. Instead, they format requests through the `ToolRegistry` which enforces `policy_rules` and requires user `approvals` if a security risk gate matches.

```python
class ToolRequest(pydantic.BaseModel):
    tool_name: str
    arguments: Dict[str, Any]
    agent_run_id: UUID
    trace_id: str

class ToolResponse(pydantic.BaseModel):
    success: bool
    data: Dict[str, Any]
    error_message: str | None = None
    proof_paths: List[str] = []

class ToolRegistry:
    def __init__(self):
        self._tools = {}

    def register(self, name: str, handler_func):
        self._tools[name] = handler_func

    async def invoke(self, request: ToolRequest) -> ToolResponse:
        # Check permissions & trigger approvals prior to execution
        pass
```

### Example Invocation Payload
```json
{
  "tool_name": "browser.navigate",
  "arguments": {
    "url": "https://linkedin.com/jobs"
  },
  "agent_run_id": "8b52f123-1c39-445a-a430-b3026aef88e1",
  "trace_id": "trace-uuid-example"
}
```

---

## 3. Browser Automation Design (Playwright)

To ensure resilient web automation, Jarvis manages persistent profiles isolated from standard session cleanups.

```
Jarvis Browser Sessions
├── /profiles/
│   └── default_user/
│       ├── cookies.json        # Saved authentication states
│       ├── localStorage.json   # HTML5 storage dump
│       └── profile_metadata    # User-Agent, viewports config
├── /screenshots/
│   └── [task_id]/
│       └── step_1.png          # Step-by-step visual proofs
└── /downloads/
    └── [task_id]/
        └── offer_letter.pdf    # Target documents saved
```

---

## 4. Knowledge Graph Compatibility (Future Roadmap)

While Version 1.0 uses a PostgreSQL + Qdrant hybrid memory system, the schema contains strict mappings prepared for a Neo4j Graph Database migration in Version 2.0.

```
(User) -[:CREATES]-> (Goal) -[:HAS_TASK]-> (Task) -[:TRIGGERS]-> (Application) -[:FOR_JOB]-> (Company)
```

---

## 5. Monitoring Service Specification

Background collectors inherit from `BaseMonitor` to discover opportunities (internships, hackathons, news) and feed them back to the state engines.

```python
class BaseMonitor(ABC):
    @abstractmethod
    async def collect(self) -> List[Dict[str, Any]]:
        """Scrape raw source data."""
        pass

    @abstractmethod
    async def normalize(self, raw_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert raw entries to standard format schema."""
        pass

    @abstractmethod
    async def deduplicate(self, normalized_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filter out already parsed findings using key indexes."""
        pass

    @abstractmethod
    async def score(self, entry: Dict[str, Any]) -> float:
        """Evaluate matching score relative to user profile preferences."""
        pass

    @abstractmethod
    async def publish(self, filtered_data: List[Dict[str, Any]]) -> None:
        """Write to database and notify Event Bus."""
        pass
```

---

## 6. State Machine Definitions

```
Goal State Transitions:
[Created] ──> [Planning] ──> [Active] ──> [Verifying] ──> [Completed]
                                │               │
                                └───(Failure)───┴──> [Failed]
```

### Transition Rule Table
| Source State | Trigger / Event | Target State | Action / Event Emitted |
| --- | --- | --- | --- |
| `created` | `goal.plan_started` | `planning` | Generate initial tasks list |
| `planning` | `goal.plan_approved` | `active` | Queue tasks to high-priority Celery |
| `active` | `all_tasks_completed` | `verifying` | Trigger verification agent check |
| `verifying` | `verification.passed` | `completed` | Emit `jarvis.goal.completed` |
| `active` / `verifying` | `task.failed` | `failed` | Send notification to Telegram/UI |

---

## 7. OpenTelemetry & Distributed Tracing

Unified tracing matches Celery workers and Web Server requests.

```
[FastAPI: POST /goals] (Generates Trace ID: "tr-9999", Correlation ID: "cor-1111")
       │
       ▼ (Publishes Event)
[Redis Pub/Sub] (Propagates Headers)
       │
       ▼ (Executes Task)
[Celery Swarm Worker: ExecutionAgent] (Inherits Trace ID: "tr-9999", Span ID: "sp-2222")
```

---

## 8. Observability Metrics Specification

Prometheus tracks performance indicators:
- `agent_execution_time_seconds`: Summary metric monitoring agent execution durations.
- `goal_completion_rate`: Gauge tracking (Succeeded Goals / Total Goals).
- `task_failure_rate`: Counter logging execution error incidents.
- `tool_invocations_total`: Counter tracking tool executions grouped by `tool_name`.
- `memory_retrieval_latency_seconds`: Histogram measuring query speeds on Qdrant.

---

## 9. Backup & Disaster Recovery

- **Daily PostgreSQL Backup**:
  `pg_dump -U postgres jarvis | gzip > /backups/db/postgres_$(date +%F).sql.gz`
- **Daily Qdrant Snapshot**:
  `curl -X POST http://qdrant:6333/collections/episodic_memories/snapshots`
- **Redis Persistence**:
  Enforce AOF (Append Only File) configurations: `appendonly yes` in `redis.conf`.

---

## 10. Jarvis OS Engineering Roadmap

### Milestone 1: Jarvis Core Foundations (Weeks 1 - 4)
- **Deliverables**: FastAPI backbone, PostgreSQL schemas, Celery tasks setup.
- **Success Criteria**: A goal created via REST generates sequential tasks, routes them to workers, and logs status correctly.

### Milestone 2: Swarm Intelligence & Memory (Weeks 5 - 8)
- **Deliverables**: Qdrant integration, Memory Agent, event-driven message bus.
- **Success Criteria**: Retrieval logic fetches relevant episodic context during task execution.

### Milestone 3: Web Automation Engine (Weeks 9 - 12)
- **Deliverables**: Playwright wrappers, authentication vault, verification agent.
- **Success Criteria**: Complete a form and upload a resume on a target job portal autonomously.

### Milestone 4: Autonomous Internship Swarm (Weeks 13 - 16)
- **Deliverables**: Internship Monitor, Policy rule validation, Telegram alerts.
- **Success Criteria**: The system autonomously tracks, matches, and applies to backend internship job openings.
