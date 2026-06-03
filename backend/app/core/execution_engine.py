import uuid
from datetime import datetime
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


class ExecutionEngine:
    def __init__(self, db: AsyncSession, event_bus: EventBus):
        self.db = db
        self.event_bus = event_bus
        self.registry = CapabilityRegistry(db)

    async def execute_task(self, task_id: uuid.UUID) -> TaskResult:
        # 1. Load Task
        task_query = await self.db.execute(select(Task).filter(Task.id == task_id))
        task = task_query.scalar_one_or_none()
        if not task:
            raise ValueError(f"Task with id {task_id} not found")

        # Skip if already completed
        if task.status == TaskStatus.COMPLETED.value:
            # Return existing result
            res_query = await self.db.execute(select(TaskResult).filter(TaskResult.task_id == task.id))
            return res_query.scalar_one()

        # Update task status
        task.status = TaskStatus.RUNNING.value
        await self.db.flush()

        # Generate trace and correlation IDs
        trace_id = f"trace-{uuid.uuid4().hex[:12]}"
        correlation_id = f"goal-{task.goal_id.hex[:12]}"

        # 2. Resolve Capability & Agent Definition
        cap_name = task.required_capability or "task_execution"
        resolution = await self.registry.resolve(cap_name)

        # 3. Create Agent Run row
        agent_run = AgentRun(
            task_id=task.id,
            agent_name=resolution.agent_name,
            status="running",
            input_payload={"required_capability": cap_name},
            output_payload={},
            retry_count=0,
            trace_id=trace_id,
            correlation_id=correlation_id
        )
        self.db.add(agent_run)
        await self.db.flush()

        # 4. Emit task started event
        started_event = TaskStartedEvent(
            task_id=task.id,
            agent_name=resolution.agent_name
        )
        await self.event_bus.publish("jarvis.task.started", started_event)

        # Log timeline event
        start_timeline = GoalEvent(
            goal_id=task.goal_id,
            event_type="task.started",
            description=f"Task '{task.title}' execution started by {resolution.agent_name}."
        )
        self.db.add(start_timeline)
        await self.db.flush()

        try:
            # 5. Instantiate and Execute Agent
            agent = AgentFactory.get_agent(cap_name, db=self.db, event_bus=self.event_bus)
            result_payload = await agent.execute(str(task.id))

            # 6. Store Result
            task_result = TaskResult(
                task_id=task.id,
                agent_run_id=agent_run.id,
                result_payload=result_payload
            )
            self.db.add(task_result)

            # Update Agent Run status
            agent_run.status = "completed"
            agent_run.output_payload = result_payload
            agent_run.ended_at = datetime.utcnow()

            # Update Task status
            task.status = TaskStatus.COMPLETED.value

            # Log episodic memory
            from app.core.memory_engine import MemoryEngine
            mem_engine = MemoryEngine(self.db, self.event_bus)
            await mem_engine.store_episode(
                event_type="task.completed",
                content=f"Task '{task.title}' completed successfully.",
                importance_score=3,
                goal_id=task.goal_id,
                task_id=task.id,
                tags=["task", "success", cap_name]
            )

            # Log completion timeline event
            complete_timeline = GoalEvent(
                goal_id=task.goal_id,
                event_type="task.completed",
                description=f"Task '{task.title}' completed successfully.",
                metadata_json=result_payload
            )
            self.db.add(complete_timeline)
            await self.db.flush()

            # Commit transactions
            await self.db.commit()

            # 7. Publish execution and completion events
            executed_event = TaskExecutedEvent(
                task_id=task.id,
                agent_name=resolution.agent_name,
                result=result_payload
            )
            await self.event_bus.publish("jarvis.task.executed", executed_event)

            current_time = datetime.utcnow()
            completed_event = TaskCompletedEvent(
                task_id=task.id,
                goal_id=task.goal_id,
                result=result_payload,
                timestamp=current_time
            )
            await self.event_bus.publish("jarvis.task.completed", completed_event)

            return task_result

        except ApprovalRequiredException as e:
            # Handle human approval pause gracefully without marking task as failed
            agent_run.status = "pending_approval"
            agent_run.output_payload = {"approval_id": str(e.approval_id)}
            # Keep task status as RUNNING or update it, we can keep it as is
            await self.db.commit()
            raise e

        except Exception as e:
            # Record failure
            agent_run.status = "failed"
            agent_run.output_payload = {"error": str(e)}
            agent_run.ended_at = datetime.utcnow()
            task.status = TaskStatus.FAILED.value

            # Log failed memory
            from app.core.memory_engine import MemoryEngine
            mem_engine = MemoryEngine(self.db, self.event_bus)
            await mem_engine.store_episode(
                event_type="task.failed",
                content=f"Task '{task.title}' failed: {e}",
                importance_score=7,
                goal_id=task.goal_id,
                task_id=task.id,
                tags=["task", "failure", cap_name]
            )

            fail_timeline = GoalEvent(
                goal_id=task.goal_id,
                event_type="task.failed",
                description=f"Task '{task.title}' failed: {e}"
            )
            self.db.add(fail_timeline)
            await self.db.commit()

            # Publish failed event
            failed_event = TaskFailedEvent(
                task_id=task.id,
                agent_name=resolution.agent_name,
                error_message=str(e)
            )
            await self.event_bus.publish("jarvis.task.failed", failed_event)
            raise e

