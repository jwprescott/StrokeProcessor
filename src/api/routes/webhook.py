"""Webhook endpoints for receiving notifications from Orthanc."""

from fastapi import APIRouter, BackgroundTasks, status

from src.api.deps import ApiKeyDep
from src.core.logging import get_logger
from src.models.job import WebhookResponse
from src.models.study import StableStudyWebhook
from src.processing.pipeline import ProcessingPipeline

router = APIRouter()
logger = get_logger(__name__)


@router.post(
    "/orthanc/stable-study",
    response_model=WebhookResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Handle stable study webhook from Orthanc",
    description="Receives notification when a DICOM study becomes stable in Orthanc and queues it for processing.",
)
async def handle_stable_study(
    payload: StableStudyWebhook,
    background_tasks: BackgroundTasks,
    _: ApiKeyDep,
) -> WebhookResponse:
    """
    Handle the OnStableStudy webhook from Orthanc.

    This endpoint is called by Orthanc's Lua script when a study has been
    fully received and is stable (no new instances for the configured time).

    The study is queued for background processing, and a job ID is returned
    immediately.
    """
    logger.info(
        "Received stable study webhook",
        study_uid=payload.study_uid,
        modality=payload.modality,
        series_count=payload.series_count,
    )

    # Queue the processing task
    pipeline = ProcessingPipeline()
    job_id = pipeline.queue_study(
        study_uid=payload.study_uid,
        orthanc_id=payload.orthanc_id,
        modality=payload.modality,
        webhook_data=payload.model_dump(by_alias=True),
    )

    logger.info(
        "Study queued for processing",
        study_uid=payload.study_uid,
        job_id=job_id,
    )

    return WebhookResponse(job_id=job_id, status="queued")
