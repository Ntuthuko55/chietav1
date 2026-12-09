"""Workspace document groups retain the recorded approval and upload states."""

from sqlalchemy.orm import Session

from app.api.dependencies import Actor
from app.repositories.workspace import fetch_documents
from app.schemas.workspace import DocumentFilter, WorkspaceDocument, WorkspaceDocuments

STATUS_GROUPS = {
    "pending": {"pending"},
    "approved": {"approved", "approved_with_conditions"},
    "rejected": {"rejected"},
    "in_progress": {
        "created",
        "uploading",
        "scanned",
        "profiled",
        "scan_unavailable",
        "scan_failed",
        "failed",
        "not_submitted",
        "changes_requested",
    },
    "other": {"expired", "revoked", "expired_upload"},
}


def workspace_documents(
    db: Session,
    actor: Actor,
    status: DocumentFilter,
    search: str,
    limit: int,
    offset: int,
) -> WorkspaceDocuments:
    rows, raw_counts, total = fetch_documents(
        db,
        actor,
        STATUS_GROUPS.get(status),
        search.strip(),
        limit,
        offset,
        excluded_statuses=set().union(
            *(values for group, values in STATUS_GROUPS.items() if group != "other")
        )
        if status == "other"
        else None,
    )
    counts = {
        group: sum(raw_counts.get(value, 0) for value in values)
        for group, values in STATUS_GROUPS.items()
    }
    counts["all"] = sum(raw_counts.values())
    # Future source states remain visible in All and Other rather than disappearing.
    counts["other"] = counts["all"] - sum(
        counts[key]
        for key in (
            "pending",
            "approved",
            "rejected",
            "in_progress",
        )
    )
    return WorkspaceDocuments(
        items=[WorkspaceDocument.model_validate(row) for row in rows],
        counts=counts,
        total=total,
        limit=limit,
        offset=offset,
    )
