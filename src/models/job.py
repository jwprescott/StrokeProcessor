"""Processing job data models."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    """Status of a processing job."""

    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ProcessingResult(BaseModel):
    """Result from an AI plugin processing."""

    plugin: str = Field(description="Name of the plugin that produced this result")
    status: str = Field(description="Result status: positive, negative, error, skipped")
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Confidence score (0-1) if applicable",
    )
    findings: list[str] = Field(
        default_factory=list,
        description="List of findings/observations",
    )
    message: str | None = Field(
        default=None,
        description="Human-readable message about the result",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional plugin-specific metadata",
    )


class ProcessingJob(BaseModel):
    """A processing job for a DICOM study."""

    job_id: str = Field(description="Unique job identifier (Celery task ID)")
    study_uid: str = Field(description="DICOM Study Instance UID")
    orthanc_id: str = Field(description="Orthanc internal study ID")
    modality: str = Field(description="Study modality")
    status: JobStatus = Field(default=JobStatus.QUEUED, description="Current job status")

    # Timestamps
    queued_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: datetime | None = None
    completed_at: datetime | None = None

    # Results
    results: list[ProcessingResult] = Field(default_factory=list)
    error: str | None = Field(default=None, description="Error message if failed")

    # Metadata
    webhook_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Original webhook payload",
    )


class ProcessingStatusResponse(BaseModel):
    """API response for processing status endpoint."""

    study_uid: str = Field(alias="studyUid")
    status: JobStatus
    queued_at: datetime = Field(alias="queuedAt")
    started_at: datetime | None = Field(alias="startedAt", default=None)
    completed_at: datetime | None = Field(alias="completedAt", default=None)
    results: list[ProcessingResult] = []
    error: str | None = None

    class Config:
        populate_by_name = True


class WebhookResponse(BaseModel):
    """Response when a webhook is received."""

    job_id: str = Field(alias="jobId", description="The queued job ID")
    status: str = Field(default="queued", description="Initial status")

    class Config:
        populate_by_name = True
