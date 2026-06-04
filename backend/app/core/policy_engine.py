import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.approval import Policy, PolicyRule, Approval
from app.core.event_bus import EventBus
from app.core.events.approval_events import ApprovalRequestedEvent

class PolicyEngine:
    def __init__(self, db: AsyncSession, event_bus: EventBus):
        self.db = db
        self.event_bus = event_bus

    async def evaluate(self, action_name: str, payload: dict, requested_by: str) -> bool:
        """Evaluate if an action requires human approval based on policy rules."""
        # Find active policy rules matching action name
        query = (
            select(PolicyRule)
            .join(Policy)
            .filter(Policy.is_active == True)
            .filter(PolicyRule.action_name == action_name)
        )
        result = await self.db.execute(query)
        rules = list(result.scalars().all())

        # If any rule requires approval, flag it
        for rule in rules:
            if rule.requires_approval:
                return True
        return False

    async def get_risk_level(self, action_name: str) -> str:
        query = (
            select(PolicyRule.risk_level)
            .join(Policy)
            .filter(Policy.is_active == True)
            .filter(PolicyRule.action_name == action_name)
            .limit(1)
        )
        result = await self.db.execute(query)
        risk = result.scalar_one_or_none()
        return risk or "medium"

    async def create_approval(
        self,
        action_name: str,
        payload: dict,
        requested_by: str,
        risk_level: str,
        task_id=None,
        checkpoint_context: dict = None
    ) -> Approval:
        approval = Approval(
            action_name=action_name,
            requested_by_agent=requested_by,
            status="pending",
            risk_level=risk_level,
            payload=payload,
            task_id=task_id,
            # Fix #3: store the resumable checkpoint context so the agent can
            # resume at the specific approved action rather than re-running the whole task.
            checkpoint_context=checkpoint_context or payload,
        )
        self.db.add(approval)
        await self.db.flush()

        # Emit event
        event = ApprovalRequestedEvent(
            approval_id=approval.id,
            action_name=action_name,
            risk_level=risk_level
        )
        await self.event_bus.publish("jarvis.approval.requested", event)

        return approval
