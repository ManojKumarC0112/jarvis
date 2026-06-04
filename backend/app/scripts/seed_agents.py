import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.future import select
from app.database import DATABASE_URL
from app.models.capability import Capability, AgentDefinition, AgentCapability

INITIAL_AGENTS = [
    {
        "name": "planner_agent",
        "description": "Specialized agent for decomposing instructions and task planning",
        "capabilities": ["task_planning"]
    },
    {
        "name": "research_agent",
        "description": "Specialized agent for web scraping and information queries",
        "capabilities": ["web_search", "content_extraction"]
    },
    {
        "name": "execution_agent",
        "description": "Specialized agent for running tools and taking actions",
        "capabilities": ["task_execution"]
    },
    {
        "name": "verification_agent",
        "description": "Specialized agent for outcome checks and database/memory logs",
        "capabilities": ["verification", "memory_storage"]
    },
    {
        "name": "internship_agent",
        "description": "Specialized agent for executing and applying to internships",
        "capabilities": ["job_apply"]
    }
]

async def seed_agents():
    engine = create_async_engine(DATABASE_URL)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession)
    
    async with SessionLocal() as session:
        for agent_data in INITIAL_AGENTS:
            # Check if agent exists
            query = await session.execute(select(AgentDefinition).filter(AgentDefinition.name == agent_data["name"]))
            agent = query.scalar_one_or_none()
            if not agent:
                agent = AgentDefinition(name=agent_data["name"], description=agent_data["description"])
                session.add(agent)
                await session.flush()
                print(f"Created agent: {agent_data['name']}")
            
            # Link capabilities
            for cap_name in agent_data["capabilities"]:
                cap_query = await session.execute(select(Capability).filter(Capability.name == cap_name))
                cap = cap_query.scalar_one_or_none()
                if not cap:
                    raise RuntimeError(
                        f"Capability '{cap_name}' not found for agent '{agent_data['name']}'. "
                        f"Run seed_capabilities.py before seed_agents.py."
                    )
                link_query = await session.execute(
                    select(AgentCapability)
                    .filter(AgentCapability.agent_id == agent.id)
                    .filter(AgentCapability.capability_id == cap.id)
                )
                existing_link = link_query.scalar_one_or_none()
                if not existing_link:
                    link = AgentCapability(agent_id=agent.id, capability_id=cap.id)
                    session.add(link)
                    print(f"Mapped capability {cap_name} to agent {agent_data['name']}")
        await session.commit()
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(seed_agents())
