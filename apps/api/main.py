from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from contextlib import asynccontextmanager
import asyncio
import logging
from typing import List, Optional
import os

from infrastructure.database import get_db, init_db
from infrastructure.celery_app import celery_app
from infrastructure.config import Settings
from infrastructure.logging import setup_logging
from infrastructure.tracing import setup_tracing

from api.routes import ingest, sources, documents, chat
from api.middleware import audit_middleware

# Initialize settings
settings = Settings()

# Setup logging
setup_logging(settings.LOG_LEVEL)

# Setup tracing
if settings.ENABLE_TRACING:
    setup_tracing()

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting AI Knowledge Assistant API")
    await init_db()
    logger.info("Database initialized")
    yield
    # Shutdown
    logger.info("Shutting down AI Knowledge Assistant API")

# Create FastAPI app
app = FastAPI(
    title="AI Knowledge Assistant",
    description="Personal AI knowledge assistant with RAG capabilities",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add audit middleware
app.middleware("http")(audit_middleware)

# Include routers
app.include_router(ingest.router, prefix="/api/v1", tags=["ingest"])
app.include_router(sources.router, prefix="/api/v1", tags=["sources"])
app.include_router(documents.router, prefix="/api/v1", tags=["documents"])
app.include_router(chat.router, prefix="/api/v1", tags=["chat"])

@app.get("/")
async def root():
    return {"message": "AI Knowledge Assistant API", "version": "1.0.0"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "ai-knowledge-assistant"}

@app.get("/version")
async def version():
    return {"version": "1.0.0", "build": "dev"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        reload=settings.RELOAD,
        workers=settings.WORKERS
    )
