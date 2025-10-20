from abc import ABC, abstractmethod
from typing import List, Union
import numpy as np

class Embedder(ABC):
    """Abstract base class for text embedders"""
    
    @abstractmethod
    async def embed_texts(self, texts: List[str]) -> np.ndarray:
        """Embed a list of texts and return numpy array of embeddings"""
        pass
    
    @abstractmethod
    async def embed_text(self, text: str) -> np.ndarray:
        """Embed a single text and return numpy array"""
        pass
    
    @property
    @abstractmethod
    def dimensions(self) -> int:
        """Return the dimension of embeddings"""
        pass

class OpenAIEmbedder(Embedder):
    """OpenAI embeddings using text-embedding-3-large"""
    
    def __init__(self, api_key: str, model: str = "text-embedding-3-large"):
        import openai
        self.client = openai.AsyncOpenAI(api_key=api_key)
        self.model = model
        self._dimensions = 3072  # text-embedding-3-large dimensions
    
    async def embed_texts(self, texts: List[str]) -> np.ndarray:
        """Embed multiple texts"""
        try:
            response = await self.client.embeddings.create(
                model=self.model,
                input=texts
            )
            
            embeddings = [data.embedding for data in response.data]
            return np.array(embeddings)
            
        except Exception as e:
            raise Exception(f"OpenAI embedding failed: {str(e)}")
    
    async def embed_text(self, text: str) -> np.ndarray:
        """Embed single text"""
        embeddings = await self.embed_texts([text])
        return embeddings[0]
    
    @property
    def dimensions(self) -> int:
        return self._dimensions

class SentenceTransformersEmbedder(Embedder):
    """Local embeddings using sentence-transformers"""
    
    def __init__(self, model_name: str = "BAAI/bge-large-en-v1.5"):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name)
        self.model_name = model_name
        self._dimensions = self.model.get_sentence_embedding_dimension()
    
    async def embed_texts(self, texts: List[str]) -> np.ndarray:
        """Embed multiple texts"""
        try:
            # Run in thread pool to avoid blocking
            import asyncio
            loop = asyncio.get_event_loop()
            embeddings = await loop.run_in_executor(
                None, 
                self.model.encode, 
                texts,
                {"batch_size": 32, "show_progress_bar": False}
            )
            return embeddings
            
        except Exception as e:
            raise Exception(f"SentenceTransformers embedding failed: {str(e)}")
    
    async def embed_text(self, text: str) -> np.ndarray:
        """Embed single text"""
        embeddings = await self.embed_texts([text])
        return embeddings[0]
    
    @property
    def dimensions(self) -> int:
        return self._dimensions

class EmbedderFactory:
    """Factory for creating embedders"""
    
    @staticmethod
    def create_embedder(provider: str = "local", **kwargs) -> Embedder:
        """Create embedder based on provider"""
        if provider == "openai":
            api_key = kwargs.get("api_key")
            if not api_key:
                raise ValueError("OpenAI API key required")
            return OpenAIEmbedder(api_key, kwargs.get("model", "text-embedding-3-large"))
        
        elif provider == "local":
            model_name = kwargs.get("model_name", "BAAI/bge-large-en-v1.5")
            return SentenceTransformersEmbedder(model_name)
        
        else:
            raise ValueError(f"Unknown embedder provider: {provider}")
    
    @staticmethod
    def create_from_config(config) -> Embedder:
        """Create embedder from configuration"""
        if config.LOCAL_ONLY_MODE or not config.OPENAI_API_KEY:
            return EmbedderFactory.create_embedder(
                "local",
                model_name=config.LOCAL_EMBEDDING_MODEL
            )
        else:
            return EmbedderFactory.create_embedder(
                "openai",
                api_key=config.OPENAI_API_KEY,
                model=config.OPENAI_EMBEDDING_MODEL
            )
