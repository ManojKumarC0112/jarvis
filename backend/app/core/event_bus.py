import os
import json
import asyncio
import logging
from collections import deque
from typing import Callable, Any, Awaitable
from redis.asyncio import Redis
from app.core.events.base import BaseEvent

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

logger = logging.getLogger("event_bus")
logger.setLevel(logging.INFO)

class EventBus:
    def __init__(self, redis_url: str = REDIS_URL):
        self.redis_url = redis_url
        self.client = Redis.from_url(redis_url, decode_responses=True)
        self.pubsub = None

        # Instance-level subscriber registry — NOT class-level.
        # Class-level dicts are shared across ALL EventBus instances, causing
        # callbacks from one test to fire in another when Redis is unavailable.
        self._in_memory_subscribers: dict = {}

        # Lightweight transactional outbox (Fix #15).
        # When Redis is unavailable, failed publish attempts are queued here.
        # On the next successful publish call, queued events are drained first.
        # This prevents silent event loss under transient Redis failures.
        # In production this should be a persistent DB table (v2 concern).
        self._outbox: deque = deque()

    async def publish(self, channel: str, event: BaseEvent) -> None:
        event_json = event.model_dump_json()

        # Drain the outbox first — retry any previously failed publishes (Fix #15)
        await self._drain_outbox()

        try:
            await self.client.publish(channel, event_json)
            logger.info(f"Published event {event.event_type} to channel {channel}")
        except Exception as e:
            logger.warning(
                f"EventBus publish to Redis failed — queuing in outbox and falling back to in-memory: {e}"
            )
            # Queue for later retry when Redis recovers (Fix #15)
            self._outbox.append((channel, event_json))

            # Dispatch in-memory callbacks immediately for subscribers registered in this process
            if channel in self._in_memory_subscribers:
                data = json.loads(event_json)
                for cb in self._in_memory_subscribers[channel]:
                    try:
                        await cb(channel, data)
                    except Exception as cb_err:
                        logger.error(f"In-memory callback execution failed: {cb_err}")

    async def _drain_outbox(self) -> None:
        """
        Attempt to re-publish all events that previously failed to reach Redis.
        Silently stops draining if Redis is still unavailable — events remain queued.
        """
        if not self._outbox:
            return
        retry_queue = deque()
        while self._outbox:
            channel, event_json = self._outbox.popleft()
            try:
                await self.client.publish(channel, event_json)
                logger.info(f"Outbox drained: re-published event to channel {channel}")
            except Exception:
                # Redis still down — re-queue and stop trying
                retry_queue.append((channel, event_json))
                # Put remaining items back and abort drain
                while self._outbox:
                    retry_queue.append(self._outbox.popleft())
                break
        self._outbox = retry_queue

    async def subscribe(self, channel: str, callback: Callable[[str, dict], Awaitable[Any]]) -> None:
        if channel not in self._in_memory_subscribers:
            self._in_memory_subscribers[channel] = []
        if callback not in self._in_memory_subscribers[channel]:
            self._in_memory_subscribers[channel].append(callback)

        try:
            if not self.pubsub:
                self.pubsub = self.client.pubsub()
            await self.pubsub.subscribe(channel)
            logger.info(f"Subscribed to channel {channel} on Redis")
        except Exception as e:
            logger.warning(
                f"Redis subscribe failed, falling back to in-memory subscription for channel {channel}: {e}"
            )

    async def listen(self, callback: Callable[[str, dict], Awaitable[Any]]) -> None:
        """Listen to incoming pubsub events and execute the callback."""
        try:
            if not self.pubsub:
                return
            async for message in self.pubsub.listen():
                if message and message["type"] == "message":
                    channel = message["channel"]
                    data = json.loads(message["data"])
                    await callback(channel, data)
        except Exception as e:
            logger.error(f"Error in EventBus listen loop: {e}")

    async def close(self) -> None:
        try:
            if self.pubsub:
                await self.pubsub.unsubscribe()
        except Exception:
            pass
        try:
            await self.client.close()
        except Exception:
            pass
