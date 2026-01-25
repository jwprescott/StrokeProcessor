"""Orthanc DICOMweb client for fetching DICOM data."""

from typing import Any

import httpx

from src.core.logging import get_logger

logger = get_logger(__name__)


class OrthancClient:
    """Client for interacting with Orthanc PACS via DICOMweb and REST APIs."""

    def __init__(
        self,
        base_url: str,
        username: str | None = None,
        password: str | None = None,
        timeout: int = 30,
    ) -> None:
        """
        Initialize the Orthanc client.

        Args:
            base_url: Orthanc server URL (e.g., http://localhost:8042)
            username: Optional username for authentication
            password: Optional password for authentication
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        # Set up authentication if provided
        self._auth = None
        if username and password:
            self._auth = (username, password)

    async def _get(self, path: str, **kwargs: Any) -> httpx.Response:
        """Make a GET request to Orthanc."""
        async with httpx.AsyncClient(auth=self._auth, timeout=self.timeout) as client:
            url = f"{self.base_url}{path}"
            response = await client.get(url, **kwargs)
            response.raise_for_status()
            return response

    async def _post(self, path: str, **kwargs: Any) -> httpx.Response:
        """Make a POST request to Orthanc."""
        async with httpx.AsyncClient(auth=self._auth, timeout=self.timeout) as client:
            url = f"{self.base_url}{path}"
            response = await client.post(url, **kwargs)
            response.raise_for_status()
            return response

    async def test_connection(self) -> bool:
        """Test connectivity to Orthanc."""
        try:
            response = await self._get("/system")
            return response.status_code == 200
        except Exception as e:
            logger.error("Failed to connect to Orthanc", error=str(e))
            return False

    async def get_system_info(self) -> dict[str, Any]:
        """Get Orthanc system information."""
        response = await self._get("/system")
        return response.json()

    # DICOMweb QIDO-RS endpoints

    async def get_studies(self) -> list[dict[str, Any]]:
        """Get all studies via DICOMweb QIDO-RS."""
        response = await self._get(
            "/dicom-web/studies",
            headers={"Accept": "application/dicom+json"},
        )
        return response.json()

    async def get_study(self, study_uid: str) -> dict[str, Any]:
        """Get study metadata via DICOMweb."""
        response = await self._get(
            f"/dicom-web/studies/{study_uid}/metadata",
            headers={"Accept": "application/dicom+json"},
        )
        data = response.json()
        return data[0] if data else {}

    async def get_series(self, study_uid: str) -> list[dict[str, Any]]:
        """Get all series for a study via DICOMweb."""
        response = await self._get(
            f"/dicom-web/studies/{study_uid}/series",
            headers={"Accept": "application/dicom+json"},
        )
        return response.json()

    async def get_instances(
        self,
        study_uid: str,
        series_uid: str,
    ) -> list[dict[str, Any]]:
        """Get all instances for a series via DICOMweb."""
        response = await self._get(
            f"/dicom-web/studies/{study_uid}/series/{series_uid}/instances",
            headers={"Accept": "application/dicom+json"},
        )
        return response.json()

    # DICOMweb WADO-RS endpoints

    async def get_instance_frames(
        self,
        study_uid: str,
        series_uid: str,
        instance_uid: str,
        frame_numbers: list[int] | None = None,
    ) -> bytes:
        """
        Get pixel data for an instance via DICOMweb WADO-RS.

        Args:
            study_uid: Study Instance UID
            series_uid: Series Instance UID
            instance_uid: SOP Instance UID
            frame_numbers: Optional list of frame numbers (1-indexed)

        Returns:
            Raw pixel data bytes
        """
        if frame_numbers:
            frames = ",".join(str(f) for f in frame_numbers)
            path = f"/dicom-web/studies/{study_uid}/series/{series_uid}/instances/{instance_uid}/frames/{frames}"
        else:
            path = f"/dicom-web/studies/{study_uid}/series/{series_uid}/instances/{instance_uid}"

        response = await self._get(
            path,
            headers={"Accept": "multipart/related; type=application/octet-stream"},
        )
        return response.content

    async def get_rendered_frame(
        self,
        study_uid: str,
        series_uid: str,
        instance_uid: str,
        frame_number: int = 1,
    ) -> bytes:
        """Get a rendered (JPEG/PNG) frame for an instance."""
        response = await self._get(
            f"/dicom-web/studies/{study_uid}/series/{series_uid}/instances/{instance_uid}/frames/{frame_number}/rendered",
            headers={"Accept": "image/jpeg"},
        )
        return response.content

    # Orthanc REST API (non-DICOMweb)

    async def get_study_by_orthanc_id(self, orthanc_id: str) -> dict[str, Any]:
        """Get study details using Orthanc's internal ID."""
        response = await self._get(f"/studies/{orthanc_id}")
        return response.json()

    async def get_study_instance_uid(self, orthanc_id: str) -> str:
        """Get the DICOM Study Instance UID from Orthanc's internal ID."""
        study = await self.get_study_by_orthanc_id(orthanc_id)
        return study.get("MainDicomTags", {}).get("StudyInstanceUID", "")

    async def download_instance(
        self,
        study_uid: str,
        series_uid: str,
        instance_uid: str,
    ) -> bytes:
        """Download a DICOM instance as raw bytes."""
        # Use WADO-URI for downloading full DICOM files
        response = await self._get(
            "/wado",
            params={
                "requestType": "WADO",
                "studyUID": study_uid,
                "seriesUID": series_uid,
                "objectUID": instance_uid,
                "contentType": "application/dicom",
            },
        )
        return response.content
