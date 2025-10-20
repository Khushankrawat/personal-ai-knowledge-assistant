-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Sources table - represents data sources (folders, URLs, etc.)
CREATE TABLE IF NOT EXISTS sources (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  type TEXT NOT NULL CHECK (type IN ('local', 'url', 'gmail', 'drive')),
  uri TEXT NOT NULL,
  title TEXT,
  tags TEXT[],
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now(),
  checksum TEXT,
  metadata JSONB DEFAULT '{}'::jsonb
);

-- Documents table - represents individual files/documents
CREATE TABLE IF NOT EXISTS documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id UUID REFERENCES sources(id) ON DELETE CASCADE,
  path_or_url TEXT NOT NULL,
  mime TEXT,
  page_count INT,
  size_bytes BIGINT,
  imported_at TIMESTAMPTZ DEFAULT now(),
  checksum TEXT,
  metadata JSONB DEFAULT '{}'::jsonb
);

-- Chunks table - represents text chunks with embeddings
CREATE TABLE IF NOT EXISTS chunks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
  ordinal INT NOT NULL,
  text TEXT NOT NULL,
  tokens INT,
  span JSONB DEFAULT '{}'::jsonb, -- {start, end, page, lineRange}
  checksum TEXT,
  embedding vector(1024), -- match the embedding model dimensions
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Citations table - tracks citations in answers
CREATE TABLE IF NOT EXISTS citations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  answer_id UUID,
  chunk_id UUID REFERENCES chunks(id) ON DELETE CASCADE,
  confidence FLOAT,
  spans JSONB DEFAULT '[]'::jsonb,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Answers table - tracks chat responses
CREATE TABLE IF NOT EXISTS answers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  query TEXT NOT NULL,
  response TEXT,
  model TEXT,
  latency_ms INT,
  created_at TIMESTAMPTZ DEFAULT now(),
  metadata JSONB DEFAULT '{}'::jsonb
);

-- Ingest jobs table - tracks ingestion progress
CREATE TABLE IF NOT EXISTS ingest_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id UUID REFERENCES sources(id) ON DELETE CASCADE,
  status TEXT NOT NULL CHECK (status IN ('pending', 'running', 'completed', 'failed')),
  started_at TIMESTAMPTZ,
  finished_at TIMESTAMPTZ,
  stats JSONB DEFAULT '{}'::jsonb,
  error_message TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Audit log table - tracks user actions
CREATE TABLE IF NOT EXISTS audit_log (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id TEXT,
  action TEXT NOT NULL,
  resource_type TEXT,
  resource_id UUID,
  metadata JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_chunks_embedding 
  ON chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

CREATE INDEX IF NOT EXISTS idx_chunks_document_id 
  ON chunks(document_id);

CREATE INDEX IF NOT EXISTS idx_documents_source_id 
  ON documents(source_id);

CREATE INDEX IF NOT EXISTS idx_documents_checksum 
  ON documents(checksum);

CREATE INDEX IF NOT EXISTS idx_sources_type 
  ON sources(type);

CREATE INDEX IF NOT EXISTS idx_sources_uri 
  ON sources(uri);

CREATE INDEX IF NOT EXISTS idx_ingest_jobs_status 
  ON ingest_jobs(status);

CREATE INDEX IF NOT EXISTS idx_ingest_jobs_source_id 
  ON ingest_jobs(source_id);

CREATE INDEX IF NOT EXISTS idx_audit_log_created_at 
  ON audit_log(created_at);

-- Full-text search indexes
CREATE INDEX IF NOT EXISTS idx_sources_title_fts 
  ON sources USING gin(to_tsvector('english', COALESCE(title, '')));

CREATE INDEX IF NOT EXISTS idx_chunks_text_fts 
  ON chunks USING gin(to_tsvector('english', text));

-- Functions for updating timestamps
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Triggers for updating timestamps
CREATE TRIGGER update_sources_updated_at 
  BEFORE UPDATE ON sources 
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
