import uuid
import pytest
from unittest.mock import AsyncMock, patch
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.memory_engine import MemoryEngine
from app.core.event_bus import EventBus
from app.models.memory import EpisodicMemory, SemanticMemory

# Fixed vectors for deterministic cosine similarity in tests.
# Vector A is used for episodic content and its matching query.
# Vector B is used for semantic content and its matching query.
# By using identical vectors for content and query, similarity is guaranteed = 1.0.
VECTOR_A = [1.0] + [0.0] * 767  # Unit vector along dimension 0
VECTOR_B = [0.0, 1.0] + [0.0] * 766  # Unit vector along dimension 1


async def _mock_embedding(text: str):
    """Return VECTOR_A for google-related queries/content, VECTOR_B for everything else."""
    if "google" in text.lower() or "Google" in text:
        return VECTOR_A
    return VECTOR_B


@pytest.mark.asyncio
async def test_hybrid_vector_memory_pipeline(db_session: AsyncSession):
    event_bus = EventBus()
    # Force VectorStore to use in-memory Qdrant client for test
    mem_engine = MemoryEngine(db_session, event_bus, vector_store_url=":memory:")

    # Patch EmbeddingService to return deterministic vectors so cosine similarity
    # is predictable and the test does not rely on pseudo-random vector alignment.
    with patch.object(mem_engine.embedding_service, "generate_embedding", side_effect=_mock_embedding):

        # 1. Store episodic memory — will use VECTOR_A (contains "Google")
        episode = await mem_engine.store_episode(
            event_type="task.completed",
            content="Google backend developer internship matched required criteria.",
            importance_score=8,
            tags=["google", "internship"]
        )
        assert episode.id is not None

        # 2. Store semantic fact memory — will use VECTOR_B (no "google")
        fact = await mem_engine.store_fact(
            category="job_platforms",
            content="Acme platform is the best place to find backend software internships.",
            confidence=0.95,
            tags=["job_search", "platforms"]
        )
        assert fact.id is not None

        # 3. Query "Google developer" → VECTOR_A → should retrieve the episodic entry
        results = await mem_engine.retrieve_semantic("Google developer internship", limit=2)
        assert len(results["episodic"]) >= 1
        assert results["episodic"][0].id == episode.id
        assert "Google backend developer" in results["episodic"][0].content

        # 4. Query "Acme platform" → VECTOR_B → should retrieve the semantic fact
        results_fact = await mem_engine.retrieve_semantic("Acme platform backends", limit=2)
        assert len(results_fact["semantic"]) >= 1
        assert results_fact["semantic"][0].id == fact.id
        assert "Acme platform" in results_fact["semantic"][0].content

    await event_bus.close()
