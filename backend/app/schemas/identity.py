"""Validated request and response schemas for identity and application services."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(StrictSchema):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)
    remember_device: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
            raise ValueError("Enter a valid work email address")
        return normalized


class LoginResponse(BaseModel):
    status: Literal["authenticated", "mfa_required", "mfa_setup_required", "onboarding_required"]
    display_name: str
    roles: list[str]
    next_route: str
    remember_device_available: bool = True


class MfaCodeRequest(StrictSchema):
    code: str = Field(min_length=6, max_length=32)


class MfaEnrollRequest(StrictSchema):
    code: str | None = Field(default=None, min_length=6, max_length=8)


class MfaEnrollResponse(BaseModel):
    status: Literal["setup_required", "verified"]
    otpauth_uri: str | None = None
    qr_svg: str | None = None
    recovery_codes: list[str] | None = None


class ProfileResponse(BaseModel):
    id: UUID
    email: str
    display_name: str
    department: str | None
    roles: list[str]
    active_role: str | None
    must_change_password: bool
    onboarding_required: bool
    mfa_enabled: bool
    account_status: str


class SessionResponse(BaseModel):
    status: Literal[
        "anonymous", "mfa_required", "mfa_setup_required", "onboarding_required", "authenticated"
    ]
    display_name: str | None = None
    roles: list[str] = Field(default_factory=list)
    csrf_token: str | None = None
    idle_expires_at: datetime | None = None
    absolute_expires_at: datetime | None = None


class PreferenceResponse(BaseModel):
    theme: Literal["light", "dark", "high-contrast", "system"]
    text_size: Literal[100, 125, 150]
    number_format: str
    date_format: str
    language: str
    reduced_motion: bool
    colour_blind_safe: bool
    default_landing_page: str
    reporting_year_id: UUID | None = None
    reporting_period_id: UUID | None = None


class PreferenceUpdate(StrictSchema):
    theme: Literal["light", "dark", "high-contrast", "system"] | None = None
    text_size: Literal[100, 125, 150] | None = None
    number_format: Literal["en-ZA", "en-US"] | None = None
    date_format: Literal["yyyy-MM-dd", "dd MMM yyyy", "dd/MM/yyyy"] | None = None
    language: Literal["en-ZA", "af-ZA", "zu-ZA", "st-ZA"] | None = None
    reduced_motion: bool | None = None
    colour_blind_safe: bool | None = None
    default_landing_page: Literal["/", "/data-catalogue", "/performance", "/dashboards"] | None = (
        None
    )


class PasswordUpdate(StrictSchema):
    current_password: str | None = Field(default=None, max_length=1024)
    new_password: str = Field(min_length=12, max_length=1024)
    confirm_password: str = Field(min_length=12, max_length=1024)


class LocalPasswordResetRequest(StrictSchema):
    email: str = Field(min_length=3, max_length=320)
    new_password: str = Field(min_length=12, max_length=1024)
    confirm_password: str = Field(min_length=12, max_length=1024)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
            raise ValueError("Enter a valid work email address")
        return normalized


class AcknowledgementRequest(StrictSchema):
    policy_id: UUID
    acknowledged: bool


class PolicyResponse(BaseModel):
    id: UUID
    code: str
    version: str
    title: str
    body: str
    status: str
    acknowledged: bool


class RoleContextRequest(StrictSchema):
    role_id: UUID | None


class NotificationUpdate(StrictSchema):
    read: bool


class NotificationPreferenceUpdate(StrictSchema):
    category: Literal["validation", "authorisation", "review", "sharing", "security", "system"]
    in_app_enabled: bool
    email_enabled: bool
    digest_frequency: Literal["immediately", "hourly", "daily_0700", "weekly", "off"]


class ReportingContextUpdate(StrictSchema):
    financial_year_id: UUID
    reporting_period_id: UUID
