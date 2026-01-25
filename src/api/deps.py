"""FastAPI dependencies for dependency injection."""

from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from src.core.config import settings
from src.services.orthanc_client import OrthancClient


async def get_orthanc_client() -> OrthancClient:
    """Get an Orthanc client instance."""
    return OrthancClient(
        base_url=settings.orthanc_url,
        username=settings.orthanc_username,
        password=settings.orthanc_password,
        timeout=settings.orthanc_timeout,
    )


async def verify_api_key(
    x_api_key: Annotated[str | None, Header()] = None,
) -> None:
    """
    Verify the API key if one is configured.

    If no API key is configured in settings, all requests are allowed.
    """
    if settings.api_key is None:
        return

    if x_api_key is None or x_api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )


# Type aliases for cleaner dependency injection
OrthancClientDep = Annotated[OrthancClient, Depends(get_orthanc_client)]
ApiKeyDep = Annotated[None, Depends(verify_api_key)]
