from typing import List, Optional, Dict, Any
from infrastructure.database import get_db
from infrastructure.logging import get_logger
from packages.retrieval.hybrid_retriever import HybridRetriever, RetrievedChunk
from packages.rerank.cross_encoder_reranker import CrossEncoderReranker, RerankerFactory
from packages.embeddings.embedder import EmbedderFactory
from infrastructure.config import settings

logger = get_logger(__name__)

class RetrievalService:
    """Service for retrieving relevant chunks"""
    
    def __init__(self, db_connection):
        self.db = db_connection
        self.embedder = EmbedderFactory.create_from_config(settings)
        self.retriever = HybridRetriever(db_connection, self.embedder)
        self.reranker = RerankerFactory.create_reranker("cross_encoder")
        
        logger.info("Initialized RetrievalService")
    
    async def retrieve(self, 
                      query: str, 
                      filters: Optional[Dict[str, Any]] = None,
                      limit: int = 20) -> List[RetrievedChunk]:
        """Retrieve and rerank chunks for a query"""
        
        try:
            # Retrieve chunks using hybrid search
            chunks = await self.retriever.retrieve(query, filters, limit * 2)
            
            if not chunks:
                return []
            
            # Rerank chunks using cross-encoder
            reranked_chunks = await self.reranker.rerank(query, chunks, limit)
            
            logger.info("Retrieved chunks", 
                       query_length=len(query),
                       chunks_found=len(chunks),
                       chunks_returned=len(reranked_chunks))
            
            return reranked_chunks
            
        except Exception as e:
            logger.error("Retrieval failed", error=str(e))
            return []

class SynthesizerService:
    """Service for synthesizing answers"""
    
    def __init__(self):
        from packages.synthesizer.answer_synthesizer import SynthesizerFactory
        self.synthesizer = SynthesizerFactory.create_synthesizer()
        
        logger.info("Initialized SynthesizerService")
    
    async def synthesize(self, 
                        query: str, 
                        chunks: List[RetrievedChunk],
                        answer_id: str):
        """Synthesize answer from chunks"""
        return self.synthesizer.synthesize(query, chunks, answer_id)
