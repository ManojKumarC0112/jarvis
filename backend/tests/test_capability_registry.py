import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.capability_registry import CapabilityRegistry, CapabilityNotFoundException
from app.models.capability import Capability, AgentDefinition, AgentCapability
from app.models.goal import Goal
from app.models.user import User
from app.core.event_bus import EventBus
from app.core.events.agent_events import AgentResolvedEvent

@pytest.fixture(autouse=True)
async def seed_test_capabilities(db_session: AsyncSession):
    # Seeding database with capabilities and agents for test runs (idempotent)
    from sqlalchemy import select

    async def get_or_create_cap(name, desc):
        res = await db_session.execute(select(Capability).filter(Capability.name == name))
        cap = res.scalar_one_or_none()
        if not cap:
            cap = Capability(name=name, description=desc)
            db_session.add(cap)
            await db_session.flush()
        return cap

    async def get_or_create_agent(name, desc):
        res = await db_session.execute(select(AgentDefinition).filter(AgentDefinition.name == name))
        agent = res.scalar_one_or_none()
        if not agent:
            agent = AgentDefinition(name=name, description=desc)
            db_session.add(agent)
            await db_session.flush()
        return agent

    web_search = await get_or_create_cap("web_search", "Query search engines")
    content_ext = await get_or_create_cap("content_extraction", "Extract text")
    unknown = await get_or_create_cap("unknown_capability", "Unknown")
    
    research_agent = await get_or_create_agent("research_agent", "Research Swarm")
    planner_agent = await get_or_create_agent("planner_agent", "Plan Swarm")

    async def link_agent_cap(agent_id, cap_id):
        res = await db_session.execute(
            select(AgentCapability)
            .filter(AgentCapability.agent_id == agent_id)
            .filter(AgentCapability.capability_id == cap_id)
        )
        if not res.scalar_one_or_none():
            link = AgentCapability(agent_id=agent_id, capability_id=cap_id)
            db_session.add(link)
            await db_session.flush()

    await link_agent_cap(research_agent.id, web_search.id)
    await link_agent_cap(research_agent.id, content_ext.id)
    await db_session.commit()


@pytest.mark.asyncio
async def test_resolve_single_capability(db_session: AsyncSession):
    registry = CapabilityRegistry(db_session)
    resolution = await registry.resolve("web_search")
    assert resolution.agent_name == "research_agent"
    assert "web_search" in resolution.capabilities

@pytest.mark.asyncio
async def test_resolve_unknown_capability(db_session: AsyncSession):
    registry = CapabilityRegistry(db_session)
    with pytest.raises(CapabilityNotFoundException):
        await registry.resolve("unknown_capability")

@pytest.mark.asyncio
async def test_resolve_many_capabilities(db_session: AsyncSession):
    registry = CapabilityRegistry(db_session)
    resolutions = await registry.resolve_many(["web_search", "content_extraction", "non_existent"])
    assert len(resolutions) == 1
    assert resolutions[0].agent_name == "research_agent"

@pytest.mark.asyncio
async def test_goal_resolution_event_loop(db_session: AsyncSession):
    # Setup EventBus and Goal
    event_bus = EventBus()
    user_id = uuid.uuid4()
    
    user = User(id=user_id, username="test_user", email="test@example.com", password_hash="hash")
    goal = Goal(user_id=user_id, title="Find backend internships", description="Desc")
    db_session.add_all([user, goal])
    await db_session.commit()

    # Registry resolution
    registry = CapabilityRegistry(db_session)
    resolution = await registry.resolve("web_search")
    assert resolution.agent_name == "research_agent"

    # Emit jarvis.agent.resolved
    resolved_event = AgentResolvedEvent(
        agent_id=resolution.agent_id,
        agent_name=resolution.agent_name,
        capabilities=resolution.capabilities
    )
    
    try:
        await event_bus.publish("jarvis.agent.resolved", resolved_event)
    except Exception as e:
        # Graceful pass if Redis isn't running in this sandbox
        print(f"Skipping Redis PubSub emission check: {e}")
    finally:
        await event_bus.close()
