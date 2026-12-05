"""Persist an observed session expiry and its audit event in one transaction."""

from datetime import datetime

from fastapi import Request
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.identity import UserSession
from app.services.audit import record_event


def session_expired(db: Session, request: Request, session: UserSession, now: datetime) -> bool:
    if session.revoked_at:
        return True
    if now < min(session.absolute_expires_at, session.idle_expires_at):
        return False
    revoked = db.scalar(
        update(UserSession)
        .where(UserSession.id == session.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
        .returning(UserSession.id)
    )
    if revoked:
        record_event(
            db,
            request,
            "authentication.session_expired",
            "expired",
            actor_user_id=session.user_id,
            details={"reason": "absolute" if now >= session.absolute_expires_at else "idle"},
        )
    db.commit()
    return True
