import uuid
import asyncio
import pytest
from unittest.mock import AsyncMock, patch
from app.core.event_bus import EventBus
from app.core.events.goal_events import GoalCreatedEvent


@pytest.mark.asyncio
async def test_event_bus_in_memory_fallback():
    """
    Tests in-memory pub/sub fallback path directly — no Redis required.

    The original test started a listener task, then published, then did asyncio.sleep(0.2)
    to "hope" the callback fired. This is a race condition: if the publish triggers the
    in-memory fallback (Redis down), the callback runs synchronously inside publish() and
    there is no need for the listener. If Redis is up, the listener callback fires via the
    pubsub loop — but only if the loop iteration happens within 200ms, which is not guaranteed.

    Fix: Test the in-memory fallback path directly by patching Redis to raise, which ensures
    the in-memory dispatch path is always exercised deterministically.
    """
    event_bus = EventBus()
    received_events = []

    async def mock_callback(channel: str, data: dict):
        received_events.append((channel, data))

    # Subscribe (registers in-memory callback)
    await event_bus.subscribe("jarvis.goal.created", mock_callback)

    # Patch Redis publish to always raise so the in-memory fallback path is taken
    async def raise_connection_error(*args, **kwargs):
        raise ConnectionError("Redis not available (test-controlled)")

    event_bus.client.publish = raise_connection_error

    # Publish — will fall through to in-memory callback synchronously
    event = GoalCreatedEvent(
        goal_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        instruction="Find summer internships 2026"
    )
    await event_bus.publish("jarvis.goal.created", event)

    # In-memory callbacks are awaited synchronously inside publish() —
    # no sleep needed, no race condition.
    assert len(received_events) == 1
    channel, data = received_events[0]
    assert channel == "jarvis.goal.created"
    assert data["instruction"] == "Find summer internships 2026"
    assert data["event_type"] == "jarvis.goal.created"

    await event_bus.close()


@pytest.mark.asyncio
async def test_event_bus_no_subscriber_does_not_crash():
    """Publishing to a channel with no subscriber must not raise."""
    event_bus = EventBus()

    async def raise_connection_error(*args, **kwargs):
        raise ConnectionError("Redis not available (test-controlled)")

    event_bus.client.publish = raise_connection_error

    event = GoalCreatedEvent(
        goal_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        instruction="Orphan publish"
    )
    # Must not raise
    await event_bus.publish("jarvis.goal.created", event)
    await event_bus.close()
