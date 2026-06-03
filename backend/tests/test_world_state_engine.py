import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.core.goal_engine import GoalEngine
from app.core.execution_engine import ExecutionEngine
from app.core.world_state_engine import WorldStateEngine
from app.core.event_bus import EventBus
from app.models.capability import Capability, AgentDefinition, AgentCapability
from app.models.world_state import WorldState, GoalSnapshot
from app.models.task import Task, TaskStatus

@pytest.fixture(autouse=True)
async def seed_world_state_test_registry(db_session: AsyncSession):
    # Seed capability registry
    res = await db_session.execute(select(Capability).filter(Capability.name == "web_search"))
    web_search = res.scalar_one_or_none()
    if not web_search:
        web_search = Capability(name="web_search", description="Query search engines")
        db_session.add(web_search)
        await db_session.flush()

    res = await db_session.execute(select(AgentDefinition).filter(AgentDefinition.name == "research_agent"))
    research_agent = res.scalar_one_or_none()
    if not research_agent:
        research_agent = AgentDefinition(name="research_agent", description="Scraper")
        db_session.add(research_agent)
        await db_session.flush()

    res = await db_session.execute(
        select(AgentCapability)
        .filter(AgentCapability.agent_id == research_agent.id)
        .filter(AgentCapability.capability_id == web_search.id)
    )
    if not res.scalar_one_or_none():
        link = AgentCapability(agent_id=research_agent.id, capability_id=web_search.id)
        db_session.add(link)
        await db_session.flush()
    await db_session.commit()

@pytest.mark.asyncio
async def test_world_state_engine_pipeline(db_session: AsyncSession):
    event_bus = EventBus()
    goal_engine = GoalEngine(db_session, event_bus)
    exec_engine = ExecutionEngine(db_session, event_bus)
    ws_engine = WorldStateEngine(db_session, event_bus)

    user_id = uuid.uuid4()
    
    # 1. Goal Creation & Init
    goal = await goal_engine.create_goal(user_id, "Find backend internships")
    state = await ws_engine.initialize_goal_state(goal.id)
    
    assert state.goal_id == goal.id
    assert state.status == "created"
    assert state.progress_percent == 0.0
    assert state.tasks_total == 0

    # 2. Decompose Goal & Update State
    tasks = await goal_engine.decompose_goal(goal.id)
    state = await ws_engine.update_goal_state(goal.id)
    
    assert state.tasks_total == 4
    assert state.tasks_completed == 0
    assert state.progress_percent == 0.0

    # 3. Complete Task 1 & Update State
    await exec_engine.execute_task(tasks[0].id)
    state = await ws_engine.update_goal_state(goal.id)
    
    assert state.tasks_completed == 1
    assert state.progress_percent == 25.0
    assert state.health_score == 100

    # 4. Fail Task 2 manually & Update State
    tasks[1].status = TaskStatus.FAILED.value
    db_session.add(tasks[1])
    await db_session.flush()
    state = await ws_engine.update_goal_state(goal.id)
    
    assert state.tasks_failed == 1
    assert state.health_score == 75

    # 5. Check Goal Snapshots count
    snapshots_query = await db_session.execute(
        select(GoalSnapshot).filter(GoalSnapshot.goal_id == goal.id)
    )
    snapshots = list(snapshots_query.scalars().all())
    assert len(snapshots) >= 4  # Initial, post-decomp, task-1 comp, task-2 fail

    await event_bus.close()
