"""Health check endpoints."""

from fastapi import APIRouter

from src.core.config import settings

router = APIRouter()


@router.get(
    "/health",
    summary="Health check",
    description="Returns the health status of the service.",
)
async def health_check() -> dict:
    """
    Basic health check endpoint.

    Returns service name, version, and status.
    """
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@router.get(
    "/health/ready",
    summary="Readiness check",
    description="Checks if the service is ready to handle requests.",
)
async def readiness_check() -> dict:
    """
    Readiness check for Kubernetes/orchestration systems.

    Verifies that all dependencies are available.
    """
    checks = {
        "redis": await _check_redis(),
        "database": await _check_database(),
        "orthanc": await _check_orthanc(),
    }

    all_healthy = all(c["status"] == "ok" for c in checks.values())

    return {
        "ready": all_healthy,
        "checks": checks,
    }


async def _check_redis() -> dict:
    """Check Redis connectivity."""
    try:
        import redis

        client = redis.from_url(settings.redis_url)
        client.ping()
        return {"status": "ok"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


async def _check_database() -> dict:
    """Check database connectivity."""
    # TODO: Implement actual database check
    return {"status": "ok", "message": "Not implemented"}


async def _check_orthanc() -> dict:
    """Check Orthanc connectivity."""
    try:
        import httpx

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{settings.orthanc_url}/system",
                timeout=5.0,
            )
            if response.status_code == 200:
                return {"status": "ok"}
            return {"status": "error", "message": f"HTTP {response.status_code}"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
