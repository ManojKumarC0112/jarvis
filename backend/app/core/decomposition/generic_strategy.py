from typing import Dict, Any, List
from app.core.decomposition.base import BaseDecompositionStrategy

class GenericStrategy(BaseDecompositionStrategy):
    def get_strategy_name(self) -> str:
        return "generic_strategy"

    def decompose(self, instruction: str) -> List[Dict[str, Any]]:
        return [
            {
                "title": f"Execute instruction: {instruction}",
                "description": "Fulfill user request generically.",
                "required_capability": "task_execution",
                "priority": "medium"
            }
        ]
