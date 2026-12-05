"""Phase 4 APP processing and validation persistence.

Revision ID: d691a4c2f4a1
Revises: c0843803cce8
"""

# ruff: noqa: E501 -- raw PostgreSQL DDL is kept readable as SQL.

from collections.abc import Sequence
from uuid import NAMESPACE_URL, uuid5

from alembic import op

revision: str = "d691a4c2f4a1"
down_revision: str | None = "c0843803cce8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PERFORMANCE_PERMISSION_ROLES = {
    "app.ingest": ("analyst", "performance_officer", "data_steward"),
    "app.records.read": ("analyst", "performance_officer", "data_owner", "data_steward"),
    "app.evidence.read": ("analyst", "performance_officer", "data_owner", "data_steward"),
    "app.validation.read": ("analyst", "performance_officer", "data_owner", "data_steward"),
    "app.validation.run": ("analyst", "performance_officer", "data_steward"),
    "app.validation.assign": ("performance_officer", "data_owner", "data_steward"),
    "app.validation.comment": ("performance_officer", "data_owner", "data_steward"),
    "app.validation.resolve": ("performance_officer", "data_owner"),
    "app.validation.exception.request": ("performance_officer", "data_steward"),
    "app.validation.accept_exception": ("data_owner",),
    "app.validation.export": ("analyst", "performance_officer"),
    "rulesets.read": ("analyst", "performance_officer", "data_owner", "data_steward"),
    "rulesets.test": ("analyst", "data_steward"),
    "rulesets.create": ("data_steward",),
    "rulesets.update": ("data_steward",),
    "reconciliation.read": ("analyst", "performance_officer", "data_owner", "data_steward"),
    "reconciliation.prepare": ("analyst", "performance_officer", "data_steward"),
    "reconciliation.decide": ("data_owner",),
    "reconciliation.export": ("performance_officer", "data_owner"),
    "app.readiness.read": ("analyst", "performance_officer", "data_owner", "data_steward"),
}


def upgrade() -> None:
    op.execute("""
        CREATE TABLE app_ingestion_runs (
            id UUID PRIMARY KEY,
            dataset_id UUID NOT NULL REFERENCES datasets(id) ON DELETE RESTRICT,
            dataset_version_id UUID NOT NULL REFERENCES dataset_versions(id) ON DELETE RESTRICT,
            source_sha256 VARCHAR(64) NOT NULL,
            mapping_template_id UUID REFERENCES mapping_templates(id) ON DELETE SET NULL,
            mapping_template_version INTEGER,
            triggered_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            data_origin VARCHAR(24) NOT NULL DEFAULT 'UNCLASSIFIED',
            metadata_json JSON NOT NULL DEFAULT '{}',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX ix_app_ingestion_runs_dataset_created ON app_ingestion_runs(dataset_id, created_at)"
    )
    op.execute(
        "CREATE INDEX ix_app_ingestion_runs_version ON app_ingestion_runs(dataset_version_id)"
    )

    op.execute("""
        CREATE TABLE app_performance_records (
            id UUID PRIMARY KEY,
            ingestion_run_id UUID NOT NULL REFERENCES app_ingestion_runs(id) ON DELETE CASCADE,
            source_dataset_version_id UUID NOT NULL REFERENCES dataset_versions(id) ON DELETE RESTRICT,
            indicator_id VARCHAR(120), indicator_name TEXT, programme VARCHAR(240), category VARCHAR(240),
            financial_year VARCHAR(24), reporting_period VARCHAR(32), unit_of_measure VARCHAR(120),
            calculation_method VARCHAR(64), annual_target NUMERIC(30,10), period_target NUMERIC(30,10),
            period_actual NUMERIC(30,10), cumulative_actual NUMERIC(30,10), baseline_value NUMERIC(30,10),
            reported_variance NUMERIC(30,10), calculated_variance NUMERIC(30,10),
            reported_achievement_percentage NUMERIC(30,10), calculated_achievement_percentage NUMERIC(30,10),
            reported_status VARCHAR(64), calculated_status VARCHAR(64), calculation_state VARCHAR(32) NOT NULL,
            validation_status VARCHAR(32) NOT NULL DEFAULT 'pending', worksheet_name VARCHAR(180) NOT NULL,
            worksheet_index INTEGER NOT NULL, source_row_number INTEGER NOT NULL,
            data_origin VARCHAR(24) NOT NULL DEFAULT 'UNCLASSIFIED', source_values JSON NOT NULL DEFAULT '{}',
            CONSTRAINT uq_app_performance_records_source_row UNIQUE(ingestion_run_id, worksheet_index, source_row_number)
        )
    """)
    op.execute(
        "CREATE INDEX ix_app_performance_records_run_indicator ON app_performance_records(ingestion_run_id, indicator_id)"
    )

    op.execute("""
        CREATE TABLE app_source_evidence (
            id UUID PRIMARY KEY,
            ingestion_run_id UUID NOT NULL REFERENCES app_ingestion_runs(id) ON DELETE CASCADE,
            performance_record_id UUID REFERENCES app_performance_records(id) ON DELETE CASCADE,
            dataset_id UUID NOT NULL REFERENCES datasets(id) ON DELETE RESTRICT,
            dataset_version_id UUID NOT NULL REFERENCES dataset_versions(id) ON DELETE RESTRICT,
            original_filename VARCHAR(255) NOT NULL, file_checksum VARCHAR(64) NOT NULL,
            worksheet_name VARCHAR(180) NOT NULL, worksheet_index INTEGER NOT NULL,
            field_name VARCHAR(120), cell_address VARCHAR(32) NOT NULL, row_number INTEGER NOT NULL,
            column_number INTEGER NOT NULL, original_value JSON, original_formula TEXT, parsed_value JSON,
            transformation_method VARCHAR(180) NOT NULL, mapping_template_version INTEGER,
            formula_state VARCHAR(40), data_origin VARCHAR(24) NOT NULL DEFAULT 'UNCLASSIFIED'
        )
    """)
    op.execute(
        "CREATE INDEX ix_app_source_evidence_record ON app_source_evidence(performance_record_id)"
    )
    op.execute(
        "CREATE INDEX ix_app_source_evidence_version ON app_source_evidence(dataset_version_id, worksheet_name)"
    )

    op.execute("""
        CREATE TABLE validation_rule_sets (
            id UUID PRIMARY KEY,
            code VARCHAR(64) NOT NULL,
            name VARCHAR(180) NOT NULL,
            version INTEGER NOT NULL,
            description TEXT NOT NULL,
            applicable_dataset_type VARCHAR(64) NOT NULL DEFAULT 'APP_QPR',
            status VARCHAR(24) NOT NULL DEFAULT 'draft',
            effective_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            created_by UUID REFERENCES users(id) ON DELETE SET NULL,
            updated_by UUID REFERENCES users(id) ON DELETE SET NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_validation_rule_sets_code_version UNIQUE(code, version)
        )
    """)
    op.execute(
        "CREATE INDEX ix_validation_rule_sets_code_status ON validation_rule_sets(code, status)"
    )
    op.execute("""
        CREATE TABLE validation_rules (
            id UUID PRIMARY KEY,
            rule_set_id UUID NOT NULL REFERENCES validation_rule_sets(id) ON DELETE CASCADE,
            rule_id VARCHAR(48) NOT NULL,
            name VARCHAR(180) NOT NULL,
            description TEXT NOT NULL,
            dimension VARCHAR(32) NOT NULL,
            severity VARCHAR(16) NOT NULL,
            scope VARCHAR(24) NOT NULL,
            applicable_fields JSON NOT NULL DEFAULT '[]',
            evaluator_type VARCHAR(48) NOT NULL,
            parameters JSON NOT NULL DEFAULT '{}',
            tolerance VARCHAR(64) NOT NULL DEFAULT '0',
            enabled BOOLEAN NOT NULL DEFAULT true,
            publication_blocking BOOLEAN NOT NULL DEFAULT false,
            version INTEGER NOT NULL DEFAULT 1,
            effective_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            created_by UUID REFERENCES users(id) ON DELETE SET NULL,
            updated_by UUID REFERENCES users(id) ON DELETE SET NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_validation_rules_set_rule UNIQUE(rule_set_id, rule_id)
        )
    """)
    op.execute(
        "CREATE INDEX ix_validation_rules_set_enabled ON validation_rules(rule_set_id, enabled)"
    )

    rule_set_id = str(uuid5(NAMESPACE_URL, "chieta.validation-rule-set:APP-QPR:1"))
    op.execute(
        "INSERT INTO validation_rule_sets(id, code, name, version, description, status) "
        f"VALUES ('{rule_set_id}', 'APP-QPR', 'APP quarterly performance rules', 1, "
        "'Baseline APP-QPR validation rules. Each run stores a full immutable snapshot.', 'active')"
    )
    baseline_rules = (
        (
            1,
            "Formula integrity",
            "Detect spreadsheet formula errors and missing cached results.",
            "validity",
            "ROW",
            "formula_errors",
        ),
        (
            2,
            "Numeric validity",
            "Ensure reported target and actual values are numeric.",
            "validity",
            "ROW",
            "numeric_values",
        ),
        (
            3,
            "Cross-source consistency",
            "Compare totals and claims across sheets and narrative sources.",
            "consistency",
            "CROSS_SHEET",
            "summary_and_narrative",
        ),
        (
            4,
            "Cumulative actual consistency",
            "Compare cumulative actuals with quarter source values.",
            "consistency",
            "ROW",
            "cumulative_actual",
        ),
        (
            5,
            "Indicator uniqueness",
            "Ensure each indicator appears only once in the submitted workbook.",
            "uniqueness",
            "ROW",
            "indicator_id",
        ),
        (
            6,
            "Register completeness",
            "Check that expected register indicators are present.",
            "completeness",
            "CROSS_DATASET",
            "indicator_id",
        ),
        (
            7,
            "Submission timeliness",
            "Compare the submitted timestamp with the configured period deadline.",
            "timeliness",
            "METADATA",
            "submitted_at",
        ),
        (
            8,
            "Percentage methodology",
            "Require a compatible calculation method for percentage units.",
            "validity",
            "ROW",
            "unit,calculation_method",
        ),
    )
    for number, name, description, dimension, scope, fields in baseline_rules:
        rule_id = f"R-{number:02}"
        severity = "WARNING" if number in {3, 7, 8} else "CRITICAL"
        blocking = "true" if number in {1, 2, 4, 5, 6, 8} else "false"
        record_id = str(uuid5(NAMESPACE_URL, f"chieta.validation-rule:APP-QPR:1:{rule_id}"))
        field_json = "[" + ",".join(f'"{field}"' for field in fields.split(",")) + "]"
        op.execute(
            "INSERT INTO validation_rules(id, rule_set_id, rule_id, name, description, "
            "dimension, severity, scope, applicable_fields, evaluator_type, tolerance, enabled, "
            "publication_blocking) VALUES ("
            f"'{record_id}', '{rule_set_id}', '{rule_id}', '{name}', '{description}', "
            f"'{dimension}', '{severity}', '{scope}', '{field_json}', '{rule_id}', '0', true, {blocking})"
        )

    op.execute("""
        CREATE TABLE validation_runs (
            id UUID PRIMARY KEY,
            ingestion_run_id UUID NOT NULL REFERENCES app_ingestion_runs(id) ON DELETE CASCADE,
            dataset_id UUID NOT NULL REFERENCES datasets(id) ON DELETE RESTRICT,
            dataset_version_id UUID NOT NULL REFERENCES dataset_versions(id) ON DELETE RESTRICT,
            narrative_dataset_version_id UUID REFERENCES dataset_versions(id) ON DELETE SET NULL,
            reference_dataset_version_id UUID REFERENCES dataset_versions(id) ON DELETE SET NULL,
            rule_set_id UUID REFERENCES validation_rule_sets(id) ON DELETE SET NULL,
            triggered_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            rule_set_name VARCHAR(120) NOT NULL DEFAULT 'APP-QPR', rule_set_version INTEGER NOT NULL DEFAULT 1,
            rules_snapshot JSON NOT NULL DEFAULT '[]', context_snapshot JSON NOT NULL DEFAULT '{}',
            status VARCHAR(24) NOT NULL DEFAULT 'completed', content_fingerprint VARCHAR(64) NOT NULL,
            summary JSON NOT NULL DEFAULT '{}', started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            completed_at TIMESTAMPTZ NOT NULL DEFAULT now(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            duration_ms INTEGER NOT NULL DEFAULT 0
        )
    """)
    op.execute(
        "CREATE INDEX ix_validation_runs_dataset_created ON validation_runs(dataset_id, created_at)"
    )
    op.execute("CREATE INDEX ix_validation_runs_ingestion ON validation_runs(ingestion_run_id)")

    op.execute("""
        CREATE TABLE validation_findings (
            id UUID PRIMARY KEY,
            validation_run_id UUID NOT NULL REFERENCES validation_runs(id) ON DELETE CASCADE,
            rule_id VARCHAR(48) NOT NULL, discrepancy_id VARCHAR(48) NOT NULL,
            severity VARCHAR(16) NOT NULL, dimension VARCHAR(32) NOT NULL, description TEXT NOT NULL,
            programme VARCHAR(240), indicator_id VARCHAR(120), recommended_action TEXT NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'OPEN', assigned_to UUID REFERENCES users(id) ON DELETE SET NULL,
            publication_blocking BOOLEAN NOT NULL DEFAULT false, accepted_exception_id UUID,
            data_origin VARCHAR(24) NOT NULL DEFAULT 'UNCLASSIFIED', details JSON NOT NULL DEFAULT '{}',
            fingerprint VARCHAR(64) NOT NULL,
            CONSTRAINT ck_validation_findings_severity CHECK(severity IN ('INFO','WARNING','CRITICAL')),
            CONSTRAINT uq_validation_findings_fingerprint UNIQUE(validation_run_id, fingerprint)
        )
    """)
    op.execute(
        "CREATE INDEX ix_validation_findings_run_status ON validation_findings(validation_run_id, status)"
    )

    op.execute("""
        CREATE TABLE validation_finding_evidence (
            id UUID PRIMARY KEY,
            finding_id UUID NOT NULL REFERENCES validation_findings(id) ON DELETE CASCADE,
            source_evidence_id UUID REFERENCES app_source_evidence(id) ON DELETE SET NULL,
            evidence JSON NOT NULL DEFAULT '{}'
        )
    """)
    op.execute(
        "CREATE INDEX ix_validation_finding_evidence_finding ON validation_finding_evidence(finding_id)"
    )

    op.execute("""
        CREATE TABLE validation_rule_results (
            id UUID PRIMARY KEY,
            validation_run_id UUID NOT NULL REFERENCES validation_runs(id) ON DELETE CASCADE,
            rule_id VARCHAR(48) NOT NULL, status VARCHAR(24) NOT NULL,
            finding_count INTEGER NOT NULL DEFAULT 0, details JSON NOT NULL DEFAULT '{}',
            CONSTRAINT uq_validation_rule_results_run_rule UNIQUE(validation_run_id, rule_id)
        )
    """)

    op.execute("""
        CREATE TABLE validation_finding_comments (
            id UUID PRIMARY KEY,
            finding_id UUID NOT NULL REFERENCES validation_findings(id) ON DELETE CASCADE,
            author_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            comment TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX ix_validation_finding_comments_finding ON validation_finding_comments(finding_id, created_at)"
    )

    op.execute("""
        CREATE TABLE validation_finding_history (
            id UUID PRIMARY KEY,
            finding_id UUID NOT NULL REFERENCES validation_findings(id) ON DELETE CASCADE,
            actor_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            action VARCHAR(48) NOT NULL, previous_state JSON NOT NULL DEFAULT '{}',
            new_state JSON NOT NULL DEFAULT '{}', created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX ix_validation_finding_history_finding "
        "ON validation_finding_history(finding_id, created_at)"
    )

    op.execute("""
        CREATE TABLE validation_exceptions (
            id UUID PRIMARY KEY,
            finding_id UUID NOT NULL REFERENCES validation_findings(id) ON DELETE CASCADE,
            requested_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            decided_by UUID REFERENCES users(id) ON DELETE SET NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'pending', rationale TEXT NOT NULL,
            decision_rationale TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), decided_at TIMESTAMPTZ,
            CONSTRAINT ck_validation_exceptions_status CHECK(status IN ('pending','accepted','rejected'))
        )
    """)
    op.execute(
        "CREATE INDEX ix_validation_exceptions_finding_status ON validation_exceptions(finding_id, status)"
    )

    op.execute("""
        CREATE TABLE reconciliation_measures (
            id UUID PRIMARY KEY,
            validation_run_id UUID NOT NULL REFERENCES validation_runs(id) ON DELETE CASCADE,
            measure VARCHAR(120) NOT NULL, programme VARCHAR(240),
            source_a NUMERIC(30,10), source_b NUMERIC(30,10), source_c TEXT,
            difference NUMERIC(30,10), unit VARCHAR(120),
            status VARCHAR(32) NOT NULL, source_evidence JSON,
            data_origin VARCHAR(24) NOT NULL DEFAULT 'UNCLASSIFIED'
        )
    """)
    op.execute(
        "CREATE INDEX ix_reconciliation_measures_run ON reconciliation_measures(validation_run_id)"
    )

    op.execute("""
        CREATE TABLE reconciliation_comments (
            id UUID PRIMARY KEY,
            measure_id UUID NOT NULL REFERENCES reconciliation_measures(id) ON DELETE CASCADE,
            author_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            comment TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX ix_reconciliation_comments_measure ON reconciliation_comments(measure_id, created_at)"
    )

    op.execute("""
        CREATE TABLE reconciliation_decisions (
            id UUID PRIMARY KEY,
            measure_id UUID NOT NULL REFERENCES reconciliation_measures(id) ON DELETE CASCADE,
            decided_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            decision VARCHAR(32) NOT NULL, rationale TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_reconciliation_decisions_decision
                CHECK(decision IN ('accept_source_a','accept_source_b','request_correction','owner_to_confirm','keep_both','defer'))
        )
    """)
    op.execute(
        "CREATE INDEX ix_reconciliation_decisions_measure ON reconciliation_decisions(measure_id, created_at)"
    )

    descriptions = {
        "app.ingest": "Process an eligible authorised APP dataset version.",
        "app.records.read": "Read canonical records for permitted APP datasets.",
        "app.evidence.read": "Read source-cell evidence for permitted APP datasets.",
        "app.validation.read": "Read APP validation runs and findings.",
        "app.validation.run": "Run APP validation on an eligible dataset version.",
        "app.validation.assign": "Assign APP validation findings for resolution.",
        "app.validation.comment": "Comment on APP validation findings.",
        "app.validation.resolve": "Resolve APP validation findings.",
        "app.validation.exception.request": "Request a documented APP validation exception.",
        "app.validation.accept_exception": "Accept or reject APP validation exceptions.",
        "app.validation.export": "Export APP validation reports.",
        "rulesets.read": "Read versioned APP validation rule sets.",
        "rulesets.test": "Test APP validation rules against permitted examples.",
        "rulesets.create": "Create a draft APP validation rule set.",
        "rulesets.update": "Create or activate a new APP validation rule set version.",
        "reconciliation.read": "Read APP reconciliation measures.",
        "reconciliation.prepare": "Prepare APP reconciliation measures for decision.",
        "reconciliation.decide": "Record an authorised APP reconciliation decision.",
        "reconciliation.export": "Export APP reconciliation reports.",
        "app.readiness.read": "Read APP reporting readiness assessments.",
    }
    for code, description in descriptions.items():
        permission_id = str(uuid5(NAMESPACE_URL, f"chieta.permission:{code}"))
        op.execute(
            "INSERT INTO permissions(id, code, description) "
            f"VALUES ('{permission_id}', '{code}', '{description}') "
            "ON CONFLICT (code) DO UPDATE SET description = EXCLUDED.description"
        )
        for role_code in PERFORMANCE_PERMISSION_ROLES[code]:
            op.execute(
                "INSERT INTO role_permissions(role_id, permission_id) "
                "SELECT role.id, permission.id FROM roles role "
                "JOIN permissions permission ON permission.code = "
                f"'{code}' WHERE role.code = '{role_code}' ON CONFLICT DO NOTHING"
            )


def downgrade() -> None:
    for code in PERFORMANCE_PERMISSION_ROLES:
        op.execute(
            "DELETE FROM role_permissions WHERE permission_id IN "
            f"(SELECT id FROM permissions WHERE code = '{code}')"
        )
        op.execute(f"DELETE FROM permissions WHERE code = '{code}'")
    for table in (
        "reconciliation_decisions",
        "reconciliation_comments",
        "reconciliation_measures",
        "validation_exceptions",
        "validation_finding_comments",
        "validation_finding_history",
        "validation_rule_results",
        "validation_finding_evidence",
        "validation_findings",
        "validation_runs",
        "validation_rules",
        "validation_rule_sets",
        "app_source_evidence",
        "app_performance_records",
        "app_ingestion_runs",
    ):
        op.execute(f"DROP TABLE {table}")
