import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.policy_engine import PolicyEngine
from app.core.event_bus import EventBus
from app.models.approval import Policy, PolicyRule

@pytest.fixture(autouse=True)
async def seed_test_policies(db_session: AsyncSession):
    from sqlalchemy import select
    res = await db_session.execute(select(Policy).filter(Policy.name == "default_policy"))
    policy = res.scalar_one_or_none()
    if not policy:
        policy = Policy(name="default_policy", description="Default policy rules", is_active=True)
        db_session.add(policy)
        await db_session.flush()

    res = await db_session.execute(select(PolicyRule).filter(PolicyRule.policy_id == policy.id).filter(PolicyRule.action_name == "browser.navigate"))
    if not res.scalar_one_or_none():
        rule1 = PolicyRule(policy_id=policy.id, action_name="browser.navigate", risk_level="LOW", requires_approval=False)
        db_session.add(rule1)
        await db_session.flush()

    res = await db_session.execute(select(PolicyRule).filter(PolicyRule.policy_id == policy.id).filter(PolicyRule.action_name == "job.apply"))
    if not res.scalar_one_or_none():
        rule2 = PolicyRule(policy_id=policy.id, action_name="job.apply", risk_level="HIGH", requires_approval=True)
        db_session.add(rule2)
        await db_session.flush()
    await db_session.commit()

@pytest.mark.asyncio
async def test_policy_evaluation_low_risk(db_session: AsyncSession):
    event_bus = EventBus()
    engine = PolicyEngine(db_session, event_bus)

    requires_app = await engine.evaluate("browser.navigate", {}, "test_agent")
    assert requires_app is False
    await event_bus.close()

@pytest.mark.asyncio
async def test_policy_evaluation_high_risk(db_session: AsyncSession):
    event_bus = EventBus()
    engine = PolicyEngine(db_session, event_bus)

    requires_app = await engine.evaluate("job.apply", {"job_id": "123"}, "test_agent")
    assert requires_app is True
    await event_bus.close()
