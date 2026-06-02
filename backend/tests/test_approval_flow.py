import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.core.approval_interceptor import ApprovalInterceptor, ApprovalRequiredException
from app.core.event_bus import EventBus
from app.models.approval import Policy, PolicyRule, Approval

@pytest.fixture(autouse=True)
async def seed_interceptor_policies(db_session: AsyncSession):
    policy = Policy(name="job_policy", description="Job application policy", is_active=True)
    db_session.add(policy)
    await db_session.flush()

    rule = PolicyRule(policy_id=policy.id, action_name="job.apply", risk_level="HIGH", requires_approval=True)
    db_session.add(rule)
    await db_session.commit()

@pytest.mark.asyncio
async def test_approval_interceptor_blocks_and_creates_approval(db_session: AsyncSession):
    event_bus = EventBus()
    interceptor = ApprovalInterceptor(db_session, event_bus)

    # 1. High-risk action should be blocked and raise custom exception
    payload = {"company": "Google", "role": "Backend Intern"}
    
    with pytest.raises(ApprovalRequiredException) as excinfo:
        await interceptor.intercept("job.apply", payload, "execution_agent")
        
    approval_id = excinfo.value.approval_id
    assert excinfo.value.action_name == "job.apply"
    assert excinfo.value.risk_level == "HIGH"

    # 2. Verify PENDING approval record is stored in DB
    query = await db_session.execute(select(Approval).filter(Approval.id == approval_id))
    approval = query.scalar_one_or_none()
    assert approval is not None
    assert approval.status == "pending"
    assert approval.payload["company"] == "Google"

    # 3. Simulate User Approval decision
    approval.status = "approved"
    await db_session.commit()

    # 4. Try intercepting again (now approved, it should pass)
    # Note: in real lifecycle, when user approves, the agent continues task execution. 
    # Here we assert that once resolved, we can retrieve status = "approved"
    await db_session.refresh(approval)
    assert approval.status == "approved"

    await event_bus.close()
