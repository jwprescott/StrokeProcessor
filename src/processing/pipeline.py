"""Processing pipeline for orchestrating study analysis."""

import uuid
from datetime import datetime
from typing import Any

from src.core.config import settings
from src.core.logging import get_logger
from src.models.job import JobStatus, ProcessingJob, ProcessingResult
from src.processing.plugins.registry import get_registry
from src.services.notification_hub import NotificationHub
from src.services.orthanc_client import OrthancClient

logger = get_logger(__name__)

# In-memory job storage (replace with database in production)
_jobs: dict[str, ProcessingJob] = {}
_study_to_job: dict[str, str] = {}  # study_uid -> job_id mapping


class ProcessingPipeline:
    """
    Orchestrates the processing of DICOM studies through AI plugins.

    The pipeline:
    1. Receives a study from the webhook
    2. Queues a processing job
    3. Runs applicable AI plugins
    4. Stores results
    5. Dispatches notifications
    """

    def __init__(self) -> None:
        """Initialize the processing pipeline."""
        self._registry = get_registry()
        self._notification_hub = NotificationHub()

    def queue_study(
        self,
        study_uid: str,
        orthanc_id: str,
        modality: str,
        webhook_data: dict[str, Any],
    ) -> str:
        """
        Queue a study for processing.

        Args:
            study_uid: DICOM Study Instance UID
            orthanc_id: Orthanc internal ID
            modality: Study modality
            webhook_data: Original webhook payload

        Returns:
            Job ID for tracking
        """
        # Check if study is already being processed
        if study_uid in _study_to_job:
            existing_job_id = _study_to_job[study_uid]
            existing_job = _jobs.get(existing_job_id)
            if existing_job and existing_job.status in [JobStatus.QUEUED, JobStatus.PROCESSING]:
                logger.info(
                    "Study already queued for processing",
                    study_uid=study_uid,
                    job_id=existing_job_id,
                )
                return existing_job_id

        # Create new job
        job_id = str(uuid.uuid4())
        job = ProcessingJob(
            job_id=job_id,
            study_uid=study_uid,
            orthanc_id=orthanc_id,
            modality=modality,
            status=JobStatus.QUEUED,
            queued_at=datetime.utcnow(),
            webhook_data=webhook_data,
        )

        # Store job
        _jobs[job_id] = job
        _study_to_job[study_uid] = job_id

        logger.info(
            "Study queued for processing",
            job_id=job_id,
            study_uid=study_uid,
            modality=modality,
        )

        # Queue the Celery task
        from src.worker.tasks import process_study_task

        process_study_task.delay(job_id)

        return job_id

    def get_job(self, job_id: str) -> ProcessingJob | None:
        """Get a job by its ID."""
        return _jobs.get(job_id)

    def get_job_by_study(self, study_uid: str) -> ProcessingJob | None:
        """Get a job by study UID."""
        job_id = _study_to_job.get(study_uid)
        if job_id:
            return _jobs.get(job_id)
        return None

    async def run_processing(self, job_id: str) -> ProcessingJob:
        """
        Run the processing pipeline for a job.

        This is called by the Celery worker.
        """
        job = _jobs.get(job_id)
        if not job:
            raise ValueError(f"Job not found: {job_id}")

        logger.info(
            "Starting processing",
            job_id=job_id,
            study_uid=job.study_uid,
            modality=job.modality,
        )

        # Update status
        job.status = JobStatus.PROCESSING
        job.started_at = datetime.utcnow()

        # Create Orthanc client
        orthanc_client = OrthancClient(
            base_url=settings.orthanc_url,
            username=settings.orthanc_username,
            password=settings.orthanc_password,
            timeout=settings.orthanc_timeout,
        )

        # Get applicable plugins
        plugins = self._registry.get_plugins_for_modality(job.modality)

        if not plugins:
            logger.warning(
                "No plugins available for modality",
                modality=job.modality,
                study_uid=job.study_uid,
            )
            job.results.append(
                ProcessingResult(
                    plugin="pipeline",
                    status="skipped",
                    message=f"No plugins available for modality {job.modality}",
                )
            )
        else:
            # Run each applicable plugin
            for plugin in plugins:
                try:
                    logger.info(
                        "Running plugin",
                        plugin=plugin.name,
                        study_uid=job.study_uid,
                    )

                    # Validate study for this plugin
                    is_valid, error_msg = await plugin.validate_study(
                        job.study_uid,
                        orthanc_client,
                    )

                    if not is_valid:
                        job.results.append(
                            ProcessingResult(
                                plugin=plugin.name,
                                status="skipped",
                                message=f"Validation failed: {error_msg}",
                            )
                        )
                        continue

                    # Run processing
                    result = await plugin.process(job.study_uid, orthanc_client)
                    job.results.append(result)

                    logger.info(
                        "Plugin completed",
                        plugin=plugin.name,
                        status=result.status,
                        study_uid=job.study_uid,
                    )

                except Exception as e:
                    logger.error(
                        "Plugin failed",
                        plugin=plugin.name,
                        study_uid=job.study_uid,
                        error=str(e),
                    )
                    job.results.append(
                        ProcessingResult(
                            plugin=plugin.name,
                            status="error",
                            message=str(e),
                        )
                    )

        # Mark as completed
        job.status = JobStatus.COMPLETED
        job.completed_at = datetime.utcnow()

        logger.info(
            "Processing completed",
            job_id=job_id,
            study_uid=job.study_uid,
            result_count=len(job.results),
        )

        # Send notifications
        try:
            await self._notification_hub.notify_processing_complete(job)
        except Exception as e:
            logger.error(
                "Failed to send notifications",
                job_id=job_id,
                error=str(e),
            )

        return job

    async def mark_failed(self, job_id: str, error: str) -> None:
        """Mark a job as failed."""
        job = _jobs.get(job_id)
        if job:
            job.status = JobStatus.FAILED
            job.completed_at = datetime.utcnow()
            job.error = error

            logger.error(
                "Job marked as failed",
                job_id=job_id,
                study_uid=job.study_uid,
                error=error,
            )

            # Send failure notification
            try:
                await self._notification_hub.notify_processing_failed(job)
            except Exception as e:
                logger.error(
                    "Failed to send failure notification",
                    job_id=job_id,
                    error=str(e),
                )
