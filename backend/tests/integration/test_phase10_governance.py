"""PostgreSQL migration, worker lifecycle and governance permission checks."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url


@pytest.mark.integration
def test_phase10_postgres_migrations_worker_and_access_control(monkeypatch, request) -> None:
    database_url = os.getenv("CHIETA_PHASE10_REVIEW_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set CHIETA_PHASE10_REVIEW_DATABASE_URL to a disposable local phase10_review database."
        )
    parsed = make_url(database_url)
    if parsed.host not in {"127.0.0.1", "localhost", "::1"}:
        pytest.fail("Phase 10 integration tests only allow a loopback PostgreSQL host.")
    if "phase10_review" not in (parsed.database or "").lower():
        pytest.fail("Use a disposable database whose name contains 'phase10_review'.")

    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("CHIETA_ENVIRONMENT", "development")
    monkeypatch.setenv("CHIETA_LOCAL_AUTH_ENABLED", "true")

    from app.api.dependencies import Actor, get_db, require_onboarded
    from app.api.v1.auth import onboarded_csrf_actor
    from app.core.config import get_settings
    from app.db import session as db_session
    from app.main import app
    from app.models.identity import AuditEvent, User, UserSession
    from app.modules.catalogue.models import (
        ColumnProfile,
        DataPurpose,
        Dataset,
        DatasetCategory,
        DatasetColumn,
        DatasetFile,
        DatasetVersion,
        DatasetWorksheet,
        IngestionFinding,
        UploadSession,
    )
    from app.modules.enterprise_governance.models import (
        GovernanceJobDefinition,
        GovernanceJobRun,
        GovernanceQualityIssue,
        GovernanceQualityRule,
        GovernanceQualityRun,
        GovernanceWorkerHeartbeat,
    )
    from app.modules.enterprise_governance.worker import _heartbeat, run_once

    get_settings.cache_clear()
    db_session.dispose_database()

    def reset_application_database() -> None:
        db_session.dispose_database()
        get_settings.cache_clear()
        app.dependency_overrides.clear()

    request.addfinalizer(reset_application_database)

    backend_root = Path(__file__).resolve().parents[2]
    alembic_config = Config(str(backend_root / "alembic.ini"))
    command.upgrade(alembic_config, "head")

    engine = db_session.get_engine()
    with engine.connect() as connection:
        revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert revision == "a6e0b4c92f31"
    tables = set(inspect(engine).get_table_names())
    assert {
        "governance_quality_runs",
        "governance_quality_issues",
        "governance_integration_executions",
        "governance_worker_heartbeats",
        "governance_dictionary_history",
    }.issubset(tables)
    finding_columns = {
        column["name"] for column in inspect(engine).get_columns("ingestion_findings")
    }
    assert {"status", "assigned_to", "resolved_by", "resolved_at"}.issubset(finding_columns)

    factory = db_session.get_session_factory()
    job_code = f"phase10-review-{uuid4().hex[:12]}"
    with factory() as db:
        job = GovernanceJobDefinition(
            code=job_code,
            name="Synthetic retry lifecycle check",
            description="Unsupported handler used to exercise bounded retry behavior.",
            enabled=False,
            handler_key="synthetic_unsupported_handler",
            max_attempts=2,
            is_synthetic=True,
        )
        db.add(job)
        db.flush()
        first_run = GovernanceJobRun(
            job_id=job.id,
            status="pending",
            attempt=1,
            message="",
            is_synthetic=True,
        )
        db.add(first_run)
        db.commit()
        first_run_id = first_run.id

    worker_id = f"phase10-review-{uuid4().hex[:12]}"
    _heartbeat(factory, worker_id)
    assert run_once(factory) is True
    with factory() as db:
        heartbeat = db.get(GovernanceWorkerHeartbeat, worker_id)
        failed_run = db.get(GovernanceJobRun, first_run_id)
        retries = db.query(GovernanceJobRun).filter_by(job_id=job.id, status="pending").all()
        assert heartbeat is not None
        assert failed_run is not None and failed_run.status == "failed"
        assert "source data was not changed" in failed_run.message
        assert len(retries) == 1 and retries[0].attempt == 2
        db.delete(retries[0])
        db.delete(failed_run)
        db.delete(db.get(GovernanceJobDefinition, job.id))
        db.commit()

    actor_user_id = uuid4()
    with factory() as db:
        user = User(
            id=actor_user_id,
            email="phase10-review@synthetic.test",
            display_name="Synthetic Governance Reviewer",
            status="active",
            auth_source="local",
            password_history=[],
            must_change_password=False,
        )
        category = DatasetCategory(
            code=f"phase10-{uuid4().hex[:8]}",
            name=f"Phase 10 Synthetic {uuid4().hex[:8]}",
        )
        purpose = DataPurpose(
            code=f"phase10-{uuid4().hex[:8]}",
            name="Phase 10 synthetic quality test",
            description="Disposable PostgreSQL integration fixture.",
        )
        db.add_all((user, category, purpose))
        db.flush()
        dataset = Dataset(
            name="Phase 10 synthetic dataset",
            description="Disposable quality integration fixture.",
            category_id=category.id,
            owner_user_id=user.id,
            created_by=user.id,
            source_organisation="Synthetic test",
            source_description="No operational source data.",
            permitted_purpose_id=purpose.id,
            lawful_basis="not_applicable",
            authorisation_status="approved",
        )
        db.add(dataset)
        db.flush()
        upload = UploadSession(
            uploader_id=user.id,
            original_filename="synthetic_phase10.xlsx",
            file_format="xlsx",
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            total_size=8,
            total_chunks=1,
            chunk_size=8,
            idempotency_key=f"phase10-{uuid4().hex}",
            expires_at=datetime.now(UTC),
        )
        db.add(upload)
        db.flush()
        dataset_file = DatasetFile(
            upload_session_id=upload.id,
            original_filename=upload.original_filename,
            file_size=8,
            file_format="xlsx",
            content_type=upload.content_type,
            sha256="0" * 64,
            storage_key=f"synthetic/phase10-{uuid4().hex}.xlsx",
            uploaded_by=user.id,
        )
        db.add(dataset_file)
        db.flush()
        version = DatasetVersion(
            dataset_id=dataset.id,
            version_number=1,
            original_filename=dataset_file.original_filename,
            file_size=dataset_file.file_size,
            file_format="xlsx",
            sha256=dataset_file.sha256,
            storage_key=dataset_file.storage_key,
            uploader_id=user.id,
            idempotency_key=f"phase10-{uuid4().hex}",
            record_count=2,
            worksheet_count=1,
        )
        db.add(version)
        db.flush()
        dataset_file.dataset_version_id = version.id
        worksheet = DatasetWorksheet(
            dataset_file_id=dataset_file.id,
            sheet_name="Synthetic",
            sheet_index=0,
            selected=True,
            row_count=3,
            column_count=1,
            header_row=1,
        )
        db.add(worksheet)
        db.flush()
        column = DatasetColumn(
            dataset_version_id=version.id,
            worksheet_id=worksheet.id,
            position=1,
            original_name="Hours",
            canonical_field_name="hours",
            inferred_type="decimal",
            total_records=2,
            missing_values=1,
            missing_percent=50.0,
            distinct_count=1,
            duplicate_values=0,
            minimum_value="1",
            maximum_value="2",
            sensitivity="public",
            treatment="show",
            profiling_flags=[],
        )
        db.add(column)
        db.flush()
        db.add(
            ColumnProfile(
                dataset_column_id=column.id,
                excel_errors={"#REF!": 1},
                sensitivity_suggestions=[],
                sample_count=2,
                suppressed=False,
            )
        )
        rules = [
            GovernanceQualityRule(
                name="Synthetic required hours",
                dimension="completeness",
                dataset_id=dataset.id,
                field_name="hours",
                rule_type="not_null",
                configuration={},
                created_by=user.id,
            ),
            GovernanceQualityRule(
                name="Synthetic spreadsheet errors",
                dimension="validity",
                dataset_id=dataset.id,
                field_name="hours",
                rule_type="no_excel_errors",
                configuration={},
                created_by=user.id,
            ),
            GovernanceQualityRule(
                name="Synthetic missing percentage cap",
                dimension="completeness",
                dataset_id=dataset.id,
                field_name="hours",
                rule_type="max_missing_percent",
                configuration={"maximum_percent": 20},
                created_by=user.id,
            ),
            GovernanceQualityRule(
                name="Synthetic distinct values floor",
                dimension="uniqueness",
                dataset_id=dataset.id,
                field_name="hours",
                rule_type="minimum_distinct_count",
                configuration={"minimum": 2},
                created_by=user.id,
            ),
            GovernanceQualityRule(
                name="Synthetic numeric range",
                dimension="validity",
                dataset_id=dataset.id,
                field_name="hours",
                rule_type="numeric_range",
                configuration={"minimum": 0, "maximum": 3},
                created_by=user.id,
            ),
            GovernanceQualityRule(
                name="Synthetic uniqueness",
                dimension="uniqueness",
                dataset_id=dataset.id,
                field_name="hours",
                rule_type="unique",
                configuration={},
                created_by=user.id,
            ),
        ]
        db.add_all(rules)
        db.flush()
        quality_job = GovernanceJobDefinition(
            code=f"phase10-quality-{uuid4().hex[:12]}",
            name="Synthetic quality validation",
            description="Exercise persisted profile rule execution.",
            enabled=False,
            handler_key="quality_validation",
            max_attempts=1,
            dataset_id=dataset.id,
            is_synthetic=True,
        )
        db.add(quality_job)
        db.flush()
        quality_queued = GovernanceJobRun(
            job_id=quality_job.id,
            dataset_id=dataset.id,
            status="pending",
            attempt=1,
            requested_by=user.id,
            is_synthetic=True,
        )
        db.add(quality_queued)
        finding = IngestionFinding(
            dataset_version_id=version.id,
            finding_code="SYNTHETIC_INGESTION_FINDING",
            severity="warning",
            message="Synthetic finding for issue workflow coverage.",
            details={"synthetic": True},
        )
        db.add(finding)
        db.commit()
        quality_job_id = quality_job.id
        dataset_id = dataset.id
        finding_id = finding.id

    assert run_once(factory) is True
    with factory() as db:
        quality_run = db.query(GovernanceQualityRun).filter_by(dataset_id=dataset_id).one()
        quality_issues = db.query(GovernanceQualityIssue).filter_by(run_id=quality_run.id).all()
        assert quality_run.status == "completed_with_findings"
        assert quality_run.rules_evaluated == 6
        assert len(quality_issues) == 4
        completed_quality_job = db.query(GovernanceJobRun).filter_by(job_id=quality_job_id).one()
        assert completed_quality_job.status == "completed"

    permission_set = {"value": frozenset()}

    def override_actor() -> Actor:
        user = User(
            id=actor_user_id,
            email="phase10-review@synthetic.test",
            display_name="Synthetic Governance Reviewer",
            status="active",
        )
        session = UserSession(id=uuid4(), user_id=actor_user_id)
        return Actor(user=user, session=session, roles=(), permissions=permission_set["value"])

    def override_database():
        with factory() as db:
            yield db

    app.dependency_overrides[onboarded_csrf_actor] = override_actor
    app.dependency_overrides[require_onboarded] = override_actor
    app.dependency_overrides[get_db] = override_database
    with TestClient(app) as client:
        denied = client.get("/api/v1/governance/data-quality/issues")
        assert denied.status_code == 403
        permission_set["value"] = frozenset({"governance:quality.manage", "datasets:upload"})
        allowed = client.get("/api/v1/governance/data-quality/issues")
        assert allowed.status_code == 200
        assert any(
            row["id"] == str(finding_id) and row["kind"] == "ingestion"
            for row in allowed.json()["items"]
        )
        resolved = client.patch(
            f"/api/v1/governance/data-quality/issues/{finding_id}",
            json={
                "kind": "ingestion",
                "assigned_to": None,
                "resolution_comment": "Synthetic issue reviewed.",
                "status": "resolved",
            },
        )
        assert resolved.status_code == 200, resolved.text
        assert resolved.json()["status"] == "resolved"

    with factory() as db:
        stored_finding = db.get(IngestionFinding, finding_id)
        assert stored_finding is not None and stored_finding.status == "resolved"
        audit = db.query(AuditEvent).filter_by(event_code="governance.quality_issue.updated").one()
        assert audit.outcome == "success"
