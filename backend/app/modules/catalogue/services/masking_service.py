"""Reusable server-side column treatments for later governed data access."""

from __future__ import annotations

import hashlib
import hmac
from datetime import date, datetime
from decimal import Decimal

from app.core.config import get_settings


class TreatmentBlocked(ValueError):
    """Raised when the requested field treatment cannot be safely applied."""


def apply_treatment(
    value: object,
    treatment: str,
    *,
    authorised_to_show: bool = False,
    band_size: int = 10,
) -> object | None:
    if treatment == "drop":
        return None
    if treatment == "review":
        raise TreatmentBlocked("This field is blocked until a treatment decision is made.")
    if treatment == "show":
        if not authorised_to_show:
            raise TreatmentBlocked("Showing this field requires a matching access grant.")
        return value
    if value is None:
        return None
    if treatment == "mask":
        text = str(value)
        if len(text) <= 3:
            return "*" * len(text)
        return "*" * (len(text) - 3) + text[-3:]
    if treatment == "pseudonymise":
        key = get_settings().masking_key
        if not key:
            raise TreatmentBlocked("Pseudonymisation requires a configured CHIETA masking key.")
        digest = hmac.new(
            key.get_secret_value().encode(), str(value).encode(), hashlib.sha256
        ).hexdigest()
        return f"P-{digest[:20]}"
    if treatment == "generalise":
        if isinstance(value, (datetime, date)):
            return value.strftime("%Y-%m")
        if isinstance(value, (int, float, Decimal)):
            size = max(1, band_size)
            lower = int(value // size) * size
            return f"{lower}-{lower + size - 1}"
        return "Other" if value else value
    raise TreatmentBlocked("Unknown field treatment.")
