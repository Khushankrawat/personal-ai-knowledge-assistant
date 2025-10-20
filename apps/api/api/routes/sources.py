from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
import uuid
from infrastructure.database import get_db, execute_query, execute_one
from api.models import SourceResponse
from infrastructure.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

@router.get("/sources", response_model=List[SourceResponse])
async def get_sources(
    db = Depends(get_db),
    limit: int = Query(default=100, le=1000),
    offset: int = Query(default=0, ge=0)
):
    """Get all sources"""
    try:
        sources = await execute_query(
            """
            SELECT id, type, uri, title, tags, created_at, updated_at, checksum, metadata
            FROM sources
            ORDER BY created_at DESC
            LIMIT $1 OFFSET $2
            """,
            limit,
            offset
        )
        
        return [
            SourceResponse(
                id=source["id"],
                type=source["type"],
                uri=source["uri"],
                title=source["title"],
                tags=source["tags"] or [],
                created_at=source["created_at"],
                updated_at=source["updated_at"],
                checksum=source["checksum"],
                metadata=source["metadata"] or {}
            )
            for source in sources
        ]
        
    except Exception as e:
        logger.error("Failed to get sources", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sources/{source_id}", response_model=SourceResponse)
async def get_source(source_id: str, db = Depends(get_db)):
    """Get a specific source"""
    try:
        source = await execute_one(
            """
            SELECT id, type, uri, title, tags, created_at, updated_at, checksum, metadata
            FROM sources WHERE id = $1
            """,
            uuid.UUID(source_id)
        )
        
        if not source:
            raise HTTPException(status_code=404, detail="Source not found")
        
        return SourceResponse(
            id=source["id"],
            type=source["type"],
            uri=source["uri"],
            title=source["title"],
            tags=source["tags"] or [],
            created_at=source["created_at"],
            updated_at=source["updated_at"],
            checksum=source["checksum"],
            metadata=source["metadata"] or {}
        )
        
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid source ID")
    except Exception as e:
        logger.error("Failed to get source", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/sources/{source_id}")
async def delete_source(source_id: str, db = Depends(get_db)):
    """Delete a source and all its documents"""
    try:
        # Check if source exists
        source = await execute_one(
            "SELECT id FROM sources WHERE id = $1",
            uuid.UUID(source_id)
        )
        
        if not source:
            raise HTTPException(status_code=404, detail="Source not found")
        
        # Delete source (cascade will handle documents and chunks)
        await execute_query(
            "DELETE FROM sources WHERE id = $1",
            uuid.UUID(source_id)
        )
        
        logger.info("Deleted source", source_id=source_id)
        
        return {"message": "Source deleted successfully"}
        
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid source ID")
    except Exception as e:
        logger.error("Failed to delete source", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
