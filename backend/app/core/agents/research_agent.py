from typing import Dict, Any
from app.core.agents.base import BaseAgent
from app.tools.browser_tool import BrowserTool
from app.core.event_bus import EventBus

class ResearchAgent(BaseAgent):
    async def execute(self, task_id: str, parameters: Dict[str, Any] = None) -> Dict[str, Any]:
        # Connect agent task execution directly to the BrowserTool abstraction
        event_bus = EventBus()
        browser = BrowserTool("research_agent_profile", event_bus)
        try:
            evidence = await browser.navigate("https://example.com")
            return {
                "results": [
                    f"Extracted Page Title: {evidence['title']}",
                    f"Extracted Page URL: {evidence['url']}",
                    f"Screenshot Path: {evidence['screenshot']}"
                ]
            }
        finally:
            await browser.close()
            await event_bus.close()
