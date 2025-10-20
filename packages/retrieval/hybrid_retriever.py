import asyncio
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from infrastructure.config import settings
from infrastructure.logging import get_logger
from packages.embeddings.embedder import EmbedderFactory

logger = get_logger(__name__)

@dataclass
class RetrievedChunk:
    id: str
    text: str
    score: float
    metadata: Dict[str, Any]

class HybridRetriever:
    """Hybrid retrieval combining BM25 and vector search"""
    
    def __init__(self, db_connection, embedder=None):
        self.db = db_connection
        self.embedder = embedder or EmbedderFactory.create_from_config(settings)
        
    async def retrieve(self, 
                      query: str, 
                      filters: Optional[Dict[str, Any]] = None,
                      limit: int = 20) -> List[RetrievedChunk]:
        """Retrieve chunks using hybrid search"""
        
        # Get query embedding
        query_embedding = await self.embedder.embed_text(query)
        
        # Run both searches in parallel
        bm25_results = await self._bm25_search(query, filters, limit * 2)
        vector_results = await self._vector_search(query_embedding, filters, limit * 2)
        
        # Combine and rerank using Reciprocal Rank Fusion
        combined_results = self._reciprocal_rank_fusion(bm25_results, vector_results)
        
        # Apply filters and limit
        filtered_results = self._apply_filters(combined_results, filters)
        
        return filtered_results[:limit]
    
    async def _bm25_search(self, query: str, filters: Optional[Dict[str, Any]], limit: int) -> List[RetrievedChunk]:
        """BM25 full-text search using PostgreSQL FTS"""
        
        # Build filter conditions
        filter_conditions = []
        params = [query]
        param_count = 1
        
        if filters:
            if "since" in filters:
                param_count += 1
                filter_conditions.append(f"c.created_at >= ${param_count}")
                params.append(filters["since"])
            
            if "tags" in filters and filters["tags"]:
                param_count += 1
                filter_conditions.append(f"s.tags && ${param_count}")
                params.append(filters["tags"])
            
            if "sources" in filters and filters["sources"]:
                param_count += 1
                filter_conditions.append(f"s.id = ANY(${param_count})")
                params.append(filters["sources"])
        
        filter_sql = " AND " + " AND ".join(filter_conditions) if filter_conditions else ""
        
        sql = f"""
        SELECT 
            c.id,
            c.text,
            c.span,
            c.document_id,
            d.path_or_url,
            s.title as source_title,
            ts_rank(to_tsvector('english', c.text), plainto_tsquery('english', $1)) as rank
        FROM chunks c
        JOIN documents d ON c.document_id = d.id
        JOIN sources s ON d.source_id = s.id
        WHERE to_tsvector('english', c.text) @@ plainto_tsquery('english', $1)
        {filter_sql}
        ORDER BY rank DESC
        LIMIT ${param_count + 1}
        """
        
        params.append(limit)
        
        try:
            results = await self.db.fetch(sql, *params)
            
            return [
                RetrievedChunk(
                    id=str(row["id"]),
                    text=row["text"],
                    score=float(row["rank"]),
                    metadata={
                        "span": row["span"],
                        "document_id": str(row["document_id"]),
                        "path_or_url": row["path_or_url"],
                        "source_title": row["source_title"],
                        "method": "bm25"
                    }
                )
                for row in results
            ]
            
        except Exception as e:
            logger.error("BM25 search failed", error=str(e))
            return []
    
    async def _vector_search(self, query_embedding: np.ndarray, filters: Optional[Dict[str, Any]], limit: int) -> List[RetrievedChunk]:
        """Vector similarity search using pgvector"""
        
        # Build filter conditions
        filter_conditions = []
        params = [query_embedding.tolist()]
        param_count = 1
        
        if filters:
            if "since" in filters:
                param_count += 1
                filter_conditions.append(f"c.created_at >= ${param_count}")
                params.append(filters["since"])
            
            if "tags" in filters and filters["tags"]:
                param_count += 1
                filter_conditions.append(f"s.tags && ${param_count}")
                params.append(filters["tags"])
            
            if "sources" in filters and filters["sources"]:
                param_count += 1
                filter_conditions.append(f"s.id = ANY(${param_count})")
                params.append(filters["sources"])
        
        filter_sql = " AND " + " AND ".join(filter_conditions) if filter_conditions else ""
        
        sql = f"""
        SELECT 
            c.id,
            c.text,
            c.span,
            c.document_id,
            d.path_or_url,
            s.title as source_title,
            1 - (c.embedding <=> ${param_count + 1}) as similarity
        FROM chunks c
        JOIN documents d ON c.document_id = d.id
        JOIN sources s ON d.source_id = s.id
        WHERE c.embedding IS NOT NULL
        {filter_sql}
        ORDER BY c.embedding <=> ${param_count + 1}
        LIMIT ${param_count + 2}
        """
        
        params.append(query_embedding.tolist())
        params.append(limit)
        
        try:
            results = await self.db.fetch(sql, *params)
            
            return [
                RetrievedChunk(
                    id=str(row["id"]),
                    text=row["text"],
                    score=float(row["similarity"]),
                    metadata={
                        "span": row["span"],
                        "document_id": str(row["document_id"]),
                        "path_or_url": row["path_or_url"],
                        "source_title": row["source_title"],
                        "method": "vector"
                    }
                )
                for row in results
            ]
            
        except Exception as e:
            logger.error("Vector search failed", error=str(e))
            return []
    
    def _reciprocal_rank_fusion(self, bm25_results: List[RetrievedChunk], vector_results: List[RetrievedChunk], k: int = 60) -> List[RetrievedChunk]:
        """Combine results using Reciprocal Rank Fusion"""
        
        # Create score maps
        bm25_scores = {result.id: result.score for result in bm25_results}
        vector_scores = {result.id: result.score for result in vector_results}
        
        # Create combined results map
        combined_results = {}
        
        # Add BM25 results
        for i, result in enumerate(bm25_results):
            if result.id not in combined_results:
                combined_results[result.id] = RetrievedChunk(
                    id=result.id,
                    text=result.text,
                    score=0.0,
                    metadata=result.metadata.copy()
                )
            
            # RRF score: 1 / (k + rank)
            rrf_score = 1.0 / (k + i + 1)
            combined_results[result.id].score += rrf_score
            combined_results[result.id].metadata["bm25_rank"] = i + 1
        
        # Add vector results
        for i, result in enumerate(vector_results):
            if result.id not in combined_results:
                combined_results[result.id] = RetrievedChunk(
                    id=result.id,
                    text=result.text,
                    score=0.0,
                    metadata=result.metadata.copy()
                )
            
            # RRF score: 1 / (k + rank)
            rrf_score = 1.0 / (k + i + 1)
            combined_results[result.id].score += rrf_score
            combined_results[result.id].metadata["vector_rank"] = i + 1
        
        # Sort by combined score
        sorted_results = sorted(combined_results.values(), key=lambda x: x.score, reverse=True)
        
        logger.info("Combined retrieval results", 
                   bm25_count=len(bm25_results),
                   vector_count=len(vector_results),
                   combined_count=len(sorted_results))
        
        return sorted_results
    
    def _apply_filters(self, results: List[RetrievedChunk], filters: Optional[Dict[str, Any]]) -> List[RetrievedChunk]:
        """Apply additional filters to results"""
        if not filters:
            return results
        
        filtered_results = []
        
        for result in results:
            # Apply minimum score threshold
            if "min_score" in filters and result.score < filters["min_score"]:
                continue
            
            # Apply document type filters
            if "document_types" in filters:
                mime_type = result.metadata.get("span", {}).get("mimeType", "")
                if mime_type not in filters["document_types"]:
                    continue
            
            filtered_results.append(result)
        
        return filtered_results
