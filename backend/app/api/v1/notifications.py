"""Per-user in-app notification and notification-preference endpoints."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select

from app.api.dependencies import Actor, DbSession, OnboardedActor
from app.api.v1.auth import onboarded_csrf_actor
from app.models.identity import Notification, NotificationPreference
from app.schemas.identity import NotificationPreferenceUpdate, NotificationUpdate
from app.services.audit import record_event

router = APIRouter(tags=["Notifications"])


@router.get("/notifications")
def list_notifications(
    actor: OnboardedActor,
    db: DbSession,
    category: str | None = None,
    unread: bool = False,
    limit: int = 30,
    offset: int = 0,
) -> dict[str, object]:
    if "notifications:read" not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "PAGINATION_INVALID",
                "message": "Use a page size from 1 to 100 and a non-negative offset.",
            },
        )
    query = select(Notification).where(Notification.user_id == actor.user.id)
    if category:
        query = query.where(Notification.category == category)
    if unread:
        query = query.where(Notification.read_at.is_(None))
    rows = db.scalars(
        query.order_by(Notification.created_at.desc()).limit(limit).offset(offset)
    ).all()
    unread_count = (
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == actor.user.id,
                Notification.read_at.is_(None),
            )
        )
        or 0
    )
    return {
        "items": [
            {
                "id": item.id,
                "category": item.category,
                "title": item.title,
                "body": item.body,
                "route": item.route,
                "read_at": item.read_at,
                "created_at": item.created_at,
            }
            for item in rows
        ],
        "unread_count": int(unread_count),
        "limit": limit,
        "offset": offset,
    }


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, int]:
    if "notifications:update" not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    now = datetime.now(UTC)
    count = (
        db.query(Notification)
        .filter(
            Notification.user_id == actor.user.id,
            Notification.read_at.is_(None),
        )
        .update({Notification.read_at: now}, synchronize_session=False)
    )
    record_event(
        db,
        request,
        "notification.read_all",
        "success",
        actor_user_id=actor.user.id,
        details={"count": int(count)},
    )
    db.commit()
    return {"updated": int(count)}


@router.patch("/notifications/{notification_id}")
def update_notification(
    notification_id: UUID,
    body: NotificationUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    if "notifications:update" not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    item = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == actor.user.id,
        )
    )
    if not item:
        raise HTTPException(
            status_code=404,
            detail={"code": "NOTIFICATION_NOT_FOUND", "message": "The notification was not found."},
        )
    item.read_at = datetime.now(UTC) if body.read else None
    record_event(
        db,
        request,
        "notification.read_state_changed",
        "success",
        actor_user_id=actor.user.id,
        details={"notification_id": str(item.id), "read": body.read},
    )
    db.commit()
    return {"id": item.id, "read_at": item.read_at}


@router.get("/me/notification-preferences")
def get_notification_preferences(actor: OnboardedActor, db: DbSession) -> list[dict[str, object]]:
    if "notifications:read" not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    rows = db.scalars(
        select(NotificationPreference).where(NotificationPreference.user_id == actor.user.id)
    ).all()
    defaults = ("validation", "authorisation", "review", "sharing", "security", "system")
    existing = {row.category: row for row in rows}
    return [
        {
            "category": category,
            "in_app_enabled": existing[category].in_app_enabled if category in existing else True,
            "email_enabled": existing[category].email_enabled if category in existing else False,
            "digest_frequency": existing[category].digest_frequency
            if category in existing
            else "immediately",
            "email_delivery_available": False,
            "mandatory": category == "security",
        }
        for category in defaults
    ]


@router.put("/me/notification-preferences")
def update_notification_preferences(
    body: NotificationPreferenceUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(onboarded_csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    if "notifications:update" not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    if body.email_enabled:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "EMAIL_DELIVERY_UNAVAILABLE",
                "message": (
                    "Email delivery is not configured. In-app security notifications "
                    "remain available."
                ),
            },
        )
    preference = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == actor.user.id,
            NotificationPreference.category == body.category,
        )
    )
    if not preference:
        preference = NotificationPreference(user_id=actor.user.id, category=body.category)
        db.add(preference)
    preference.in_app_enabled = True if body.category == "security" else body.in_app_enabled
    preference.email_enabled = False
    preference.digest_frequency = body.digest_frequency
    record_event(
        db,
        request,
        "notification.preferences_changed",
        "success",
        actor_user_id=actor.user.id,
        details={"category": body.category},
    )
    db.commit()
    return {
        "category": preference.category,
        "in_app_enabled": preference.in_app_enabled,
        "email_enabled": False,
        "email_delivery_available": False,
        "digest_frequency": preference.digest_frequency,
    }


@router.get("/administration/audit")
def read_audit_events(
    actor: OnboardedActor,
    db: DbSession,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, object]:
    if "audit:read" not in actor.permissions:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PERMISSION_DENIED",
                "message": "You do not have access to this resource.",
            },
        )
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "PAGINATION_INVALID",
                "message": "Use a page size from 1 to 100 and a non-negative offset.",
            },
        )
    from app.models.identity import AuditEvent, User

    rows = db.execute(
        select(AuditEvent, User.email)
        .outerjoin(User, User.id == AuditEvent.actor_user_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return {
        "items": [
            {
                "id": event.id,
                "event_code": event.event_code,
                "outcome": event.outcome,
                "actor_email": email,
                "correlation_id": event.correlation_id,
                "created_at": event.created_at,
                "details": event.details,
            }
            for event, email in rows
        ],
        "limit": limit,
        "offset": offset,
    }
