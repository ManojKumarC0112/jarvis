from typing import Any
from app.core.agents.base import BaseAgent
from app.core.agents.research_agent import ResearchAgent
from app.core.agents.memory_agent import MemoryAgent
from app.core.agents.internship_agent import InternshipAgent

class AgentFactory:
    @staticmethod
    def get_agent(capability: str, db: Any = None, event_bus: Any = None) -> BaseAgent:
        if capability in ["web_search", "content_extraction"]:
            return ResearchAgent()
        elif capability in ["memory_storage"]:
            return MemoryAgent()
        elif capability == "job_apply":
            return InternshipAgent(db=db, event_bus=event_bus)
        else:
            raise ValueError(f"Capability '{capability}' has no mock agent mapped in AgentFactory")

