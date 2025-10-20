from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from typing import AsyncGenerator
import json
import uuid
import time
from infrastructure.database import get_db
from api.models import ChatQuery, ChatResponse
from services.retrieval import RetrievalService
from services.synthesizer import SynthesizerService
from infrastructure.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

@router.post("/chat/query")
async def chat_query(
    query: ChatQuery,
    db = Depends(get_db)
):
    """Stream chat response with citations"""
    try:
        # Initialize services
        retrieval_service = RetrievalService(db)
        synthesizer_service = SynthesizerService()
        
        # Record query start time
        start_time = time.time()
        
        # Create answer record
        answer_id = uuid.uuid4()
        
        async def generate_response() -> AsyncGenerator[str, None]:
            try:
                # Retrieve relevant chunks
                logger.info("Retrieving chunks", query=query.query)
                chunks = await retrieval_service.retrieve(
                    query.query,
                    filters=query.filters,
                    limit=20
                )
                
                if not chunks:
                    yield json.dumps({
                        "token": "I don't have enough information to answer your question. Please try ingesting more sources.",
                        "done": True,
                        "citations": []
                    }) + "\n"
                    return
                
                # Generate streaming response
                logger.info("Generating response", chunks_count=len(chunks))
                async for token_data in synthesizer_service.synthesize(
                    query.query,
                    chunks,
                    answer_id
                ):
                    yield json.dumps(token_data) + "\n"
                
                # Record completion time
                latency_ms = int((time.time() - start_time) * 1000)
                
                # Update answer record
                await db.execute(
                    """
                    INSERT INTO answers (id, query, model, latency_ms, metadata)
                    VALUES ($1, $2, $3, $4, $5)
                    """,
                    answer_id,
                    query.query,
                    "gpt-4o-mini",  # TODO: get from config
                    latency_ms,
                    {"chunks_used": len(chunks)}
                )
                
                logger.info("Query completed", 
                           answer_id=str(answer_id), 
                           latency_ms=latency_ms,
                           chunks_used=len(chunks))
                
            except Exception as e:
                logger.error("Error in chat generation", error=str(e))
                yield json.dumps({
                    "token": f"Error: {str(e)}",
                    "done": True,
                    "citations": []
                }) + "\n"
        
        return StreamingResponse(
            generate_response(),
            media_type="text/plain",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
            }
        )
        
    except Exception as e:
        logger.error("Failed to process chat query", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
