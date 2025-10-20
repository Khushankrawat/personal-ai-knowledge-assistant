import re
import tiktoken
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
from infrastructure.config import settings
from infrastructure.logging import get_logger

logger = get_logger(__name__)

@dataclass
class Chunk:
    text: str
    tokens: int
    span: Dict[str, Any]
    checksum: str

class SemanticChunker:
    """Paragraph-aware chunker with sliding windows"""
    
    def __init__(self, 
                 chunk_size: int = None,
                 chunk_overlap: int = None,
                 tokenizer_name: str = "cl100k_base"):
        self.chunk_size = chunk_size or settings.CHUNK_SIZE_TOKENS
        self.chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP_TOKENS
        self.tokenizer = tiktoken.get_encoding(tokenizer_name)
        
        logger.info("Initialized SemanticChunker", 
                   chunk_size=self.chunk_size,
                   chunk_overlap=self.chunk_overlap)
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text"""
        return len(self.tokenizer.encode(text))
    
    def split_into_paragraphs(self, text: str) -> List[Tuple[str, int, int]]:
        """Split text into paragraphs with start/end positions"""
        # Split on double newlines, but preserve single newlines within paragraphs
        paragraphs = re.split(r'\n\s*\n', text)
        
        result = []
        current_pos = 0
        
        for para in paragraphs:
            if para.strip():  # Skip empty paragraphs
                start = current_pos
                end = current_pos + len(para)
                result.append((para.strip(), start, end))
                current_pos = end + 2  # Account for the double newline
        
        return result
    
    def create_sliding_windows(self, text: str, start_pos: int, end_pos: int) -> List[Tuple[str, int, int]]:
        """Create sliding windows for a paragraph that's too long"""
        tokens = self.tokenizer.encode(text)
        
        if len(tokens) <= self.chunk_size:
            return [(text, start_pos, end_pos)]
        
        windows = []
        step_size = self.chunk_size - self.chunk_overlap
        
        for i in range(0, len(tokens), step_size):
            window_tokens = tokens[i:i + self.chunk_size]
            window_text = self.tokenizer.decode(window_tokens)
            
            # Calculate approximate positions
            window_start = start_pos + int((i / len(tokens)) * (end_pos - start_pos))
            window_end = start_pos + int(((i + len(window_tokens)) / len(tokens)) * (end_pos - start_pos))
            
            windows.append((window_text, window_start, window_end))
        
        return windows
    
    def chunk_text(self, text: str, metadata: Dict[str, Any] = None) -> List[Chunk]:
        """Chunk text into semantic chunks with metadata"""
        if not text.strip():
            return []
        
        metadata = metadata or {}
        chunks = []
        
        # Split into paragraphs
        paragraphs = self.split_into_paragraphs(text)
        
        for para_text, start_pos, end_pos in paragraphs:
            para_tokens = self.count_tokens(para_text)
            
            if para_tokens <= self.chunk_size:
                # Paragraph fits in one chunk
                chunk = Chunk(
                    text=para_text,
                    tokens=para_tokens,
                    span={
                        "start": start_pos,
                        "end": end_pos,
                        "page": metadata.get("page", 1),
                        "lineRange": [metadata.get("startLine", 1), metadata.get("endLine", 1)],
                        "type": "paragraph"
                    },
                    checksum=self._calculate_checksum(para_text)
                )
                chunks.append(chunk)
            else:
                # Paragraph too long, create sliding windows
                windows = self.create_sliding_windows(para_text, start_pos, end_pos)
                
                for window_text, window_start, window_end in windows:
                    window_tokens = self.count_tokens(window_text)
                    
                    chunk = Chunk(
                        text=window_text,
                        tokens=window_tokens,
                        span={
                            "start": window_start,
                            "end": window_end,
                            "page": metadata.get("page", 1),
                            "lineRange": [metadata.get("startLine", 1), metadata.get("endLine", 1)],
                            "type": "sliding_window"
                        },
                        checksum=self._calculate_checksum(window_text)
                    )
                    chunks.append(chunk)
        
        logger.info("Chunked text", 
                   original_length=len(text),
                   chunks_created=len(chunks),
                   avg_chunk_size=sum(c.tokens for c in chunks) / len(chunks) if chunks else 0)
        
        return chunks
    
    def _calculate_checksum(self, text: str) -> str:
        """Calculate checksum for text"""
        import hashlib
        return hashlib.md5(text.encode('utf-8')).hexdigest()
    
    def chunk_document(self, content: str, document_metadata: Dict[str, Any] = None) -> List[Chunk]:
        """Chunk a document with document-level metadata"""
        document_metadata = document_metadata or {}
        
        # Add document metadata to each chunk's span
        chunks = self.chunk_text(content, document_metadata)
        
        for chunk in chunks:
            chunk.span.update({
                "documentId": document_metadata.get("documentId"),
                "sourceId": document_metadata.get("sourceId"),
                "mimeType": document_metadata.get("mimeType"),
                "fileName": document_metadata.get("fileName")
            })
        
        return chunks
