from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.database import get_db
from app.models.task import Task
from app.models.task_event import TaskEvent
from app.models.goal import Goal
from app.schemas.task import TaskCreateRequest, TaskResponse

router = APIRouter(prefix="/tasks", tags=["tasks"])

@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(payload: TaskCreateRequest, db: AsyncSession = Depends(get_db)):
    # Verify goal exists
    goal_query = await db.execute(select(Goal).filter(Goal.id == payload.goal_id))
    goal = goal_query.scalar_one_or_none()
    if not goal:
        raise HTTPException(status_code=404, detail="Goal not found")

    task = Task(
        goal_id=payload.goal_id,
        title=payload.title,
        description=payload.description,
        priority=payload.priority
    )
    db.add(task)
    await db.flush()

    # Log initial task event
    event = TaskEvent(
        task_id=task.id,
        event_name="task.created",
        payload={"message": "Task queued for execution"}
    )
    db.add(event)
    await db.commit()
    
    return task

@router.get("/{id}", response_model=TaskResponse)
async def get_task(id: UUID, db: AsyncSession = Depends(get_db)):
    query = await db.execute(select(Task).filter(Task.id == id))
    task = query.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task
