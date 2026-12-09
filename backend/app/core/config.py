"""Validated settings for the CHIETA Data Lab API process."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CHIETA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        enable_decoding=False,
    )

    environment: Literal["development", "test", "staging", "production"] = "development"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]
    log_level: str = "INFO"
    docs_enabled: bool = True
    database_url: SecretStr | None = Field(default=None, validation_alias="DATABASE_URL")
    database_pool_size: int = 5
    database_pool_overflow: int = 5
    database_pool_timeout_seconds: int = 20
    session_secret: SecretStr | None = None
    mfa_encryption_key: SecretStr | None = None
    local_auth_enabled: bool = True
    oidc_enabled: bool = Field(default=False, validation_alias="OIDC_ENABLED")
    oidc_issuer_url: str | None = Field(default=None, validation_alias="OIDC_ISSUER_URL")
    oidc_client_id: str | None = Field(default=None, validation_alias="OIDC_CLIENT_ID")
    oidc_client_secret: SecretStr | None = Field(
        default=None, validation_alias="OIDC_CLIENT_SECRET"
    )
    oidc_redirect_uri: str | None = Field(default=None, validation_alias="OIDC_REDIRECT_URI")
    oidc_recovery_url: str | None = Field(default=None, validation_alias="OIDC_RECOVERY_URL")
    storage_backend: Literal["local", "s3"] = "local"
    storage_root: str | None = None
    s3_bucket: str | None = None
    s3_region: str | None = None
    s3_endpoint_url: str | None = None
    s3_access_key_id: SecretStr | None = None
    s3_secret_access_key: SecretStr | None = None
    clamav_host: str | None = None
    clamav_port: int = 3310
    clamav_timeout_seconds: int = 30
    max_upload_bytes: int = 100 * 1024 * 1024
    upload_chunk_bytes: int = 5 * 1024 * 1024
    upload_session_hours: int = 24
    masking_key: SecretStr | None = None
    allow_owner_self_authorisation: bool = False
    session_cookie_name: str = "chieta_session"
    csrf_cookie_name: str = "chieta_csrf"
    session_idle_minutes: int = 30
    admin_idle_minutes: int = 30
    session_absolute_hours: int = 12
    session_warning_minutes: int = 2
    login_failure_limit: int = 5
    login_lock_minutes: int = 15
    auth_rate_limit_per_minute: int = 10
    mfa_required_roles: list[str] = ["Administrator", "Data Owner"]
    oidc_mfa_amr_values: list[str] = ["mfa", "otp"]
    seed_enabled: bool = False
    synthetic_test_submissions_enabled: bool = False

    @field_validator("oidc_recovery_url", mode="before")
    @classmethod
    def validate_recovery_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        url = HttpUrl(value)
        if url.scheme != "https" or url.username is not None or url.password is not None:
            raise ValueError("OIDC recovery requires an HTTPS URL without embedded credentials")
        return str(url)

    @field_validator("mfa_required_roles", mode="before")
    @classmethod
    def parse_mfa_roles(cls, value: object) -> object:
        if isinstance(value, str):
            return [role.strip() for role in value.split(",") if role.strip()]
        return value

    @field_validator("oidc_mfa_amr_values", mode="before")
    @classmethod
    def parse_oidc_amr_values(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip().lower() for item in value.split(",") if item.strip()]
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def allowed_origins(self) -> list[str]:
        return self.cors_origins

    @property
    def local_mfa_setup_deferral_enabled(self) -> bool:
        return self.local_auth_enabled and self.environment in {"development", "test"}

    @property
    def local_password_reset_enabled(self) -> bool:
        return self.local_auth_enabled and self.environment in {"development", "test"}

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("log_level must be a standard Python logging level")
        return normalized

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        if self.max_upload_bytes < 1 or self.upload_chunk_bytes < 1:
            raise ValueError("Upload size limits must be positive")
        if (
            self.database_pool_size < 1
            or self.database_pool_overflow < 0
            or self.database_pool_timeout_seconds < 1
        ):
            raise ValueError("Database pool limits must be positive (overflow may be zero)")
        if self.upload_chunk_bytes > self.max_upload_bytes:
            raise ValueError("Upload chunks cannot exceed the maximum file size")
        if self.clamav_port not in range(1, 65536) or self.clamav_timeout_seconds < 1:
            raise ValueError("ClamAV connection settings are invalid")
        if self.storage_backend == "s3" and not (self.s3_bucket and self.s3_region):
            raise ValueError("S3 storage requires CHIETA_S3_BUCKET and CHIETA_S3_REGION")
        if self.oidc_enabled and not all(
            [
                self.oidc_issuer_url,
                self.oidc_client_id,
                self.oidc_client_secret,
                self.oidc_redirect_uri,
            ]
        ):
            raise ValueError("OIDC_ENABLED requires issuer, client, secret and redirect settings")
        if self.oidc_enabled and (
            not self.session_secret or len(self.session_secret.get_secret_value()) < 32
        ):
            raise ValueError("OIDC requires CHIETA_SESSION_SECRET with at least 32 characters")
        if self.environment == "production":
            if self.local_auth_enabled:
                raise ValueError("Local authentication must be disabled in production")
            if not self.oidc_enabled:
                raise ValueError("Production requires a configured OIDC provider")
            if not self.session_secret or len(self.session_secret.get_secret_value()) < 32:
                raise ValueError(
                    "Production requires CHIETA_SESSION_SECRET with at least 32 characters"
                )
            if not self.mfa_encryption_key:
                raise ValueError("Production requires CHIETA_MFA_ENCRYPTION_KEY")
            if self.docs_enabled:
                raise ValueError("API documentation must be disabled in production")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
