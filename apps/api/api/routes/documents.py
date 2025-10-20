from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
import uuid
from infrastructure.database import get_db, execute_query, execute_one
from api.models import DocumentResponse
from infrastructure.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

@router.get("/documents", response_model=List[DocumentResponse])
async def get_documents(
    db = Depends(get_db),
    source_id: Optional[str] = Query(None, description="Filter by source ID"),
    limit: int = Query(default=100, le=1000),
    offset: int = Query(default=0, ge=0)
):
    """Get documents, optionally filtered by source"""
    try:
        if source_id:
            # Validate source_id
            try:
                source_uuid = uuid.UUID(source_id)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid source ID")
            
            documents = await execute_query(
                """
                SELECT id, source_id, path_or_url, mime, page_count, size_bytes, 
                       imported_at, checksum, metadata
                FROM documents 
                WHERE source_id = $1
                ORDER BY imported_at DESC
                LIMIT $2 OFFSET $3
                """,
                source_uuid,
                limit,
                offset
            )
        else:
            documents = await execute_query(
                """
                SELECT id, source_id, path_or_url, mime, page_count, size_bytes, 
                       imported_at, checksum, metadata
                FROM documents 
                ORDER BY imported_at DESC
                LIMIT $1 OFFSET $2
                """,
                limit,
                offset
            )
        
        return [
            DocumentResponse(
                id=doc["id"],
                source_id=doc["source_id"],
                path_or_url=doc["path_or_url"],
                mime=doc["mime"],
                page_count=doc["page_count"],
                size_bytes=doc["size_bytes"],
                imported_at=doc["imported_at"],
                checksum=doc["checksum"],
                metadata=doc["metadata"] or {}
            )
            for doc in documents
        ]
        
    except Exception as e:
        logger.error("Failed to get documents", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/documents/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: str, db = Depends(get_db)):
    """Get a specific document"""
    try:
        document = await execute_one(
            """
            SELECT id, source_id, path_or_url, mime, page_count, size_bytes, 
                   imported_at, checksum, metadata
            FROM documents WHERE id = $1
            """,
            uuid.UUID(document_id)
        )
        
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        
        return DocumentResponse(
            id=document["id"],
            source_id=document["source_id"],
            path_or_url=document["path_or_url"],
            mime=document["mime"],
            page_count=document["page_count"],
            size_bytes=document["size_bytes"],
            imported_at=document["imported_at"],
            checksum=document["checksum"],
            metadata=document["metadata"] or {}
        )
        
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID")
    except Exception as e:
        logger.error("Failed to get document", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/documents/{document_id}")
async def delete_document(document_id: str, db = Depends(get_db)):
    """Delete a document and all its chunks"""
    try:
        # Check if document exists
        document = await execute_one(
            "SELECT id FROM documents WHERE id = $1",
            uuid.UUID(document_id)
        )
        
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        
        # Delete document (cascade will handle chunks)
        await execute_query(
            "DELETE FROM documents WHERE id = $1",
            uuid.UUID(document_id)
        )
        
        logger.info("Deleted document", document_id=document_id)
        
        return {"message": "Document deleted successfully"}
        
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID")
    except Exception as e:
        logger.error("Failed to delete document", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
