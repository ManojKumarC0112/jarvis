from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field
from app.schemas.common import BaseDTO

class GoalCreateRequest(BaseModel):
    user_id: UUID
    title: str = Field(..., max_length=255)
    description: str | None = None

class GoalResponse(BaseDTO):
    id: UUID
    user_id: UUID
    title: str
    description: str | None
    status: str
    created_at: datetime
    updated_at: datetime
