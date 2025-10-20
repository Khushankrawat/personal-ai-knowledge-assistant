import asyncio
from typing import List, Tuple
from sentence_transformers import CrossEncoder
from infrastructure.config import settings
from infrastructure.logging import get_logger
from packages.retrieval.hybrid_retriever import RetrievedChunk

logger = get_logger(__name__)

class CrossEncoderReranker:
    """Cross-encoder reranker for passage scoring"""
    
    def __init__(self, model_name: str = None):
        self.model_name = model_name or settings.RERANKER_MODEL
        self.model = None
        self._load_model()
        
        logger.info("Initialized CrossEncoderReranker", model=self.model_name)
    
    def _load_model(self):
        """Load the cross-encoder model"""
        try:
            self.model = CrossEncoder(self.model_name)
            logger.info("Cross-encoder model loaded", model=self.model_name)
        except Exception as e:
            logger.error("Failed to load cross-encoder model", error=str(e))
            raise
    
    async def rerank(self, query: str, chunks: List[RetrievedChunk], top_k: int = 10) -> List[RetrievedChunk]:
        """Rerank chunks using cross-encoder"""
        if not chunks:
            return []
        
        if len(chunks) <= top_k:
            return chunks
        
        try:
            # Prepare query-passage pairs
            pairs = [(query, chunk.text) for chunk in chunks]
            
            # Run inference in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            scores = await loop.run_in_executor(
                None,
                self.model.predict,
                pairs
            )
            
            # Combine chunks with scores
            scored_chunks = list(zip(chunks, scores))
            
            # Sort by cross-encoder score
            scored_chunks.sort(key=lambda x: x[1], reverse=True)
            
            # Update metadata with rerank scores
            reranked_chunks = []
            for i, (chunk, score) in enumerate(scored_chunks[:top_k]):
                chunk.metadata["rerank_score"] = float(score)
                chunk.metadata["rerank_rank"] = i + 1
                reranked_chunks.append(chunk)
            
            logger.info("Reranked chunks", 
                       original_count=len(chunks),
                       reranked_count=len(reranked_chunks),
                       top_score=scored_chunks[0][1] if scored_chunks else 0)
            
            return reranked_chunks
            
        except Exception as e:
            logger.error("Reranking failed", error=str(e))
            # Return original chunks if reranking fails
            return chunks[:top_k]
    
    async def rerank_with_threshold(self, 
                                  query: str, 
                                  chunks: List[RetrievedChunk], 
                                  top_k: int = 10,
                                  min_score: float = 0.5) -> List[RetrievedChunk]:
        """Rerank chunks and filter by minimum score threshold"""
        reranked_chunks = await self.rerank(query, chunks, top_k)
        
        # Filter by minimum score
        filtered_chunks = [
            chunk for chunk in reranked_chunks 
            if chunk.metadata.get("rerank_score", 0) >= min_score
        ]
        
        logger.info("Filtered chunks by threshold", 
                   threshold=min_score,
                   before_count=len(reranked_chunks),
                   after_count=len(filtered_chunks))
        
        return filtered_chunks

class RerankerFactory:
    """Factory for creating rerankers"""
    
    @staticmethod
    def create_reranker(provider: str = "cross_encoder", **kwargs):
        """Create reranker based on provider"""
        if provider == "cross_encoder":
            model_name = kwargs.get("model_name", settings.RERANKER_MODEL)
            return CrossEncoderReranker(model_name)
        elif provider == "none":
            return NoneReranker()
        else:
            raise ValueError(f"Unknown reranker provider: {provider}")

class NoneReranker:
    """No-op reranker that returns chunks as-is"""
    
    async def rerank(self, query: str, chunks: List[RetrievedChunk], top_k: int = 10) -> List[RetrievedChunk]:
        """Return chunks without reranking"""
        return chunks[:top_k]
    
    async def rerank_with_threshold(self, 
                                  query: str, 
                                  chunks: List[RetrievedChunk], 
                                  top_k: int = 10,
                                  min_score: float = 0.0) -> List[RetrievedChunk]:
        """Return chunks without reranking or filtering"""
        return chunks[:top_k]
