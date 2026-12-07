from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.permissions import ROLE_PERMISSIONS
from app.db.base import Base
from app.main import app
from app.modules.catalogue.models import ColumnProfile, Dataset, DatasetColumn, DatasetVersion
from app.modules.enterprise_governance.models import (
    GovernanceDataSource,
    GovernanceQualityIssue,
    GovernanceQualityRule,
)
from app.modules.enterprise_governance.quality_service import _evaluate, run_dataset_quality
from app.modules.enterprise_governance.router import _source_response
from app.modules.enterprise_governance.schemas import QualityRuleCreate, SourceCreate


def test_governance_permissions_are_least_privilege() -> None:
    assert "governance:read" in ROLE_PERMISSIONS["data_steward"]
    assert "governance:integrations.manage" not in ROLE_PERMISSIONS["data_steward"]
    assert "governance:integrations.manage" in ROLE_PERMISSIONS["administrator"]
    assert "governance:read" in ROLE_PERMISSIONS["auditor"]


def test_source_registration_rejects_secret_values_and_unknown_types() -> None:
    with pytest.raises(ValidationError):
        SourceCreate(
            name="Synthetic API", source_type="external_api", secret_reference="my-password"
        )
    SourceCreate(
        name="Synthetic API",
        source_type="external_api",
        secret_reference="vault:/synthetic/source-credential",
    )
    with pytest.raises(ValidationError):
        SourceCreate(name="Synthetic API", source_type="arbitrary")


def test_registered_source_is_not_presented_as_a_live_connection() -> None:
    source = GovernanceDataSource(
        id=uuid4(),
        name="Synthetic API",
        source_type="external_api",
        description="Synthetic test source",
        owner="Synthetic owner",
        integration_method="api",
        enabled=True,
        secret_reference="vault-ref/synthetic-source",
        is_synthetic=True,
    )

    result = _source_response(source)

    assert result["connection_status"] == "adapter_unavailable"
    assert result["secret_reference_configured"] is True
    assert "secret_reference" not in result
    assert result["is_synthetic"] is True


def test_quality_rule_contract_restricts_rule_and_dimension() -> None:
    valid = QualityRuleCreate(name="Required field", dimension="completeness", rule_type="not_null")
    assert valid.rule_type == "not_null"
    with pytest.raises(ValidationError):
        QualityRuleCreate(name="Unsupported", dimension="privacy", rule_type="execute_sql")
    with pytest.raises(ValidationError):
        QualityRuleCreate(
            name="Unconfigured range", dimension="validity", rule_type="numeric_range"
        )
    assert QualityRuleCreate(
        name="Bounded value",
        dimension="validity",
        rule_type="numeric_range",
        configuration={"minimum": 0, "maximum": 10},
    )
    with pytest.raises(ValidationError):
        QualityRuleCreate(name="Wrong dimension", dimension="accuracy", rule_type="not_null")
    assert QualityRuleCreate(
        name="Missing data cap",
        dimension="completeness",
        rule_type="max_missing_percent",
        configuration={"maximum_percent": 15},
    )
    assert QualityRuleCreate(
        name="Spreadsheet errors",
        dimension="validity",
        rule_type="no_excel_errors",
    )
    with pytest.raises(ValidationError):
        QualityRuleCreate(
            name="Unsupported raw value comparison",
            dimension="validity",
            rule_type="allowed_values",
            configuration={"values": ["A"]},
        )


def test_phase_10_endpoints_are_in_the_api_contract() -> None:
    with TestClient(app) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/governance/dashboard" in paths
    assert "/api/v1/governance/data-dictionary" in paths
    assert "/api/v1/governance/data-lineage/{entity_type}/{entity_id}" in paths
    assert "/api/v1/administration/operational-readiness" in paths
    assert "/api/v1/governance/data-quality/runs" in paths
    assert "/api/v1/governance/data-quality/issues/{issue_id}" in paths
    assert "/api/v1/governance/jobs" in paths
    assert "/api/v1/governance/integrations/{source_id}/history" in paths
    assert "/api/v1/governance/data-lineage/search" in paths


def test_governance_models_are_registered_for_alembic() -> None:
    assert {
        "governance_data_sources",
        "governance_dictionary_entries",
        "governance_quality_rules",
        "governance_job_definitions",
        "governance_job_runs",
        "governance_quality_runs",
        "governance_quality_issues",
        "governance_dictionary_history",
        "governance_integration_executions",
        "governance_worker_heartbeats",
    }.issubset(Base.metadata.tables)


def test_profile_rule_evaluation_counts_findings_without_reading_source_values() -> None:
    column = DatasetColumn(
        id=uuid4(),
        original_name="Hours",
        canonical_field_name="hours",
        missing_values=2,
        missing_percent=2.5,
        distinct_count=5,
        duplicate_values=1,
        minimum_value="-1",
        maximum_value="12",
    )
    missing_rule = GovernanceQualityRule(rule_type="not_null", configuration={})
    unique_rule = GovernanceQualityRule(rule_type="unique", configuration={})
    range_rule = GovernanceQualityRule(
        rule_type="numeric_range", configuration={"minimum": 0, "maximum": 10}
    )

    assert _evaluate(missing_rule, column) == ("MISSING_VALUES", 2)
    assert _evaluate(unique_rule, column) == ("DUPLICATE_VALUES", 1)
    assert _evaluate(range_rule, column) == ("NUMERIC_RANGE_EXCEEDED", None)
    missing_rate = GovernanceQualityRule(
        rule_type="max_missing_percent", configuration={"maximum_percent": 1}
    )
    distinct_floor = GovernanceQualityRule(
        rule_type="minimum_distinct_count", configuration={"minimum": 20}
    )
    assert _evaluate(missing_rate, column) == ("MISSING_PERCENT_EXCEEDED", 2)
    assert _evaluate(distinct_floor, column) == ("DISTINCT_COUNT_BELOW_MINIMUM", None)
    spreadsheet_rule = GovernanceQualityRule(rule_type="no_excel_errors", configuration={})
    profile = ColumnProfile(excel_errors={"#REF!": 3})
    assert _evaluate(spreadsheet_rule, column, profile) == ("EXCEL_ERRORS_FOUND", 3)


def test_quality_run_persists_profile_issues_and_does_not_mutate_source() -> None:
    dataset = Dataset(id=uuid4(), quality_status="not_assessed")
    version = DatasetVersion(id=uuid4(), dataset_id=dataset.id, version_number=1)
    column = DatasetColumn(
        id=uuid4(),
        original_name="Hours",
        canonical_field_name="hours",
        missing_values=2,
        duplicate_values=0,
        minimum_value="0",
        maximum_value="12",
    )
    rule = GovernanceQualityRule(
        id=uuid4(),
        name="Required hours",
        rule_type="not_null",
        configuration={},
        enabled=True,
        dataset_id=dataset.id,
        field_name="hours",
    )

    class Results:
        def __init__(self, rows):
            self.rows = rows

        def all(self):
            return self.rows

    class Database:
        def __init__(self):
            self.added = []
            self.scalars_calls = 0

        def get(self, model, key):
            return dataset if model is Dataset else None

        def scalar(self, statement):
            return version

        def scalars(self, statement):
            self.scalars_calls += 1
            return Results({1: [rule], 2: [column], 3: []}[self.scalars_calls])

        def add(self, item):
            self.added.append(item)

        def flush(self):
            run = next(
                item for item in self.added if item.__class__.__name__ == "GovernanceQualityRun"
            )
            run.id = uuid4()

    db = Database()
    original_status = dataset.quality_status
    run = run_dataset_quality(db, dataset.id, uuid4())

    assert run.status == "completed_with_findings"
    assert run.rules_evaluated == 1
    assert run.issues_found == 1
    assert any(isinstance(item, GovernanceQualityIssue) for item in db.added)
    assert dataset.quality_status == "requires_review"
    assert original_status == "not_assessed"
    assert run.summary["source_mutated"] is False
