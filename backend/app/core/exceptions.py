"""RFC 7807-style error response handling."""

import logging
from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


def problem_response(
    request: Request,
    *,
    status: int,
    title: str,
    detail: str,
    code: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    trace_id = getattr(request.state, "trace_id", "unavailable")
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        headers=headers,
        content={
            "type": "about:blank",
            "title": title,
            "status": status,
            "detail": detail,
            "code": code,
            "traceId": trace_id,
        },
    )


async def validation_error_handler(
    request: Request, _error: RequestValidationError
) -> JSONResponse:
    return problem_response(
        request,
        status=422,
        title="Request validation failed",
        detail="The supplied request is invalid.",
        code="VALIDATION_ERROR",
    )


async def http_error_handler(request: Request, error: StarletteHTTPException) -> JSONResponse:
    messages = {
        400: ("Bad request", "The request could not be processed.", "BAD_REQUEST"),
        401: ("Authentication required", "The request requires authentication.", "UNAUTHORIZED"),
        403: ("Forbidden", "The requested operation is not available.", "FORBIDDEN"),
        409: ("Conflict", "The requested operation conflicts with the current state.", "CONFLICT"),
        404: ("Resource not found", "The requested resource was not found.", "NOT_FOUND"),
        405: ("Method not allowed", "The request method is not supported.", "METHOD_NOT_ALLOWED"),
        423: ("Temporarily locked", "The requested operation is temporarily locked.", "LOCKED"),
        429: ("Too many requests", "Try again after a short wait.", "RATE_LIMITED"),
        503: (
            "Service unavailable",
            "A required service is not configured or available.",
            "SERVICE_UNAVAILABLE",
        ),
    }
    title, detail, code = messages.get(
        error.status_code,
        ("Request failed", "The request could not be processed.", "HTTP_ERROR"),
    )
    detail_value = error.detail
    if isinstance(detail_value, dict):
        code = str(detail_value.get("code", code))
        detail_value = detail_value.get("message", detail_value)
    return problem_response(
        request,
        status=error.status_code,
        title=title,
        detail=str(detail_value),
        code=code,
        headers=error.headers,
    )


async def unhandled_error_handler(request: Request, error: Exception) -> JSONResponse:
    logger.error("Unhandled request error", exc_info=error)
    return problem_response(
        request,
        status=500,
        title="Internal server error",
        detail="The request could not be completed.",
        code="INTERNAL_SERVER_ERROR",
    )


async def database_error_handler(request: Request, _error: SQLAlchemyError) -> JSONResponse:
    logger.exception("Database request failed")
    return problem_response(
        request,
        status=503,
        title="Database unavailable",
        detail="The database operation could not be completed.",
        code="DATABASE_UNAVAILABLE",
    )


def install_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(SQLAlchemyError, database_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
