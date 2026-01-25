"""Firebase Cloud Messaging (FCM) notification service."""

from typing import Any

from src.core.logging import get_logger

logger = get_logger(__name__)


class FirebaseNotifier:
    """
    Send push notifications via Firebase Cloud Messaging.

    This integrates with the existing StrokeApp Firebase backend
    to send notifications when studies are processed.
    """

    def __init__(
        self,
        credentials_path: str,
        project_id: str,
    ) -> None:
        """
        Initialize Firebase Admin SDK.

        Args:
            credentials_path: Path to Firebase service account JSON file
            project_id: Firebase project ID
        """
        self.project_id = project_id
        self._app = None

        try:
            import firebase_admin
            from firebase_admin import credentials

            # Check if already initialized
            try:
                self._app = firebase_admin.get_app()
            except ValueError:
                # Not initialized, create new app
                cred = credentials.Certificate(credentials_path)
                self._app = firebase_admin.initialize_app(cred, {
                    "projectId": project_id,
                })

            logger.info("Firebase Admin SDK initialized", project_id=project_id)
        except Exception as e:
            logger.error(
                "Failed to initialize Firebase Admin SDK",
                error=str(e),
            )
            raise

    async def send_study_notification(
        self,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Send a study processed notification to all registered devices.

        Args:
            payload: Notification payload (must not contain PHI)

        Returns:
            Dictionary with send results
        """
        from firebase_admin import firestore, messaging

        # Get all registered FCM tokens from Firestore
        db = firestore.client()
        tokens_ref = db.collection("fcmTokens")
        tokens_docs = tokens_ref.stream()

        tokens = []
        for doc in tokens_docs:
            data = doc.to_dict()
            if data and "token" in data:
                tokens.append(data["token"])

        if not tokens:
            logger.warning("No FCM tokens registered, skipping notification")
            return {"sent": 0, "failed": 0, "message": "No tokens registered"}

        # Build FCM message
        # Determine notification content based on results
        is_critical = payload.get("isCritical", False)
        modality = payload.get("modality", "Unknown")
        study_uid = payload.get("studyUid", "")

        if is_critical:
            title = f"URGENT: {modality} Study Ready"
            body = "Critical finding detected - immediate review recommended"
            priority = "high"
        else:
            title = f"New {modality} Study Processed"
            body = "Study is ready for review"
            priority = "normal"

        # Create multicast message
        message = messaging.MulticastMessage(
            tokens=tokens,
            notification=messaging.Notification(
                title=title,
                body=body,
            ),
            data={
                "type": payload.get("type", "study_processed"),
                "studyUid": study_uid,
                "modality": modality,
                "isCritical": str(is_critical).lower(),
            },
            android=messaging.AndroidConfig(
                priority=priority,
                notification=messaging.AndroidNotification(
                    channel_id="study_alerts",
                    priority="max" if is_critical else "high",
                ),
            ),
            apns=messaging.APNSConfig(
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        alert=messaging.ApsAlert(
                            title=title,
                            body=body,
                        ),
                        sound="default",
                        badge=1,
                    ),
                ),
            ),
        )

        # Send to all devices
        response = messaging.send_each_for_multicast(message)

        logger.info(
            "FCM multicast sent",
            success_count=response.success_count,
            failure_count=response.failure_count,
        )

        # Clean up invalid tokens
        if response.failure_count > 0:
            await self._cleanup_invalid_tokens(tokens, response.responses, db)

        return {
            "sent": response.success_count,
            "failed": response.failure_count,
        }

    async def _cleanup_invalid_tokens(
        self,
        tokens: list[str],
        responses: list,
        db: Any,
    ) -> None:
        """Remove invalid/expired tokens from Firestore."""
        from firebase_admin import messaging

        for idx, resp in enumerate(responses):
            if not resp.success:
                error = resp.exception
                # Check if token is invalid
                if isinstance(error, messaging.UnregisteredError):
                    # Find and delete the token document
                    token = tokens[idx]
                    tokens_ref = db.collection("fcmTokens")
                    query = tokens_ref.where("token", "==", token).limit(1)
                    docs = query.stream()

                    for doc in docs:
                        doc.reference.delete()
                        logger.info("Removed invalid FCM token", token_prefix=token[:20])
