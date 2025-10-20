from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/aikb"
    REDIS_URL: str = "redis://localhost:6379"
    
    # OpenAI
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-large"
    
    # Local Models
    LOCAL_EMBEDDING_MODEL: str = "BAAI/bge-large-en-v1.5"
    LOCAL_LLM_MODEL: str = "llama3.1:8b"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    
    # Security
    SECRET_KEY: str = "your_secret_key_here_change_in_production"
    JWT_SECRET: str = "your_jwt_secret_here_change_in_production"
    
    # Application
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    MAX_FILE_SIZE_MB: int = 50
    CHUNK_SIZE_TOKENS: int = 400
    CHUNK_OVERLAP_TOKENS: int = 60
    MAX_CHUNKS_PER_QUERY: int = 20
    
    # Privacy & Security
    ENABLE_PII_REDACTION: bool = False
    AUDIT_LOG_RETENTION_DAYS: int = 90
    LOCAL_ONLY_MODE: bool = True
    
    # Performance
    EMBEDDING_BATCH_SIZE: int = 32
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    MAX_CONCURRENT_INGESTIONS: int = 5
    
    # Observability
    ENABLE_TRACING: bool = True
    PROMETHEUS_PORT: int = 9090
    JAEGER_ENDPOINT: str = "http://localhost:14268/api/traces"
    
    # Development
    RELOAD: bool = True
    WORKERS: int = 1
    
    class Config:
        env_file = ".env"
        case_sensitive = True

# Global settings instance
settings = Settings()
