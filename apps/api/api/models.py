from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID

# Base models
class BaseResponse(BaseModel):
    success: bool = True
    message: Optional[str] = None

# Source models
class SourceCreate(BaseModel):
    type: str = Field(..., description="Source type: local, url, gmail, drive")
    uri: str = Field(..., description="Source URI or path")
    title: Optional[str] = None
    tags: List[str] = Field(default_factory=list)

class SourceResponse(BaseModel):
    id: UUID
    type: str
    uri: str
    title: Optional[str]
    tags: List[str]
    created_at: datetime
    updated_at: datetime
    checksum: Optional[str]
    metadata: Dict[str, Any]

# Document models
class DocumentResponse(BaseModel):
    id: UUID
    source_id: UUID
    path_or_url: str
    mime: Optional[str]
    page_count: Optional[int]
    size_bytes: Optional[int]
    imported_at: datetime
    checksum: Optional[str]
    metadata: Dict[str, Any]

# Ingest models
class IngestRequest(BaseModel):
    path: str = Field(..., description="Path to ingest")
    recursive: bool = Field(default=True, description="Recurse into subdirectories")
    tags: List[str] = Field(default_factory=list, description="Tags to apply")

class IngestResponse(BaseResponse):
    job_id: UUID
    source_id: UUID

# Chat models
class ChatQuery(BaseModel):
    query: str = Field(..., description="User query")
    filters: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Query filters")

class ChatResponse(BaseModel):
    token: str
    done: bool = False
    citations: Optional[List[Dict[str, Any]]] = None

# Citation models
class Citation(BaseModel):
    chunk_id: UUID
    document_id: UUID
    confidence: float
    spans: List[Dict[str, Any]]
    text: str

# Error models
class ErrorResponse(BaseModel):
    success: bool = False
    error: str
    details: Optional[Dict[str, Any]] = None
