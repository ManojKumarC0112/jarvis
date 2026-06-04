import uuid
from typing import List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.memory import EpisodicMemory, SemanticMemory, Tag, MemoryTag
from app.core.event_bus import EventBus
from app.core.events.memory_events import MemoryCreatedEvent, MemoryRetrievedEvent
from app.core.embedding_service import EmbeddingService
from app.core.vector_store import VectorStore

class MemoryEngine:
    def __init__(self, db: AsyncSession, event_bus: EventBus, vector_store_url: str = None):
        self.db = db
        self.event_bus = event_bus
        self.embedding_service = EmbeddingService()
        
        if vector_store_url:
            self.vector_store = VectorStore(url=vector_store_url)
        else:
            self.vector_store = VectorStore()

    async def store_episode(
        self,
        event_type: str,
        content: str,
        importance_score: int = 3,
        goal_id: uuid.UUID = None,
        task_id: uuid.UUID = None,
        tags: List[str] = None
    ) -> EpisodicMemory:
        # 1. Save to PostgreSQL (Source of Truth)
        episode = EpisodicMemory(
            goal_id=goal_id,
            task_id=task_id,
            event_type=event_type,
            content=content,
            importance_score=importance_score
        )
        self.db.add(episode)
        await self.db.flush()

        # Handle tags
        if tags:
            for tag_name in tags:
                await self.tag_memory(tag_name, episodic_id=episode.id)

        # NOTE: Do NOT commit here. MemoryEngine is a domain service.
        # The caller (ExecutionEngine, InternshipAgent, etc.) owns the transaction boundary.

        # 2. Generate Embedding & Index in Qdrant (Search Index)
        try:
            vector = await self.embedding_service.generate_embedding(content)
            payload = {
                "event_type": event_type,
                "importance_score": importance_score,
                "tags": tags or []
            }
            await self.vector_store.upsert("episodic_memories", episode.id, vector, payload)
        except Exception as e:
            # Non-blocking indexing warning
            print(f"Warning: Failed to index episodic memory {episode.id} in Qdrant: {e}")

        # Emit event
        event = MemoryCreatedEvent(
            memory_id=episode.id,
            memory_type="episodic"
        )
        await self.event_bus.publish("jarvis.memory.created", event)

        return episode

    async def store_fact(
        self,
        category: str,
        content: str,
        confidence: float = 1.0,
        tags: List[str] = None
    ) -> SemanticMemory:
        # 1. Save to PostgreSQL (Source of Truth)
        fact = SemanticMemory(
            category=category,
            content=content,
            confidence=confidence
        )
        self.db.add(fact)
        await self.db.flush()

        # Handle tags
        if tags:
            for tag_name in tags:
                await self.tag_memory(tag_name, semantic_id=fact.id)

        # NOTE: Do NOT commit here. MemoryEngine is a domain service.
        # The caller (ExecutionEngine, InternshipAgent, etc.) owns the transaction boundary.

        # 2. Generate Embedding & Index in Qdrant (Search Index)
        try:
            vector = await self.embedding_service.generate_embedding(content)
            payload = {
                "category": category,
                "confidence": confidence,
                "tags": tags or []
            }
            await self.vector_store.upsert("semantic_memories", fact.id, vector, payload)
        except Exception as e:
            print(f"Warning: Failed to index semantic memory {fact.id} in Qdrant: {e}")

        # Emit event
        event = MemoryCreatedEvent(
            memory_id=fact.id,
            memory_type="semantic"
        )
        await self.event_bus.publish("jarvis.memory.created", event)

        return fact

    async def tag_memory(self, tag_name: str, episodic_id: uuid.UUID = None, semantic_id: uuid.UUID = None) -> MemoryTag:
        tag_query = await self.db.execute(select(Tag).filter(Tag.name == tag_name))
        tag = tag_query.scalar_one_or_none()
        
        if not tag:
            tag = Tag(name=tag_name)
            self.db.add(tag)
            await self.db.flush()

        memory_tag = MemoryTag(
            tag_id=tag.id,
            episodic_memory_id=episodic_id,
            semantic_memory_id=semantic_id
        )
        self.db.add(memory_tag)
        await self.db.flush()
        return memory_tag

    async def retrieve(self, tag_name: str) -> Dict[str, List[Any]]:
        tag_query = await self.db.execute(select(Tag).filter(Tag.name == tag_name))
        tag = tag_query.scalar_one_or_none()
        
        if not tag:
            ret_event = MemoryRetrievedEvent(query_tag=tag_name, count=0)
            await self.event_bus.publish("jarvis.memory.retrieved", ret_event)
            return {"episodic": [], "semantic": []}

        episodic_query = (
            select(EpisodicMemory)
            .join(MemoryTag, MemoryTag.episodic_memory_id == EpisodicMemory.id)
            .filter(MemoryTag.tag_id == tag.id)
        )
        eps_result = await self.db.execute(episodic_query)
        episodic_memories = list(eps_result.scalars().all())

        semantic_query = (
            select(SemanticMemory)
            .join(MemoryTag, MemoryTag.semantic_memory_id == SemanticMemory.id)
            .filter(MemoryTag.tag_id == tag.id)
        )
        sem_result = await self.db.execute(semantic_query)
        semantic_memories = list(sem_result.scalars().all())

        total_count = len(episodic_memories) + len(semantic_memories)

        ret_event = MemoryRetrievedEvent(query_tag=tag_name, count=total_count)
        await self.event_bus.publish("jarvis.memory.retrieved", ret_event)

        return {
            "episodic": episodic_memories,
            "semantic": semantic_memories
        }

    async def retrieve_semantic(self, query: str, limit: int = 5) -> Dict[str, List[Any]]:
        # 1. Generate query embedding
        query_vector = await self.embedding_service.generate_embedding(query)

        # 2. Search Qdrant collections for matches
        episodic_ids = await self.vector_store.search("episodic_memories", query_vector, limit=limit)
        semantic_ids = await self.vector_store.search("semantic_memories", query_vector, limit=limit)

        # Convert hits to UUIDs
        eps_uuids = [uuid.UUID(eid) for eid in episodic_ids]
        sem_uuids = [uuid.UUID(sid) for sid in semantic_ids]

        # 3. Retrieve full DB objects from PostgreSQL (Source of Truth)
        episodic_memories = []
        if eps_uuids:
            eps_query = select(EpisodicMemory).filter(EpisodicMemory.id.in_(eps_uuids))
            eps_result = await self.db.execute(eps_query)
            episodic_memories = list(eps_result.scalars().all())

        semantic_memories = []
        if sem_uuids:
            sem_query = select(SemanticMemory).filter(SemanticMemory.id.in_(sem_uuids))
            sem_result = await self.db.execute(sem_query)
            semantic_memories = list(sem_result.scalars().all())

        total_count = len(episodic_memories) + len(semantic_memories)

        # Emit event
        ret_event = MemoryRetrievedEvent(query_tag=f"semantic:{query[:20]}", count=total_count)
        await self.event_bus.publish("jarvis.memory.retrieved", ret_event)

        return {
            "episodic": episodic_memories,
            "semantic": semantic_memories
        }
