from abc import ABC, abstractmethod
from typing import Dict, Any

class BaseAgent(ABC):
    @abstractmethod
    async def execute(self, task_id: str, parameters: Dict[str, Any] = None) -> Dict[str, Any]:
        """Runs target execution logic and returns output payload dictionary."""
        pass
