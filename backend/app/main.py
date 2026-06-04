from fastapi import FastAPI
from app.api import goals, tasks, approvals, websockets

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Jarvis OS API",
    description="The core API server for Jarvis OS multi-agent autonomous system.",
    version="1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For local dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(goals.router, prefix="/api/v1")
app.include_router(tasks.router, prefix="/api/v1")
app.include_router(approvals.router, prefix="/api/v1")
app.include_router(websockets.router)

@app.get("/")
def read_root():
    return {"message": "Welcome to Jarvis OS Core API"}
