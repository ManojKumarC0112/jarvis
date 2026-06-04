import os
import uuid
import asyncio
import logging
from typing import Dict, Any
from app.core.event_bus import EventBus
from app.core.events.browser_events import BrowserStartedEvent, BrowserNavigatedEvent, BrowserDownloadedEvent, BrowserFailedEvent

logger = logging.getLogger("browser_tool")

try:
    from playwright.async_api import async_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    logger.warning("Playwright not installed or not available in current environment. Using mock browser fallback.")

# Base storage directories
BASE_STORAGE_DIR = os.getenv("JARVIS_STORAGE_DIR", "storage")
SCREENSHOTS_DIR = os.path.join(BASE_STORAGE_DIR, "screenshots")
DOWNLOADS_DIR = os.path.join(BASE_STORAGE_DIR, "downloads")
PROFILES_DIR = os.path.join(BASE_STORAGE_DIR, "browser_profiles")

class BrowserTool:
    def __init__(self, profile_name: str, event_bus: EventBus):
        self.profile_name = profile_name
        self.event_bus = event_bus
        self.profile_dir = os.path.join(PROFILES_DIR, profile_name)
        
        # Ensure base storage folders exist
        os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
        os.makedirs(DOWNLOADS_DIR, exist_ok=True)
        os.makedirs(self.profile_dir, exist_ok=True)
        
        self.playwright = None
        self.browser_context = None
        self.page = None
        # Lock prevents concurrent coroutines from both passing the `if self.page:` check
        # before either assigns it, which would launch two browser instances.
        self._init_lock = asyncio.Lock()

    async def _init_browser(self):
        async with self._init_lock:
            if self.page:
                return

            # Emit started event
            start_event = BrowserStartedEvent(profile_name=self.profile_name)
            await self.event_bus.publish("jarvis.browser.started", start_event)

            if not PLAYWRIGHT_AVAILABLE:
                logger.info("Initializing Mock Browser session context.")
                self.page = "mock_page"
                return

            try:
                self.playwright = await async_playwright().start()
                self.browser_context = await self.playwright.chromium.launch_persistent_context(
                    user_data_dir=self.profile_dir,
                    headless=True,
                    viewport={"width": 1280, "height": 720}
                )
                self.page = await self.browser_context.new_page()
                logger.info(f"Initialized Playwright browser persistent session: {self.profile_name}")
            except Exception as e:
                logger.warning(f"Failed to start Playwright browser. Falling back to mock session: {e}")
                self.page = "mock_page"

    async def navigate(self, url: str) -> Dict[str, Any]:
        await self._init_browser()
        
        if self.page == "mock_page":
            evidence = {
                "url": url,
                "title": f"Mock Title for {url}",
                "screenshot": os.path.join(SCREENSHOTS_DIR, "mock_screenshot.png"),
                "content": f"Mock webpage content for page {url} loaded successfully."
            }
            # Write a dummy screenshot file for testing verification
            with open(evidence["screenshot"], "w") as f:
                f.write("mock_image_bytes")
            
            nav_event = BrowserNavigatedEvent(url=url, title=evidence["title"])
            await self.event_bus.publish("jarvis.browser.navigated", nav_event)
            return evidence

        try:
            await self.page.goto(url, wait_until="networkidle")
            title = await self.page.title()
            
            # Generate trace evidence screenshot
            screenshot_path = os.path.join(SCREENSHOTS_DIR, f"screenshot_{uuid.uuid4().hex[:12]}.png")
            await self.page.screenshot(path=screenshot_path)

            evidence = {
                "url": url,
                "title": title,
                "screenshot": screenshot_path,
                "content": await self.extract_text()
            }
            
            # Emit navigated event
            nav_event = BrowserNavigatedEvent(url=url, title=title)
            await self.event_bus.publish("jarvis.browser.navigated", nav_event)
            return evidence
        except Exception as e:
            fail_event = BrowserFailedEvent(action="navigate", error_message=str(e))
            await self.event_bus.publish("jarvis.browser.failed", fail_event)
            raise e

    async def search(self, query: str) -> Dict[str, Any]:
        # Formulate search URL (DuckDuckGo is robust for parsing)
        search_url = f"https://html.duckduckgo.com/html/?q={query}"
        return await self.navigate(search_url)

    async def extract_text(self) -> str:
        await self._init_browser()
        if self.page == "mock_page":
            return "Mock extracted page body text."
        return await self.page.locator("body").inner_text()

    async def screenshot(self, filename: str) -> str:
        await self._init_browser()
        filepath = os.path.join(SCREENSHOTS_DIR, filename)
        if self.page == "mock_page":
            with open(filepath, "w") as f:
                f.write("mock_image_bytes")
            return filepath
            
        await self.page.screenshot(path=filepath)
        return filepath

    async def download(self, url: str) -> Dict[str, Any]:
        await self._init_browser()
        filepath = os.path.join(DOWNLOADS_DIR, f"download_{uuid.uuid4().hex[:12]}.file")
        
        if self.page == "mock_page":
            with open(filepath, "w") as f:
                f.write("mock_downloaded_data")
                
            dl_event = BrowserDownloadedEvent(url=url, path=filepath)
            await self.event_bus.publish("jarvis.browser.downloaded", dl_event)
            return {"url": url, "path": filepath}

        try:
            # Standard HTTP request download inside current context
            async with self.browser_context.request.get(url) as response:
                with open(filepath, "wb") as f:
                    f.write(await response.body())
                    
            dl_event = BrowserDownloadedEvent(url=url, path=filepath)
            await self.event_bus.publish("jarvis.browser.downloaded", dl_event)
            return {"url": url, "path": filepath}
        except Exception as e:
            fail_event = BrowserFailedEvent(action="download", error_message=str(e))
            await self.event_bus.publish("jarvis.browser.failed", fail_event)
            raise e

    async def close(self):
        if self.browser_context:
            await self.browser_context.close()
        if self.playwright:
            await self.playwright.stop()
