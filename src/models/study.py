"""Study-related data models."""

from datetime import datetime

from pydantic import BaseModel, Field


class StableStudyWebhook(BaseModel):
    """Webhook payload received from Orthanc when a study becomes stable."""

    study_uid: str = Field(alias="studyUid", description="DICOM Study Instance UID")
    orthanc_id: str = Field(alias="orthancId", description="Orthanc internal study ID")
    modality: str = Field(description="Primary modality (CT, MR, etc.)")
    description: str | None = Field(
        default=None,
        description="Study description (should not contain PHI)",
    )
    study_date: str | None = Field(
        alias="studyDate",
        default=None,
        description="Study date in YYYYMMDD format",
    )
    timestamp: datetime = Field(description="When the study became stable")
    series_count: int = Field(alias="seriesCount", description="Number of series in the study")

    class Config:
        populate_by_name = True


class StudyMetadata(BaseModel):
    """Metadata about a DICOM study retrieved from Orthanc."""

    study_uid: str
    orthanc_id: str
    modality: str
    description: str | None = None
    study_date: str | None = None
    series_count: int = 0
    instance_count: int = 0

    # Computed from DICOM tags (no PHI)
    body_part: str | None = None
    protocol_name: str | None = None
