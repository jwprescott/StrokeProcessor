"""Celery tasks for processing DICOM studies."""

import asyncio

from celery import Task
from celery.exceptions import SoftTimeLimitExceeded

from src.core.logging import get_logger, setup_logging
from src.processing.pipeline import ProcessingPipeline
from src.worker.celery_app import celery_app

logger = get_logger(__name__)


class ProcessingTask(Task):
    """Base task class with error handling and logging."""

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Called when task fails."""
        logger.error(
            "Task failed",
            task_id=task_id,
            args=args,
            error=str(exc),
        )

    def on_success(self, retval, task_id, args, kwargs):
        """Called when task succeeds."""
        logger.info(
            "Task completed successfully",
            task_id=task_id,
            args=args,
        )

    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Called when task is being retried."""
        logger.warning(
            "Task being retried",
            task_id=task_id,
            args=args,
            error=str(exc),
        )


@celery_app.task(
    bind=True,
    base=ProcessingTask,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    retry_backoff=True,
)
def process_study_task(self, job_id: str) -> dict:
    """
    Celery task to process a DICOM study.

    This task is queued by the webhook handler and executed asynchronously
    by Celery workers.

    Args:
        job_id: The processing job ID

    Returns:
        Dictionary with processing results
    """
    # Set up logging for worker process
    setup_logging()

    logger.info(
        "Starting processing task",
        task_id=self.request.id,
        job_id=job_id,
    )

    pipeline = ProcessingPipeline()

    try:
        # Run the async processing in an event loop
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            job = loop.run_until_complete(pipeline.run_processing(job_id))
        finally:
            loop.close()

        return {
            "job_id": job.job_id,
            "study_uid": job.study_uid,
            "status": job.status.value,
            "result_count": len(job.results),
        }

    except SoftTimeLimitExceeded:
        logger.error(
            "Task exceeded time limit",
            task_id=self.request.id,
            job_id=job_id,
        )
        # Mark job as failed
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(
                pipeline.mark_failed(job_id, "Processing timeout exceeded")
            )
        finally:
            loop.close()
        raise

    except Exception as exc:
        logger.error(
            "Task failed with exception",
            task_id=self.request.id,
            job_id=job_id,
            error=str(exc),
        )
        # Mark job as failed
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(pipeline.mark_failed(job_id, str(exc)))
        finally:
            loop.close()
        raise
