import uuid
from app.core.events.base import BaseEvent

class GoalCreatedEvent(BaseEvent):
    event_type: str = "jarvis.goal.created"
    goal_id: uuid.UUID
    user_id: uuid.UUID
    instruction: str

class GoalPlannedEvent(BaseEvent):
    event_type: str = "jarvis.goal.planned"
    goal_id: uuid.UUID
    tasks_count: int

class GoalDecomposedEvent(BaseEvent):
    event_type: str = "jarvis.goal.decomposed"
    goal_id: uuid.UUID
    task_count: int
    strategy: str

class WorldStateUpdatedEvent(BaseEvent):
    event_type: str = "jarvis.world_state.updated"
    goal_id: uuid.UUID
    status: str
    progress_percent: float
    tasks_completed: int
    tasks_total: int
    health_score: int

class GoalProgressChangedEvent(BaseEvent):
    event_type: str = "jarvis.goal.progress_changed"
    goal_id: uuid.UUID
    progress: float
