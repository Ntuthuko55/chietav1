"""Local development and configurable OIDC authentication endpoints."""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

import pyotp
import qrcode
from authlib.common.security import generate_token
from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from qrcode.image.svg import SvgPathImage
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import Actor, DbSession, OnboardedActor, current_actor
from app.core.config import get_settings
from app.core.permissions import role_requires_mfa
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import (
    decrypt_mfa_secret,
    encrypt_mfa_secret,
    hash_password,
    new_token,
    password_policy_errors,
    token_digest,
    verify_password,
)
from app.models.identity import (
    Notification,
    Role,
    User,
    UserIdentity,
    UserMfaMethod,
    UserRecoveryCode,
    UserRole,
    UserSession,
    UserTrustedDevice,
)
from app.schemas.identity import (
    LocalPasswordResetRequest,
    LoginRequest,
    LoginResponse,
    MfaCodeRequest,
    MfaEnrollRequest,
    MfaEnrollResponse,
    SessionResponse,
)
from app.services.audit import record_event
from app.services.onboarding import onboarding_status
from app.services.sessions import session_expired

router = APIRouter(prefix="/auth", tags=["Identity"])


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def _roles_for_user(db: Session, user_id) -> list[Role]:
    return list(
        db.scalars(
            select(Role)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id)
            .order_by(Role.name)
        ).all()
    )


def _has_verified_mfa(db: Session, user_id) -> bool:
    return (
        db.scalar(
            select(UserMfaMethod.id).where(
                UserMfaMethod.user_id == user_id,
                UserMfaMethod.method == "totp",
                UserMfaMethod.verified_at.is_not(None),
            )
        )
        is not None
    )


def _session_cookie(
    response: Response, request: Request, raw: str, csrf: str, lifetime: int
) -> None:
    settings = get_settings()
    secure = settings.environment in {"production", "staging"}
    response.set_cookie(
        settings.session_cookie_name,
        raw,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=lifetime,
        path="/",
    )
    response.set_cookie(
        settings.csrf_cookie_name,
        csrf,
        httponly=False,
        secure=secure,
        samesite="lax",
        max_age=lifetime,
        path="/",
    )


def _trusted_device_cookie(response: Response, request: Request, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        "chieta_trusted_device",
        token,
        httponly=True,
        secure=settings.environment in {"production", "staging"},
        samesite="lax",
        max_age=30 * 24 * 60 * 60,
        path="/",
    )


def _has_trusted_device(request: Request, db: Session, user_id) -> bool:
    raw = request.cookies.get("chieta_trusted_device", "")
    if not raw:
        return False
    return (
        db.scalar(
            select(UserTrustedDevice.id).where(
                UserTrustedDevice.user_id == user_id,
                UserTrustedDevice.token_hash == token_digest(raw),
                UserTrustedDevice.revoked_at.is_(None),
                UserTrustedDevice.expires_at > datetime.now(UTC),
            )
        )
        is not None
    )


def _register_trusted_device(
    db: Session, request: Request, response: Response, session_row: UserSession, user: User
) -> None:
    if not session_row.remember_device:
        return
    settings = get_settings()
    roles = _roles_for_user(db, user.id)
    if role_requires_mfa({role.name for role in roles}, settings.mfa_required_roles):
        return
    raw = new_token()
    db.add(
        UserTrustedDevice(
            user_id=user.id,
            token_hash=token_digest(raw),
            user_agent=request.headers.get("user-agent", "")[:512] or None,
            expires_at=datetime.now(UTC) + timedelta(days=30),
        )
    )
    _trusted_device_cookie(response, request, raw)
    record_event(
        db,
        request,
        "authentication.trusted_device_registered",
        "success",
        actor_user_id=user.id,
        target_user_id=user.id,
        details={"lifetime_days": 30},
    )


def _new_signin_notification(db: Session, user: User) -> None:
    db.add(
        Notification(
            user_id=user.id,
            category="security",
            title="New sign-in",
            body="Your account signed in to CHIETA Data Lab.",
            route="/settings/security",
        )
    )


def _clear_session_cookies(response: Response) -> None:
    settings = get_settings()
    secure = settings.environment in {"production", "staging"}
    for cookie_name in (settings.session_cookie_name, settings.csrf_cookie_name):
        response.delete_cookie(cookie_name, path="/", secure=secure, samesite="lax")


def _new_session(
    db: Session,
    request: Request,
    response: Response,
    user: User,
    *,
    mfa_verified: bool,
    auth_method: str,
    remember_device: bool = False,
    active_role_id=None,
) -> UserSession:
    settings = get_settings()
    now = datetime.now(UTC)
    raw_token = new_token()
    csrf_token = new_token(24)
    absolute_expiry = now + timedelta(hours=settings.session_absolute_hours)
    idle_minutes = settings.session_idle_minutes
    roles = _roles_for_user(db, user.id)
    if any(role.name == "Administrator" for role in roles):
        idle_minutes = settings.admin_idle_minutes
    # Keep other valid sessions alive; each has its own idle and absolute expiry.
    if mfa_verified or settings.environment == "development":
        idle_expiry = min(now + timedelta(minutes=idle_minutes), absolute_expiry)
    else:
        idle_expiry = min(now + timedelta(minutes=10), absolute_expiry)
    session_row = UserSession(
        user_id=user.id,
        token_hash=token_digest(raw_token),
        csrf_token_hash=token_digest(csrf_token),
        active_role_id=active_role_id,
        auth_method=auth_method,
        mfa_verified=mfa_verified,
        remember_device=remember_device,
        created_at=now,
        last_seen_at=now,
        idle_expires_at=idle_expiry,
        absolute_expires_at=absolute_expiry,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:512] or None,
    )
    db.add(session_row)
    db.flush()
    lifetime = max(1, int((idle_expiry - now).total_seconds()))
    _session_cookie(response, request, raw_token, csrf_token, lifetime)
    return session_row


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    settings = get_settings()
    if origin:
        if origin not in settings.allowed_origins:
            raise _error(403, "ORIGIN_DENIED", "This request origin is not allowed.")
    elif settings.environment != "test":
        raise _error(403, "ORIGIN_REQUIRED", "A trusted request origin is required.")


def _check_csrf(request: Request, session: UserSession) -> None:
    settings = get_settings()
    _check_origin(request)
    cookie_token = request.cookies.get(settings.csrf_cookie_name, "")
    header_token = request.headers.get("X-CSRF-Token", "")
    if not cookie_token or not secrets.compare_digest(cookie_token, header_token):
        raise _error(403, "CSRF_INVALID", "Refresh the page and try again.")
    if not secrets.compare_digest(token_digest(cookie_token), session.csrf_token_hash):
        raise _error(403, "CSRF_INVALID", "Refresh the page and try again.")


def csrf_actor(request: Request, actor: Annotated[Actor, Depends(current_actor)]) -> Actor:
    _check_csrf(request, actor.session)
    return actor


def onboarded_csrf_actor(request: Request, actor: OnboardedActor) -> Actor:
    _check_csrf(request, actor.session)
    return actor


def _pending_session(request: Request, db: Session) -> tuple[UserSession, User]:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name, "")
    session_row = (
        db.scalar(select(UserSession).where(UserSession.token_hash == token_digest(raw_token)))
        if raw_token
        else None
    )
    now = datetime.now(UTC)
    if (
        not session_row
        or session_expired(db, request, session_row, now)
        or session_row.mfa_verified
    ):
        raise _error(401, "MFA_SESSION_INVALID", "Sign in again to continue.")
    _check_csrf(request, session_row)
    user = db.get(User, session_row.user_id)
    if not user or user.status != "active":
        raise _error(403, "ACCOUNT_DISABLED", "This account cannot access the Data Lab.")
    return session_row, user


def _mfa_setup_session(
    request: Request, response: Response, db: Session
) -> tuple[UserSession, User]:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name, "")
    row = (
        db.scalar(select(UserSession).where(UserSession.token_hash == token_digest(raw_token)))
        if raw_token
        else None
    )
    if row and row.mfa_verified:
        actor = current_actor(request, response, db)
        _check_csrf(request, row)
        return actor.session, actor.user
    return _pending_session(request, db)


def _login_limiter(request: Request) -> SlidingWindowLimiter:
    limiter = getattr(request.app.state, "login_limiter", None)
    if limiter is None:
        limiter = SlidingWindowLimiter()
        request.app.state.login_limiter = limiter
    return limiter


def _enforce_auth_rate_limit(request: Request) -> None:
    settings = get_settings()
    ip = request.client.host if request.client else "unknown"
    if not _login_limiter(request).allow(ip, settings.auth_rate_limit_per_minute):
        raise _error(
            429, "AUTH_RATE_LIMITED", "Too many authentication requests. Try again shortly."
        )


@router.post("/login", response_model=LoginResponse)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> LoginResponse:
    settings = get_settings()
    _check_origin(request)
    if not settings.local_auth_enabled or settings.environment not in {"development", "test"}:
        raise _error(403, "LOCAL_AUTH_DISABLED", "Local development sign-in is unavailable.")
    _enforce_auth_rate_limit(request)

    user = db.scalar(select(User).where(User.email == body.email).with_for_update())
    now = datetime.now(UTC)
    if user and user.locked_until and user.locked_until <= now:
        user.locked_until = None
        user.failed_login_count = 0
        if user.status == "locked":
            user.status = "active"
    password_ok = verify_password(body.password, user.password_hash if user else None)
    if (
        not user
        or not password_ok
        or user.auth_source != "local"
        or user.status != "active"
        or (user.locked_until is not None and user.locked_until > now)
    ):
        locked = False
        if (
            user
            and user.auth_source == "local"
            and user.status == "active"
            and (not password_ok or user.locked_until)
        ):
            user.failed_login_count += 1
            if user.failed_login_count >= settings.login_failure_limit:
                user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
                user.status = "locked"
                locked = True
                db.query(UserSession).filter(
                    UserSession.user_id == user.id,
                    UserSession.revoked_at.is_(None),
                ).update({UserSession.revoked_at: now}, synchronize_session=False)
                record_event(
                    db,
                    request,
                    "authentication.account_locked",
                    "locked",
                    actor_user_id=user.id,
                    target_user_id=user.id,
                    details={"lock_minutes": settings.login_lock_minutes},
                )
            record_event(
                db,
                request,
                "authentication.failed",
                "locked" if locked else "denied",
                actor_user_id=user.id,
                target_user_id=user.id,
            )
        else:
            record_event(db, request, "authentication.failed", "denied")
        db.commit()
        raise _error(
            401,
            "SIGN_IN_FAILED",
            "Sign-in failed. Check your details or contact your administrator.",
        )

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    roles = _roles_for_user(db, user.id)
    has_mfa = _has_verified_mfa(db, user.id)
    required_by_role = role_requires_mfa({role.name for role in roles}, settings.mfa_required_roles)
    trusted_device = _has_trusted_device(request, db, user.id)
    if trusted_device:
        record_event(
            db,
            request,
            "authentication.trusted_device_used",
            "success",
            actor_user_id=user.id,
            target_user_id=user.id,
        )
    mfa_required = required_by_role or (has_mfa and not trusted_device)
    pending_mfa = mfa_required
    if not pending_mfa:
        session_row = _new_session(
            db, request, response, user, mfa_verified=True, auth_method="local"
        )
        session_row.active_role_id = None
    else:
        session_row = _new_session(
            db,
            request,
            response,
            user,
            mfa_verified=False,
            auth_method="local",
            remember_device=body.remember_device,
        )
    record_event(
        db,
        request,
        "authentication.session_created",
        "success" if not pending_mfa else "mfa_pending",
        actor_user_id=user.id,
        target_user_id=user.id,
        details={"method": "local"},
    )
    if not pending_mfa:
        _new_signin_notification(db, user)
    db.commit()
    next_route = (
        "/login/mfa"
        if pending_mfa and has_mfa
        else "/settings/security/mfa-setup"
        if pending_mfa
        else "/onboarding"
        if onboarding_status(db, user, session_row.auth_method) != "complete"
        else "/"
    )
    status = (
        "mfa_required"
        if pending_mfa and has_mfa
        else "mfa_setup_required"
        if pending_mfa
        else "onboarding_required"
        if next_route == "/onboarding"
        else "authenticated"
    )
    return LoginResponse(
        status=status,
        display_name=user.display_name,
        roles=[role.name for role in roles],
        next_route=next_route,
        remember_device_available=not required_by_role,
    )


@router.get("/session", response_model=SessionResponse)
def get_auth_session(request: Request, response: Response, db: DbSession) -> SessionResponse:
    settings = get_settings()
    raw = request.cookies.get(settings.session_cookie_name, "")
    if not raw:
        return SessionResponse(status="anonymous")
    row = db.scalar(select(UserSession).where(UserSession.token_hash == token_digest(raw)))
    now = datetime.now(UTC)
    if not row or session_expired(db, request, row, now):
        return SessionResponse(status="anonymous")
    user = db.get(User, row.user_id)
    if not user or user.status != "active":
        row.revoked_at = now
        db.commit()
        return SessionResponse(status="anonymous")
    csrf = request.cookies.get(settings.csrf_cookie_name, "")
    if not csrf or not secrets.compare_digest(token_digest(csrf), row.csrf_token_hash):
        csrf = new_token(24)
        row.csrf_token_hash = token_digest(csrf)
        db.commit()
        secure = settings.environment in {"production", "staging"}
        response.set_cookie(
            settings.csrf_cookie_name,
            csrf,
            httponly=False,
            secure=secure,
            samesite="lax",
            max_age=max(1, int((row.idle_expires_at - now).total_seconds())),
            path="/",
        )
    roles = _roles_for_user(db, user.id)
    if not row.mfa_verified:
        status = "mfa_required" if _has_verified_mfa(db, user.id) else "mfa_setup_required"
    elif onboarding_status(db, user, row.auth_method) != "complete":
        status = "onboarding_required"
    else:
        status = "authenticated"
    return SessionResponse(
        status=status,
        display_name=user.display_name,
        roles=[role.name for role in roles],
        csrf_token=csrf,
        idle_expires_at=row.idle_expires_at,
        absolute_expires_at=row.absolute_expires_at,
    )


@router.post("/mfa/verify", response_model=LoginResponse)
def verify_mfa(
    body: MfaCodeRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> LoginResponse:
    _enforce_auth_rate_limit(request)
    settings = get_settings()
    if not settings.mfa_encryption_key and settings.environment != "test":
        raise _error(
            503,
            "MFA_ENCRYPTION_NOT_CONFIGURED",
            "Authenticator encryption is not configured. Contact the application administrator.",
        )
    session_row, user = _pending_session(request, db)
    now = datetime.now(UTC)
    method = db.scalar(
        select(UserMfaMethod)
        .where(UserMfaMethod.user_id == user.id, UserMfaMethod.verified_at.is_not(None))
        .with_for_update()
    )
    if not method:
        raise _error(409, "MFA_NOT_ENROLLED", "Set up an authenticator before verifying a code.")
    if method.locked_until and method.locked_until > now:
        raise _error(423, "MFA_LOCKED", "Multi-factor verification is temporarily locked.")
    if method.locked_until and method.locked_until <= now:
        method.failed_attempts = 0
        method.locked_until = None
    try:
        secret = decrypt_mfa_secret(method.secret_encrypted)
        valid = pyotp.TOTP(secret).verify(body.code, valid_window=1)
    except (ValueError, TypeError):
        valid = False
    if not valid:
        method.failed_attempts += 1
        if method.failed_attempts >= 5:
            method.locked_until = now + timedelta(minutes=15)
        record_event(
            db,
            request,
            "authentication.mfa_failed",
            "locked" if method.locked_until else "denied",
            actor_user_id=user.id,
            target_user_id=user.id,
        )
        db.commit()
        raise _error(401, "MFA_CODE_INVALID", "That code is invalid or expired. Try again.")
    method.failed_attempts = 0
    method.locked_until = None
    session_row.mfa_verified = True
    roles = _roles_for_user(db, user.id)
    settings = get_settings()
    now = datetime.now(UTC)
    idle_minutes = (
        settings.admin_idle_minutes
        if any(role.name == "Administrator" for role in roles)
        else settings.session_idle_minutes
    )
    session_row.idle_expires_at = min(
        now + timedelta(minutes=idle_minutes), session_row.absolute_expires_at
    )
    session_row.last_seen_at = now
    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.id != session_row.id,
        UserSession.revoked_at.is_(None),
    ).update({UserSession.revoked_at: now}, synchronize_session=False)
    lifetime = max(1, int((session_row.idle_expires_at - now).total_seconds()))
    _session_cookie(
        response,
        request,
        request.cookies[settings.session_cookie_name],
        request.cookies[settings.csrf_cookie_name],
        lifetime,
    )
    record_event(
        db,
        request,
        "authentication.mfa_verified",
        "success",
        actor_user_id=user.id,
        target_user_id=user.id,
    )
    _register_trusted_device(db, request, response, session_row, user)
    _new_signin_notification(db, user)
    db.commit()
    onboarding = onboarding_status(db, user, session_row.auth_method) != "complete"
    return LoginResponse(
        status="onboarding_required" if onboarding else "authenticated",
        display_name=user.display_name,
        roles=[role.name for role in roles],
        next_route="/onboarding" if onboarding else "/",
        remember_device_available=not role_requires_mfa(
            {role.name for role in roles}, get_settings().mfa_required_roles
        ),
    )


@router.post("/mfa/enrol", response_model=MfaEnrollResponse)
def enrol_mfa(
    body: MfaEnrollRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> MfaEnrollResponse:
    _enforce_auth_rate_limit(request)
    settings = get_settings()
    if not settings.mfa_encryption_key and settings.environment != "test":
        raise _error(
            503,
            "MFA_ENCRYPTION_NOT_CONFIGURED",
            "Authenticator encryption is not configured. Contact the application administrator.",
        )
    session_row, user = _mfa_setup_session(request, response, db)
    now = datetime.now(UTC)
    method = db.scalar(
        select(UserMfaMethod)
        .where(UserMfaMethod.user_id == user.id, UserMfaMethod.method == "totp")
        .with_for_update()
    )
    if method and method.verified_at:
        raise _error(409, "MFA_ALREADY_ENROLLED", "An authenticator is already enrolled.")
    if method and method.locked_until and method.locked_until > now:
        raise _error(423, "MFA_LOCKED", "Multi-factor setup is temporarily locked.")
    if method and method.locked_until and method.locked_until <= now:
        method.failed_attempts = 0
        method.locked_until = None
    if not method:
        secret = pyotp.random_base32()
        method = UserMfaMethod(
            user_id=user.id, method="totp", secret_encrypted=encrypt_mfa_secret(secret)
        )
        db.add(method)
        db.flush()
    else:
        secret = decrypt_mfa_secret(method.secret_encrypted)
    if not body.code:
        uri = pyotp.TOTP(secret).provisioning_uri(
            name=user.email,
            issuer_name="CHIETA Data Lab",
        )
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(uri)
        qr.make(fit=True)
        svg = qr.make_image(image_factory=SvgPathImage).to_string().decode("utf-8")
        db.commit()
        return MfaEnrollResponse(status="setup_required", otpauth_uri=uri, qr_svg=svg)
    if not pyotp.TOTP(secret).verify(body.code, valid_window=1):
        method.failed_attempts += 1
        if method.failed_attempts >= 5:
            method.locked_until = now + timedelta(minutes=15)
        record_event(
            db,
            request,
            "authentication.mfa_enrol_failed",
            "denied",
            actor_user_id=user.id,
            target_user_id=user.id,
        )
        db.commit()
        raise _error(401, "MFA_CODE_INVALID", "That code is invalid or expired. Try again.")
    now = datetime.now(UTC)
    method.verified_at = now
    method.failed_attempts = 0
    method.locked_until = None
    session_row.mfa_verified = True
    session_row.last_seen_at = now
    roles = _roles_for_user(db, user.id)
    idle_minutes = (
        get_settings().admin_idle_minutes
        if any(role.name == "Administrator" for role in roles)
        else get_settings().session_idle_minutes
    )
    session_row.idle_expires_at = min(
        now + timedelta(minutes=idle_minutes),
        session_row.absolute_expires_at,
    )
    _session_cookie(
        response,
        request,
        request.cookies[get_settings().session_cookie_name],
        request.cookies[get_settings().csrf_cookie_name],
        max(1, int((session_row.idle_expires_at - now).total_seconds())),
    )
    _register_trusted_device(db, request, response, session_row, user)
    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.id != session_row.id,
        UserSession.revoked_at.is_(None),
    ).update({UserSession.revoked_at: now}, synchronize_session=False)
    recovery_codes: list[str] = []
    for _ in range(10):
        raw_code = secrets.token_hex(8).upper()
        recovery_codes.append(raw_code)
        db.add(UserRecoveryCode(user_id=user.id, code_hash=token_digest(raw_code)))
    record_event(
        db,
        request,
        "authentication.mfa_enrolled",
        "success",
        actor_user_id=user.id,
        target_user_id=user.id,
    )
    _new_signin_notification(db, user)
    db.commit()
    return MfaEnrollResponse(status="verified", recovery_codes=recovery_codes)


@router.post("/mfa/defer", response_model=LoginResponse)
def defer_mfa_setup(
    request: Request,
    response: Response,
    db: DbSession,
) -> LoginResponse:
    settings = get_settings()
    if not settings.local_mfa_setup_deferral_enabled:
        raise _error(
            403,
            "MFA_DEFERRAL_DISABLED",
            "Authenticator setup cannot be deferred for this sign-in.",
        )
    _enforce_auth_rate_limit(request)
    session_row, user = _pending_session(request, db)
    if session_row.auth_method != "local":
        raise _error(
            403,
            "MFA_DEFERRAL_DISABLED",
            "Authenticator setup cannot be deferred for this sign-in.",
        )
    if _has_verified_mfa(db, user.id):
        raise _error(409, "MFA_REQUIRED", "Verify your enrolled authenticator to continue.")

    pending_method = db.scalar(
        select(UserMfaMethod).where(
            UserMfaMethod.user_id == user.id,
            UserMfaMethod.method == "totp",
            UserMfaMethod.verified_at.is_(None),
        )
    )
    if pending_method:
        db.delete(pending_method)

    now = datetime.now(UTC)
    session_row.mfa_verified = True
    session_row.last_seen_at = now
    roles = _roles_for_user(db, user.id)
    idle_minutes = (
        settings.admin_idle_minutes
        if any(role.name == "Administrator" for role in roles)
        else settings.session_idle_minutes
    )
    session_row.idle_expires_at = min(
        now + timedelta(minutes=idle_minutes), session_row.absolute_expires_at
    )
    _session_cookie(
        response,
        request,
        request.cookies[settings.session_cookie_name],
        request.cookies[settings.csrf_cookie_name],
        max(1, int((session_row.idle_expires_at - now).total_seconds())),
    )
    _new_signin_notification(db, user)
    record_event(
        db,
        request,
        "authentication.mfa_setup_deferred",
        "success",
        actor_user_id=user.id,
        target_user_id=user.id,
        details={"method": "local", "environment": settings.environment},
    )
    onboarding = onboarding_status(db, user, session_row.auth_method) != "complete"
    db.commit()
    return LoginResponse(
        status="onboarding_required" if onboarding else "authenticated",
        display_name=user.display_name,
        roles=[role.name for role in roles],
        next_route="/onboarding" if onboarding else "/",
        remember_device_available=not role_requires_mfa(
            {role.name for role in roles}, settings.mfa_required_roles
        ),
    )


@router.post("/mfa/recovery", response_model=LoginResponse)
def use_recovery_code(
    body: MfaCodeRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> LoginResponse:
    _enforce_auth_rate_limit(request)
    session_row, user = _pending_session(request, db)
    now = datetime.now(UTC)
    method = db.scalar(
        select(UserMfaMethod)
        .where(
            UserMfaMethod.user_id == user.id,
            UserMfaMethod.method == "totp",
            UserMfaMethod.verified_at.is_not(None),
        )
        .with_for_update()
    )
    if not method:
        raise _error(409, "MFA_NOT_ENROLLED", "Set up an authenticator before using recovery.")
    if method.locked_until and method.locked_until > now:
        raise _error(423, "MFA_LOCKED", "Multi-factor verification is temporarily locked.")
    if method.locked_until and method.locked_until <= now:
        method.failed_attempts = 0
        method.locked_until = None
    record = db.scalar(
        select(UserRecoveryCode)
        .where(
            UserRecoveryCode.user_id == user.id,
            UserRecoveryCode.code_hash == token_digest(body.code.strip().upper()),
            UserRecoveryCode.used_at.is_(None),
        )
        .with_for_update()
    )
    if not record:
        method.failed_attempts += 1
        if method.failed_attempts >= 5:
            method.locked_until = now + timedelta(minutes=15)
        record_event(
            db,
            request,
            "authentication.recovery_failed",
            "locked" if method.locked_until else "denied",
            actor_user_id=user.id,
            target_user_id=user.id,
        )
        db.commit()
        raise _error(
            401, "RECOVERY_CODE_INVALID", "That recovery code is invalid or has already been used."
        )
    record.used_at = now
    method.failed_attempts = 0
    method.locked_until = None
    session_row.mfa_verified = True
    roles = _roles_for_user(db, user.id)
    settings = get_settings()
    idle_minutes = (
        settings.admin_idle_minutes
        if any(role.name == "Administrator" for role in roles)
        else settings.session_idle_minutes
    )
    session_row.idle_expires_at = min(
        now + timedelta(minutes=idle_minutes), session_row.absolute_expires_at
    )
    session_row.last_seen_at = now
    _session_cookie(
        response,
        request,
        request.cookies[settings.session_cookie_name],
        request.cookies[settings.csrf_cookie_name],
        max(1, int((session_row.idle_expires_at - now).total_seconds())),
    )
    _register_trusted_device(db, request, response, session_row, user)
    _new_signin_notification(db, user)
    record_event(
        db,
        request,
        "authentication.recovery_used",
        "success",
        actor_user_id=user.id,
        target_user_id=user.id,
    )
    db.commit()
    onboarding = onboarding_status(db, user, session_row.auth_method) != "complete"
    return LoginResponse(
        status="onboarding_required" if onboarding else "authenticated",
        display_name=user.display_name,
        roles=[role.name for role in roles],
        next_route="/onboarding" if onboarding else "/",
        remember_device_available=not role_requires_mfa(
            {role.name for role in roles}, settings.mfa_required_roles
        ),
    )


@router.post("/password/forgot", status_code=202)
def forgot_password(request: Request, db: DbSession, body: dict[str, str]) -> dict[str, str]:
    _check_origin(request)
    _enforce_auth_rate_limit(request)
    email = body.get("email", "").strip().lower()[:320]
    user = db.scalar(select(User).where(User.email == email)) if email else None
    if user:
        record_event(
            db,
            request,
            "authentication.password_recovery_requested",
            "accepted",
            actor_user_id=user.id,
            target_user_id=user.id,
        )
        db.commit()
    settings = get_settings()
    if settings.oidc_enabled and settings.oidc_recovery_url:
        return {
            "message": "Continue to your organisation’s password recovery service.",
            "recovery_url": settings.oidc_recovery_url,
        }
    return {
        "message": (
            "If your account uses organisational sign-in, use your organisation’s password "
            "recovery service. Self-service recovery is not configured here."
        ),
    }


@router.post("/password/reset-local")
def reset_local_password(
    body: LocalPasswordResetRequest,
    request: Request,
    db: DbSession,
) -> dict[str, str]:
    settings = get_settings()
    _check_origin(request)
    if not settings.local_password_reset_enabled:
        raise _error(
            403,
            "LOCAL_PASSWORD_RESET_DISABLED",
            "Use your organisation’s password recovery service.",
        )
    _enforce_auth_rate_limit(request)
    if body.new_password != body.confirm_password:
        raise _error(422, "PASSWORD_CONFIRMATION_MISMATCH", "The passwords do not match.")
    errors = password_policy_errors(body.new_password)
    if errors:
        raise _error(422, "PASSWORD_POLICY_FAILED", " ".join(errors))

    user = db.scalar(
        select(User)
        .where(User.email == body.email, User.auth_source == "local")
        .with_for_update()
    )
    if not user or user.status not in {"active", "locked"}:
        raise _error(404, "LOCAL_ACCOUNT_NOT_FOUND", "No active local account matches that email.")
    old_history = [user.password_hash, *(user.password_history or [])]
    if any(item and verify_password(body.new_password, item) for item in old_history[:5]):
        raise _error(422, "PASSWORD_REUSED", "Choose a password you have not used recently.")

    now = datetime.now(UTC)
    user.password_hash = hash_password(body.new_password)
    user.password_history = [value for value in old_history if value][:5]
    user.password_changed_at = now
    user.must_change_password = False
    user.failed_login_count = 0
    user.locked_until = None
    if user.status == "locked":
        user.status = "active"
    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.revoked_at.is_(None),
    ).update({UserSession.revoked_at: now}, synchronize_session=False)
    db.query(UserTrustedDevice).filter(
        UserTrustedDevice.user_id == user.id,
        UserTrustedDevice.revoked_at.is_(None),
    ).update({UserTrustedDevice.revoked_at: now}, synchronize_session=False)
    record_event(
        db,
        request,
        "authentication.password_reset_local",
        "success",
        target_user_id=user.id,
        details={"method": "local_development"},
    )
    db.commit()
    return {"status": "password_reset"}


@router.post(
    "/password/reset",
    status_code=303,
    response_class=RedirectResponse,
    responses={503: {"description": "Provider recovery is unavailable"}},
)
def reset_password() -> RedirectResponse:
    settings = get_settings()
    if settings.oidc_enabled and settings.oidc_recovery_url:
        return RedirectResponse(settings.oidc_recovery_url, status_code=303)
    raise _error(
        503,
        "PASSWORD_RECOVERY_UNAVAILABLE",
        "Use the configured identity provider or contact your administrator.",
    )


@router.post("/refresh")
def refresh_session(
    request: Request,
    response: Response,
    actor: Annotated[Actor, Depends(csrf_actor)],
    db: DbSession,
) -> dict[str, str | datetime]:
    settings = get_settings()
    now = datetime.now(UTC)
    idle_minutes = (
        settings.admin_idle_minutes
        if any(role.name == "Administrator" for role in actor.roles)
        else settings.session_idle_minutes
    )
    actor.session.last_seen_at = now
    actor.session.idle_expires_at = min(
        now + timedelta(minutes=idle_minutes), actor.session.absolute_expires_at
    )
    lifetime = max(1, int((actor.session.idle_expires_at - now).total_seconds()))
    _session_cookie(
        response,
        request,
        request.cookies[settings.session_cookie_name],
        request.cookies[settings.csrf_cookie_name],
        lifetime,
    )
    db.commit()
    return {"status": "refreshed", "idle_expires_at": actor.session.idle_expires_at}


@router.post("/logout")
def logout(request: Request, response: Response, db: DbSession) -> dict[str, str]:
    settings = get_settings()
    raw = request.cookies.get(settings.session_cookie_name, "")
    row = (
        db.scalar(select(UserSession).where(UserSession.token_hash == token_digest(raw)))
        if raw
        else None
    )
    if row and row.revoked_at is None:
        _check_csrf(request, row)
        row.revoked_at = datetime.now(UTC)
        record_event(
            db,
            request,
            "authentication.sign_out",
            "success",
            actor_user_id=row.user_id,
            target_user_id=row.user_id,
        )
        db.commit()
    _clear_session_cookies(response)
    return {"status": "signed_out"}


@router.get("/sso/authorize")
async def sso_authorize(request: Request):
    settings = get_settings()
    if not settings.oidc_enabled:
        raise _error(
            503, "SSO_NOT_CONFIGURED", "Organisational single sign-on is not configured yet."
        )
    oauth = OAuth()
    oauth.register(
        name="chieta",
        client_id=settings.oidc_client_id,
        client_secret=settings.oidc_client_secret.get_secret_value(),
        server_metadata_url=settings.oidc_issuer_url.rstrip("/")
        + "/.well-known/openid-configuration",
        client_kwargs={"scope": "openid profile email", "code_challenge_method": "S256"},
    )
    request.session["chieta_oidc_nonce"] = generate_token(32)
    return await oauth.chieta.authorize_redirect(
        request,
        redirect_uri=settings.oidc_redirect_uri,
        nonce=request.session["chieta_oidc_nonce"],
    )


@router.get("/sso/callback")
async def sso_callback(request: Request, db: DbSession):
    settings = get_settings()
    if not settings.oidc_enabled:
        raise _error(
            503, "SSO_NOT_CONFIGURED", "Organisational single sign-on is not configured yet."
        )
    oauth = OAuth()
    oauth.register(
        name="chieta",
        client_id=settings.oidc_client_id,
        client_secret=settings.oidc_client_secret.get_secret_value(),
        server_metadata_url=settings.oidc_issuer_url.rstrip("/")
        + "/.well-known/openid-configuration",
        client_kwargs={"scope": "openid profile email", "code_challenge_method": "S256"},
    )
    try:
        token = await oauth.chieta.authorize_access_token(request)
    except Exception as exc:
        request.session.clear()
        raise _error(
            401, "SSO_CALLBACK_FAILED", "Single sign-on could not be verified. Start again."
        ) from exc
    userinfo = token.get("userinfo")
    expected_nonce = request.session.pop("chieta_oidc_nonce", None)
    request.session.clear()
    if (
        not userinfo
        or not expected_nonce
        or userinfo.get("nonce") != expected_nonce
        or userinfo.get("iss") != settings.oidc_issuer_url
    ):
        raise _error(
            401, "SSO_CLAIMS_INVALID", "The identity provider response could not be verified."
        )
    email = userinfo.get("email")
    if (
        userinfo.get("email_verified") is not True
        or not isinstance(email, str)
        or not email.strip()
        or not isinstance(userinfo.get("sub"), str)
        or not userinfo["sub"]
    ):
        raise _error(
            403, "SSO_ACCOUNT_UNVERIFIED", "The identity provider did not confirm this account."
        )

    issuer = settings.oidc_issuer_url.rstrip("/")
    identity = db.scalar(
        select(UserIdentity).where(
            UserIdentity.provider == issuer,
            UserIdentity.subject == str(userinfo["sub"]),
        )
    )
    user = (
        db.get(User, identity.user_id, with_for_update=True)
        if identity
        else db.scalar(select(User).where(User.email == email.strip().lower()).with_for_update())
    )
    if not user or user.status != "active":
        record_event(db, request, "authentication.sso_denied", "denied")
        db.commit()
        raise _error(
            403,
            "SSO_ACCOUNT_NOT_PROVISIONED",
            "This work account has not been provisioned for Data Lab access.",
        )
    if not identity:
        linked = db.scalar(
            select(UserIdentity).where(
                UserIdentity.user_id == user.id, UserIdentity.provider == issuer
            )
        )
        if linked and linked.subject != userinfo["sub"]:
            record_event(db, request, "authentication.sso_denied", "denied")
            db.commit()
            raise _error(
                403, "SSO_ACCOUNT_UNVERIFIED", "The identity provider account could not be matched."
            )
    if not identity and not linked:
        db.add(
            UserIdentity(
                user_id=user.id,
                provider=issuer,
                subject=str(userinfo["sub"]),
                email=user.email,
            )
        )
    roles = _roles_for_user(db, user.id)
    claim = userinfo.get("amr")
    amr = (
        {value.lower() for value in claim if isinstance(value, str)}
        if isinstance(claim, list)
        else set()
    )
    provider_mfa = bool(amr.intersection(settings.oidc_mfa_amr_values))
    mfa_required = role_requires_mfa({role.name for role in roles}, settings.mfa_required_roles)
    has_local_mfa = _has_verified_mfa(db, user.id)
    mfa_verified = provider_mfa or not (mfa_required or has_local_mfa)
    response = RedirectResponse(url=settings.allowed_origins[0] + "/", status_code=303)
    _new_session(
        db,
        request,
        response,
        user,
        mfa_verified=mfa_verified,
        auth_method="oidc",
    )
    if mfa_verified:
        _new_signin_notification(db, user)
    record_event(
        db,
        request,
        "authentication.oidc_session_created",
        "success" if mfa_verified else "mfa_pending",
        actor_user_id=user.id,
        target_user_id=user.id,
        details={"issuer": issuer, "mfa_claim_present": provider_mfa},
    )
    db.commit()
    return response


@router.get("/mfa/status")
def mfa_status(request: Request, db: DbSession) -> dict[str, bool]:
    session_row, user = _pending_session_without_csrf(request, db)
    return {
        "enrolled": _has_verified_mfa(db, user.id),
        "setup_required": not _has_verified_mfa(db, user.id),
    }


def _pending_session_without_csrf(request: Request, db: Session) -> tuple[UserSession, User]:
    settings = get_settings()
    raw = request.cookies.get(settings.session_cookie_name, "")
    row = (
        db.scalar(select(UserSession).where(UserSession.token_hash == token_digest(raw)))
        if raw
        else None
    )
    now = datetime.now(UTC)
    if not row or session_expired(db, request, row, now) or row.mfa_verified:
        raise _error(401, "MFA_SESSION_INVALID", "Sign in again to continue.")
    user = db.get(User, row.user_id)
    if not user or user.status != "active":
        raise _error(403, "ACCOUNT_DISABLED", "This account cannot access the Data Lab.")
    return row, user
