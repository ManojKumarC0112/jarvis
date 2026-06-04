import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.policy_engine import PolicyEngine
from app.core.event_bus import EventBus

class ApprovalRequiredException(Exception):
    def __init__(self, approval_id: uuid.UUID, action_name: str, risk_level: str):
        self.approval_id = approval_id
        self.action_name = action_name
        self.risk_level = risk_level
        super().__init__(f"Action '{action_name}' requires approval (Approval ID: {approval_id})")

class ApprovalInterceptor:
    def __init__(self, db: AsyncSession, event_bus: EventBus):
        self.db = db
        self.event_bus = event_bus
        self.policy_engine = PolicyEngine(db, event_bus)

    async def intercept(
        self,
        action_name: str,
        payload: dict,
        requested_by: str,
        task_id=None,
        checkpoint_context: dict = None
    ) -> bool:
        """Intercepts an action request, checks policies, and raises an exception if approval is needed."""
        requires_app = await self.policy_engine.evaluate(action_name, payload, requested_by)

        if requires_app:
            risk = await self.policy_engine.get_risk_level(action_name)
            # Create a pending approval request with checkpoint context for resume
            approval = await self.policy_engine.create_approval(
                action_name=action_name,
                payload=payload,
                requested_by=requested_by,
                risk_level=risk,
                task_id=task_id,
                checkpoint_context=checkpoint_context
            )
            # Raise exception to halt execution
            raise ApprovalRequiredException(approval.id, action_name, risk)

        return True
