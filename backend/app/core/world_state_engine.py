import uuid
import json
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from app.models.world_state import WorldState, GoalSnapshot
from app.models.goal import Goal
from app.models.task import Task, TaskStatus
from app.core.event_bus import EventBus
from app.core.events.goal_events import WorldStateUpdatedEvent, GoalProgressChangedEvent

class WorldStateEngine:
    def __init__(self, db: AsyncSession, event_bus: EventBus):
        self.db = db
        self.event_bus = event_bus

    async def initialize_goal_state(self, goal_id: uuid.UUID) -> WorldState:
        # Check if state already exists
        query = await self.db.execute(select(WorldState).filter(WorldState.goal_id == goal_id))
        state = query.scalar_one_or_none()
        
        if not state:
            state = WorldState(
                goal_id=goal_id,
                status="created",
                progress_percent=0.0,
                tasks_total=0,
                tasks_completed=0,
                tasks_failed=0,
                health_score=100
            )
            self.db.add(state)
            await self.db.flush()
            
            # Create initial snapshot
            await self._create_snapshot(state)
            await self.db.commit()
            
        return state

    async def update_goal_state(self, goal_id: uuid.UUID) -> WorldState:
        # Load state
        state_query = await self.db.execute(select(WorldState).filter(WorldState.goal_id == goal_id))
        state = state_query.scalar_one_or_none()
        if not state:
            state = await self.initialize_goal_state(goal_id)

        # Load goal to get status
        goal_query = await self.db.execute(select(Goal).filter(Goal.id == goal_id))
        goal = goal_query.scalar_one_or_none()
        if goal:
            state.status = goal.status

        # Query total, completed, failed tasks
        total_query = await self.db.execute(
            select(func.count(Task.id)).filter(Task.goal_id == goal_id)
        )
        tasks_total = total_query.scalar() or 0

        completed_query = await self.db.execute(
            select(func.count(Task.id))
            .filter(Task.goal_id == goal_id)
            .filter(Task.status == TaskStatus.COMPLETED.value)
        )
        tasks_completed = completed_query.scalar() or 0

        failed_query = await self.db.execute(
            select(func.count(Task.id))
            .filter(Task.goal_id == goal_id)
            .filter(Task.status == TaskStatus.FAILED.value)
        )
        tasks_failed = failed_query.scalar() or 0

        # Update properties
        state.tasks_total = tasks_total
        state.tasks_completed = tasks_completed
        state.tasks_failed = tasks_failed
        
        # Calculate progress
        if tasks_total > 0:
            state.progress_percent = round((tasks_completed / tasks_total) * 100.0, 2)
        else:
            state.progress_percent = 0.0

        # Calculate health score: subtract 25 points per failed task
        state.health_score = max(0, 100 - (tasks_failed * 25))
        state.last_activity_at = datetime.now(timezone.utc)
        state.updated_at = datetime.now(timezone.utc)

        await self.db.flush()

        # Create Snapshot
        await self._create_snapshot(state)
        await self.db.commit()

        # Emit events
        updated_event = WorldStateUpdatedEvent(
            goal_id=goal_id,
            status=state.status,
            progress_percent=state.progress_percent,
            tasks_completed=state.tasks_completed,
            tasks_total=state.tasks_total,
            health_score=state.health_score
        )
        await self.event_bus.publish("jarvis.world_state.updated", updated_event)

        progress_event = GoalProgressChangedEvent(
            goal_id=goal_id,
            progress=state.progress_percent
        )
        await self.event_bus.publish("jarvis.goal.progress_changed", progress_event)

        return state

    async def get_goal_state(self, goal_id: uuid.UUID) -> WorldState | None:
        query = await self.db.execute(select(WorldState).filter(WorldState.goal_id == goal_id))
        return query.scalar_one_or_none()

    async def rebuild_goal_state(self, goal_id: uuid.UUID) -> WorldState:
        return await self.update_goal_state(goal_id)

    async def _create_snapshot(self, state: WorldState) -> None:
        snapshot_payload = {
            "goal_id": str(state.goal_id),
            "status": state.status,
            "progress_percent": state.progress_percent,
            "tasks_total": state.tasks_total,
            "tasks_completed": state.tasks_completed,
            "tasks_failed": state.tasks_failed,
            "health_score": state.health_score,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        snapshot = GoalSnapshot(
            goal_id=state.goal_id,
            snapshot_json=snapshot_payload
        )
        self.db.add(snapshot)
