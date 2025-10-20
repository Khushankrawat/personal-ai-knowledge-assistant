import asyncio
import json
from typing import List, Dict, Any, AsyncGenerator, Optional
from dataclasses import dataclass
from infrastructure.config import settings
from infrastructure.logging import get_logger
from packages.retrieval.hybrid_retriever import RetrievedChunk

logger = get_logger(__name__)

@dataclass
class Citation:
    chunk_id: str
    document_id: str
    confidence: float
    spans: List[Dict[str, Any]]
    text: str

class AnswerSynthesizer:
    """Answer synthesizer with streaming and citations"""
    
    def __init__(self, llm_provider: str = "openai"):
        self.llm_provider = llm_provider
        self.client = None
        self._initialize_client()
        
        logger.info("Initialized AnswerSynthesizer", provider=llm_provider)
    
    def _initialize_client(self):
        """Initialize LLM client"""
        if self.llm_provider == "openai":
            import openai
            self.client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        elif self.llm_provider == "ollama":
            # For Ollama, we'll use httpx directly
            import httpx
            self.client = httpx.AsyncClient(base_url=settings.OLLAMA_BASE_URL)
        else:
            raise ValueError(f"Unknown LLM provider: {self.llm_provider}")
    
    async def synthesize(self, 
                        query: str, 
                        chunks: List[RetrievedChunk],
                        answer_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        """Synthesize answer with streaming and citations"""
        
        if not chunks:
            yield {
                "token": "I don't have enough information to answer your question. Please try ingesting more sources.",
                "done": True,
                "citations": []
            }
            return
        
        try:
            # Build context from chunks
            context = self._build_context(chunks)
            
            # Create system prompt with guardrails
            system_prompt = self._create_system_prompt()
            
            # Generate streaming response
            async for token_data in self._generate_streaming_response(
                query, context, system_prompt, chunks, answer_id
            ):
                yield token_data
                
        except Exception as e:
            logger.error("Synthesis failed", error=str(e))
            yield {
                "token": f"Error generating response: {str(e)}",
                "done": True,
                "citations": []
            }
    
    def _build_context(self, chunks: List[RetrievedChunk]) -> str:
        """Build context string from chunks"""
        context_parts = []
        
        for i, chunk in enumerate(chunks):
            context_parts.append(f"[{i+1}] {chunk.text}")
        
        return "\n\n".join(context_parts)
    
    def _create_system_prompt(self) -> str:
        """Create system prompt with guardrails"""
        return """You are a personal knowledge assistant. Use ONLY the provided context passages to answer questions.

IMPORTANT RULES:
1. Only use information from the provided context passages
2. If the context is insufficient, say you don't have enough information and suggest which sources to ingest
3. Cite using the provided chunk IDs and spans
4. Prefer synthesis that compares/contrasts multiple sources
5. Respect time filters ("last month", "in 2024") by using metadata
6. If asked for private data outside indexed content, refuse
7. Be concise but comprehensive
8. When citing, use format: [1], [2], etc. referring to the passage numbers

Context passages:
{context}

Answer the following question using only the provided context:"""
    
    async def _generate_streaming_response(self, 
                                         query: str, 
                                         context: str, 
                                         system_prompt: str,
                                         chunks: List[RetrievedChunk],
                                         answer_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        """Generate streaming response from LLM"""
        
        if self.llm_provider == "openai":
            async for token_data in self._openai_streaming(query, context, system_prompt, chunks, answer_id):
                yield token_data
        elif self.llm_provider == "ollama":
            async for token_data in self._ollama_streaming(query, context, system_prompt, chunks, answer_id):
                yield token_data
        else:
            raise ValueError(f"Unsupported LLM provider: {self.llm_provider}")
    
    async def _openai_streaming(self, 
                              query: str, 
                              context: str, 
                              system_prompt: str,
                              chunks: List[RetrievedChunk],
                              answer_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        """OpenAI streaming response"""
        
        try:
            messages = [
                {"role": "system", "content": system_prompt.format(context=context)},
                {"role": "user", "content": query}
            ]
            
            stream = await self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=messages,
                stream=True,
                temperature=0.1,
                max_tokens=2000
            )
            
            full_response = ""
            citations = []
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    token = chunk.choices[0].delta.content
                    full_response += token
                    
                    # Extract citations as we go
                    if "[" in token and "]" in token:
                        citations.extend(self._extract_citations(token, chunks))
                    
                    yield {
                        "token": token,
                        "done": False,
                        "citations": citations
                    }
            
            # Final response with all citations
            final_citations = self._extract_citations(full_response, chunks)
            yield {
                "token": "",
                "done": True,
                "citations": final_citations
            }
            
        except Exception as e:
            logger.error("OpenAI streaming failed", error=str(e))
            yield {
                "token": f"Error: {str(e)}",
                "done": True,
                "citations": []
            }
    
    async def _ollama_streaming(self, 
                              query: str, 
                              context: str, 
                              system_prompt: str,
                              chunks: List[RetrievedChunk],
                              answer_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        """Ollama streaming response"""
        
        try:
            prompt = f"{system_prompt.format(context=context)}\n\nQuestion: {query}\n\nAnswer:"
            
            response = await self.client.post(
                f"/api/generate",
                json={
                    "model": settings.LOCAL_LLM_MODEL,
                    "prompt": prompt,
                    "stream": True,
                    "options": {
                        "temperature": 0.1,
                        "num_predict": 2000
                    }
                }
            )
            
            full_response = ""
            citations = []
            
            async for line in response.aiter_lines():
                if line.strip():
                    try:
                        data = json.loads(line)
                        if "response" in data:
                            token = data["response"]
                            full_response += token
                            
                            # Extract citations as we go
                            if "[" in token and "]" in token:
                                citations.extend(self._extract_citations(token, chunks))
                            
                            yield {
                                "token": token,
                                "done": False,
                                "citations": citations
                            }
                        
                        if data.get("done", False):
                            break
                            
                    except json.JSONDecodeError:
                        continue
            
            # Final response with all citations
            final_citations = self._extract_citations(full_response, chunks)
            yield {
                "token": "",
                "done": True,
                "citations": final_citations
            }
            
        except Exception as e:
            logger.error("Ollama streaming failed", error=str(e))
            yield {
                "token": f"Error: {str(e)}",
                "done": True,
                "citations": []
            }
    
    def _extract_citations(self, text: str, chunks: List[RetrievedChunk]) -> List[Citation]:
        """Extract citations from text"""
        citations = []
        
        # Look for citation patterns like [1], [2], etc.
        import re
        citation_pattern = r'\[(\d+)\]'
        matches = re.finditer(citation_pattern, text)
        
        for match in matches:
            try:
                chunk_index = int(match.group(1)) - 1  # Convert to 0-based index
                if 0 <= chunk_index < len(chunks):
                    chunk = chunks[chunk_index]
                    
                    citation = Citation(
                        chunk_id=chunk.id,
                        document_id=chunk.metadata.get("document_id", ""),
                        confidence=chunk.score,
                        spans=chunk.metadata.get("span", {}),
                        text=chunk.text[:200] + "..." if len(chunk.text) > 200 else chunk.text
                    )
                    citations.append(citation)
                    
            except (ValueError, IndexError):
                continue
        
        return citations

class SynthesizerFactory:
    """Factory for creating synthesizers"""
    
    @staticmethod
    def create_synthesizer(provider: str = None) -> AnswerSynthesizer:
        """Create synthesizer based on provider"""
        if provider is None:
            if settings.LOCAL_ONLY_MODE or not settings.OPENAI_API_KEY:
                provider = "ollama"
            else:
                provider = "openai"
        
        return AnswerSynthesizer(provider)
