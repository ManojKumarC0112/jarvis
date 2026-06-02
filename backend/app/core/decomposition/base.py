from abc import ABC, abstractmethod
from typing import Dict, Any, List

class BaseDecompositionStrategy(ABC):
    @abstractmethod
    def get_strategy_name(self) -> str:
        pass

    @abstractmethod
    def decompose(self, instruction: str) -> List[Dict[str, Any]]:
        """Decompose instruction into a list of dicts.
        Each dict must contain:
        - "title": str
        - "description": str (optional)
        - "required_capability": str (optional)
        - "priority": str (optional)
        """
        pass
