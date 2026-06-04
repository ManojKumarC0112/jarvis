from uuid import UUID
from typing import List
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.capability import Capability, AgentDefinition, AgentCapability

class AgentResolution(BaseModel):
    agent_id: UUID
    agent_name: str
    capabilities: List[str]

class CapabilityNotFoundException(Exception):
    def __init__(self, capability_name: str):
        self.capability_name = capability_name
        super().__init__(f"No active agent found supporting capability: {capability_name}")

class CapabilityRegistry:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def resolve(self, capability_name: str) -> AgentResolution:
        # Find active agent with the requested capability
        query = (
            select(AgentDefinition)
            .join(AgentCapability)
            .join(Capability)
            .filter(Capability.name == capability_name)
            .filter(AgentDefinition.is_active == True)
            .limit(1)
        )
        result = await self.db.execute(query)
        agent = result.scalar_one_or_none()
        
        if not agent:
            raise CapabilityNotFoundException(capability_name)

        # Get all capabilities supporting this agent
        caps_query = (
            select(Capability.name)
            .join(AgentCapability)
            .filter(AgentCapability.agent_id == agent.id)
        )
        caps_result = await self.db.execute(caps_query)
        capabilities = list(caps_result.scalars().all())

        return AgentResolution(
            agent_id=agent.id,
            agent_name=agent.name,
            capabilities=capabilities
        )

    async def resolve_many(self, capabilities: list[str]) -> list[AgentResolution]:
        resolutions = []
        seen_agent_ids: set = set()
        for cap in capabilities:
            try:
                res = await self.resolve(cap)
                # Deduplicate by agent_id — Pydantic models compare by value but
                # a set of UUIDs is more explicit and avoids any equality surprises.
                if res.agent_id not in seen_agent_ids:
                    seen_agent_ids.add(res.agent_id)
                    resolutions.append(res)
            except CapabilityNotFoundException:
                continue
        return resolutions
