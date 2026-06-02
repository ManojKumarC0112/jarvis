from fastapi import FastAPI
from app.api import goals, tasks

app = FastAPI(
    title="Jarvis OS API",
    description="The core API server for Jarvis OS multi-agent autonomous system.",
    version="1.0"
)

# Include routers
app.include_router(goals.router, prefix="/api/v1")
app.include_router(tasks.router, prefix="/api/v1")

@app.get("/")
def read_root():
    return {"message": "Welcome to Jarvis OS Core API"}
