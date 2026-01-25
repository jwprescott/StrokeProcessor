"""Status endpoints for querying processing status."""

from fastapi import APIRouter, HTTPException, status

from src.core.logging import get_logger
from src.models.job import JobStatus, ProcessingStatusResponse
from src.processing.pipeline import ProcessingPipeline

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/{study_uid}/status",
    response_model=ProcessingStatusResponse,
    summary="Get processing status for a study",
    description="Returns the current processing status and results for a DICOM study.",
)
async def get_study_status(study_uid: str) -> ProcessingStatusResponse:
    """
    Get the processing status for a study.

    Returns the current status (queued, processing, completed, failed)
    along with any processing results from AI plugins.
    """
    logger.debug("Getting status for study", study_uid=study_uid)

    pipeline = ProcessingPipeline()
    job = pipeline.get_job_by_study(study_uid)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No processing job found for study {study_uid}",
        )

    return ProcessingStatusResponse(
        study_uid=job.study_uid,
        status=job.status,
        queued_at=job.queued_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        results=job.results,
        error=job.error,
    )


@router.get(
    "/{study_uid}/results",
    summary="Get processing results for a study",
    description="Returns only the AI processing results for a completed study.",
)
async def get_study_results(study_uid: str) -> dict:
    """
    Get the processing results for a study.

    Returns only the results if processing is complete. Returns 202 if
    still processing, or 404 if not found.
    """
    pipeline = ProcessingPipeline()
    job = pipeline.get_job_by_study(study_uid)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No processing job found for study {study_uid}",
        )

    if job.status == JobStatus.QUEUED or job.status == JobStatus.PROCESSING:
        raise HTTPException(
            status_code=status.HTTP_202_ACCEPTED,
            detail="Study is still being processed",
            headers={"Retry-After": "10"},
        )

    if job.status == JobStatus.FAILED:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Processing failed: {job.error}",
        )

    return {
        "studyUid": job.study_uid,
        "results": [r.model_dump() for r in job.results],
    }
