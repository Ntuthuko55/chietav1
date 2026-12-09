"""Server-side session, onboarding and permission dependencies."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import token_digest
from app.db.session import get_db
from app.models.identity import (
    Permission,
    Role,
    RolePermission,
    User,
    UserRole,
    UserSession,
)
from app.services.audit import record_event
from app.services.onboarding import onboarding_status
from app.services.sessions import session_expired

DbSession = Annotated[Session, Depends(get_db)]


@dataclass(frozen=True)
class Actor:
    user: User
    session: UserSession
    roles: tuple[Role, ...]
    permissions: frozenset[str]


def _auth_error(
    status_code: int,
    code: str,
    detail: str,
) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": detail})


def current_actor(request: Request, response: Response, db: DbSession) -> Actor:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise _auth_error(401, "AUTH_REQUIRED", "Sign in to continue.")
    db_session = db.scalar(
        select(UserSession).where(UserSession.token_hash == token_digest(raw_token))
    )
    now = datetime.now(UTC)
    if not db_session or session_expired(db, request, db_session, now):
        raise _auth_error(401, "SESSION_EXPIRED", "Your session has expired. Sign in again.")
    user = db.get(User, db_session.user_id)
    if not user or user.status != "active":
        db_session.revoked_at = now
        db.commit()
        raise _auth_error(403, "ACCOUNT_DISABLED", "This account cannot access the Data Lab.")
    if not db_session.mfa_verified:
        raise _auth_error(403, "MFA_REQUIRED", "Complete multi-factor verification to continue.")

    role_rows = list(
        db.scalars(
            select(Role)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id)
            .order_by(Role.name)
        ).all()
    )
    permission_roles = role_rows
    if db_session.active_role_id:
        active_role = next(
            (role for role in role_rows if role.id == db_session.active_role_id), None
        )
        if active_role is None:
            db_session.revoked_at = now
            db.commit()
            raise _auth_error(
                401,
                "SESSION_EXPIRED",
                "Your role assignment changed. Sign in again.",
            )
        else:
            permission_roles = [active_role]

    if permission_roles:
        role_ids = [role.id for role in permission_roles]
        permission_codes = frozenset(
            db.scalars(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(RolePermission.role_id.in_(role_ids))
            ).all()
        )
    else:
        permission_codes = frozenset()

    idle_minutes = settings.session_idle_minutes
    if any(role.code == "administrator" for role in role_rows):
        idle_minutes = settings.admin_idle_minutes
    db_session.last_seen_at = now
    db_session.idle_expires_at = min(
        now + timedelta(minutes=idle_minutes), db_session.absolute_expires_at
    )
    db.commit()
    from app.api.v1.auth import _session_cookie

    _session_cookie(
        response,
        request,
        raw_token,
        request.cookies.get(settings.csrf_cookie_name, ""),
        max(1, int((db_session.idle_expires_at - now).total_seconds())),
    )
    return Actor(
        user=user, session=db_session, roles=tuple(role_rows), permissions=permission_codes
    )


def require_permission(permission: str):
    def dependency(request: Request, response: Response, db: DbSession) -> Actor:
        actor = current_actor(request, response, db)
        if permission not in actor.permissions:
            record_event(
                db,
                request,
                "permission.denied",
                "denied",
                actor_user_id=actor.user.id,
                details={"permission": permission},
            )
            db.commit()
            raise _auth_error(403, "PERMISSION_DENIED", "You do not have access to this resource.")
        return actor

    return dependency


def require_onboarded(actor: Annotated[Actor, Depends(current_actor)], db: DbSession) -> Actor:
    status = onboarding_status(db, actor.user, actor.session.auth_method)
    if status == "configuration_required":
        raise _auth_error(
            503, "POLICY_CONFIGURATION_REQUIRED", "Required onboarding policies are unavailable."
        )
    if status == "required":
        raise _auth_error(403, "ONBOARDING_REQUIRED", "Complete first-time onboarding to continue.")
    return actor


OnboardedActor = Annotated[Actor, Depends(require_onboarded)]
WorkspaceActor = Annotated[Actor, Depends(require_permission("workspace:read"))]
