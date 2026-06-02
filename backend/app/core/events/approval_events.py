import uuid
from app.core.events.base import BaseEvent

class ApprovalRequestedEvent(BaseEvent):
    event_type: str = "jarvis.approval.requested"
    approval_id: uuid.UUID
    action_name: str
    risk_level: str

class ApprovalApprovedEvent(BaseEvent):
    event_type: str = "jarvis.approval.approved"
    approval_id: uuid.UUID
    approved_by: uuid.UUID | None = None

class ApprovalRejectedEvent(BaseEvent):
    event_type: str = "jarvis.approval.rejected"
    approval_id: uuid.UUID
