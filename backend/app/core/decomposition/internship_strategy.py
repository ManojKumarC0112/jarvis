from typing import Dict, Any, List
from app.core.decomposition.base import BaseDecompositionStrategy

class InternshipStrategy(BaseDecompositionStrategy):
    def get_strategy_name(self) -> str:
        return "internship_strategy"

    def decompose(self, instruction: str) -> List[Dict[str, Any]]:
        return [
            {
                "title": "Research internship sources",
                "description": "Search web sources for backend internship opportunities.",
                "required_capability": "web_search",
                "priority": "high"
            },
            {
                "title": "Collect internship opportunities",
                "description": "Scrape and extract individual listings from selected portals.",
                "required_capability": "content_extraction",
                "priority": "medium"
            },
            {
                "title": "Store opportunities",
                "description": "Log matched opportunities to the memory database.",
                "required_capability": "memory_storage",
                "priority": "medium"
            },
            {
                "title": "Apply to backend internship",
                "description": "Submit job application for the found opportunity.",
                "required_capability": "job_apply",
                "priority": "medium"
            }
        ]
