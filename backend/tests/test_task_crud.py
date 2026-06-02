import uuid
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_create_and_get_task(client: AsyncClient):
    user_id = str(uuid.uuid4())
    
    # 1. Create a parent Goal first (since foreign key constraint exists)
    goal_payload = {
        "user_id": user_id,
        "title": "Backend Internship Goal",
        "description": "Parent goal to map tasks to"
    }
    goal_response = await client.post("/api/v1/goals", json=goal_payload)
    assert goal_response.status_code == 201
    goal_id = goal_response.json()["id"]

    # 2. Create Task
    task_payload = {
        "goal_id": goal_id,
        "title": "Scrape internship portal",
        "description": "Scrape LinkedIn and Indeed listings",
        "priority": "high"
    }
    create_response = await client.post("/api/v1/tasks", json=task_payload)
    assert create_response.status_code == 201
    created_data = create_response.json()
    assert created_data["title"] == task_payload["title"]
    assert created_data["priority"] == "high"
    assert created_data["status"] == "queued"
    task_id = created_data["id"]

    # 3. Get Task
    get_response = await client.get(f"/api/v1/tasks/{task_id}")
    assert get_response.status_code == 200
    fetched_data = get_response.json()
    assert fetched_data["id"] == task_id
    assert fetched_data["title"] == task_payload["title"]
