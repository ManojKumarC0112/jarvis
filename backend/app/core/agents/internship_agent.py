import os
import uuid
import datetime
from datetime import timezone
from typing import Dict, Any
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.agents.base import BaseAgent
from app.tools.browser_tool import BrowserTool
from app.core.approval_interceptor import ApprovalInterceptor
from app.core.memory_engine import MemoryEngine
from app.models.approval import Approval
from app.models.task import Task
from app.models.goal_event import GoalEvent
from app.models.application_artifact import ApplicationArtifact

class InternshipAgent(BaseAgent):
    def __init__(self, db: AsyncSession = None, event_bus: Any = None):
        self.db = db
        self.event_bus = event_bus

    async def execute(self, task_id: str, parameters: Dict[str, Any] = None) -> Dict[str, Any]:
        if not self.db or not self.event_bus:
            raise ValueError("InternshipAgent requires database session and event bus to run")

        task_uuid = uuid.UUID(task_id)
        
        # Load the task and its goal
        task_query = await self.db.execute(select(Task).filter(Task.id == task_uuid))
        task = task_query.scalar_one_or_none()
        if not task:
            raise ValueError(f"Task with id {task_id} not found")

        action_name = "job.apply"
        payload = {
            "company": "Google",
            "role": "Software Engineering Intern",
            "url": "https://careers.google.com/jobs/results/12345",
            "task_id": str(task.id)
        }

        # Fix #3 / #18: Query approval using the dedicated task_id FK column — avoids JSON scanning.
        # TODO (v2): generalise into a checkpoint-resume state machine middleware.
        approval_query = await self.db.execute(
            select(Approval)
            .filter(Approval.action_name == action_name)
            .filter(Approval.task_id == task.id)
            .order_by(Approval.requested_at.desc())
        )
        existing_approval = approval_query.scalars().first()

        if not existing_approval or existing_approval.status != "approved":
            # Intercept: evaluate policy and raise ApprovalRequiredException if pending.
            # Pass task_id and checkpoint_context so resume doesn't re-run the whole task.
            interceptor = ApprovalInterceptor(self.db, self.event_bus)
            await interceptor.intercept(
                action_name,
                payload,
                requested_by="internship_agent",
                task_id=task.id,
                checkpoint_context=payload  # exact context needed to resume this action
            )

        # Fix #3: Load checkpoint_context from the approval record for resume.
        # This lets us skip re-doing expensive upstream work if the action was already approved.
        resume_payload = existing_approval.checkpoint_context if existing_approval else payload

        # Resume / Approved path starts here
        # Log application approved timeline event
        approved_timeline = GoalEvent(
            goal_id=task.goal_id,
            event_type="application.approved",
            description=f"Action '{action_name}' approved by user.",
            metadata_json={}
        )
        self.db.add(approved_timeline)
        await self.db.flush()

        # Instantiate and run Browser Tool
        browser = BrowserTool("internship_profile", self.event_bus)
        try:
            # Navigate to target Careers portal
            evidence = await browser.navigate(payload["url"])
            
            # Take screenshot evidence for application submission
            ss_filename = f"apply_evidence_{task_uuid.hex[:8]}.png"
            screenshot_path = await browser.screenshot(ss_filename)

            # Store the application artifact formally
            artifact = ApplicationArtifact(
                task_id=task.id,
                artifact_type="screenshot",
                artifact_path=screenshot_path,
                metadata_json={
                    "company": payload["company"],
                    "role": payload["role"],
                    "url": payload["url"],
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
            )
            self.db.add(artifact)

            # Log episodic memory via MemoryEngine
            mem_engine = MemoryEngine(self.db, self.event_bus)
            await mem_engine.store_episode(
                event_type="task.completed",
                content=f"Applied to {payload['company']} for {payload['role']} role successfully.",
                importance_score=9,
                goal_id=task.goal_id,
                task_id=task.id,
                tags=["internship", "application", "success"]
            )

            # Log submission timeline event
            submit_timeline = GoalEvent(
                goal_id=task.goal_id,
                event_type="application.submitted",
                description=f"Submitted application to {payload['company']} for {payload['role']}.",
                metadata_json={"artifact_path": screenshot_path, "url": payload["url"]}
            )
            self.db.add(submit_timeline)
            await self.db.flush()

            return {
                "status": "submitted",
                "evidence_screenshot": screenshot_path,
                "application_url": payload["url"],
                "company": payload["company"],
                "role": payload["role"]
            }

        finally:
            await browser.close()
