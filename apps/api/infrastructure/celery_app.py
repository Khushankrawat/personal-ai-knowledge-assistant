from celery import Celery
from infrastructure.config import settings

# Create Celery app
celery_app = Celery(
    "ai-knowledge-assistant",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["tasks.ingest", "tasks.embedding", "tasks.indexing"]
)

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)

# Optional configuration for better performance
celery_app.conf.update(
    worker_hijack_root_logger=False,
    worker_log_color=False,
)
