import os
import asyncio
import uuid
from pathlib import Path
from typing import List, Dict, Any
from celery import Celery
from infrastructure.celery_app import celery_app
from infrastructure.database import get_connection
from infrastructure.logging import get_logger
from infrastructure.config import settings
from packages.chunking.semantic_chunker import SemanticChunker
from packages.embeddings.embedder import EmbedderFactory
from packages.connectors.local_connector import LocalFileConnector

logger = get_logger(__name__)

@celery_app.task(bind=True)
def ingest_local_source_task(self, source_id: str, path: str, recursive: bool = True, tags: List[str] = None):
    """Celery task to ingest local files"""
    
    async def _ingest():
        try:
            # Update job status to running
            await update_job_status(source_id, "running")
            
            # Initialize components
            connector = LocalFileConnector()
            chunker = SemanticChunker()
            embedder = EmbedderFactory.create_from_config(settings)
            
            # Get source info
            source_info = await get_source_info(source_id)
            if not source_info:
                raise Exception(f"Source {source_id} not found")
            
            # Discover files
            files = await connector.discover_files(path, recursive)
            logger.info("Discovered files", count=len(files), path=path)
            
            total_documents = 0
            total_chunks = 0
            
            # Process each file
            for file_path in files:
                try:
                    # Extract content
                    content, metadata = await connector.extract_content(file_path)
                    
                    if not content:
                        continue
                    
                    # Create document record
                    document_id = await create_document(source_id, file_path, metadata)
                    
                    # Chunk content
                    chunks = chunker.chunk_document(content, {
                        "documentId": str(document_id),
                        "sourceId": source_id,
                        "fileName": os.path.basename(file_path),
                        "mimeType": metadata.get("mime_type"),
                        **metadata
                    })
                    
                    # Generate embeddings and store chunks
                    await store_chunks(document_id, chunks, embedder)
                    
                    total_documents += 1
                    total_chunks += len(chunks)
                    
                    logger.info("Processed file", 
                               file=file_path, 
                               chunks=len(chunks),
                               document_id=str(document_id))
                    
                except Exception as e:
                    logger.error("Failed to process file", file=file_path, error=str(e))
                    continue
            
            # Update job status to completed
            await update_job_status(source_id, "completed", {
                "total_files": len(files),
                "total_documents": total_documents,
                "total_chunks": total_chunks
            })
            
            logger.info("Ingestion completed", 
                       source_id=source_id,
                       documents=total_documents,
                       chunks=total_chunks)
            
        except Exception as e:
            logger.error("Ingestion failed", source_id=source_id, error=str(e))
            await update_job_status(source_id, "failed", error_message=str(e))
            raise
    
    # Run async function
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(_ingest())
    finally:
        loop.close()

async def update_job_status(source_id: str, status: str, stats: Dict[str, Any] = None, error_message: str = None):
    """Update ingestion job status"""
    async with get_connection() as conn:
        await conn.execute(
            """
            UPDATE ingest_jobs 
            SET status = $1, finished_at = NOW(), stats = $2, error_message = $3
            WHERE source_id = $4 AND status = 'running'
            """,
            status,
            stats or {},
            error_message,
            uuid.UUID(source_id)
        )

async def get_source_info(source_id: str) -> Dict[str, Any]:
    """Get source information"""
    async with get_connection() as conn:
        row = await conn.fetchrow(
            "SELECT id, type, uri, title, tags FROM sources WHERE id = $1",
            uuid.UUID(source_id)
        )
        return dict(row) if row else None

async def create_document(source_id: str, file_path: str, metadata: Dict[str, Any]) -> uuid.UUID:
    """Create document record"""
    document_id = uuid.uuid4()
    
    async with get_connection() as conn:
        await conn.execute(
            """
            INSERT INTO documents (id, source_id, path_or_url, mime, size_bytes, metadata)
            VALUES ($1, $2, $3, $4, $5, $6)
            """,
            document_id,
            uuid.UUID(source_id),
            file_path,
            metadata.get("mime_type"),
            metadata.get("size_bytes"),
            metadata
        )
    
    return document_id

async def store_chunks(document_id: uuid.UUID, chunks: List, embedder):
    """Store chunks with embeddings"""
    if not chunks:
        return
    
    # Generate embeddings for all chunks
    texts = [chunk.text for chunk in chunks]
    embeddings = await embedder.embed_texts(texts)
    
    # Store chunks in database
    async with get_connection() as conn:
        for i, chunk in enumerate(chunks):
            await conn.execute(
                """
                INSERT INTO chunks (id, document_id, ordinal, text, tokens, span, checksum, embedding)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """,
                uuid.uuid4(),
                document_id,
                i,
                chunk.text,
                chunk.tokens,
                chunk.span,
                chunk.checksum,
                embeddings[i].tolist()
            )
