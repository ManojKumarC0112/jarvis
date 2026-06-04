import uuid
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.task import Task, TaskStatus
from app.models.goal import Goal
from app.models.goal_event import GoalEvent
from app.models.agent_run import AgentRun
from app.models.task_result import TaskResult
from app.core.event_bus import EventBus
from app.core.capability_registry import CapabilityRegistry
from app.core.agent_factory import AgentFactory
from app.core.events.task_events import TaskStartedEvent, TaskExecutedEvent, TaskCompletedEvent, TaskFailedEvent
from app.core.approval_interceptor import ApprovalRequiredException
from app.core.memory_engine import MemoryEngine


class ExecutionEngine:
    """
    HTTP API-facing task execution engine.

    Architectural boundary (Fix #17):
    - ExecutionEngine is the entry point called from FastAPI route handlers.
      It handles: task loading, goal-level timeline events, memory logging, and
      publishing task-level events (jarvis.task.*).
    - AgentRuntime is the entry point called from Celery workers.
      It handles: retry loops, agent dispatch, and agent-level timeline events
      (jarvis.agent.*).

    Duplication between the two is intentional in v1 — they serve different
    execution contexts (sync API vs. async worker). In v2, both will delegate
    to a unified TaskExecutor that contains the shared logic.

    TODO (v2): Extract shared logic into a TaskExecutor base class and make
    ExecutionEngine and AgentRuntime thin wrappers around it.
    """

    def __init__(self, db: AsyncSession, event_bus: EventBus):
        self.db = db
        self.event_bus = event_bus
        self.registry = CapabilityRegistry(db)
        self.memory_engine = MemoryEngine(db, event_bus)


    async def execute_task(self, task_id: uuid.UUID) -> TaskResult:
        # Import AgentRuntime
        from app.core.agent_runtime import AgentRuntime
        runtime = AgentRuntime(self.db, self.event_bus)

        # 1. Load Task
        task_query = await self.db.execute(select(Task).filter(Task.id == task_id))
        task = task_query.scalar_one_or_none()
        if not task:
            raise ValueError(f"Task with id {task_id} not found")

        # Skip if already completed
        if task.status == TaskStatus.COMPLETED.value:
            res_query = await self.db.execute(select(TaskResult).filter(TaskResult.task_id == task.id))
            return res_query.scalar_one()

        # 2. Dispatch
        # Dispatch handles creating the AgentRun and emitting jarvis.agent.dispatched
        agent_run = await runtime.dispatch(task.id)

        # Emit task started event
        started_event = TaskStartedEvent(
            task_id=task.id,
            agent_name=agent_run.agent_name
        )
        await self.event_bus.publish("jarvis.task.started", started_event)

        start_timeline = GoalEvent(
            goal_id=task.goal_id,
            event_type="task.started",
            description=f"Task '{task.title}' execution started by {agent_run.agent_name}."
        )
        self.db.add(start_timeline)
        await self.db.flush()

        try:
            # 3. Execute via AgentRuntime
            task_result = await runtime.execute(task.id, agent_run.id)

            # Execution was successful
            # Log episodic memory
            await self.memory_engine.store_episode(
                event_type="task.completed",
                content=f"Task '{task.title}' completed successfully.",
                importance_score=3,
                goal_id=task.goal_id,
                task_id=task.id,
                tags=["task", "success", agent_run.agent_name]
            )

            # Publish execution and completion events
            executed_event = TaskExecutedEvent(
                task_id=task.id,
                agent_name=agent_run.agent_name,
                result=task_result.result_payload
            )
            await self.event_bus.publish("jarvis.task.executed", executed_event)

            # Log completion timeline event
            complete_timeline = GoalEvent(
                goal_id=task.goal_id,
                event_type="task.completed",
                description=f"Task '{task.title}' completed successfully.",
                metadata_json=task_result.result_payload
            )
            self.db.add(complete_timeline)
            await self.db.commit()

            completed_event = TaskCompletedEvent(
                task_id=task.id,
                goal_id=task.goal_id,
                result=task_result.result_payload
            )
            await self.event_bus.publish("jarvis.task.completed", completed_event)

            return task_result

        except ApprovalRequiredException as e:
            # Re-raise so the API can catch it (AgentRuntime already handles status changes)
            raise e

        except Exception as e:
            # AgentRuntime already handles setting task.status to failed and agent_run.status
            # Log failed memory
            await self.memory_engine.store_episode(
                event_type="task.failed",
                content=f"Task '{task.title}' failed: {e}",
                importance_score=7,
                goal_id=task.goal_id,
                task_id=task.id,
                tags=["task", "failure", agent_run.agent_name]
            )

            # Publish failed event
            failed_event = TaskFailedEvent(
                task_id=task.id,
                agent_name=agent_run.agent_name,
                error_message=str(e)
            )
            await self.event_bus.publish("jarvis.task.failed", failed_event)
            raise e

