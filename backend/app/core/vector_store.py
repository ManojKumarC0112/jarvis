import os
import asyncio
import functools
import logging
from uuid import UUID
from typing import List, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
logger = logging.getLogger("vector_store")

class VectorStore:
    def __init__(self, url: str = QDRANT_URL):
        self.url = url
        if url == ":memory:":
            self.client = QdrantClient(path=":memory:")
            logger.info("Initialized local in-memory Qdrant client")
        else:
            try:
                # Try setting up Qdrant client connection
                self.client = QdrantClient(url=url, timeout=3.0)
                # Test connectivity
                self.client.get_collections()
                logger.info(f"Connected to Qdrant cluster at {url}")
            except Exception as e:
                logger.warning(f"Could not connect to Qdrant server at {url}. Falling back to in-memory mode: {e}")
                self.client = QdrantClient(path=":memory:")

    def _run_sync(self, fn, *args, **kwargs):
        """Run a synchronous Qdrant call in a thread pool executor to avoid blocking the event loop."""
        loop = asyncio.get_event_loop()
        return loop.run_in_executor(None, functools.partial(fn, *args, **kwargs))

    def _create_collection_sync(self, collection_name: str, size: int = 768) -> None:
        if not self.client.collection_exists(collection_name):
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=size, distance=Distance.COSINE),
            )
            logger.info(f"Created collection: {collection_name}")

    async def create_collection_if_not_exists(self, collection_name: str, size: int = 768) -> None:
        await self._run_sync(self._create_collection_sync, collection_name, size)

    async def upsert(self, collection_name: str, memory_id: UUID, vector: List[float], payload: Dict[str, Any]) -> None:
        await self.create_collection_if_not_exists(collection_name)
        point = PointStruct(id=str(memory_id), vector=vector, payload=payload)
        await self._run_sync(self.client.upsert, collection_name=collection_name, points=[point])
        logger.info(f"Upserted point {memory_id} to Qdrant collection {collection_name}")

    async def search(self, collection_name: str, vector: List[float], limit: int = 5) -> List[str]:
        await self.create_collection_if_not_exists(collection_name)
        if hasattr(self.client, "search"):
            results = await self._run_sync(
                self.client.search,
                collection_name=collection_name,
                query_vector=vector,
                limit=limit
            )
            return [str(hit.id) for hit in results]
        else:
            results = await self._run_sync(
                self.client.query_points,
                collection_name=collection_name,
                query=vector,
                limit=limit
            )
            return [str(hit.id) for hit in results.points]

    async def delete(self, collection_name: str, memory_id: UUID) -> None:
        await self.create_collection_if_not_exists(collection_name)
        await self._run_sync(self.client.delete, collection_name=collection_name, points_selector=[str(memory_id)])
        logger.info(f"Deleted point {memory_id} from Qdrant collection {collection_name}")
