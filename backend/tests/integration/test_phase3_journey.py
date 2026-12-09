"""Synthetic PostgreSQL-to-HTTP journey for the governed catalogue."""

from __future__ import annotations

import hashlib
import io
import os
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pyotp
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select, text
from sqlalchemy.engine import make_url

FIXTURE_DIRECTORY = Path(__file__).resolve().parents[1] / "fixtures" / "phase3"


@pytest.mark.integration
def test_synthetic_workbook_upload_review_and_approval(monkeypatch, tmp_path, request) -> None:
    database_url = os.getenv("CHIETA_INTEGRATION_DATABASE_URL")
    if not database_url:
        pytest.skip("Set CHIETA_INTEGRATION_DATABASE_URL to an isolated local PostgreSQL database.")

    parsed_url = make_url(database_url)
    if parsed_url.host not in {"127.0.0.1", "localhost", "::1"}:
        pytest.fail("Integration tests only allow a loopback PostgreSQL host.")
    if "review" not in (parsed_url.database or "").lower():
        pytest.fail("Integration tests require a database name containing 'review'.")

    from app.core.config import get_settings
    from app.core.security import hash_password
    from app.db import session as db_session
    from app.db.base import Base
    from app.main import app
    from app.models.identity import (
        FinancialYear,
        ReportingPeriod,
        User,
        UserRole,
    )
    from app.modules.catalogue.models import DataPurpose, DatasetCategory, MappingTemplate
    from app.modules.catalogue.services.malware_scan_service import MalwareScanner, ScanResult
    from app.modules.catalogue.services.storage_service import LocalStorageService
    from app.scripts import seed_dev

    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("CHIETA_ENVIRONMENT", "development")
    monkeypatch.setenv("CHIETA_LOCAL_AUTH_ENABLED", "true")
    monkeypatch.setenv("CHIETA_SESSION_SECRET", "synthetic-phase3-review-session-secret")
    monkeypatch.setenv("CHIETA_MFA_ENCRYPTION_KEY", "synthetic-review-only-key")
    monkeypatch.setenv("CHIETA_STORAGE_ROOT", str(tmp_path / "private-storage"))
    monkeypatch.setenv("CHIETA_ALLOW_OWNER_SELF_AUTHORISATION", "false")
    get_settings.cache_clear()
    db_session.dispose_database()

    def reset_database_configuration() -> None:
        db_session.dispose_database()
        get_settings.cache_clear()

    request.addfinalizer(reset_database_configuration)
    engine = db_session.get_engine()
    Base.metadata.drop_all(engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    command.upgrade(Config(str(Path(__file__).resolve().parents[2] / "alembic.ini")), "head")

    from app.modules.performance.models import AppValidationRuleSet

    with db_session.get_session_factory()() as db:
        rule_set = db.scalar(
            select(AppValidationRuleSet).where(AppValidationRuleSet.status == "active")
        )
        rule_set.version = 2
        db.commit()

    storage = LocalStorageService()
    storage.store(io.BytesIO(b"storage smoke test"), "synthetic/preflight.txt")
    storage.delete("synthetic/preflight.txt")

    with db_session.get_session_factory()() as db:
        roles = seed_dev._seed_roles(db)
        seed_dev._seed_years(db)
        seed_dev._seed_policies(db)
        seed_dev._seed_catalogue_reference(db)
        uploader = User(
            email="phase3.uploader@synthetic.test",
            display_name="Synthetic Analyst",
            status="active",
            auth_source="local",
            password_hash=hash_password("Synthetic!Password2026"),
            password_history=[],
            must_change_password=False,
        )
        owner = User(
            email="phase3.owner@synthetic.test",
            display_name="Synthetic Data Owner",
            status="active",
            auth_source="local",
            password_hash=hash_password("Synthetic!Password2026"),
            password_history=[],
            must_change_password=False,
        )
        db.add_all((uploader, owner))
        db.flush()
        db.add_all(
            (
                UserRole(user_id=uploader.id, role_id=roles["analyst"].id),
                UserRole(user_id=owner.id, role_id=roles["data_owner"].id),
            )
        )
        db.commit()
        owner_id = owner.id
        category_id = db.scalar(
            select(DatasetCategory.id).where(DatasetCategory.code == "performance")
        )
        purpose_id = db.scalar(
            select(DataPurpose.id).where(DataPurpose.code == "synthetic_development_qa")
        )
        template_id = db.scalar(
            select(MappingTemplate.id).where(MappingTemplate.code == "app_development")
        )
        year = db.scalar(select(FinancialYear).where(FinancialYear.label == "FY 2026/27"))
        period = db.scalar(
            select(ReportingPeriod).where(
                ReportingPeriod.financial_year_id == year.id,
                ReportingPeriod.code == "Q2",
            )
        )
        year_id = year.id
        period_id = period.id

    def clean_scan(_scanner: MalwareScanner, _path) -> ScanResult:
        return ScanResult("passed", "synthetic-test-scanner", "clean")

    def unavailable_scan(_scanner: MalwareScanner, _path) -> ScanResult:
        return ScanResult("unavailable", "synthetic-test-scanner", "scanner_unreachable")

    monkeypatch.setattr(MalwareScanner, "scan", unavailable_scan)

    def csrf_headers(client: TestClient) -> dict[str, str]:
        response = client.get("/api/v1/auth/session")
        assert response.status_code == 200, response.text
        token = response.json()["csrf_token"]
        return {"X-CSRF-Token": token, "Origin": "http://localhost:5173"}

    def acknowledge_current_policies(client: TestClient) -> None:
        response = client.get("/api/v1/me/onboarding/policies")
        assert response.status_code == 200, response.text
        headers = csrf_headers(client)
        for policy in response.json():
            if not policy["acknowledged"]:
                acknowledgement = client.post(
                    "/api/v1/me/acknowledgements",
                    json={"policy_id": policy["id"], "acknowledged": True},
                    headers=headers,
                )
                assert acknowledgement.status_code == 201, acknowledgement.text

    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "phase3.uploader@synthetic.test", "password": "Synthetic!Password2026"},
            headers={"Origin": "http://localhost:5173"},
        )
        assert login.status_code == 200, login.text
        acknowledge_current_policies(client)
        upload_headers = csrf_headers(client)

        workbook = load_workbook(FIXTURE_DIRECTORY / "synthetic_q2_app_sample.xlsx")
        metadata = workbook["About this fixture"]
        metadata.title = "Source Metadata"
        metadata.append(["data_origin", "SYNTHETIC"])
        metadata.append(["financial_year", "2026/27"])
        metadata.append(["reporting_period", "Q2"])
        workbook_buffer = io.BytesIO()
        workbook.save(workbook_buffer)
        workbook.close()
        content = workbook_buffer.getvalue()
        digest = hashlib.sha256(content).hexdigest()

        created = client.post(
            "/api/v1/catalogue/uploads",
            json={
                "filename": "synthetic_q2_app_sample.xlsx",
                "file_size": len(content),
                "sha256": digest,
            },
            headers={**upload_headers, "Idempotency-Key": "synthetic-upload-0001"},
        )
        assert created.status_code == 201, created.text
        upload_id = created.json()["id"]
        rejected_chunk = client.put(
            f"/api/v1/catalogue/uploads/{upload_id}/chunks/0",
            content=content,
            headers={"Origin": "http://localhost:5173"},
        )
        assert rejected_chunk.status_code == 403, rejected_chunk.text
        assert "CSRF_INVALID" in rejected_chunk.text
        unchanged_upload = client.get(f"/api/v1/catalogue/uploads/{upload_id}")
        assert unchanged_upload.status_code == 200, unchanged_upload.text
        assert unchanged_upload.json()["received_chunks"] == []
        chunk = client.put(
            f"/api/v1/catalogue/uploads/{upload_id}/chunks/0",
            content=content,
            headers=upload_headers,
        )
        assert chunk.status_code == 200, chunk.text
        completed = client.post(
            f"/api/v1/catalogue/uploads/{upload_id}/complete", headers=upload_headers
        )
        assert completed.status_code == 200, completed.text
        assert completed.json()["status"] == "scan_unavailable"
        assert completed.json()["worksheets"] == []
        blocked_profile = client.put(
            f"/api/v1/catalogue/uploads/{upload_id}/worksheets",
            json={"selected_sheet_indexes": [0], "header_rows": {"0": 2}},
            headers=upload_headers,
        )
        assert blocked_profile.status_code == 409, blocked_profile.text
        assert "UPLOAD_NOT_SCANNED" in blocked_profile.text
        quarantined_upload = client.get(f"/api/v1/catalogue/uploads/{upload_id}")
        assert quarantined_upload.status_code == 200, quarantined_upload.text
        assert "profile" not in quarantined_upload.json()["draft_data"]

        monkeypatch.setattr(MalwareScanner, "scan", clean_scan)
        retried_scan = client.post(
            f"/api/v1/catalogue/uploads/{upload_id}/retry-scan", headers=upload_headers
        )
        assert retried_scan.status_code == 200, retried_scan.text
        assert retried_scan.json()["status"] == "scanned"
        assert retried_scan.json()["worksheets"]

        profiled = client.put(
            f"/api/v1/catalogue/uploads/{upload_id}/worksheets",
            json={"selected_sheet_indexes": [0], "header_rows": {"0": 2}},
            headers=upload_headers,
        )
        assert profiled.status_code == 200, profiled.text
        assert profiled.json()["profile"]["record_count"] == 2
        columns = profiled.json()["profile"]["sheets"][0]["columns"]
        source_keys = {f"0:{column['position']}" for column in columns}

        suggestions = client.get(
            f"/api/v1/catalogue/uploads/{upload_id}/mapping-suggestions",
            params={"template_id": str(template_id)},
        )
        assert suggestions.status_code == 200, suggestions.text
        mapping = {
            f"0:{index}": target
            for index, target in enumerate(
                (
                    "financial_year",
                    "reporting_period",
                    "indicator_id",
                    "indicator_name",
                    "annual_target",
                    "period_target",
                    "period_actual",
                    "evidence_reference",
                ),
                start=1,
            )
        }
        evidence = client.post(
            f"/api/v1/catalogue/uploads/{upload_id}/authorisation-evidence",
            params={"filename": "synthetic_test_evidence_not_authorisation.pdf"},
            content=(
                FIXTURE_DIRECTORY / "synthetic_test_evidence_not_authorisation.pdf"
            ).read_bytes(),
            headers=upload_headers,
        )
        assert evidence.status_code == 200, evidence.text

        submission_body = {
            "name": "Synthetic Q2 APP review fixture",
            "description": "Generated synthetic workbook used for local acceptance testing.",
            "category_id": str(category_id),
            "owner_user_id": str(owner_id),
            "source_organisation": "Synthetic test fixture",
            "source_description": "Generated values with no CHIETA source data.",
            "purpose_id": str(purpose_id),
            "lawful_basis": "not_applicable",
            "financial_year_id": str(year_id),
            "reporting_period_id": str(period_id),
            "mapping_template_id": str(template_id),
            "mappings": mapping,
            "classifications": {key: "public" for key in source_keys},
            "treatments": {key: "show" for key in source_keys},
            "reference": "SYNTHETIC-TEST-ONLY",
            "student_access": "no_access",
            "valid_from": date.today().isoformat(),
            "valid_until": "2027-03-31",
            "uploader_declaration": True,
        }
        submission = client.post(
            f"/api/v1/catalogue/uploads/{upload_id}/submit",
            json=submission_body,
            headers={**upload_headers, "Idempotency-Key": "synthetic-submit-0001"},
        )
        assert submission.status_code == 201, submission.text
        result = submission.json()
        repeated = client.post(
            f"/api/v1/catalogue/uploads/{upload_id}/submit",
            json=submission_body,
            headers={**upload_headers, "Idempotency-Key": "synthetic-submit-0001"},
        )
        assert repeated.status_code == 201, repeated.text
        assert repeated.json()["idempotent"] is True
        assert repeated.json()["version_id"] == result["version_id"]

        uploader_decision = client.post(
            f"/api/v1/catalogue/authorisations/{result['authorisation_id']}/decision",
            json={"decision": "approved", "comments": "Uploader cannot approve this request."},
            headers=upload_headers,
        )
        assert uploader_decision.status_code == 403, uploader_decision.text
        assert "PERMISSION_DENIED" in uploader_decision.text
        pending_catalogue = client.get("/api/v1/datasets", params={"q": "Synthetic Q2 APP"})
        assert pending_catalogue.status_code == 200, pending_catalogue.text
        assert pending_catalogue.json()["total"] == 0

        client.post("/api/v1/auth/logout", headers=csrf_headers(client))
        owner_login = client.post(
            "/api/v1/auth/login",
            json={"email": "phase3.owner@synthetic.test", "password": "Synthetic!Password2026"},
            headers={"Origin": "http://localhost:5173"},
        )
        assert owner_login.status_code == 200, owner_login.text
        assert owner_login.json()["status"] == "mfa_setup_required"
        owner_pending_headers = csrf_headers(client)
        enrollment = client.post("/api/v1/auth/mfa/enrol", json={}, headers=owner_pending_headers)
        assert enrollment.status_code == 200, enrollment.text
        first_secret = parse_qs(urlparse(enrollment.json()["otpauth_uri"]).query)["secret"][0]
        deferred = client.post("/api/v1/auth/mfa/defer", headers=owner_pending_headers)
        assert deferred.status_code == 200, deferred.text
        assert deferred.json()["status"] == "onboarding_required"
        assert deferred.json()["next_route"] == "/onboarding"
        assert client.get("/api/v1/auth/session").json()["status"] == "onboarding_required"

        client.post("/api/v1/auth/logout", headers=csrf_headers(client))
        owner_login = client.post(
            "/api/v1/auth/login",
            json={"email": "phase3.owner@synthetic.test", "password": "Synthetic!Password2026"},
            headers={"Origin": "http://localhost:5173"},
        )
        assert owner_login.status_code == 200, owner_login.text
        assert owner_login.json()["status"] == "mfa_setup_required"
        owner_pending_headers = csrf_headers(client)
        enrollment = client.post("/api/v1/auth/mfa/enrol", json={}, headers=owner_pending_headers)
        assert enrollment.status_code == 200, enrollment.text
        secret = parse_qs(urlparse(enrollment.json()["otpauth_uri"]).query)["secret"][0]
        assert secret != first_secret
        verification = client.post(
            "/api/v1/auth/mfa/enrol",
            json={"code": pyotp.TOTP(secret).now()},
            headers=owner_pending_headers,
        )
        assert verification.status_code == 200, verification.text
        acknowledge_current_policies(client)
        owner_headers = csrf_headers(client)

        queue = client.get("/api/v1/catalogue/authorisations", params={"status": "pending"})
        assert queue.status_code == 200, queue.text
        assert any(item["id"] == result["authorisation_id"] for item in queue.json())
        decision = client.post(
            f"/api/v1/catalogue/authorisations/{result['authorisation_id']}/decision",
            json={"decision": "approved", "comments": "Synthetic review passed."},
            headers=owner_headers,
        )
        assert decision.status_code == 200, decision.text
        dataset = client.get(f"/api/v1/catalogue/datasets/{result['dataset_id']}")
        assert dataset.status_code == 200, dataset.text
        detail = dataset.json()
        assert detail["profile"]["record_count"] == 2
        assert detail["profile"]["column_count"] == len(mapping)
        assert {column["canonical_field_name"] for column in detail["columns"]} == set(
            mapping.values()
        )
        assert all(column["total_records"] == 2 for column in detail["columns"])
        access = detail["dataset"]["authorisation"]
        assert access["status"] == "approved"
        assert access["reference"] == submission_body["reference"]
        assert access["valid_from"] == submission_body["valid_from"]
        assert access["valid_until"] == submission_body["valid_until"]
        assert access["student_access"] == "no_access"
        assert detail["authorisation_evidence"]["scan_status"] == "passed"
        version_history = client.get(f"/api/v1/catalogue/datasets/{result['dataset_id']}/versions")
        assert version_history.status_code == 200, version_history.text
        assert len(version_history.json()) == 1
        version = version_history.json()[0]
        assert version["id"] == result["version_id"]
        assert version["sha256"] == digest
        assert version["record_count"] == 2
        assert version["uploaded_by"] == "Synthetic Analyst"
        assert version["authorisation_status"] == "approved"
        assert version["publication_status"] != "published"
        assert detail["versions"] == version_history.json()
        catalogue = client.get("/api/v1/datasets", params={"q": "Synthetic Q2 APP"})
        assert catalogue.status_code == 200, catalogue.text
        assert catalogue.json()["total"] == 1

        collection = client.post(
            "/api/v1/catalogue/collections",
            json={"name": "Synthetic review collection", "description": "Local test only."},
            headers=csrf_headers(client),
        )
        assert collection.status_code == 201, collection.text
        collection_item = client.put(
            f"/api/v1/catalogue/collections/{collection.json()['id']}/datasets",
            json={"dataset_id": result["dataset_id"]},
            headers=csrf_headers(client),
        )
        assert collection_item.status_code == 200, collection_item.text
        assert collection_item.json()["added"] is True

        # The owner can authorise but cannot execute APP validation.
        validation_path = f"/api/v1/performance/dataset-versions/{result['version_id']}/validate"
        denied = client.post(validation_path, json={}, headers=csrf_headers(client))
        assert denied.status_code == 403, denied.text
        client.post("/api/v1/auth/logout", headers=csrf_headers(client))
        analyst_login = client.post(
            "/api/v1/auth/login",
            json={"email": "phase3.uploader@synthetic.test", "password": "Synthetic!Password2026"},
            headers={"Origin": "http://localhost:5173"},
        )
        assert analyst_login.status_code == 200, analyst_login.text
        validation = client.post(validation_path, json={}, headers=csrf_headers(client))
        assert validation.status_code == 201, validation.text
        saved_run = validation.json()
        assert saved_run["rule_set_version"] == 2
        assert saved_run["summary"]["indicator_count"] == 2
        assert len(saved_run["rule_results"]) == 8
        assert saved_run["summary"]["data_origin"] == "SYNTHETIC"
        run_detail = client.get(f"/api/v1/performance/validation-runs/{saved_run['id']}")
        assert run_detail.status_code == 200, run_detail.text
        assert run_detail.json()["rule_set_version"] == 2

        filters = {"dataset_version_id": result["version_id"], "data_origin": "SYNTHETIC"}
        overview = client.get("/api/v1/performance/overview", params=filters)
        assert overview.status_code == 200, overview.text
        assert overview.json()["total_indicators"] == 2
        scorecard = client.get("/api/v1/performance/scorecard", params=filters)
        assert scorecard.status_code == 200, scorecard.text
        assert scorecard.json()["total"] == 2
        record = scorecard.json()["items"][0]
        assert record["period_target"] is not None
        assert record["period_actual"] is not None
        evidence = client.get(f"/api/v1/performance/scorecard/indicators/{record['id']}/evidence")
        assert evidence.status_code == 200, evidence.text
        assert evidence.json()
        for export_format, signature in (("pdf", b"%PDF-"), ("xlsx", b"PK")):
            report = client.get(
                "/api/v1/performance/overview/export",
                params={**filters, "format": export_format},
            )
            assert report.status_code == 200, report.text[:300]
            assert report.content.startswith(signature)
