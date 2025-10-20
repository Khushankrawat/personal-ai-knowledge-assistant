# Personal AI Knowledge Assistant

A personal AI knowledge assistant that securely ingests your private knowledge (documents, emails, notes, bookmarks, highlights, transcripts), indexes them for retrieval-augmented generation (RAG), and provides a chat interface capable of precise citations, multi-source synthesis, and personalized insights.

## Features

- **Local-first**: FastAPI + Next.js, runs entirely on your machine
- **Document ingestion**: Local folders (PDF, MD, TXT). PDF text via PyPDF2
- **Search**: Lightweight, case-insensitive keyword search with smart query parsing
- **Streaming chat**: Real-time responses with citations from your documents
- **Chat sessions**: Create/list/select/auto-title/rename/delete chats; messages are persisted
- **Persistence**: Knowledge sources and documents survive refresh/restarts
- **Privacy & security**: Local-only, restricted CORS, security headers, safe path scanning

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd personal_ai_knowledge_assisttant
```

2. Install dependencies:
```bash
make install
```

3. Start the services:
```bash
make up
```

4. Access the application:
- Web UI: http://localhost:3000
- API: http://localhost:8081 (direct access)
- API via proxy: http://localhost:3000/api/v1/* (via web app)

### Development

```bash
# Start development environment
make dev

# Run tests
make test

# Stop services
make down

# Clean up
make clean
```

## What’s included

- `apps/api`: FastAPI backend (demo-mode search, PDF parsing, persistence)
- `apps/web`: Next.js frontend (chat UI, sources, chat sessions)
- `apps/api/data`: Local JSON persistence (ignored by git)

## API Endpoints

- Sources & Documents
  - `POST /api/v1/ingest/local` – Ingest local folder/file (JSON: `{ path, tags? }`)
  - `GET /api/v1/sources` – List sources
  - `GET /api/v1/documents` – List documents (optional `?source_id=`)
  - `DELETE /api/v1/sources/{id}` – Delete a source and its documents
  - `DELETE /api/v1/documents/{id}` – Delete a document
- Chat
  - `POST /api/v1/chat/query` – Streamed response; body `{ query, chat_id? }` (Content-Type: `text/plain`, JSON lines per token)
  - `GET /api/v1/chats` – List chats
  - `POST /api/v1/chats` – Create chat (auto-title)
  - `GET /api/v1/chats/{chat_id}` – Get chat with messages
  - `PATCH /api/v1/chats/{chat_id}` – Rename chat `{ title }`
  - `DELETE /api/v1/chats/{chat_id}` – Delete chat

## Configuration

Environment variables (optional):

- `API_ENV` – `development` (default) or `production` (hides docs)
- `ALLOWED_ORIGINS` – Comma-separated origins for CORS (default: `http://localhost:3000,http://127.0.0.1:3000`)
- `MAX_SCAN_FILES` – Max files to scan per ingest (default: 1000)
- `MAX_FILE_BYTES` – Max file size in bytes per file (default: 10MB)

Local persistence paths (created automatically, ignored by git):
- `apps/api/data/sources.json`
- `apps/api/data/documents.json`
- `apps/api/data/chats.json`

## Usage

1. Start the application: `make up`
2. Add sources: Sources tab → enter a local folder path → Ingest
3. Chat: Chat tab → ask questions; answers stream with citations
4. Chat sessions: Use the left sidebar to create/select chats; auto-title on first message; rename/delete via three-dots menu
5. Persistence: Sources/documents/chats are saved under `apps/api/data` and loaded on startup

## Privacy & Security

- **Local-first**: No data leaves your machine by default; runs offline
- **Path safety**: Ingest restricted to your home directory; skips hidden files/dirs
- **Limits**: Max file count/size per ingest (configurable)
- **CORS**: Restricted via `ALLOWED_ORIGINS`
- **Security headers**: CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy
- **Git hygiene**: `.cursor/rules/prd.mdc`, `.env*`, and `apps/api/data/` are ignored

## Evaluation

The evaluation harness is available for testing the full RAG pipeline:

```bash
cd packages/eval
python3 -m pytest tests/ -v
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

MIT License - see LICENSE file for details.
