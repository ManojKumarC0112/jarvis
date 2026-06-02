import uuid
from typing import Dict, Any
from app.core.events.base import BaseEvent

class TaskCreatedEvent(BaseEvent):
    event_type: str = "jarvis.task.created"
    task_id: uuid.UUID
    goal_id: uuid.UUID
    title: str
    priority: str

class TaskCompletedEvent(BaseEvent):
    event_type: str = "jarvis.task.completed"
    task_id: uuid.UUID
    goal_id: uuid.UUID
    result: Dict[str, Any]

class TaskStartedEvent(BaseEvent):
    event_type: str = "jarvis.task.started"
    task_id: uuid.UUID
    agent_name: str

class TaskExecutedEvent(BaseEvent):
    event_type: str = "jarvis.task.executed"
    task_id: uuid.UUID
    agent_name: str
    result: Dict[str, Any]

class TaskFailedEvent(BaseEvent):
    event_type: str = "jarvis.task.failed"
    task_id: uuid.UUID
    agent_name: str
    error_message: str
