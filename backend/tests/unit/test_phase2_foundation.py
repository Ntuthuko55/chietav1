import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.core.permissions import PERMISSIONS, ROLE_PERMISSIONS, ROLES, role_requires_mfa
from app.core.security import decrypt_mfa_secret, encrypt_mfa_secret, hash_password, verify_password
from app.db.session import normalize_database_url


def test_official_roles_keep_administrator_and_student_least_privileged() -> None:
    assert len(ROLES) == 10
    assert set(ROLE_PERMISSIONS) == {role.code for role in ROLES}
    assert "datasets:upload" not in ROLE_PERMISSIONS["student"]
    assert "datasets:authorize" not in ROLE_PERMISSIONS["student"]
    assert "data:view_published" not in ROLE_PERMISSIONS["administrator"]
    assert set(PERMISSIONS).issuperset(
        permission for permissions in ROLE_PERMISSIONS.values() for permission in permissions
    )


def test_required_roles_always_trigger_mfa() -> None:
    assert role_requires_mfa({"Analyst", "Data Owner"}, ["Administrator", "Data Owner"])
    assert not role_requires_mfa({"Analyst"}, ["Administrator", "Data Owner"])


def test_database_pool_defaults_allow_normal_local_request_bursts() -> None:
    settings = Settings(_env_file=None)
    assert settings.database_pool_size == 5
    assert settings.database_pool_overflow == 5
    assert settings.database_pool_timeout_seconds == 20


def test_development_session_idle_timeout_is_thirty_minutes() -> None:
    settings = Settings(_env_file=None)
    assert settings.session_idle_minutes == 30
    assert settings.admin_idle_minutes == 30


def test_database_pool_rejects_invalid_limits() -> None:
    with pytest.raises(ValidationError, match="Database pool limits"):
        Settings(_env_file=None, database_pool_size=0)


def test_mfa_setup_deferral_is_limited_to_local_development() -> None:
    assert Settings(_env_file=None, environment="development").local_mfa_setup_deferral_enabled
    assert Settings(_env_file=None, environment="test").local_mfa_setup_deferral_enabled
    assert not Settings(_env_file=None, environment="staging").local_mfa_setup_deferral_enabled
    assert not Settings(
        _env_file=None, environment="development", local_auth_enabled=False
    ).local_mfa_setup_deferral_enabled


def test_local_password_reset_is_limited_to_local_development() -> None:
    assert Settings(_env_file=None, environment="development").local_password_reset_enabled
    assert Settings(_env_file=None, environment="test").local_password_reset_enabled
    assert not Settings(_env_file=None, environment="staging").local_password_reset_enabled
    assert not Settings(
        _env_file=None, environment="development", local_auth_enabled=False
    ).local_password_reset_enabled


def test_database_url_accepts_postgresql_and_disables_no_driver_support() -> None:
    normalized = normalize_database_url("postgresql://unit:unit-secret@localhost:5432/chieta")
    parsed = make_url(normalized)
    assert parsed.drivername == "postgresql+pg8000"
    assert parsed.username == "unit"
    assert parsed.password == "unit-secret"
    assert parsed.database == "chieta"
    with pytest.raises(ValueError, match="must use PostgreSQL"):
        normalize_database_url("sqlite:///./local.db")


def test_database_engine_requires_verified_tls_for_remote_hosts() -> None:
    from app.db.session import database_engine_config

    url, options = database_engine_config("postgresql://unit:secret@db.example.test:5432/chieta")
    assert make_url(url).drivername == "postgresql+pg8000"
    assert options == {"timeout": 30, "ssl_context": True}
    engine = create_engine(url, connect_args=options)
    assert engine.dialect.driver == "pg8000"
    engine.dispose()
    _, local_options = database_engine_config(
        "postgresql://unit:secret@127.0.0.1:5433/chieta?sslmode=disable"
    )
    assert local_options["ssl_context"] is False
    _, extended_options = database_engine_config(
        "postgresql://unit:secret@db.example.test:5432/chieta?connect_timeout=45"
    )
    assert extended_options["timeout"] == 45
    with pytest.raises(ValueError, match="verified TLS"):
        database_engine_config(
            "postgresql://unit:secret@db.example.test:5432/chieta?sslmode=disable"
        )


def test_production_rejects_local_authentication() -> None:
    with pytest.raises(ValidationError, match="disabled in production"):
        Settings(_env_file=None, environment="production", local_auth_enabled=True)


def test_oidc_requires_a_persistent_session_signing_key() -> None:
    with pytest.raises(ValidationError, match="OIDC requires CHIETA_SESSION_SECRET"):
        Settings(
            _env_file=None,
            oidc_enabled=True,
            oidc_issuer_url="https://identity.example.test",
            oidc_client_id="chieta-test-client",
            oidc_client_secret="not-a-real-secret",
            oidc_redirect_uri="http://localhost/callback",
            session_secret="too-short",
        )


def test_password_hash_and_mfa_secret_helpers(monkeypatch) -> None:
    from app.core import security

    monkeypatch.setattr(
        security, "get_settings", lambda: Settings(_env_file=None, environment="test")
    )
    security._fernet.cache_clear()
    try:
        password_hash = hash_password("Unit-Test-Password-49!")
        encrypted = encrypt_mfa_secret("JBSWY3DPEHPK3PXP")
        assert password_hash != "Unit-Test-Password-49!"
        assert verify_password("Unit-Test-Password-49!", password_hash)
        assert not verify_password("wrong", password_hash)
        assert decrypt_mfa_secret(encrypted) == "JBSWY3DPEHPK3PXP"
        assert encrypted != "JBSWY3DPEHPK3PXP"
    finally:
        security._fernet.cache_clear()
