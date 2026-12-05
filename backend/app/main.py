"""FastAPI application entry point."""

import logging
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

from app.api.v1.auth import router as auth_router
from app.api.v1.router import router as api_v1_router
from app.core.config import get_settings
from app.core.exceptions import install_exception_handlers
from app.core.logging import configure_logging
from app.core.rate_limit import SlidingWindowLimiter
from app.db.session import dispose_database
from app.middleware.request_id import RequestIdMiddleware

SERVICE_NAME = "CHIETA Data Lab API"
API_VERSION = "0.2.0"


class RootResponse(BaseModel):
    service: str
    version: str
    environment: str
    apiBase: str


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    _app.state.login_limiter = SlidingWindowLimiter()
    logging.getLogger(__name__).info("API process started")
    yield
    dispose_database()
    logging.getLogger(__name__).info("API process stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=SERVICE_NAME,
        version=API_VERSION,
        description="Versioned API foundations for the CHIETA Data Lab.",
        servers=[{"url": "/", "description": "Current API origin"}],
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
        lifespan=lifespan,
    )
    application.add_middleware(RequestIdMiddleware)
    session_secret = (
        settings.session_secret.get_secret_value()
        if settings.session_secret
        else secrets.token_urlsafe(48)
    )
    application.add_middleware(
        SessionMiddleware,
        secret_key=session_secret,
        session_cookie="chieta_oidc_state",
        max_age=600,
        same_site="lax",
        https_only=settings.environment in {"staging", "production"},
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Accept", "Content-Type", "X-CSRF-Token"],
        expose_headers=["X-Request-ID"],
    )
    install_exception_handlers(application)
    application.include_router(api_v1_router)
    application.include_router(auth_router, prefix="/api/v1")

    @application.get("/", response_model=RootResponse, tags=["Service"])
    async def get_root() -> RootResponse:
        return RootResponse(
            service=SERVICE_NAME,
            version=API_VERSION,
            environment=settings.environment,
            apiBase="/api/v1",
        )

    return application


app = create_app()
