import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.memory_engine import MemoryEngine
from app.core.execution_engine import ExecutionEngine
from app.core.goal_engine import GoalEngine
from app.core.event_bus import EventBus
from app.models.capability import Capability, AgentDefinition, AgentCapability
from app.models.memory import EpisodicMemory, SemanticMemory
from app.models.task import Task, TaskStatus

@pytest.fixture(autouse=True)
async def seed_memory_test_registry(db_session: AsyncSession):
    # Seed capability registry
    web_search = Capability(name="web_search", description="Query search engines")
    research_agent = AgentDefinition(name="research_agent", description="Scraper")
    db_session.add_all([web_search, research_agent])
    await db_session.flush()

    link = AgentCapability(agent_id=research_agent.id, capability_id=web_search.id)
    db_session.add(link)
    await db_session.commit()

@pytest.mark.asyncio
async def test_store_and_retrieve_episodic_memory(db_session: AsyncSession):
    event_bus = EventBus()
    mem_engine = MemoryEngine(db_session, event_bus)

    # 1. Store episodic memory
    episode = await mem_engine.store_episode(
        event_type="test.event",
        content="Research task completed successfully for internships",
        importance_score=5,
        tags=["internship", "test"]
    )
    assert episode.id is not None
    assert episode.content == "Research task completed successfully for internships"

    # 2. Retrieve by tag
    results = await mem_engine.retrieve("internship")
    assert len(results["episodic"]) == 1
    assert results["episodic"][0].id == episode.id

    await event_bus.close()

@pytest.mark.asyncio
async def test_store_and_retrieve_semantic_memory(db_session: AsyncSession):
    event_bus = EventBus()
    mem_engine = MemoryEngine(db_session, event_bus)

    # 1. Store semantic memory
    fact = await mem_engine.store_fact(
        category="general_knowledge",
        content="Backend internships are primarily found on LinkedIn",
        confidence=0.9,
        tags=["internship", "recruitment"]
    )
    assert fact.id is not None

    # 2. Retrieve by tag
    results = await mem_engine.retrieve("internship")
    assert len(results["semantic"]) == 1
    assert results["semantic"][0].id == fact.id

    await event_bus.close()

@pytest.mark.asyncio
async def test_execution_engine_logs_episodic_memory_automatically(db_session: AsyncSession):
    event_bus = EventBus()
    goal_engine = GoalEngine(db_session, event_bus)
    exec_engine = ExecutionEngine(db_session, event_bus)
    mem_engine = MemoryEngine(db_session, event_bus)

    user_id = uuid.uuid4()
    
    # 1. Create and decompose goal
    goal = await goal_engine.create_goal(user_id, "Find backend internships")
    tasks = await goal_engine.decompose_goal(goal.id)
    
    # 2. Execute Task 1 (should automatically write episodic memory on success)
    await exec_engine.execute_task(tasks[0].id)
    
    # 3. Retrieve memories tagged with "web_search" (capability name is added as a tag)
    memories = await mem_engine.retrieve("web_search")
    assert len(memories["episodic"]) == 1
    assert "completed successfully" in memories["episodic"][0].content
    assert memories["episodic"][0].importance_score == 3  # Success score

    await event_bus.close()
