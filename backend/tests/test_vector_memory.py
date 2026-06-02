import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.memory_engine import MemoryEngine
from app.core.event_bus import EventBus
from app.models.memory import EpisodicMemory, SemanticMemory

@pytest.mark.asyncio
async def test_hybrid_vector_memory_pipeline(db_session: AsyncSession):
    event_bus = EventBus()
    # Force VectorStore to use in-memory sqlite/qdrant client for test
    mem_engine = MemoryEngine(db_session, event_bus, vector_store_url=":memory:")

    # 1. Store episodic memory (indices to Postgres + Qdrant)
    episode = await mem_engine.store_episode(
        event_type="task.completed",
        content="Google backend developer internship matched required criteria.",
        importance_score=8,
        tags=["google", "internship"]
    )
    assert episode.id is not None

    # 2. Store semantic fact memory
    fact = await mem_engine.store_fact(
        category="job_platforms",
        content="Acme platform is the best place to find backend software internships.",
        confidence=0.95,
        tags=["job_search", "platforms"]
    )
    assert fact.id is not None

    # 3. Retrieve using semantic vector search querying "Google developer"
    results = await mem_engine.retrieve_semantic("Google developer", limit=2)
    
    # Assert episodic memory returned (mock vector match will score Google developer close to Google content)
    assert len(results["episodic"]) == 1
    assert results["episodic"][0].id == episode.id
    assert "Google backend developer" in results["episodic"][0].content

    # 4. Retrieve query "Acme platform"
    results_fact = await mem_engine.retrieve_semantic("Acme platform", limit=2)
    assert len(results_fact["semantic"]) == 1
    assert results_fact["semantic"][0].id == fact.id
    assert "Acme platform" in results_fact["semantic"][0].content

    await event_bus.close()
