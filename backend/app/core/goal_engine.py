import uuid
from typing import Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.goal import Goal, GoalStatus
from app.models.task import Task
from app.models.goal_event import GoalEvent
from app.models.user import User
from app.core.event_bus import EventBus
from app.core.events.goal_events import GoalCreatedEvent, GoalDecomposedEvent
from app.core.events.task_events import TaskCreatedEvent
from app.core.decomposition.internship_strategy import InternshipStrategy
from app.core.decomposition.generic_strategy import GenericStrategy

class GoalEngine:
    def __init__(self, db: AsyncSession, event_bus: EventBus):
        self.db = db
        self.event_bus = event_bus

    async def create_goal(self, user_id: uuid.UUID, instruction: str) -> Goal:
        # Check if user exists or auto-create a mock user
        user_query = await self.db.execute(select(User).filter(User.id == user_id))
        user = user_query.scalar_one_or_none()
        if not user:
            user = User(id=user_id, username=f"user_{user_id.hex[:6]}", email=f"{user_id.hex[:6]}@example.com", password_hash="hash")
            self.db.add(user)
            await self.db.flush()

        goal = Goal(
            user_id=user_id,
            title=instruction[:255],
            description=instruction,
            status=GoalStatus.CREATED.value
        )
        self.db.add(goal)
        await self.db.flush()

        # Log goal event
        event = GoalEvent(
            goal_id=goal.id,
            event_type="goal.created",
            description="Goal created via Goal Engine"
        )
        self.db.add(event)
        await self.db.commit()

        # Publish Event
        created_event = GoalCreatedEvent(
            goal_id=goal.id,
            user_id=goal.user_id,
            instruction=goal.title
        )
        await self.event_bus.publish("jarvis.goal.created", created_event)

        return goal

    async def decompose_goal(self, goal_id: uuid.UUID) -> List[Task]:
        # Fetch goal
        goal_query = await self.db.execute(select(Goal).filter(Goal.id == goal_id))
        goal = goal_query.scalar_one_or_none()
        if not goal:
            raise ValueError(f"Goal with id {goal_id} not found")

        # Update status
        goal.status = GoalStatus.PLANNING.value
        await self.db.flush()

        # Choose strategy
        instruction_lower = goal.description.lower() if goal.description else ""
        if "internship" in instruction_lower:
            strategy = InternshipStrategy()
        else:
            strategy = GenericStrategy()

        # Decompose tasks
        task_data_list = strategy.decompose(goal.description or goal.title)
        tasks = []

        for task_data in task_data_list:
            task = Task(
                goal_id=goal.id,
                title=task_data["title"],
                description=task_data.get("description"),
                required_capability=task_data.get("required_capability"),
                priority=task_data.get("priority", "medium")
            )
            self.db.add(task)
            await self.db.flush()
            tasks.append(task)

            # Publish Task Created Event
            task_event = TaskCreatedEvent(
                task_id=task.id,
                goal_id=goal.id,
                title=task.title,
                priority=task.priority
            )
            await self.event_bus.publish("jarvis.task.created", task_event)

        # Update goal status to active
        goal.status = GoalStatus.ACTIVE.value
        
        # Log timeline event
        timeline_event = GoalEvent(
            goal_id=goal.id,
            event_type="goal.decomposed",
            description=f"Decomposed goal using {strategy.get_strategy_name()} into {len(tasks)} tasks."
        )
        self.db.add(timeline_event)
        await self.db.commit()

        # Publish Goal Decomposed Event
        decomposed_event = GoalDecomposedEvent(
            goal_id=goal.id,
            task_count=len(tasks),
            strategy=strategy.get_strategy_name()
        )
        await self.event_bus.publish("jarvis.goal.decomposed", decomposed_event)

        return tasks
