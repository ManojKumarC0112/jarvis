import os
import json
import logging
from typing import Callable, Any, Awaitable
from redis.asyncio import Redis
from app.core.events.base import BaseEvent

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

logger = logging.getLogger("event_bus")
logger.setLevel(logging.INFO)

class EventBus:
    _shared_in_memory_subscribers = {}

    def __init__(self, redis_url: str = REDIS_URL):
        self.redis_url = redis_url
        self.client = Redis.from_url(redis_url, decode_responses=True)
        self.pubsub = None

    async def publish(self, channel: str, event: BaseEvent) -> None:
        event_json = event.model_dump_json()
        try:
            await self.client.publish(channel, event_json)
            logger.info(f"Published event {event.event_type} to channel {channel}")
        except Exception as e:
            logger.warning(f"EventBus publish to Redis failed, running in-memory fallback: {e}")
            if channel in self._shared_in_memory_subscribers:
                data = json.loads(event_json)
                for cb in self._shared_in_memory_subscribers[channel]:
                    try:
                        await cb(channel, data)
                    except Exception as cb_err:
                        logger.error(f"In-memory callback execution failed: {cb_err}")

    async def subscribe(self, channel: str, callback: Callable[[str, dict], Awaitable[Any]]) -> None:
        if channel not in self._shared_in_memory_subscribers:
            self._shared_in_memory_subscribers[channel] = []
        if callback not in self._shared_in_memory_subscribers[channel]:
            self._shared_in_memory_subscribers[channel].append(callback)
        
        try:
            if not self.pubsub:
                self.pubsub = self.client.pubsub()
            await self.pubsub.subscribe(channel)
            logger.info(f"Subscribed to channel {channel} on Redis")
        except Exception as e:
            logger.warning(f"Redis subscribe failed, falling back to in-memory subscription for channel {channel}: {e}")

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

