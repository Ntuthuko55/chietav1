from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.api.v1 import auth
from app.core.config import Settings
from app.core.security import hash_password, verify_password
from app.schemas.identity import LocalPasswordResetRequest


def _request() -> Request:
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/auth/password/reset-local",
            "headers": [],
            "query_string": b"",
        }
    )


def test_local_password_reset_updates_local_account_and_revokes_sessions(monkeypatch) -> None:
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: Settings(_env_file=None, environment="development", local_auth_enabled=True),
    )
    monkeypatch.setattr(auth, "_check_origin", lambda _request: None)
    monkeypatch.setattr(auth, "_enforce_auth_rate_limit", lambda _request: None)
    monkeypatch.setattr(auth, "record_event", Mock())
    user = SimpleNamespace(
        id=uuid4(),
        email="owner@example.test",
        auth_source="local",
        status="locked",
        password_hash=hash_password("Old-DataOwner-2026!"),
        password_history=[],
        password_changed_at=None,
        must_change_password=True,
        failed_login_count=5,
        locked_until=None,
    )
    old_hash = user.password_hash
    db = Mock()
    db.scalar.return_value = user
    db.query.return_value.filter.return_value.update.return_value = 1
    body = LocalPasswordResetRequest(
        email=" OWNER@example.test ",
        new_password="Fresh-DataOwner-2027!",
        confirm_password="Fresh-DataOwner-2027!",
    )

    result = auth.reset_local_password(body, _request(), db)

    assert result == {"status": "password_reset"}
    assert verify_password("Fresh-DataOwner-2027!", user.password_hash)
    assert user.status == "active"
    assert user.must_change_password is False
    assert user.failed_login_count == 0
    assert user.password_history == [old_hash]
    assert db.query.call_count == 2
    assert db.commit.call_count == 1


def test_local_password_reset_is_rejected_outside_local_auth(monkeypatch) -> None:
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: Settings(_env_file=None, environment="staging", local_auth_enabled=False),
    )
    monkeypatch.setattr(auth, "_check_origin", lambda _request: None)
    db = Mock()
    body = LocalPasswordResetRequest(
        email="owner@example.test",
        new_password="Fresh-DataOwner-2027!",
        confirm_password="Fresh-DataOwner-2027!",
    )

    with pytest.raises(HTTPException) as error:
        auth.reset_local_password(body, _request(), db)

    assert error.value.status_code == 403
    db.scalar.assert_not_called()
