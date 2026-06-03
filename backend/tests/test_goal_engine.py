import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.core.goal_engine import GoalEngine
from app.core.event_bus import EventBus
from app.models.goal import Goal, GoalStatus
from app.models.task import Task

@pytest.mark.asyncio
async def test_goal_creation(db_session: AsyncSession):
    event_bus = EventBus()
    goal_engine = GoalEngine(db_session, event_bus)
    user_id = uuid.uuid4()
    
    # 1. Create Goal
    goal = await goal_engine.create_goal(user_id, "Find backend internships")
    assert goal.id is not None
    assert goal.title == "Find backend internships"
    assert goal.status == GoalStatus.CREATED.value
    
    # Verify DB persistence
    query = await db_session.execute(select(Goal).filter(Goal.id == goal.id))
    db_goal = query.scalar_one_or_none()
    assert db_goal is not None
    await event_bus.close()

@pytest.mark.asyncio
async def test_goal_decomposition_internship_strategy(db_session: AsyncSession):
    event_bus = EventBus()
    goal_engine = GoalEngine(db_session, event_bus)
    user_id = uuid.uuid4()
    
    # 1. Create Goal
    goal = await goal_engine.create_goal(user_id, "Find backend internships")
    
    # 2. Decompose Goal
    tasks = await goal_engine.decompose_goal(goal.id)
    
    # Assert 4 tasks created
    assert len(tasks) == 4
    assert tasks[0].title == "Research internship sources"
    assert tasks[0].required_capability == "web_search"
    assert tasks[1].title == "Collect internship opportunities"
    assert tasks[1].required_capability == "content_extraction"
    assert tasks[2].title == "Store opportunities"
    assert tasks[2].required_capability == "memory_storage"
    assert tasks[3].title == "Apply to backend internship"
    assert tasks[3].required_capability == "job_apply"

    # Verify status changed to active
    await db_session.refresh(goal)
    assert goal.status == GoalStatus.ACTIVE.value
    
    # Verify tasks persisted in DB
    tasks_query = await db_session.execute(select(Task).filter(Task.goal_id == goal.id))
    db_tasks = list(tasks_query.scalars().all())
    assert len(db_tasks) == 4
    await event_bus.close()
