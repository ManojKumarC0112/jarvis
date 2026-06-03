import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.core.goal_engine import GoalEngine
from app.core.execution_engine import ExecutionEngine
from app.core.event_bus import EventBus
from app.models.capability import Capability, AgentDefinition, AgentCapability
from app.models.goal import Goal
from app.models.task import Task, TaskStatus
from app.models.agent_run import AgentRun
from app.models.task_result import TaskResult
from app.models.goal_event import GoalEvent

@pytest.fixture(autouse=True)
async def seed_test_execution_registry(db_session: AsyncSession):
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
async def test_task_execution_flow(db_session: AsyncSession):
    event_bus = EventBus()
    goal_engine = GoalEngine(db_session, event_bus)
    exec_engine = ExecutionEngine(db_session, event_bus)

    user_id = uuid.uuid4()
    
    # 1. Create and decompose goal to generate tasks
    goal = await goal_engine.create_goal(user_id, "Find backend internships")
    tasks = await goal_engine.decompose_goal(goal.id)
    
    # Verify task 1 is queued and needs web_search
    target_task = tasks[0]
    assert target_task.required_capability == "web_search"
    assert target_task.status == TaskStatus.QUEUED.value

    # 2. Execute Task 1
    result = await exec_engine.execute_task(target_task.id)
    
    # 3. Assert results
    assert result.id is not None
    assert "results" in result.result_payload
    assert len(result.result_payload["results"]) == 3

    # Assert Task status updated to completed
    await db_session.refresh(target_task)
    assert target_task.status == TaskStatus.COMPLETED.value

    # Assert AgentRun created and updated
    run_query = await db_session.execute(select(AgentRun).filter(AgentRun.task_id == target_task.id))
    agent_run = run_query.scalar_one_or_none()
    assert agent_run is not None
    assert agent_run.agent_name == "research_agent"
    assert agent_run.status == "completed"

    # Assert Goal Timeline events updated
    events_query = await db_session.execute(select(GoalEvent).filter(GoalEvent.goal_id == goal.id))
    events = list(events_query.scalars().all())
    
    event_types = [e.event_type for e in events]
    assert "task.started" in event_types
    assert "task.completed" in event_types

    await event_bus.close()
