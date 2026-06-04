import uuid
from typing import Any
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.task import Task, TaskStatus
from app.models.agent_run import AgentRun
from app.models.task_result import TaskResult
from app.models.goal_event import GoalEvent
from app.core.event_bus import EventBus
from app.core.capability_registry import CapabilityRegistry
from app.core.agent_factory import AgentFactory
from app.core.events.agent_events import AgentDispatchedEvent, AgentStartedEvent, AgentCompletedEvent, AgentRetryingEvent, AgentFailedEvent
from app.core.approval_interceptor import ApprovalRequiredException


class AgentRuntime:
    def __init__(self, db: AsyncSession, event_bus: EventBus):
        self.db = db
        self.event_bus = event_bus
        self.registry = CapabilityRegistry(db)

    async def dispatch(self, task_id: uuid.UUID) -> AgentRun:
        # Load Task
        task_query = await self.db.execute(select(Task).filter(Task.id == task_id))
        task = task_query.scalar_one_or_none()
        if not task:
            raise ValueError(f"Task with id {task_id} not found")

        # Resolve capability
        cap_name = task.required_capability or "task_execution"
        resolution = await self.registry.resolve(cap_name)

        # Create AgentRun in PENDING state
        agent_run = AgentRun(
            task_id=task.id,
            agent_name=resolution.agent_name,
            status="pending",
            input_payload={"required_capability": cap_name},
            output_payload={},
            retry_count=0,
            trace_id=f"trace-{uuid.uuid4().hex[:12]}",
            correlation_id=f"goal-{task.goal_id.hex[:12]}"
        )
        self.db.add(agent_run)
        await self.db.flush()

        # Emit dispatched event
        disp_event = AgentDispatchedEvent(
            task_id=task.id,
            agent_name=resolution.agent_name
        )
        await self.event_bus.publish("jarvis.agent.dispatched", disp_event)
        await self.db.commit()

        # In real swarm, we trigger Celery task routing here. 
        # For Milestone J stubs, we trigger it asynchronously or mock routing.
        return agent_run

    async def execute(self, task_id: uuid.UUID, agent_run_id: uuid.UUID) -> TaskResult:
        # Load run
        run_query = await self.db.execute(select(AgentRun).filter(AgentRun.id == agent_run_id))
        agent_run = run_query.scalar_one_or_none()
        if not agent_run:
            raise ValueError(f"AgentRun with id {agent_run_id} not found")

        task_query = await self.db.execute(select(Task).filter(Task.id == task_id))
        task = task_query.scalar_one_or_none()
        if not task:
            raise ValueError(f"Task with id {task_id} not found")

        while True:
            # Set status to running; only stamp started_at on the very first run (not retries)
            agent_run.status = "running"
            if agent_run.started_at is None:
                agent_run.started_at = datetime.now(timezone.utc)
            task.status = TaskStatus.RUNNING.value
            await self.db.flush()

            # Emit started event
            start_event = AgentStartedEvent(task_id=task_id, agent_name=agent_run.agent_name)
            await self.event_bus.publish("jarvis.agent.started", start_event)

            # Log to goal timeline
            start_timeline = GoalEvent(
                goal_id=task.goal_id,
                event_type="agent.started",
                description=f"Agent '{agent_run.agent_name}' started executing task '{task.title}'.",
                metadata_json={"retry_count": agent_run.retry_count}
            )
            self.db.add(start_timeline)
            await self.db.flush()

            try:
                # Resolve mock agent and execute
                cap_name = agent_run.input_payload.get("required_capability", "task_execution")
                agent = AgentFactory.get_agent(cap_name, db=self.db, event_bus=self.event_bus)
                result_payload = await agent.execute(str(task_id))

                # Success path: Store Result
                result = TaskResult(
                    task_id=task_id,
                    agent_run_id=agent_run_id,
                    result_payload=result_payload
                )
                self.db.add(result)

                # Update statuses
                agent_run.status = "completed"
                agent_run.output_payload = result_payload
                agent_run.ended_at = datetime.now(timezone.utc)
                task.status = TaskStatus.COMPLETED.value
                await self.db.flush()

                # Emit completed event
                comp_event = AgentCompletedEvent(
                    task_id=task_id,
                    agent_name=agent_run.agent_name,
                    result=result_payload
                )
                await self.event_bus.publish("jarvis.agent.completed", comp_event)

                # Log to goal timeline
                comp_timeline = GoalEvent(
                    goal_id=task.goal_id,
                    event_type="agent.completed",
                    description=f"Agent '{agent_run.agent_name}' completed task '{task.title}' successfully.",
                    metadata_json=result_payload
                )
                self.db.add(comp_timeline)
                await self.db.commit()

                return result

            except ApprovalRequiredException as e:
                # Catch human approval requirement and update run status without rolling back
                agent_run.status = "pending_approval"
                agent_run.output_payload = {"approval_id": str(e.approval_id)}
                await self.db.commit()
                raise e

            except Exception as e:
                # Trigger rollback and retry policy on failure
                await self.db.rollback()

                # Reload run and task to refresh state after rollback
                run_query = await self.db.execute(select(AgentRun).filter(AgentRun.id == agent_run_id))
                agent_run = run_query.scalar_one_or_none()
                if not agent_run:
                    raise ValueError(f"AgentRun with id {agent_run_id} was lost during rollback")

                task_query = await self.db.execute(select(Task).filter(Task.id == task_id))
                task = task_query.scalar_one_or_none()
                if not task:
                    raise ValueError(f"Task with id {task_id} was lost during rollback")

                if agent_run.retry_count < 3:
                    agent_run.retry_count += 1
                    agent_run.status = "retrying"
                    await self.db.flush()

                    # Emit retrying event
                    retry_event = AgentRetryingEvent(
                        task_id=task_id,
                        agent_name=agent_run.agent_name,
                        retry_count=agent_run.retry_count
                    )
                    await self.event_bus.publish("jarvis.agent.retrying", retry_event)

                    # Log retry to goal timeline
                    retry_timeline = GoalEvent(
                        goal_id=task.goal_id,
                        event_type="agent.retrying",
                        description=f"Agent '{agent_run.agent_name}' retrying task '{task.title}' (attempt {agent_run.retry_count}/3).",
                        metadata_json={"retry_count": agent_run.retry_count, "error": str(e)}
                    )
                    self.db.add(retry_timeline)
                    await self.db.commit()
                    continue  # Continue the while loop to retry execution
                else:
                    # Permanent failure path
                    agent_run.status = "failed_permanently"
                    agent_run.ended_at = datetime.now(timezone.utc)
                    agent_run.output_payload = {"error": str(e)}
                    task.status = TaskStatus.FAILED.value
                    await self.db.flush()

                    # Emit failed event
                    failed_event = AgentFailedEvent(
                        agent_instance_id=agent_run_id,
                        task_id=task_id,
                        error_message=str(e)
                    )
                    await self.event_bus.publish("jarvis.agent.failed", failed_event)

                    # Log permanent failure to goal timeline
                    fail_timeline = GoalEvent(
                        goal_id=task.goal_id,
                        event_type="agent.failed_permanently",
                        description=f"Agent '{agent_run.agent_name}' permanently failed on task '{task.title}' after 3 retries.",
                        metadata_json={"error": str(e)}
                    )
                    self.db.add(fail_timeline)
                    await self.db.commit()
                    raise e

