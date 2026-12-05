"""Process liveness endpoint."""

from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.health import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def get_health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="healthy",
        service="CHIETA Data Lab API",
        version="0.2.0",
        environment=settings.environment,
    )
