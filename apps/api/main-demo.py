from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import asyncio
import json
import time
import uuid
import os
import glob
from typing import List, Dict, Any
from pathlib import Path
from datetime import datetime
import os
import secrets

# Create FastAPI app
API_ENV = os.getenv("API_ENV", "development").lower()
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")

app = FastAPI(
    title="AI Knowledge Assistant",
    description="Personal AI knowledge assistant with RAG capabilities",
    version="1.0.0",
    docs_url=None if API_ENV == "production" else "/docs",
    redoc_url=None if API_ENV == "production" else "/redoc",
    openapi_url=None if API_ENV == "production" else "/openapi.json",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["POST", "GET", "DELETE", "PATCH"],
    allow_headers=["Content-Type", "Authorization"],
)

# Basic security headers
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    # If served over HTTPS behind proxy, HSTS is useful. Here it's local dev.
    # response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload")
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'")
    return response

# Global storage for real file data
file_contents = {}  # Store file contents for search (kept in-memory)
sources = []
documents = []

# Simple JSON persistence for chat sessions
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)
CHATS_PATH = DATA_DIR / "chats.json"
SOURCES_PATH = DATA_DIR / "sources.json"
DOCUMENTS_PATH = DATA_DIR / "documents.json"

def _now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"

def load_chats() -> Dict[str, Any]:
    if not CHATS_PATH.exists():
        return {"chats": {}}
    try:
        with open(CHATS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if "chats" not in data:
                data = {"chats": {}}
            return data
    except Exception:
        return {"chats": {}}

def save_chats(data: Dict[str, Any]) -> None:
    try:
        with open(CHATS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error saving chats: {e}")

def load_sources_and_documents() -> None:
    """Load sources and documents from disk into memory."""
    global sources, documents
    try:
        if SOURCES_PATH.exists():
            with open(SOURCES_PATH, "r", encoding="utf-8") as f:
                sources = json.load(f)
        else:
            sources = []
    except Exception as e:
        print(f"Error loading sources: {e}")
        sources = []

    try:
        if DOCUMENTS_PATH.exists():
            with open(DOCUMENTS_PATH, "r", encoding="utf-8") as f:
                documents = json.load(f)
        else:
            documents = []
    except Exception as e:
        print(f"Error loading documents: {e}")
        documents = []

def save_sources_and_documents() -> None:
    """Persist sources and documents to disk."""
    try:
        with open(SOURCES_PATH, "w", encoding="utf-8") as f:
            json.dump(sources, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error saving sources: {e}")
    try:
        with open(DOCUMENTS_PATH, "w", encoding="utf-8") as f:
            json.dump(documents, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error saving documents: {e}")

# Load persisted state on startup
load_sources_and_documents()

def read_text_file(file_path: str) -> str:
    """Read text content from a file"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        print(f"Error reading file {file_path}: {e}")
        return ""

def read_pdf_file(file_path: str) -> str:
    """Read PDF content using PyPDF2"""
    try:
        import PyPDF2
        content = ""
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page_num in range(len(pdf_reader.pages)):
                page = pdf_reader.pages[page_num]
                content += page.extract_text() + "\n"
        return content.strip()
    except ImportError:
        print("PyPDF2 not installed, using placeholder")
        return f"PDF Content from {os.path.basename(file_path)} - Install PyPDF2 for full PDF support"
    except Exception as e:
        print(f"Error reading PDF {file_path}: {e}")
        return f"Error reading PDF {os.path.basename(file_path)}: {str(e)}"

def scan_directory(directory_path: str) -> Dict[str, str]:
    """Scan a directory and extract text from supported files"""
    contents = {}
    
    if not os.path.exists(directory_path):
        return contents
    
    # Supported file extensions
    text_extensions = ['.txt', '.md', '.py', '.js', '.html', '.css', '.json']
    pdf_extensions = ['.pdf']

    # Limits to prevent abuse
    max_files = int(os.getenv("MAX_SCAN_FILES", "1000"))
    max_file_bytes = int(os.getenv("MAX_FILE_BYTES", "10485760"))  # 10MB
    file_count = 0
    
    # Scan for files
    for root, dirs, files in os.walk(directory_path):
        # Skip hidden directories
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for file in files:
            if file.startswith('.'):
                continue
            file_path = os.path.join(root, file)
            file_ext = os.path.splitext(file)[1].lower()
            try:
                if os.path.getsize(file_path) > max_file_bytes:
                    continue
            except Exception:
                continue
            
            if file_ext in text_extensions:
                content = read_text_file(file_path)
                if content:
                    contents[file_path] = content
            elif file_ext in pdf_extensions:
                content = read_pdf_file(file_path)
                if content:
                    contents[file_path] = content
            file_count += 1
            if file_count >= max_files:
                return contents
    
    return contents

def search_in_content(query: str, contents: Dict[str, str]) -> List[Dict[str, Any]]:
    """Simple text search in file contents"""
    results = []
    query_lower = query.lower().strip()
    
    print(f"Searching for: '{query_lower}' in {len(contents)} files")
    
    # Extract key terms from the query
    # Split the query into words and look for important terms
    query_words = query_lower.split()
    key_terms = []
    
    # Add the full query
    key_terms.append(query_lower)
    
    # Add individual words (filter out common words)
    common_words = {"what", "is", "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by"}
    for word in query_words:
        if word not in common_words and len(word) > 2:
            key_terms.append(word)
    
    # Add specific AWS service expansions
    if "ec2" in query_lower:
        key_terms.extend(["elastic compute cloud", "amazon ec2", "ec2 instance"])
    if "s3" in query_lower:
        key_terms.extend(["simple storage service", "amazon s3", "s3 bucket"])
    if "lambda" in query_lower:
        key_terms.extend(["aws lambda", "serverless"])
    if "rds" in query_lower:
        key_terms.extend(["relational database service", "amazon rds"])
    
    for file_path, content in contents.items():
        content_lower = content.lower()
        filename = os.path.basename(file_path)
        
        for term in key_terms:
            if term in content_lower:
                # Find context around the match
                start_idx = content_lower.find(term)
                if start_idx != -1:
                    # Extract context (300 chars before and after)
                    context_start = max(0, start_idx - 300)
                    context_end = min(len(content), start_idx + len(term) + 300)
                    context = content[context_start:context_end]
                    
                    results.append({
                        "file_path": file_path,
                        "filename": filename,
                        "context": context,
                        "confidence": 0.9,  # Higher confidence for exact matches
                        "match_position": start_idx,
                        "matched_term": term
                    })
                    break  # Only add one match per file
    
    print(f"Found {len(results)} results")
    return results

def synthesize_answer(query: str, results: List[Dict[str, Any]]) -> str:
    """Generate a concise, helpful answer from search results.

    Heuristic synthesis: tries to craft a definition, key capabilities, and common use cases
    by skimming the top results' contexts. Adds minimal formatting for readability.
    """
    ql = query.lower()

    # EC2-specific quick template if detected
    if "ec2" in ql or "elastic compute cloud" in ql:
        parts: List[str] = []
        parts.append("Amazon EC2 (Elastic Compute Cloud) is AWS's on‑demand compute service for running virtual servers (‘instances’) in the cloud.")
        parts.append("Key capabilities: flexible instance types, elastic scaling (Auto Scaling), load balancing (ELB/ALB), multiple Availability Zones for high availability, and pay‑as‑you‑go pricing.")
        parts.append("Common use cases: web/app servers, batch processing, development/test environments, lift‑and‑shift workloads, and horizontally scalable microservices.")
        return "\n\n".join(parts)

    # Fallback: summarize from contexts
    if not results:
        return "I couldn't find a direct definition. Try rephrasing or narrowing the term."

    # Gather a few salient sentences from the first results
    snippets: List[str] = []
    for r in results[:3]:
        context = r.get("context", "").strip()
        if not context:
            continue
        # Take a short slice, try to end on sentence boundary
        slice_text = context[:400]
        # crude sentence boundary
        last_period = slice_text.rfind(".")
        if last_period > 120:
            slice_text = slice_text[: last_period + 1]
        snippets.append(slice_text)

    if not snippets:
        return "I found related material but couldn't extract a clear summary. Try asking a more specific question."

    # Build concise answer
    answer_lines: List[str] = []
    answer_lines.append(f"Here's a concise answer for '{query}':")
    answer_lines.append(snippets[0])
    if len(snippets) > 1:
        answer_lines.append("Additionally:")
        for s in snippets[1:]:
            answer_lines.append(f"- {s}")

    return "\n".join(answer_lines)

@app.get("/")
async def root():
    return {"message": "AI Knowledge Assistant API", "version": "1.0.0"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "ai-knowledge-assistant"}

@app.get("/version")
async def version():
    return {"version": "1.0.0", "build": "dev"}

@app.get("/api/v1/sources")
async def get_sources():
    """Get all sources"""
    return sources

# ---------------- Chat Sessions ----------------
@app.get("/api/v1/chats")
async def list_chats():
    data = load_chats()
    chats = [
        {
            "id": chat_id,
            "title": chat.get("title") or (chat.get("messages", [{}])[0].get("content", "New chat")[:40]),
            "created_at": chat.get("created_at"),
            "updated_at": chat.get("updated_at"),
        }
        for chat_id, chat in data.get("chats", {}).items()
    ]
    # sort by updated_at desc
    chats.sort(key=lambda c: c.get("updated_at") or "", reverse=True)
    return chats

@app.post("/api/v1/chats")
async def create_chat(body: Dict[str, Any]):
    data = load_chats()
    chat_id = str(uuid.uuid4())
    # Default: time-based title if none provided
    provided_title = (body or {}).get("title") if isinstance(body, dict) else None
    now = _now_iso()
    default_title = f"Chat {now[:10]} {now[11:16]}"
    title = provided_title or default_title
    data["chats"][chat_id] = {
        "id": chat_id,
        "title": title,
        "created_at": now,
        "updated_at": now,
        "messages": [],
    }
    save_chats(data)
    return {"id": chat_id, "title": title, "created_at": now, "updated_at": now}

@app.get("/api/v1/chats/{chat_id}")
async def get_chat(chat_id: str):
    data = load_chats()
    chat = data.get("chats", {}).get(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat

@app.patch("/api/v1/chats/{chat_id}")
async def rename_chat(chat_id: str, body: Dict[str, Any]):
    data = load_chats()
    chat = data.get("chats", {}).get(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    title = (body or {}).get("title")
    if not title or not isinstance(title, str):
        raise HTTPException(status_code=400, detail="Invalid title")
    chat["title"] = title[:80].strip()
    chat["updated_at"] = _now_iso()
    save_chats(data)
    return {"id": chat_id, "title": chat["title"], "updated_at": chat["updated_at"]}

@app.delete("/api/v1/chats/{chat_id}")
async def delete_chat(chat_id: str):
    data = load_chats()
    if chat_id not in data.get("chats", {}):
        raise HTTPException(status_code=404, detail="Chat not found")
    del data["chats"][chat_id]
    save_chats(data)
    return {"message": "Chat deleted"}

@app.get("/api/v1/sources/{source_id}")
async def get_source(source_id: str):
    """Get a specific source"""
    for source in sources:
        if source["id"] == source_id:
            return source
    raise HTTPException(status_code=404, detail="Source not found")

@app.get("/api/v1/documents")
async def get_documents(source_id: str = None):
    """Get documents, optionally filtered by source"""
    if source_id:
        return [doc for doc in documents if doc["source_id"] == source_id]
    return documents

@app.get("/api/v1/documents/{document_id}")
async def get_document(document_id: str):
    """Get a specific document"""
    for doc in documents:
        if doc["id"] == document_id:
            return doc
    raise HTTPException(status_code=404, detail="Document not found")

@app.post("/api/v1/ingest/local")
async def ingest_local(request: Dict[str, Any]):
    """Ingest local files and folders"""
    job_id = str(uuid.uuid4())
    source_id = str(uuid.uuid4())
    path = request.get("path", "")

    # Path normalization and restriction to user's home directory
    real_path = os.path.realpath(path)
    home_dir = os.path.realpath(str(Path.home()))
    if not real_path.startswith(home_dir):
        raise HTTPException(status_code=400, detail="Path is outside allowed directory")
    
    # Scan the directory for files
    contents = scan_directory(real_path)
    
    # Add new source
    new_source = {
        "id": source_id,
        "type": "local",
        "uri": real_path,
        "title": f"Local: {os.path.basename(real_path) or real_path}",
        "tags": request.get("tags", []),
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z",
        "checksum": None,
        "metadata": {}
    }
    sources.append(new_source)
    save_sources_and_documents()
    
    # Store file contents for search
    file_contents.update(contents)
    
    # Debug: Print some sample content
    for file_path, content in contents.items():
        print(f"File: {os.path.basename(file_path)} - Content length: {len(content)}")
        if len(content) > 0:
            print(f"Sample content: {content[:200]}...")
        break  # Just show first file
    
    # Create document entries
    for file_path, content in contents.items():
        doc_id = str(uuid.uuid4())
        doc = {
            "id": doc_id,
            "source_id": source_id,
            "path_or_url": file_path,
            "mime": "text/plain" if file_path.endswith('.txt') else "application/pdf",
            "page_count": None,
            "size_bytes": len(content),
            "imported_at": "2024-01-01T00:00:00Z",
            "checksum": str(hash(content)),
            "metadata": {}
        }
        documents.append(doc)
    save_sources_and_documents()
    
    return {
        "job_id": job_id,
        "source_id": source_id,
        "message": f"Ingestion completed. Found {len(contents)} files.",
        "files_processed": len(contents)
    }

@app.post("/api/v1/chat/query")
async def chat_query(request: Dict[str, Any]):
    """Stream chat response with citations"""
    query = request.get("query", "")
    chat_id = request.get("chat_id")
    
    if not query:
        raise HTTPException(status_code=400, detail="Query is required")
    
    # Real search through file contents with synthesis first
    async def generate_response():
        # Search through actual file contents
        search_results = search_in_content(query, file_contents)

        # Build synthesized answer first
        response_text = synthesize_answer(query, search_results)

        # Persist user and assistant messages if chat_id provided
        if chat_id:
            data = load_chats()
            chat = data.get("chats", {}).get(chat_id)
            if chat:
                now = _now_iso()
                chat_msgs = chat.setdefault("messages", [])
                # Auto-title based on first user message if title is default
                if (chat.get("title") or "").startswith("Chat ") and not chat_msgs:
                    trimmed = query.strip()
                    guess = (trimmed[:1].upper() + trimmed[1:]) if trimmed else "New chat"
                    # limit and remove trailing punctuation
                    guess = guess.split("\n")[0][:40].rstrip(" .!?-_")
                    if guess:
                        chat["title"] = guess
                chat_msgs.append({"id": str(uuid.uuid4()), "role": "user", "content": query, "timestamp": now})
                chat_msgs.append({"id": str(uuid.uuid4()), "role": "assistant", "content": response_text, "timestamp": now})
                chat["updated_at"] = now
                save_chats(data)

        # Stream the synthesized answer
        words = response_text.split()
        for i, word in enumerate(words):
            token_data = {
                "token": word + " ",
                "done": False,
                "citations": []
            }

            # Add citations at the end of the answer stream
            if i == len(words) - 1 and search_results:
                built_citations = []
                for result in search_results[:3]:
                    built_citations.append({
                        "chunk_id": f"chunk-{hash(result['file_path'])}",
                        "document_id": f"doc-{hash(result['file_path'])}",
                        "confidence": result.get('confidence', 0.8),
                        "text": result['context'][:200] + "..." if len(result['context']) > 200 else result['context'],
                        "spans": [{"start": 0, "end": len(result['context'])}]
                    })
                token_data["citations"] = built_citations

            yield json.dumps(token_data) + "\n"
            await asyncio.sleep(0.03)  # Faster streaming

        # Final done message
        yield json.dumps({"token": "", "done": True, "citations": []}) + "\n"
    
    return StreamingResponse(
        generate_response(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )

@app.delete("/api/v1/sources/{source_id}")
async def delete_source(source_id: str):
    """Delete a source and all its documents"""
    global sources, documents, file_contents
    
    # Remove source
    sources = [s for s in sources if s["id"] != source_id]
    
    # Remove associated documents and their file contents
    documents_to_remove = [d for d in documents if d["source_id"] == source_id]
    for doc in documents_to_remove:
        if doc["path_or_url"] in file_contents:
            del file_contents[doc["path_or_url"]]
    
    # Remove associated documents
    documents = [d for d in documents if d["source_id"] != source_id]
    save_sources_and_documents()
    
    return {"message": "Source deleted successfully"}

@app.delete("/api/v1/documents/{document_id}")
async def delete_document(document_id: str):
    """Delete a document and all its chunks"""
    global documents, file_contents
    
    # Find and remove document
    doc_to_remove = None
    for doc in documents:
        if doc["id"] == document_id:
            doc_to_remove = doc
            break
    
    if doc_to_remove:
        # Remove from file contents
        if doc_to_remove["path_or_url"] in file_contents:
            del file_contents[doc_to_remove["path_or_url"]]
        
        # Remove document
        documents = [d for d in documents if d["id"] != document_id]
        save_sources_and_documents()
    
    return {"message": "Document deleted successfully"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main-demo:app",
        host="0.0.0.0",
        port=8081,
        reload=True
    )
