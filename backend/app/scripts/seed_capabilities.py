import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.future import select
from app.database import DATABASE_URL
from app.models.capability import Capability

INITIAL_CAPABILITIES = [
    {"name": "web_search", "description": "Query information from search engines"},
    {"name": "content_extraction", "description": "Extract text/HTML content from webpage URLs"},
    {"name": "task_planning", "description": "Decompose complex instructions into execution tasks"},
    {"name": "task_execution", "description": "Execute system, browser, or filesystem tasks"},
    {"name": "verification", "description": "Evaluate and verify task outcome correctness"},
    {"name": "memory_storage", "description": "Read and write semantic/episodic memory files"},
    {"name": "job_apply", "description": "Apply to job openings or submit application forms"},
]

async def seed_capabilities():
    engine = create_async_engine(DATABASE_URL)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession)
    
    async with SessionLocal() as session:
        for cap_data in INITIAL_CAPABILITIES:
            query = await session.execute(select(Capability).filter(Capability.name == cap_data["name"]))
            existing = query.scalar_one_or_none()
            if not existing:
                cap = Capability(name=cap_data["name"], description=cap_data["description"])
                session.add(cap)
                print(f"Seeded capability: {cap_data['name']}")
        await session.commit()
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(seed_capabilities())
