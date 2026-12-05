"""Public application metadata with unimplemented integrations marked clearly."""

from fastapi import APIRouter

from app.core.config import get_settings
from app.db.session import database_status
from app.schemas.health import CapabilityStatus, StatusResponse

router = APIRouter(tags=["Status"])


@router.get("/status", response_model=StatusResponse)
async def get_status() -> StatusResponse:
    settings = get_settings()
    return StatusResponse(
        service="CHIETA Data Lab API",
        version="0.2.0",
        environment=settings.environment,
        apiVersion="v1",
        capabilities=[
            CapabilityStatus(name="database", status=database_status()),
            CapabilityStatus(
                name="authentication",
                status="oidc_configured"
                if settings.oidc_enabled
                else "development_only"
                if settings.local_auth_enabled and settings.environment == "development"
                else "not_configured",
            ),
            CapabilityStatus(
                name="local_password_authentication",
                status="enabled"
                if settings.local_auth_enabled and settings.environment in {"development", "test"}
                else "disabled",
            ),
            CapabilityStatus(name="object_storage", status=settings.storage_backend),
        ],
    )
