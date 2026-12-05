"""Audit event persistence that accepts only explicitly supplied safe metadata."""

from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from app.models.identity import AuditEvent


def record_event(
    db: Session,
    request: Request,
    event_code: str,
    outcome: str,
    *,
    actor_user_id: UUID | None = None,
    target_user_id: UUID | None = None,
    details: dict[str, object] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        actor_user_id=actor_user_id,
        target_user_id=target_user_id,
        event_code=event_code,
        outcome=outcome,
        correlation_id=getattr(request.state, "trace_id", None),
        details=details or {},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:512] or None,
    )
    db.add(event)
    return event
