"""Expire stale catalogue authorisations and remove expired upload objects.

Run this command daily from the deployment scheduler:
    python -m app.scripts.cleanup_catalogue
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import select

from app.db.session import get_session_factory
from app.models.identity import Notification
from app.modules.catalogue.models import (
    Dataset,
    DatasetAccessGrant,
    DatasetAuthorisation,
    DatasetFile,
    DatasetWorksheet,
    FileScanResult,
    UploadChunk,
    UploadDraft,
    UploadSession,
)
from app.modules.catalogue.services.storage_service import get_storage_service


def _business_days_elapsed(start: date, end: date) -> int:
    days = 0
    cursor = start
    while cursor < end:
        cursor = date.fromordinal(cursor.toordinal() + 1)
        if cursor.weekday() < 5:
            days += 1
    return days


def cleanup_catalogue() -> tuple[int, int, int]:
    now = datetime.now(UTC)
    today = now.date()
    factory = get_session_factory()
    db = factory()
    expired_uploads = 0
    expired_authorisations = 0
    reminders = 0
    try:
        storage = get_storage_service()
        sessions = db.scalars(
            select(UploadSession).where(
                UploadSession.expires_at <= now,
                UploadSession.status.notin_(("submitted", "cancelled", "expired")),
            )
        ).all()
        for session in sessions:
            chunks = db.scalars(
                select(UploadChunk).where(UploadChunk.upload_session_id == session.id)
            ).all()
            files = db.scalars(
                select(DatasetFile).where(
                    DatasetFile.upload_session_id == session.id,
                    DatasetFile.dataset_version_id.is_(None),
                )
            ).all()
            evidence = (session.draft_data or {}).get("evidence")
            storage_keys = [item.storage_key for item in chunks]
            storage_keys.extend(item.storage_key for item in files)
            if isinstance(evidence, dict) and isinstance(evidence.get("storage_key"), str):
                storage_keys.append(evidence["storage_key"])
            # Keep the database retryable if private object deletion is unavailable.
            for key in storage_keys:
                storage.delete(key)
            for file_row in files:
                db.query(FileScanResult).filter(
                    FileScanResult.dataset_file_id == file_row.id
                ).delete(synchronize_session=False)
                db.query(DatasetWorksheet).filter(
                    DatasetWorksheet.dataset_file_id == file_row.id
                ).delete(synchronize_session=False)
                db.delete(file_row)
            db.query(UploadChunk).filter(UploadChunk.upload_session_id == session.id).delete(
                synchronize_session=False
            )
            db.query(UploadDraft).filter(UploadDraft.upload_session_id == session.id).delete(
                synchronize_session=False
            )
            session.status = "expired"
            session.draft_data = {}
            db.commit()
            expired_uploads += 1

        auth_rows = db.scalars(
            select(DatasetAuthorisation).where(
                DatasetAuthorisation.status.in_(
                    ("pending", "approved", "approved_with_conditions", "changes_requested")
                ),
                DatasetAuthorisation.valid_until < today,
            )
        ).all()
        for row in auth_rows:
            row.status = "expired"
            dataset = db.get(Dataset, row.dataset_id)
            latest_id = db.scalar(
                select(DatasetAuthorisation.id)
                .where(DatasetAuthorisation.dataset_id == row.dataset_id)
                .order_by(DatasetAuthorisation.submitted_at.desc())
                .limit(1)
            )
            if dataset and latest_id == row.id:
                dataset.authorisation_status = "expired"
            db.query(DatasetAccessGrant).filter(
                DatasetAccessGrant.dataset_id == row.dataset_id,
                DatasetAccessGrant.purpose_id == row.purpose_id,
                DatasetAccessGrant.revoked_at.is_(None),
            ).update({DatasetAccessGrant.revoked_at: now}, synchronize_session=False)
            expired_authorisations += 1

        pending_rows = db.scalars(
            select(DatasetAuthorisation).where(
                DatasetAuthorisation.status == "pending",
                DatasetAuthorisation.valid_until >= today,
            )
        ).all()
        for row in pending_rows:
            if _business_days_elapsed(row.submitted_at.date(), today) < 3:
                continue
            marker = f"authorisation_id={row.id}"
            if db.scalar(
                select(Notification.id).where(
                    Notification.user_id == row.owner_user_id,
                    Notification.category == "authorisation",
                    Notification.title == "Authorisation reminder pending delivery",
                    Notification.body.contains(marker),
                )
            ):
                continue
            db.add(
                Notification(
                    user_id=row.owner_user_id,
                    category="authorisation",
                    title="Authorisation reminder pending delivery",
                    body=(
                        "A dataset request is awaiting review. Email delivery is not configured; "
                        f"this reminder is available in the application. {marker}"
                    ),
                    route="/catalogue/authorisations",
                )
            )
            reminders += 1
        db.commit()
    finally:
        db.close()
    return expired_uploads, expired_authorisations, reminders


if __name__ == "__main__":
    uploads, authorisations, reminder_count = cleanup_catalogue()
    print(
        "Catalogue cleanup completed: "
        f"{uploads} upload sessions expired, {authorisations} authorisations expired, "
        f"{reminder_count} in-app reminders recorded."
    )
