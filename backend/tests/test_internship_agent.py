import os
import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.core.goal_engine import GoalEngine
from app.core.execution_engine import ExecutionEngine
from app.core.world_state_engine import WorldStateEngine
from app.core.event_bus import EventBus
from app.core.approval_interceptor import ApprovalRequiredException
from app.models.capability import Capability, AgentDefinition, AgentCapability
from app.models.approval import Policy, PolicyRule, Approval
from app.models.task import Task, TaskStatus
from app.models.agent_run import AgentRun
from app.models.application_artifact import ApplicationArtifact
from app.models.goal_event import GoalEvent
from app.models.world_state import WorldState

@pytest.fixture(autouse=True)
async def seed_integration_registry(db_session: AsyncSession):
    # Idempotent seeding for the internship flow
    async def get_or_create_cap(name, desc):
        res = await db_session.execute(select(Capability).filter(Capability.name == name))
        cap = res.scalar_one_or_none()
        if not cap:
            cap = Capability(name=name, description=desc)
            db_session.add(cap)
            await db_session.flush()
        return cap

    async def get_or_create_agent(name, desc):
        res = await db_session.execute(select(AgentDefinition).filter(AgentDefinition.name == name))
        agent = res.scalar_one_or_none()
        if not agent:
            agent = AgentDefinition(name=name, description=desc)
            db_session.add(agent)
            await db_session.flush()
        return agent

    async def link_agent_cap(agent_id, cap_id):
        res = await db_session.execute(
            select(AgentCapability)
            .filter(AgentCapability.agent_id == agent_id)
            .filter(AgentCapability.capability_id == cap_id)
        )
        if not res.scalar_one_or_none():
            link = AgentCapability(agent_id=agent_id, capability_id=cap_id)
            db_session.add(link)
            await db_session.flush()

    # Capabilities
    web_search = await get_or_create_cap("web_search", "Search portal")
    content_ext = await get_or_create_cap("content_extraction", "Extract portals")
    memory_store = await get_or_create_cap("memory_storage", "Log memories")
    job_apply = await get_or_create_cap("job_apply", "Apply capability")

    # Agents
    research_agent = await get_or_create_agent("research_agent", "Research team")
    verification_agent = await get_or_create_agent("verification_agent", "Verifier team")
    internship_agent = await get_or_create_agent("internship_agent", "Internship specialist")

    # Linkages
    await link_agent_cap(research_agent.id, web_search.id)
    await link_agent_cap(research_agent.id, content_ext.id)
    await link_agent_cap(verification_agent.id, memory_store.id)
    await link_agent_cap(internship_agent.id, job_apply.id)

    # Set up safety policy
    res = await db_session.execute(select(Policy).filter(Policy.name == "job_policy"))
    policy = res.scalar_one_or_none()
    if not policy:
        policy = Policy(name="job_policy", description="Job safety policy", is_active=True)
        db_session.add(policy)
        await db_session.flush()

    res = await db_session.execute(select(PolicyRule).filter(PolicyRule.action_name == "job.apply"))
    rule = res.scalar_one_or_none()
    if not rule:
        rule = PolicyRule(policy_id=policy.id, action_name="job.apply", risk_level="HIGH", requires_approval=True)
        db_session.add(rule)
        await db_session.flush()

    await db_session.commit()

@pytest.mark.asyncio
async def test_end_to_end_internship_agent_flow(db_session: AsyncSession):
    event_bus = EventBus()
    goal_engine = GoalEngine(db_session, event_bus)
    execution_engine = ExecutionEngine(db_session, event_bus)
    ws_engine = WorldStateEngine(db_session, event_bus)

    user_id = uuid.uuid4()
    
    # 1. Create Goal
    goal = await goal_engine.create_goal(user_id, "Find backend internships")
    assert goal.id is not None
    await ws_engine.initialize_goal_state(goal.id)

    # 2. Decompose Goal
    tasks = await goal_engine.decompose_goal(goal.id)
    assert len(tasks) == 4
    assert tasks[0].required_capability == "web_search"
    assert tasks[1].required_capability == "content_extraction"
    assert tasks[2].required_capability == "memory_storage"
    assert tasks[3].required_capability == "job_apply"
    await ws_engine.update_goal_state(goal.id)

    # 3. Execute Research Task (Task 1)
    res1 = await execution_engine.execute_task(tasks[0].id)
    assert res1 is not None
    await db_session.refresh(tasks[0])
    assert tasks[0].status == TaskStatus.COMPLETED.value
    await ws_engine.update_goal_state(goal.id)

    # 4. Execute Scrape Task (Task 2)
    res2 = await execution_engine.execute_task(tasks[1].id)
    assert res2 is not None
    await db_session.refresh(tasks[1])
    assert tasks[1].status == TaskStatus.COMPLETED.value
    await ws_engine.update_goal_state(goal.id)

    # 5. Execute Memory Task (Task 3)
    res3 = await execution_engine.execute_task(tasks[2].id)
    assert res3 is not None
    await db_session.refresh(tasks[2])
    assert tasks[2].status == TaskStatus.COMPLETED.value
    await ws_engine.update_goal_state(goal.id)

    # 6. Execute Application Task (Task 4) -> Should intercept and raise ApprovalRequiredException
    with pytest.raises(ApprovalRequiredException) as excinfo:
        await execution_engine.execute_task(tasks[3].id)

    approval_id = excinfo.value.approval_id
    assert excinfo.value.action_name == "job.apply"

    # Verify Agent Run status updated to pending_approval
    run_query = await db_session.execute(
        select(AgentRun).filter(AgentRun.task_id == tasks[3].id).order_by(AgentRun.started_at.desc()).limit(1)
    )
    agent_run = run_query.scalar_one()
    assert agent_run.status == "pending_approval"

    # Verify Task is still in assigned/running/queued (not failed)
    await db_session.refresh(tasks[3])
    assert tasks[3].status == TaskStatus.RUNNING.value
    await ws_engine.update_goal_state(goal.id)

    # 7. Approve the pending request
    app_query = await db_session.execute(select(Approval).filter(Approval.id == approval_id))
    approval = app_query.scalar_one()
    approval.status = "approved"
    await db_session.commit()

    # 8. Re-execute Application Task -> should proceed and finish successfully
    res4 = await execution_engine.execute_task(tasks[3].id)
    assert res4 is not None
    assert res4.result_payload["status"] == "submitted"

    await db_session.refresh(tasks[3])
    assert tasks[3].status == TaskStatus.COMPLETED.value
    await ws_engine.update_goal_state(goal.id)

    # 9. Verify Application Artifact was written
    artifact_query = await db_session.execute(
        select(ApplicationArtifact).filter(ApplicationArtifact.task_id == tasks[3].id)
    )
    artifact = artifact_query.scalar_one_or_none()
    assert artifact is not None
    assert artifact.artifact_type == "screenshot"
    assert "apply_evidence" in artifact.artifact_path

    # 10. Verify Goal Events/Timeline
    events_query = await db_session.execute(
        select(GoalEvent).filter(GoalEvent.goal_id == goal.id).order_by(GoalEvent.timestamp.asc())
    )
    events = list(events_query.scalars().all())
    event_types = [e.event_type for e in events]
    assert "application.approved" in event_types
    assert "application.submitted" in event_types

    # 11. Verify world state is updated on task completions
    ws_query = await db_session.execute(select(WorldState).filter(WorldState.goal_id == goal.id))
    world_state = ws_query.scalar_one_or_none()
    assert world_state is not None
    # 4 out of 4 tasks completed -> 100% progress
    assert world_state.progress_percent == 100.0

    await event_bus.close()

