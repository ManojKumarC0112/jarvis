import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.core.goal_engine import GoalEngine
from app.core.agent_runtime import AgentRuntime
from app.core.event_bus import EventBus
from app.models.capability import Capability, AgentDefinition, AgentCapability
from app.models.agent_run import AgentRun
from app.models.task import Task, TaskStatus

@pytest.fixture(autouse=True)
async def seed_runtime_test_registry(db_session: AsyncSession):
    # Seed capability registry with duplicate protection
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
async def test_agent_runtime_dispatch_and_execute(db_session: AsyncSession):
    event_bus = EventBus()
    goal_engine = GoalEngine(db_session, event_bus)
    runtime = AgentRuntime(db_session, event_bus)
    
    user_id = uuid.uuid4()
    goal = await goal_engine.create_goal(user_id, "Find backend internships")
    tasks = await goal_engine.decompose_goal(goal.id)
    
    # 1. Dispatch
    agent_run = await runtime.dispatch(tasks[0].id)
    assert agent_run.status == "pending"
    assert agent_run.retry_count == 0

    # 2. Execute
    result = await runtime.execute(tasks[0].id, agent_run.id)
    assert result is not None
    assert "results" in result.result_payload

    # Assert status completed
    await db_session.refresh(agent_run)
    assert agent_run.status == "completed"
    await db_session.refresh(tasks[0])
    assert tasks[0].status == TaskStatus.COMPLETED.value

    await event_bus.close()

@pytest.mark.asyncio
async def test_agent_runtime_retry_limit(db_session: AsyncSession):
    event_bus = EventBus()
    runtime = AgentRuntime(db_session, event_bus)

    # Setup a mock task that has no capability mapped (triggers value error in AgentFactory -> exception)
    task = Task(
        goal_id=uuid.uuid4(),
        title="Failing Task",
        description="Fails automatically",
        required_capability="broken_capability",
        status=TaskStatus.QUEUED.value
    )
    db_session.add(task)
    await db_session.flush()

    agent_run = AgentRun(
        task_id=task.id,
        agent_name="failing_agent",
        status="pending",
        input_payload={"required_capability": "broken_capability"},
        output_payload={},
        retry_count=0,
        trace_id="test-trace",
        correlation_id="test-correlation"
    )
    db_session.add(agent_run)
    await db_session.commit()

    # Try executing (should retry 3 times and fail permanently)
    with pytest.raises(ValueError):
        await runtime.execute(task.id, agent_run.id)

    await db_session.refresh(agent_run)
    assert agent_run.status == "failed_permanently"
    assert agent_run.retry_count == 3
    
    await db_session.refresh(task)
    assert task.status == TaskStatus.FAILED.value

    await event_bus.close()
