from prometheus_client import Counter, Histogram, Gauge, start_http_server
from infrastructure.config import settings
from infrastructure.logging import get_logger

logger = get_logger(__name__)

# Metrics
REQUEST_COUNT = Counter('http_requests_total', 'Total HTTP requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('http_request_duration_seconds', 'HTTP request duration')
CHAT_QUERIES = Counter('chat_queries_total', 'Total chat queries', ['status'])
INGESTION_JOBS = Counter('ingestion_jobs_total', 'Total ingestion jobs', ['status'])
DOCUMENTS_PROCESSED = Counter('documents_processed_total', 'Total documents processed')
CHUNKS_CREATED = Counter('chunks_created_total', 'Total chunks created')
EMBEDDING_TIME = Histogram('embedding_duration_seconds', 'Time spent generating embeddings')
RETRIEVAL_TIME = Histogram('retrieval_duration_seconds', 'Time spent on retrieval')
SYNTHESIS_TIME = Histogram('synthesis_duration_seconds', 'Time spent on synthesis')

# Gauges
ACTIVE_CONNECTIONS = Gauge('active_database_connections', 'Active database connections')
QUEUE_SIZE = Gauge('celery_queue_size', 'Celery queue size')
MEMORY_USAGE = Gauge('memory_usage_bytes', 'Memory usage in bytes')

def setup_prometheus():
    """Setup Prometheus metrics server"""
    try:
        start_http_server(settings.PROMETHEUS_PORT)
        logger.info("Prometheus metrics server started", port=settings.PROMETHEUS_PORT)
    except Exception as e:
        logger.error("Failed to start Prometheus server", error=str(e))

def record_request(method: str, endpoint: str, status_code: int, duration: float):
    """Record HTTP request metrics"""
    REQUEST_COUNT.labels(method=method, endpoint=endpoint, status=status_code).inc()
    REQUEST_DURATION.observe(duration)

def record_chat_query(status: str):
    """Record chat query metrics"""
    CHAT_QUERIES.labels(status=status).inc()

def record_ingestion_job(status: str):
    """Record ingestion job metrics"""
    INGESTION_JOBS.labels(status=status).inc()

def record_document_processed():
    """Record document processing"""
    DOCUMENTS_PROCESSED.inc()

def record_chunk_created():
    """Record chunk creation"""
    CHUNKS_CREATED.inc()

def record_embedding_time(duration: float):
    """Record embedding generation time"""
    EMBEDDING_TIME.observe(duration)

def record_retrieval_time(duration: float):
    """Record retrieval time"""
    RETRIEVAL_TIME.observe(duration)

def record_synthesis_time(duration: float):
    """Record synthesis time"""
    SYNTHESIS_TIME.observe(duration)
