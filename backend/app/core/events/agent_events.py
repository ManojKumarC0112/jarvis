import uuid
from typing import List, Dict, Any
from app.core.events.base import BaseEvent

class AgentFailedEvent(BaseEvent):
    event_type: str = "jarvis.agent.failed"
    agent_instance_id: uuid.UUID
    task_id: uuid.UUID
    error_message: str

class AgentResolvedEvent(BaseEvent):
    event_type: str = "jarvis.agent.resolved"
    agent_id: uuid.UUID
    agent_name: str
    capabilities: List[str]

class AgentDispatchedEvent(BaseEvent):
    event_type: str = "jarvis.agent.dispatched"
    task_id: uuid.UUID
    agent_name: str

class AgentStartedEvent(BaseEvent):
    event_type: str = "jarvis.agent.started"
    task_id: uuid.UUID
    agent_name: str

class AgentCompletedEvent(BaseEvent):
    event_type: str = "jarvis.agent.completed"
    task_id: uuid.UUID
    agent_name: str
    result: Dict[str, Any]

class AgentRetryingEvent(BaseEvent):
    event_type: str = "jarvis.agent.retrying"
    task_id: uuid.UUID
    agent_name: str
    retry_count: int
