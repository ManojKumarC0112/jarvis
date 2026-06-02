import os
import pytest
from app.core.event_bus import EventBus
from app.tools.browser_tool import BrowserTool

@pytest.mark.asyncio
async def test_browser_tool_pipeline():
    event_bus = EventBus()
    tool = BrowserTool("test_profile", event_bus)

    # 1. Navigation Test
    evidence = await tool.navigate("https://example.com")
    
    assert evidence["url"] == "https://example.com"
    assert "title" in evidence
    assert "screenshot" in evidence
    assert "content" in evidence

    # Assert screenshot actually exists on disk
    assert os.path.exists(evidence["screenshot"])

    # 2. Search Test
    search_evidence = await tool.search("junior backend internships")
    assert "junior backend internships" in search_evidence["url"]

    # 3. Screenshot Test
    ss_path = await tool.screenshot("manual_screenshot.png")
    assert os.path.exists(ss_path)

    # 4. Download Test
    dl_evidence = await tool.download("https://example.com/sample.pdf")
    assert os.path.exists(dl_evidence["path"])

    # Cleanup files
    if os.path.exists(evidence["screenshot"]):
        os.remove(evidence["screenshot"])
    if os.path.exists(ss_path):
        os.remove(ss_path)
    if os.path.exists(dl_evidence["path"]):
        os.remove(dl_evidence["path"])

    await tool.close()
    await event_bus.close()
