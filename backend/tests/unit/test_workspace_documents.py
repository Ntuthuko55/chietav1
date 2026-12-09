"""Synthetic, isolated SQL policy tests; SQLite is only the test query adapter."""

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.dependencies import Actor
from app.models.identity import User
from app.modules.catalogue.models import (
    DataOwnerAssignment,
    Dataset,
    DatasetAccessGrant,
    DatasetAuthorisation,
    DatasetFile,
    DatasetVersion,
    UploadSession,
)
from app.modules.performance.models import AppPerformanceRecord
from app.services.workspace import workspace_documents


@pytest.fixture
def records():
    engine = create_engine("sqlite://")
    for model in (
        User,
        Dataset,
        DatasetVersion,
        DatasetAuthorisation,
        DataOwnerAssignment,
        DatasetAccessGrant,
        DatasetFile,
        UploadSession,
        AppPerformanceRecord,
    ):
        model.__table__.create(engine)
    with Session(engine) as db:
        uploader = User(
            id=uuid4(), email="uploader@example.test", display_name="Synthetic uploader"
        )
        owner = User(id=uuid4(), email="owner@example.test", display_name="Synthetic owner")
        outsider = User(id=uuid4(), email="other@example.test", display_name="Synthetic other")
        db.add_all([uploader, owner, outsider])
        db.flush()
        purpose_id = uuid4()
        versions = []
        for index, status in enumerate(
            ("pending", "approved", "rejected", "approved_with_conditions")
        ):
            dataset = Dataset(
                id=uuid4(),
                name=f"Synthetic document {index}",
                description="Synthetic test only",
                category_id=uuid4(),
                owner_user_id=owner.id,
                created_by=uploader.id,
                source_organisation="Synthetic",
                source_description="Test",
                permitted_purpose_id=purpose_id,
                lawful_basis="consent",
                sensitivity="internal",
                authorisation_status=status,
            )
            authorisation = DatasetAuthorisation(
                id=uuid4(),
                dataset_id=dataset.id,
                requester_id=uploader.id,
                owner_user_id=owner.id,
                purpose_id=purpose_id,
                lawful_basis="consent",
                reference=f"SYN-{index}",
                student_access="none",
                valid_from=date.today() - timedelta(days=1),
                valid_until=date.today() + timedelta(days=10),
                status=status,
            )
            version = DatasetVersion(
                id=uuid4(),
                dataset_id=dataset.id,
                version_number=1,
                original_filename=f"synthetic-{index}.csv",
                file_size=10,
                file_format="csv",
                sha256="0" * 64,
                storage_key=f"synthetic/{index}",
                uploader_id=uploader.id,
                authorisation_id=authorisation.id,
                idempotency_key=str(uuid4()),
            )
            db.add_all([dataset, authorisation, version])
            versions.append(version)
        upload = UploadSession(
            id=uuid4(),
            uploader_id=uploader.id,
            original_filename="synthetic-draft.csv",
            file_format="csv",
            content_type="text/csv",
            total_size=10,
            total_chunks=1,
            chunk_size=10,
            status="scan_unavailable",
            current_step=2,
            idempotency_key=str(uuid4()),
            expires_at=datetime.now(UTC) + timedelta(days=1),
        )
        db.add(upload)
        db.commit()
        yield db, uploader, owner, outsider, versions, upload
    engine.dispose()


def actor(user, *permissions):
    return Actor(
        user=user,
        session=SimpleNamespace(active_role_id=None),
        roles=(),
        permissions=frozenset({"workspace:read", *permissions}),
    )


def test_uploader_sees_own_statuses_and_scan_is_not_pending_approval(records):
    db, uploader, _, _, _, _ = records
    result = workspace_documents(db, actor(uploader, "datasets:upload"), "all", "", 2, 0)
    assert result.total == 5
    assert len(result.items) == 2
    assert result.counts == {
        "all": 5,
        "pending": 1,
        "approved": 2,
        "rejected": 1,
        "in_progress": 1,
        "other": 0,
    }
    rejected = workspace_documents(db, actor(uploader, "datasets:upload"), "rejected", "", 10, 0)
    assert [item.status for item in rejected.items] == ["rejected"]
    assert rejected.items[0].route.startswith("/catalogue/")


def test_other_uploader_cannot_see_private_requests_or_drafts(records):
    db, _, _, outsider, _, _ = records
    result = workspace_documents(db, actor(outsider, "datasets:upload"), "all", "", 10, 0)
    assert result.total == 0
    assert result.counts["all"] == 0


def test_reader_sees_only_current_approved_datasets_and_restricted_grant_is_required(records):
    db, _, _, outsider, versions, _ = records
    reader = actor(outsider, "datasets:view_approved")
    assert workspace_documents(db, reader, "all", "", 10, 0).total == 2
    db.get(Dataset, versions[1].dataset_id).sensitivity = "highly_restricted"
    db.commit()
    assert workspace_documents(db, reader, "all", "", 10, 0).total == 1
    db.get(DatasetAuthorisation, versions[3].authorisation_id).valid_until = (
        date.today() - timedelta(days=1)
    )
    db.commit()
    assert workspace_documents(db, reader, "all", "", 10, 0).total == 0


def test_assigned_owner_gets_review_link_and_admin_gets_read_only_link(records):
    db, _, owner, outsider, _, _ = records
    pending = workspace_documents(db, actor(owner, "datasets:authorize"), "pending", "", 10, 0)
    assert pending.total == 1
    assert pending.items[0].action_label == "Review"
    assert "status=all#request-" in pending.items[0].route
    admin = workspace_documents(
        db, actor(outsider, "datasets:authorization_queue:read"), "all", "", 10, 0
    )
    assert admin.total == 4
    assert all(item.action_label == "View request" for item in admin.items)


def test_submitted_file_never_duplicates_its_version_and_search_is_literal(records):
    db, uploader, _, _, versions, upload = records
    db.add(
        DatasetFile(
            upload_session_id=upload.id,
            dataset_version_id=versions[0].id,
            original_filename=upload.original_filename,
            file_size=10,
            file_format="csv",
            content_type="text/csv",
            sha256="0" * 64,
            storage_key="synthetic/linked",
            uploaded_by=uploader.id,
        )
    )
    db.commit()
    user = actor(uploader, "datasets:upload")
    assert workspace_documents(db, user, "all", "", 10, 0).total == 4
    assert workspace_documents(db, user, "all", "%", 10, 0).total == 0
    assert workspace_documents(db, user, "all", "synthetic-2", 10, 0).total == 1


def test_new_approval_and_new_source_states_update_totals(records):
    db, uploader, _, _, versions, upload = records
    user = actor(uploader, "datasets:upload")
    db.get(DatasetAuthorisation, versions[0].authorisation_id).status = "approved"
    upload.status = "processing"
    db.commit()
    result = workspace_documents(db, user, "other", "", 10, 0)
    assert result.counts["pending"] == 0
    assert result.counts["approved"] == 3
    assert result.counts["other"] == result.total == 1
    assert result.items[0].status == "processing"


def test_active_role_does_not_inherit_administrator_queue_access(records):
    db, _, _, outsider, _, _ = records
    admin_role = SimpleNamespace(id=uuid4(), name="Administrator")
    owner_role = SimpleNamespace(id=uuid4(), name="Data Owner")
    user = Actor(
        user=outsider,
        session=SimpleNamespace(active_role_id=owner_role.id),
        roles=(admin_role, owner_role),
        permissions=frozenset({"datasets:authorize", "workspace:read"}),
    )
    assert workspace_documents(db, user, "all", "", 10, 0).total == 0
