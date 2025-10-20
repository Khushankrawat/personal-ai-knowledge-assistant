from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from typing import List
import uuid
import json
import asyncio
from infrastructure.database import get_db, execute_query, execute_one
from api.models import IngestRequest, IngestResponse, SourceResponse
from tasks.ingest import ingest_local_source_task
from infrastructure.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

@router.post("/ingest/local", response_model=IngestResponse)
async def ingest_local(
    request: IngestRequest,
    background_tasks: BackgroundTasks,
    db = Depends(get_db)
):
    """Ingest local files and folders"""
    try:
        # Create source record
        source_id = uuid.uuid4()
        await execute_query(
            """
            INSERT INTO sources (id, type, uri, title, tags, checksum)
            VALUES ($1, $2, $3, $4, $5, $6)
            """,
            source_id,
            "local",
            request.path,
            f"Local: {request.path}",
            request.tags,
            None  # checksum will be calculated during ingestion
        )
        
        # Create ingest job
        job_id = uuid.uuid4()
        await execute_query(
            """
            INSERT INTO ingest_jobs (id, source_id, status, started_at)
            VALUES ($1, $2, $3, NOW())
            """,
            job_id,
            source_id,
            "pending"
        )
        
        # Start background task
        background_tasks.add_task(
            ingest_local_source_task,
            str(source_id),
            request.path,
            request.recursive,
            request.tags
        )
        
        logger.info("Started ingestion", source_id=str(source_id), path=request.path)
        
        return IngestResponse(
            job_id=job_id,
            source_id=source_id,
            message="Ingestion started"
        )
        
    except Exception as e:
        logger.error("Failed to start ingestion", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/ingest/status/{job_id}")
async def get_ingest_status(job_id: str, db = Depends(get_db)):
    """Get ingestion job status"""
    try:
        job = await execute_one(
            """
            SELECT id, source_id, status, started_at, finished_at, stats, error_message
            FROM ingest_jobs WHERE id = $1
            """,
            uuid.UUID(job_id)
        )
        
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        return {
            "job_id": str(job["id"]),
            "source_id": str(job["source_id"]),
            "status": job["status"],
            "started_at": job["started_at"],
            "finished_at": job["finished_at"],
            "stats": job["stats"],
            "error_message": job["error_message"]
        }
        
    except Exception as e:
        logger.error("Failed to get job status", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
