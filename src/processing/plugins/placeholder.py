"""Placeholder AI plugin for testing the processing pipeline."""

import asyncio
import random

from src.core.logging import get_logger
from src.models.job import ProcessingResult
from src.processing.plugins.base import AIPlugin
from src.services.orthanc_client import OrthancClient

logger = get_logger(__name__)


class PlaceholderPlugin(AIPlugin):
    """
    Placeholder plugin for testing the processing pipeline.

    This plugin simulates AI processing by:
    1. Fetching study metadata from Orthanc
    2. Waiting a configurable delay (simulating inference time)
    3. Returning mock results

    Use this to test the full pipeline before integrating real AI models.
    """

    def __init__(
        self,
        processing_delay: float = 2.0,
        simulate_findings: bool = True,
    ) -> None:
        """
        Initialize the placeholder plugin.

        Args:
            processing_delay: Seconds to wait (simulating inference)
            simulate_findings: Whether to randomly generate mock findings
        """
        self.processing_delay = processing_delay
        self.simulate_findings = simulate_findings

    @property
    def name(self) -> str:
        return "placeholder"

    @property
    def supported_modalities(self) -> list[str]:
        # Supports all modalities for testing
        return ["CT", "MR", "CR", "US", "XA", "PT", "NM"]

    @property
    def description(self) -> str:
        return "Placeholder plugin for testing the processing pipeline"

    @property
    def version(self) -> str:
        return "1.0.0"

    async def process(
        self,
        study_uid: str,
        orthanc_client: OrthancClient,
    ) -> ProcessingResult:
        """
        Process a study with mock AI analysis.

        This fetches real metadata from Orthanc but returns simulated results.
        """
        logger.info(
            "Placeholder plugin processing study",
            study_uid=study_uid,
            delay=self.processing_delay,
        )

        # Fetch study metadata to verify connectivity
        try:
            series_list = await orthanc_client.get_series(study_uid)
            series_count = len(series_list)
            logger.debug(
                "Fetched study series",
                study_uid=study_uid,
                series_count=series_count,
            )
        except Exception as e:
            logger.warning(
                "Could not fetch study metadata, continuing with mock processing",
                study_uid=study_uid,
                error=str(e),
            )
            series_count = 0

        # Simulate processing delay
        await asyncio.sleep(self.processing_delay)

        # Generate mock results
        if self.simulate_findings:
            result = self._generate_mock_result(series_count)
        else:
            result = ProcessingResult(
                plugin=self.name,
                status="processed",
                message="Study processed successfully (placeholder)",
            )

        logger.info(
            "Placeholder plugin completed",
            study_uid=study_uid,
            status=result.status,
        )

        return result

    def _generate_mock_result(self, series_count: int) -> ProcessingResult:
        """Generate random mock results for testing."""
        # Randomly decide if this is a "positive" finding (10% chance)
        is_positive = random.random() < 0.1

        if is_positive:
            return ProcessingResult(
                plugin=self.name,
                status="positive",
                confidence=random.uniform(0.75, 0.95),
                findings=[
                    "Mock finding: Simulated abnormality detected",
                    f"Analyzed {series_count} series",
                ],
                message="PLACEHOLDER: This is a simulated positive finding for testing",
                metadata={
                    "simulated": True,
                    "series_analyzed": series_count,
                },
            )
        else:
            return ProcessingResult(
                plugin=self.name,
                status="negative",
                confidence=random.uniform(0.85, 0.99),
                findings=[
                    f"Analyzed {series_count} series",
                    "No abnormalities detected (simulated)",
                ],
                message="PLACEHOLDER: This is a simulated negative result for testing",
                metadata={
                    "simulated": True,
                    "series_analyzed": series_count,
                },
            )
