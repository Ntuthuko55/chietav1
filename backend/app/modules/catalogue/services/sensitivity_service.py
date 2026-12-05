"""Suggestion-only column sensitivity checks. Suggestions never grant access."""

from __future__ import annotations

import re

_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
_PHONE = re.compile(r"^(?:\+?27|0)\d{9}$")
_SA_ID = re.compile(r"^\d{13}$")
_PASSPORT = re.compile(r"^[A-Z0-9]{7,12}$", re.IGNORECASE)
_BANK_ACCOUNT = re.compile(r"^\d{8,13}$")


def sensitivity_suggestions(column_name: str, samples: list[object]) -> list[str]:
    name = re.sub(r"[^a-z0-9]+", " ", column_name.lower()).strip()
    suggestions: set[str] = set()
    name_rules = {
        "identity_number": ("identity", "id number", "sa id", "id no"),
        "passport_number": ("passport",),
        "name": ("name", "surname", "first name", "last name"),
        "email": ("email", "e mail"),
        "telephone": ("phone", "telephone", "mobile", "cell number"),
        "residential_address": ("address", "residential", "street"),
        "date_of_birth": ("date of birth", "birth date", "dob"),
        "bank_account": ("bank account", "account number", "banking"),
        "learner_identifier": ("learner id", "learner number", "student id"),
        "employee_identifier": ("employee id", "staff number", "persal"),
        "free_text": ("comment", "narrative", "notes", "description", "free text"),
    }
    for flag, terms in name_rules.items():
        if any(term in name for term in terms):
            suggestions.add(flag)
    for value in samples:
        if value is None:
            continue
        candidate = str(value).strip().replace(" ", "").replace("-", "")
        if _EMAIL.fullmatch(candidate):
            suggestions.add("email_pattern")
        elif _PHONE.fullmatch(candidate):
            suggestions.add("telephone_pattern")
        elif _SA_ID.fullmatch(candidate):
            suggestions.add("sa_identity_number_pattern")
        elif (
            _PASSPORT.fullmatch(candidate)
            and any(char.isalpha() for char in candidate)
            and any(char.isdigit() for char in candidate)
        ):
            suggestions.add("possible_passport_pattern")
        elif _BANK_ACCOUNT.fullmatch(candidate):
            suggestions.add("possible_bank_account_pattern")
    return sorted(suggestions)


def inferred_sensitivity(suggestions: list[str]) -> str:
    """Return unclassified unless a human has explicitly classified the field."""
    return "unclassified"
