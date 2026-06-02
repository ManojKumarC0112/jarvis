import uuid
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_create_and_get_goal(client: AsyncClient):
    user_id = str(uuid.uuid4())
    goal_payload = {
        "user_id": user_id,
        "title": "Find summer internship 2026",
        "description": "Looking for junior backend developer positions"
    }

    # 1. Create Goal
    create_response = await client.post("/api/v1/goals", json=goal_payload)
    assert create_response.status_code == 201
    created_data = create_response.json()
    assert created_data["title"] == goal_payload["title"]
    assert created_data["status"] == "created"
    goal_id = created_data["id"]

    # 2. Get Goal
    get_response = await client.get(f"/api/v1/goals/{goal_id}")
    assert get_response.status_code == 200
    fetched_data = get_response.json()
    assert fetched_data["id"] == goal_id
    assert fetched_data["title"] == goal_payload["title"]
