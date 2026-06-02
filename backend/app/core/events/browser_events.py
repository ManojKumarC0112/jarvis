from app.core.events.base import BaseEvent

class BrowserStartedEvent(BaseEvent):
    event_type: str = "jarvis.browser.started"
    profile_name: str

class BrowserNavigatedEvent(BaseEvent):
    event_type: str = "jarvis.browser.navigated"
    url: str
    title: str

class BrowserDownloadedEvent(BaseEvent):
    event_type: str = "jarvis.browser.downloaded"
    url: str
    path: str

class BrowserFailedEvent(BaseEvent):
    event_type: str = "jarvis.browser.failed"
    action: str
    error_message: str
