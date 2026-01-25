"""Notification hub for dispatching to multiple consumers."""

from typing import Any

import httpx

from src.core.config import settings
from src.core.logging import get_logger
from src.models.job import ProcessingJob, ProcessingResult
from src.services.firebase_notifier import FirebaseNotifier

logger = get_logger(__name__)


class NotificationHub:
    """
    Central hub for dispatching notifications to multiple consumers.

    Supports:
    - Firebase Cloud Messaging (FCM) for mobile push notifications
    - Webhooks for third-party integrations
    """

    def __init__(self) -> None:
        """Initialize the notification hub."""
        self._firebase: FirebaseNotifier | None = None
        self._webhook_urls: list[str] = settings.notification_webhook_urls

        # Initialize Firebase if credentials are configured
        if settings.firebase_credentials_path and settings.firebase_project_id:
            self._firebase = FirebaseNotifier(
                credentials_path=settings.firebase_credentials_path,
                project_id=settings.firebase_project_id,
            )

    async def notify_processing_complete(
        self,
        job: ProcessingJob,
    ) -> dict[str, Any]:
        """
        Send notifications that processing is complete.

        Args:
            job: The completed processing job

        Returns:
            Dictionary with notification results per channel
        """
        results: dict[str, Any] = {}

        # Build notification payload (NO PHI!)
        payload = self._build_payload(job)

        # Send to Firebase
        if self._firebase:
            try:
                firebase_result = await self._firebase.send_study_notification(payload)
                results["firebase"] = {"status": "sent", "result": firebase_result}
                logger.info(
                    "Firebase notification sent",
                    study_uid=job.study_uid,
                )
            except Exception as e:
                logger.error(
                    "Failed to send Firebase notification",
                    study_uid=job.study_uid,
                    error=str(e),
                )
                results["firebase"] = {"status": "error", "error": str(e)}
        else:
            results["firebase"] = {"status": "not_configured"}

        # Send to webhook URLs
        if self._webhook_urls:
            webhook_results = await self._send_webhooks(payload)
            results["webhooks"] = webhook_results

        return results

    async def notify_processing_failed(
        self,
        job: ProcessingJob,
    ) -> dict[str, Any]:
        """
        Send notifications that processing failed.

        Args:
            job: The failed processing job

        Returns:
            Dictionary with notification results per channel
        """
        results: dict[str, Any] = {}

        payload = {
            "type": "processing_failed",
            "studyUid": job.study_uid,
            "modality": job.modality,
            "error": job.error,
            "timestamp": job.completed_at.isoformat() if job.completed_at else None,
        }

        # For failures, we might want to send to specific alert channels
        if self._webhook_urls:
            webhook_results = await self._send_webhooks(payload)
            results["webhooks"] = webhook_results

        return results

    def _build_payload(self, job: ProcessingJob) -> dict[str, Any]:
        """
        Build notification payload from a processing job.

        IMPORTANT: This payload must NOT contain any PHI.
        Only study UIDs, modality, and processing results are included.
        """
        # Summarize results by plugin
        results_summary = {}
        for result in job.results:
            results_summary[result.plugin] = {
                "status": result.status,
                "confidence": result.confidence,
                "findings": result.findings,
            }

        # Determine if any results are critical (e.g., positive LVO)
        is_critical = any(
            r.status == "positive" and r.confidence and r.confidence > 0.8
            for r in job.results
        )

        return {
            "type": "study_processed",
            "studyUid": job.study_uid,
            "modality": job.modality,
            "processingResults": results_summary,
            "isCritical": is_critical,
            "timestamp": job.completed_at.isoformat() if job.completed_at else None,
        }

    async def _send_webhooks(
        self,
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Send payload to all configured webhook URLs."""
        results = []

        async with httpx.AsyncClient(timeout=10.0) as client:
            for url in self._webhook_urls:
                try:
                    response = await client.post(
                        url,
                        json=payload,
                        headers={"Content-Type": "application/json"},
                    )
                    results.append({
                        "url": url,
                        "status": "sent",
                        "statusCode": response.status_code,
                    })
                    logger.info(
                        "Webhook notification sent",
                        url=url,
                        status_code=response.status_code,
                    )
                except Exception as e:
                    results.append({
                        "url": url,
                        "status": "error",
                        "error": str(e),
                    })
                    logger.error(
                        "Failed to send webhook notification",
                        url=url,
                        error=str(e),
                    )

        return results
