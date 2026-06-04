from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.database import get_db
from app.models.goal import Goal
from app.models.goal_event import GoalEvent
from app.models.user import User
from app.schemas.goal import GoalCreateRequest, GoalResponse
from app.core.event_bus import EventBus
from app.core.events.goal_events import GoalCreatedEvent

router = APIRouter(prefix="/goals", tags=["goals"])

async def get_event_bus():
    bus = EventBus()
    try:
        yield bus
    finally:
        await bus.close()

@router.post("", response_model=GoalResponse, status_code=status.HTTP_201_CREATED)
async def create_goal(
    payload: GoalCreateRequest, 
    db: AsyncSession = Depends(get_db),
    event_bus: EventBus = Depends(get_event_bus)
):
    # Verify user exists or seed a default user for Milestone B/C CRUD validation
    user_query = await db.execute(select(User).filter(User.id == payload.user_id))
    user = user_query.scalar_one_or_none()
    
    if not user:
        # Auto-create user for testing simplicity in Milestone B if user_id doesn't exist
        user = User(id=payload.user_id, username=f"user_{payload.user_id.hex[:6]}", email=f"{payload.user_id.hex[:6]}@example.com", password_hash="hash")
        db.add(user)
        await db.flush()

    goal = Goal(
        user_id=payload.user_id,
        title=payload.title,
        description=payload.description
    )
    db.add(goal)
    await db.flush()

    # Log initial timeline event
    event = GoalEvent(
        goal_id=goal.id,
        event_type="goal.created",
        description="Goal created by user"
    )
    db.add(event)
    await db.flush()

    # Publish event
    created_event = GoalCreatedEvent(
        goal_id=goal.id,
        user_id=goal.user_id,
        instruction=goal.title
    )
    await db.commit()
    await event_bus.publish("jarvis.goal.created", created_event)
    
    return goal

@router.get("/{id}", response_model=GoalResponse)
async def get_goal(id: UUID, db: AsyncSession = Depends(get_db)):
    query = await db.execute(select(Goal).filter(Goal.id == id))
    goal = query.scalar_one_or_none()
    if not goal:
        raise HTTPException(status_code=404, detail="Goal not found")
    return goal

@router.get("/{id}/timeline")
async def get_goal_timeline(id: UUID, db: AsyncSession = Depends(get_db)):
    query = await db.execute(select(GoalEvent).filter(GoalEvent.goal_id == id).order_by(GoalEvent.timestamp))
    events = query.scalars().all()
    return events
