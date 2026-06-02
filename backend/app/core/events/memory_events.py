import uuid
from app.core.events.base import BaseEvent

class MemoryCreatedEvent(BaseEvent):
    event_type: str = "jarvis.memory.created"
    memory_id: uuid.UUID
    memory_type: str  # "episodic" or "semantic"

class MemoryRetrievedEvent(BaseEvent):
    event_type: str = "jarvis.memory.retrieved"
    query_tag: str
    count: int
