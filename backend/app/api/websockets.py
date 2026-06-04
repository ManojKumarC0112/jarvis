import asyncio
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, BackgroundTasks, Depends
from app.core.event_bus import EventBus

router = APIRouter(tags=["websockets"])

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception:
                pass

manager = ConnectionManager()

# Background task to bridge Redis EventBus to WebSockets
async def event_bus_listener():
    # Only works if Redis is actually running. If not, fallback in-memory is local to the process.
    bus = EventBus()
    
    # We will subscribe to all jarvis events
    channels = [
        "jarvis.goal.created",
        "jarvis.task.started",
        "jarvis.task.executed",
        "jarvis.task.completed",
        "jarvis.task.failed",
        "jarvis.agent.dispatched",
        "jarvis.agent.started",
        "jarvis.agent.completed",
        "jarvis.agent.retrying",
        "jarvis.agent.failed",
    ]
    
    async def ws_callback(channel: str, data: dict):
        payload = json.dumps({"channel": channel, "data": data})
        await manager.broadcast(payload)
        
    for ch in channels:
        await bus.subscribe(ch, ws_callback)
        
    # Start the listening loop
    asyncio.create_task(bus.listen(ws_callback))

@router.on_event("startup")
async def startup_event():
    asyncio.create_task(event_bus_listener())

@router.websocket("/ws/events")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
