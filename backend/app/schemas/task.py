from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field
from app.schemas.common import BaseDTO

class TaskCreateRequest(BaseModel):
    goal_id: UUID
    title: str = Field(..., max_length=255)
    description: str | None = None
    priority: str = "medium"
    required_capability: str | None = None

class TaskResponse(BaseDTO):
    id: UUID
    goal_id: UUID
    title: str
    description: str | None
    status: str
    priority: str
    required_capability: str | None
    created_at: datetime
    updated_at: datetime
