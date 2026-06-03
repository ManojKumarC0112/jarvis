import os
import asyncio
from uuid import UUID
from celery import Celery
from app.database import SessionLocal
from app.core.event_bus import EventBus
from app.core.agent_runtime import AgentRuntime

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "jarvis_tasks",
    broker=REDIS_URL,
    backend=REDIS_URL
)

# Celery Configuration with custom Queue Routing
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_routes={
        "app.workers.tasks.execute_planner_task": {"queue": "planner"},
        "app.workers.tasks.execute_research_task": {"queue": "research"},
        "app.workers.tasks.execute_execution_task": {"queue": "execution"},
        "app.workers.tasks.execute_verification_task": {"queue": "verification"},
    }
)

# Helper to run async db and event_bus operations inside Celery tasks
def run_async(coro):
    try:
        return asyncio.run(coro)
    except RuntimeError:
        # Fallback for when there is an event loop already running in the current thread (e.g. in tests)
        import threading
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as executor:
            return executor.submit(asyncio.run, coro).result()

async def _run_agent_task(task_id: str, agent_run_id: str):
    async with SessionLocal() as db:
        event_bus = EventBus()
        runtime = AgentRuntime(db, event_bus)
        try:
            result = await runtime.execute(UUID(task_id), UUID(agent_run_id))
            return result.result_payload
        finally:
            await event_bus.close()

@celery_app.task(name="app.workers.tasks.execute_planner_task", bind=True, max_retries=3)
def execute_planner_task(self, task_id: str, agent_run_id: str):
    try:
        return run_async(_run_agent_task(task_id, agent_run_id))
    except Exception as e:
        self.retry(exc=e, countdown=5)

@celery_app.task(name="app.workers.tasks.execute_research_task", bind=True, max_retries=3)
def execute_research_task(self, task_id: str, agent_run_id: str):
    try:
        return run_async(_run_agent_task(task_id, agent_run_id))
    except Exception as e:
        self.retry(exc=e, countdown=5)

@celery_app.task(name="app.workers.tasks.execute_execution_task", bind=True, max_retries=3)
def execute_execution_task(self, task_id: str, agent_run_id: str):
    try:
        return run_async(_run_agent_task(task_id, agent_run_id))
    except Exception as e:
        self.retry(exc=e, countdown=5)

@celery_app.task(name="app.workers.tasks.execute_verification_task", bind=True, max_retries=3)
def execute_verification_task(self, task_id: str, agent_run_id: str):
    try:
        return run_async(_run_agent_task(task_id, agent_run_id))
    except Exception as e:
        self.retry(exc=e, countdown=5)
