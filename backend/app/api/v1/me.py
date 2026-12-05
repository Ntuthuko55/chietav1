"""Authenticated profile, preferences, onboarding and personal-resource APIs."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import Actor, DbSession, current_actor
from app.api.v1.auth import csrf_actor
from app.core.config import get_settings
from app.core.security import hash_password, password_policy_errors, token_digest, verify_password
from app.models.identity import (
    PolicyDocument,
    Role,
    User,
    UserAcknowledgement,
    UserFavourite,
    UserMfaMethod,
    UserPreference,
    UserRecentItem,
    UserRole,
    UserSession,
    UserTrustedDevice,
)
from app.schemas.identity import (
    AcknowledgementRequest,
    PasswordUpdate,
    PolicyResponse,
    PreferenceResponse,
    PreferenceUpdate,
    ProfileResponse,
    RoleContextRequest,
)
from app.services.audit import record_event
from app.services.onboarding import current_policies, onboarding_status, password_change_required

router = APIRouter(prefix="/me", tags=["My account"])


def _preference(db: Session, user: User) -> UserPreference:
    preference = db.get(UserPreference, user.id)
    if preference is None:
        preference = UserPreference(user_id=user.id)
        db.add(preference)
        db.flush()
    return preference


def _roles(db: Session, user_id: UUID) -> list[Role]:
    return list(
        db.scalars(
            select(Role)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id)
        ).all()
    )


@router.get("/profile", response_model=ProfileResponse)
def get_profile(actor: Annotated[Actor, Depends(current_actor)], db: DbSession) -> ProfileResponse:
    roles = _roles(db, actor.user.id)
    active_role = next(
        (role.name for role in roles if role.id == actor.session.active_role_id), None
    )
    has_mfa = (
        db.scalar(
            select(UserMfaMethod.id).where(
                UserMfaMethod.user_id == actor.user.id,
                UserMfaMethod.verified_at.is_not(None),
            )
        )
        is not None
    )
    return ProfileResponse(
        id=actor.user.id,
        email=actor.user.email,
        display_name=actor.user.display_name,
        department=actor.user.department,
        roles=[role.name for role in roles],
        active_role=active_role,
        must_change_password=password_change_required(actor.user, actor.session.auth_method),
        onboarding_required=onboarding_status(db, actor.user, actor.session.auth_method)
        != "complete",
        mfa_enabled=has_mfa,
        account_status=actor.user.status,
    )


@router.get("/permissions")
def get_permissions(actor: Annotated[Actor, Depends(current_actor)]) -> dict[str, object]:
    return {
        "roles": [role.name for role in actor.roles],
        "active_role": next(
            (role.name for role in actor.roles if role.id == actor.session.active_role_id), None
        ),
        "permissions": sorted(actor.permissions),
    }


@router.get("/role-contexts")
def get_role_contexts(
    actor: Annotated[Actor, Depends(current_actor)], db: DbSession
) -> list[dict[str, object]]:
    return [
        {
            "id": role.id,
            "name": role.name,
            "active": role.id == actor.session.active_role_id,
        }
        for role in _roles(db, actor.user.id)
    ]


@router.get("/trusted-devices")
def get_trusted_devices(
    actor: Annotated[Actor, Depends(current_actor)], request: Request, db: DbSession
) -> list[dict[str, object]]:
    raw = request.cookies.get("chieta_trusted_device", "")
    active_hash = token_digest(raw) if raw else None
    rows = db.scalars(
        select(UserTrustedDevice)
        .where(
            UserTrustedDevice.user_id == actor.user.id,
            UserTrustedDevice.revoked_at.is_(None),
            UserTrustedDevice.expires_at > datetime.now(UTC),
        )
        .order_by(UserTrustedDevice.created_at.desc())
    ).all()
    return [
        {
            "id": row.id,
            "created_at": row.created_at,
            "expires_at": row.expires_at,
            "current_device": row.token_hash == active_hash,
        }
        for row in rows
    ]


@router.delete("/trusted-devices/{device_id}", status_code=204)
def revoke_trusted_device(
    device_id: UUID,
    request: Request,
    response: Response,
    actor: Annotated[Actor, Depends(csrf_actor)],
    db: DbSession,
) -> None:
    device = db.scalar(
        select(UserTrustedDevice).where(
            UserTrustedDevice.id == device_id,
            UserTrustedDevice.user_id == actor.user.id,
            UserTrustedDevice.revoked_at.is_(None),
        )
    )
    if not device:
        raise HTTPException(
            status_code=404,
            detail={"code": "DEVICE_NOT_FOUND", "message": "The trusted device was not found."},
        )
    active_token = request.cookies.get("chieta_trusted_device", "")
    if active_token and device.token_hash == token_digest(active_token):
        secure = get_settings().environment in {"production", "staging"}
        response.delete_cookie(
            "chieta_trusted_device", path="/", secure=secure, httponly=True, samesite="lax"
        )
    device.revoked_at = datetime.now(UTC)
    record_event(
        db,
        request,
        "authentication.trusted_device_revoked",
        "success",
        actor_user_id=actor.user.id,
        target_user_id=actor.user.id,
    )
    db.commit()


@router.get("/preferences", response_model=PreferenceResponse)
def get_preferences(
    actor: Annotated[Actor, Depends(current_actor)], db: DbSession
) -> PreferenceResponse:
    preference = _preference(db, actor.user)
    db.commit()
    return PreferenceResponse.model_validate(preference, from_attributes=True)


@router.patch("/preferences", response_model=PreferenceResponse)
def update_preferences(
    body: PreferenceUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(csrf_actor)],
    db: DbSession,
) -> PreferenceResponse:
    preference = _preference(db, actor.user)
    updates = body.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in updates.items():
        setattr(preference, key, value)
    record_event(
        db,
        request,
        "user.preferences_changed",
        "success",
        actor_user_id=actor.user.id,
        target_user_id=actor.user.id,
        details={"fields": sorted(updates.keys())},
    )
    db.commit()
    db.refresh(preference)
    return PreferenceResponse.model_validate(preference, from_attributes=True)


@router.post("/password")
def change_password(
    body: PasswordUpdate,
    request: Request,
    actor: Annotated[Actor, Depends(csrf_actor)],
    db: DbSession,
) -> dict[str, str]:
    if actor.user.auth_source != "local" or actor.session.auth_method != "local":
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PASSWORD_MANAGED_BY_PROVIDER",
                "message": "Use your organisational identity provider to change your password.",
            },
        )
    if body.new_password != body.confirm_password:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "PASSWORD_CONFIRMATION_MISMATCH",
                "message": "The passwords do not match.",
            },
        )
    errors = password_policy_errors(body.new_password)
    if errors:
        raise HTTPException(
            status_code=422, detail={"code": "PASSWORD_POLICY_FAILED", "message": " ".join(errors)}
        )
    history = [actor.user.password_hash, *(actor.user.password_history or [])]
    if any(item and verify_password(body.new_password, item) for item in history[:5]):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "PASSWORD_REUSED",
                "message": "Choose a password you have not used recently.",
            },
        )
    if not actor.user.must_change_password and (
        not body.current_password
        or not verify_password(body.current_password, actor.user.password_hash)
    ):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "CURRENT_PASSWORD_INVALID",
                "message": "The current password is incorrect.",
            },
        )
    old_history = [actor.user.password_hash, *(actor.user.password_history or [])]
    actor.user.password_hash = hash_password(body.new_password)
    actor.user.password_history = [value for value in old_history if value][:5]
    actor.user.password_changed_at = datetime.now(UTC)
    actor.user.must_change_password = False
    db.query(UserSession).filter(
        UserSession.user_id == actor.user.id,
        UserSession.id != actor.session.id,
        UserSession.revoked_at.is_(None),
    ).update({UserSession.revoked_at: datetime.now(UTC)}, synchronize_session=False)
    record_event(
        db,
        request,
        "user.password_changed",
        "success",
        actor_user_id=actor.user.id,
        target_user_id=actor.user.id,
    )
    db.commit()
    return {"status": "password_updated"}


@router.get("/onboarding/policies", response_model=list[PolicyResponse])
def get_onboarding_policies(
    actor: Annotated[Actor, Depends(current_actor)],
    db: DbSession,
) -> list[PolicyResponse]:
    documents = current_policies(db)
    acknowledgements = (
        set(
            db.scalars(
                select(UserAcknowledgement.policy_document_id).where(
                    UserAcknowledgement.user_id == actor.user.id,
                    UserAcknowledgement.policy_document_id.in_(
                        [document.id for document in documents]
                    ),
                )
            ).all()
        )
        if documents
        else set()
    )
    return [
        PolicyResponse(
            id=document.id,
            code=document.code,
            version=document.version,
            title=document.title,
            body=document.body,
            status=document.status,
            acknowledged=document.id in acknowledgements,
        )
        for document in documents
    ]


@router.post("/acknowledgements", status_code=201)
def acknowledge_policy(
    body: AcknowledgementRequest,
    request: Request,
    actor: Annotated[Actor, Depends(csrf_actor)],
    db: DbSession,
) -> dict[str, object]:
    if not body.acknowledged:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "ACKNOWLEDGEMENT_REQUIRED",
                "message": "Confirm the acknowledgement to continue.",
            },
        )
    settings = get_settings()
    document = db.get(PolicyDocument, body.policy_id)
    allowed_status = (
        {"approved", "draft"} if settings.environment == "development" else {"approved"}
    )
    if not document or not document.is_current or document.status not in allowed_status:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "POLICY_NOT_AVAILABLE",
                "message": "The current policy could not be found.",
            },
        )
    existing = db.scalar(
        select(UserAcknowledgement).where(
            UserAcknowledgement.user_id == actor.user.id,
            UserAcknowledgement.policy_document_id == document.id,
        )
    )
    if not existing:
        audit = record_event(
            db,
            request,
            "user.policy_acknowledged",
            "success",
            actor_user_id=actor.user.id,
            target_user_id=actor.user.id,
            details={
                "policy_code": document.code,
                "policy_version": document.version,
                "policy_status": document.status,
            },
        )
        db.flush()
        db.add(
            UserAcknowledgement(
                user_id=actor.user.id,
                policy_document_id=document.id,
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent", "")[:512] or None,
                audit_event_id=audit.id,
            )
        )
    db.commit()
    return {
        "status": "acknowledged",
        "onboarding_required": onboarding_status(db, actor.user, actor.session.auth_method)
        != "complete",
    }


@router.patch("/role-context")
def switch_role_context(
    body: RoleContextRequest,
    request: Request,
    actor: Annotated[Actor, Depends(csrf_actor)],
    db: DbSession,
) -> dict[str, str | None]:
    assigned = {role.id: role for role in _roles(db, actor.user.id)}
    if body.role_id is not None and body.role_id not in assigned:
        record_event(
            db,
            request,
            "authorization.role_context_denied",
            "denied",
            actor_user_id=actor.user.id,
            details={"role_id": str(body.role_id)},
        )
        db.commit()
        raise HTTPException(
            status_code=403,
            detail={
                "code": "ROLE_NOT_ASSIGNED",
                "message": "You can only use a role assigned to your account.",
            },
        )
    actor.session.active_role_id = body.role_id
    record_event(
        db,
        request,
        "authorization.role_context_changed",
        "success",
        actor_user_id=actor.user.id,
        details={"role_id": str(body.role_id) if body.role_id else None},
    )
    db.commit()
    db.refresh(actor.session)
    return {
        "status": "updated",
        "active_role": assigned[body.role_id].name if body.role_id else None,
    }


@router.get("/favourites")
def get_favourites(
    actor: Annotated[Actor, Depends(current_actor)], db: DbSession
) -> list[dict[str, object]]:
    from app.modules.navigation import NAVIGATION, filter_navigation

    allowed = filter_navigation(NAVIGATION, actor.permissions)
    item_by_id = {item["id"]: item for item in _flatten(allowed)}
    rows = db.scalars(
        select(UserFavourite)
        .where(UserFavourite.user_id == actor.user.id)
        .order_by(UserFavourite.created_at.desc())
    ).all()
    return [item_by_id[row.resource_key] for row in rows if row.resource_key in item_by_id]


@router.put("/favourites/{resource_key}", status_code=201)
def add_favourite(
    resource_key: str,
    request: Request,
    actor: Annotated[Actor, Depends(csrf_actor)],
    db: DbSession,
) -> dict[str, str]:
    item = _permitted_navigation_item(resource_key, actor.permissions)
    existing = db.scalar(
        select(UserFavourite).where(
            UserFavourite.user_id == actor.user.id, UserFavourite.resource_key == resource_key
        )
    )
    if not existing:
        db.add(UserFavourite(user_id=actor.user.id, resource_key=resource_key))
        record_event(
            db,
            request,
            "workspace.favourite_added",
            "success",
            actor_user_id=actor.user.id,
            details={"resource_key": resource_key},
        )
        db.commit()
    return {"status": "saved", "resource_key": item["id"]}


@router.delete("/favourites/{resource_key}", status_code=204)
def remove_favourite(
    resource_key: str,
    request: Request,
    actor: Annotated[Actor, Depends(csrf_actor)],
    db: DbSession,
) -> None:
    _permitted_navigation_item(resource_key, actor.permissions)
    db.query(UserFavourite).filter(
        UserFavourite.user_id == actor.user.id,
        UserFavourite.resource_key == resource_key,
    ).delete(synchronize_session=False)
    record_event(
        db,
        request,
        "workspace.favourite_removed",
        "success",
        actor_user_id=actor.user.id,
        details={"resource_key": resource_key},
    )
    db.commit()


@router.get("/recent-items")
def get_recent_items(
    actor: Annotated[Actor, Depends(current_actor)], db: DbSession
) -> list[dict[str, object]]:
    from app.modules.navigation import NAVIGATION, filter_navigation

    item_by_id = {
        item["id"]: item for item in _flatten(filter_navigation(NAVIGATION, actor.permissions))
    }
    rows = db.scalars(
        select(UserRecentItem)
        .where(UserRecentItem.user_id == actor.user.id)
        .order_by(UserRecentItem.last_accessed_at.desc())
        .limit(12)
    ).all()
    return [item_by_id[row.resource_key] for row in rows if row.resource_key in item_by_id]


def _flatten(items: list[dict[str, object]]) -> list[dict[str, object]]:
    flattened = []
    for item in items:
        flattened.append(item)
        flattened.extend(_flatten(item["children"]))
    return flattened


def _permitted_navigation_item(resource_key: str, permissions: frozenset[str]) -> dict[str, object]:
    from app.modules.navigation import NAVIGATION, filter_navigation

    item = next(
        (
            row
            for row in _flatten(filter_navigation(NAVIGATION, permissions))
            if row["id"] == resource_key
        ),
        None,
    )
    if not item:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "RESOURCE_NOT_FOUND",
                "message": "The requested item is not available.",
            },
        )
    return item


@router.post("/recent-items/{resource_key}")
def track_recent_item(
    resource_key: str,
    request: Request,
    actor: Annotated[Actor, Depends(csrf_actor)],
    db: DbSession,
) -> dict[str, str]:
    _permitted_navigation_item(resource_key, actor.permissions)
    row = db.scalar(
        select(UserRecentItem).where(
            UserRecentItem.user_id == actor.user.id, UserRecentItem.resource_key == resource_key
        )
    )
    now = datetime.now(UTC)
    if row:
        row.last_accessed_at = now
    else:
        db.add(
            UserRecentItem(user_id=actor.user.id, resource_key=resource_key, last_accessed_at=now)
        )
    db.commit()
    return {"status": "recorded"}


@router.get("/purposes")
def get_data_purposes(actor: Annotated[Actor, Depends(current_actor)]) -> dict[str, object]:
    return {
        "items": [],
        "message": (
            "No dataset-specific purposes have been assigned yet. "
            "Access remains limited by your permissions."
        ),
        "roles": [role.name for role in actor.roles],
    }
