"""Strategic management lifecycle and request validation tests."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.strategic_management.models import ManagementIntervention
from app.modules.strategic_management.router import _transition
from app.modules.strategic_management.schemas import (
    ConfiguredOptionsUpdate,
    ProgressInput,
)


def actor():
    return SimpleNamespace(user=SimpleNamespace(id=uuid4()))


def intervention(status="DRAFT"):
    return SimpleNamespace(status=status, status_history=[])


def test_intervention_lifecycle_records_actor_reason_and_transition():
    row = ManagementIntervention(status="DRAFT", status_history=[])
    user = actor()

    _transition(row, "SUBMITTED", "Ready for review", user)

    assert row.status == "SUBMITTED"
    assert row.status_history[0]["from"] == "DRAFT"
    assert row.status_history[0]["to"] == "SUBMITTED"
    assert row.status_history[0]["reason"] == "Ready for review"
    assert row.status_history[0]["user_id"] == str(user.user.id)
    assert row.status_history[0]["at"]


def test_intervention_lifecycle_rejects_unpermitted_transition():
    row = ManagementIntervention(status="DRAFT", status_history=[])

    with pytest.raises(HTTPException) as error:
        _transition(row, "APPROVED", "Skip review", actor())

    assert error.value.status_code == 409
    assert error.value.detail["code"] == "INVALID_TRANSITION"
    assert row.status == "DRAFT"


def test_progress_payload_rejects_percentage_above_one_hundred():
    with pytest.raises(ValidationError):
        ProgressInput(progress=101, comment="Progress updated")


def test_configured_option_codes_must_be_unique_and_well_formed():
    with pytest.raises(ValidationError):
        ConfiguredOptionsUpdate(
            options=[
                {"code": "RISK_MITIGATION", "label": "Risk mitigation"},
                {"code": "RISK_MITIGATION", "label": "Another label"},
            ]
        )

    with pytest.raises(ValidationError):
        ConfiguredOptionsUpdate(options=[{"code": "lowercase", "label": "Invalid code"}])
