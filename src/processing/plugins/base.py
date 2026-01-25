"""Base class for AI processing plugins."""

from abc import ABC, abstractmethod

from src.models.job import ProcessingResult
from src.services.orthanc_client import OrthancClient


class AIPlugin(ABC):
    """
    Abstract base class for AI processing plugins.

    Plugins implement specific AI algorithms for processing DICOM studies.
    Each plugin declares which modalities it supports and implements the
    processing logic.

    Example:
        class LVODetector(AIPlugin):
            @property
            def name(self) -> str:
                return "lvo_detector"

            @property
            def supported_modalities(self) -> list[str]:
                return ["CT"]

            async def process(self, study_uid, orthanc_client) -> ProcessingResult:
                # Fetch CTA images, run inference, return result
                ...
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """
        Unique name identifier for this plugin.

        This is used in configuration and result reporting.
        """
        ...

    @property
    @abstractmethod
    def supported_modalities(self) -> list[str]:
        """
        List of DICOM modalities this plugin can process.

        Common modalities: CT, MR, CR, US, etc.
        """
        ...

    @property
    def description(self) -> str:
        """Human-readable description of what this plugin does."""
        return ""

    @property
    def version(self) -> str:
        """Plugin version string."""
        return "1.0.0"

    def supports_modality(self, modality: str) -> bool:
        """Check if this plugin supports the given modality."""
        return modality.upper() in [m.upper() for m in self.supported_modalities]

    @abstractmethod
    async def process(
        self,
        study_uid: str,
        orthanc_client: OrthancClient,
    ) -> ProcessingResult:
        """
        Process a DICOM study and return results.

        Args:
            study_uid: The DICOM Study Instance UID
            orthanc_client: Client for fetching DICOM data from Orthanc

        Returns:
            ProcessingResult with status, findings, confidence, etc.

        Raises:
            Exception: If processing fails
        """
        ...

    async def validate_study(
        self,
        study_uid: str,
        orthanc_client: OrthancClient,
    ) -> tuple[bool, str | None]:
        """
        Validate that a study is suitable for this plugin.

        Override this to add custom validation (e.g., check for specific
        series types, minimum number of slices, etc.).

        Args:
            study_uid: The DICOM Study Instance UID
            orthanc_client: Client for fetching DICOM data

        Returns:
            Tuple of (is_valid, error_message)
        """
        return True, None
