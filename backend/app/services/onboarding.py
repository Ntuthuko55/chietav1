"""Shared policy and password requirements for sign-in and protected resources."""

from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.identity import PolicyDocument, User, UserAcknowledgement

REQUIRED_POLICIES = {"confidentiality", "intellectual_property", "popia"}


def current_policies(db: Session) -> list[PolicyDocument]:
    statuses = (
        ["approved", "draft"] if get_settings().environment == "development" else ["approved"]
    )
    return list(
        db.scalars(
            select(PolicyDocument)
            .where(PolicyDocument.is_current.is_(True), PolicyDocument.status.in_(statuses))
            .order_by(PolicyDocument.code)
        )
    )


def password_change_required(user: User, auth_method: str) -> bool:
    return auth_method == "local" and user.must_change_password


def onboarding_status(
    db: Session, user: User, auth_method: str
) -> Literal["required", "configuration_required", "complete"]:
    if password_change_required(user, auth_method):
        return "required"
    documents = current_policies(db)
    if not REQUIRED_POLICIES.issubset(doc.code for doc in documents):
        return "configuration_required"
    document_ids = {doc.id for doc in documents}
    accepted = set(
        db.scalars(
            select(UserAcknowledgement.policy_document_id).where(
                UserAcknowledgement.user_id == user.id,
                UserAcknowledgement.policy_document_id.in_(document_ids),
            )
        )
    )
    return "complete" if document_ids <= accepted else "required"
