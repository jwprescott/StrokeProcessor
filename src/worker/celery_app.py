"""Celery application configuration."""

from celery import Celery

from src.core.config import settings

# Create Celery app
celery_app = Celery(
    "stroke_processor",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["src.worker.tasks"],
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,

    # Task execution settings
    task_acks_late=True,  # Acknowledge after task completes
    task_reject_on_worker_lost=True,
    task_time_limit=settings.processing_timeout,  # Hard limit
    task_soft_time_limit=settings.processing_timeout - 30,  # Soft limit (allows cleanup)

    # Worker settings
    worker_prefetch_multiplier=1,  # Process one task at a time
    worker_concurrency=2,  # Number of concurrent workers

    # Result settings
    result_expires=3600,  # Results expire after 1 hour

    # Retry settings
    task_default_retry_delay=60,  # 1 minute between retries
    task_max_retries=3,

    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
)

# Task routes (optional, for when we have multiple queues)
celery_app.conf.task_routes = {
    "src.worker.tasks.process_study_task": {"queue": "processing"},
}

# Default queue
celery_app.conf.task_default_queue = "processing"
