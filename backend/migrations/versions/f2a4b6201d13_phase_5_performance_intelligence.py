"""Phase 5 versioned performance classification."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "f2a4b6201d13"
down_revision = "d691a4c2f4a1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "performance_rule_sets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False, server_default="CHIETA-FOUR-ROBOT"),
        sa.Column("name", sa.String(180), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="draft"),
        sa.Column("provisional", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("effective_financial_year", sa.String(24)),
        sa.Column("effective_reporting_period", sa.String(32)),
        sa.Column("change_rationale", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "updated_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "approved_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("effective_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("code", "version", name="uq_performance_rule_set_version"),
    )
    op.create_table(
        "performance_classification_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "rule_set_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("performance_rule_sets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("robot_id", sa.String(32), nullable=False),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("colour", sa.String(16), nullable=False),
        sa.Column("minimum", sa.Numeric(12, 4)),
        sa.Column("maximum", sa.Numeric(12, 4)),
        sa.Column("direction", sa.String(32), nullable=False, server_default="higher_is_better"),
        sa.Column("methodology", sa.String(64)),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.UniqueConstraint("rule_set_id", "robot_id", name="uq_performance_rule_robot"),
    )
    op.create_table(
        "performance_classification_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "performance_record_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_performance_records.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "dataset_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("dataset_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "rule_set_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("performance_rule_sets.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "rule_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("performance_classification_rules.id", ondelete="SET NULL"),
        ),
        sa.Column("indicator_id", sa.String(120), nullable=False),
        sa.Column("financial_year", sa.String(24)),
        sa.Column("reporting_period", sa.String(32)),
        sa.Column("calculated_value", sa.Numeric(30, 10)),
        sa.Column("classification", sa.String(32), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("calculation_method", sa.String(64)),
        sa.Column(
            "classified_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_perf_classification_context",
        "performance_classification_history",
        ["indicator_id", "financial_year", "reporting_period"],
    )
    # A clearly provisional local rule set uses only the design-system labels.
    # These thresholds are development defaults and do not imply CHIETA approval.
    op.execute("""
        INSERT INTO performance_rule_sets
        (id, code, name, version, status, provisional, change_rationale)
        VALUES ('f2a4b620-1d13-4000-8000-000000000001', 'CHIETA-FOUR-ROBOT',
        'Provisional development classification', 1, 'active', true,
        'Provisional development thresholds; official CHIETA rules remain to be agreed.')
    """)
    op.execute("""
        INSERT INTO performance_classification_rules
        (id, rule_set_id, robot_id, label, description, colour, minimum, maximum,
         direction, priority, enabled)
        VALUES
        (
          'f2a4b620-1d13-4000-8000-000000000011',
          'f2a4b620-1d13-4000-8000-000000000001',
          'achieved', 'Achieved', 'Achievement is at or above 100% of target.',
          '#1e8e3e', 100, NULL, 'any', 1, true
        ),
        (
          'f2a4b620-1d13-4000-8000-000000000012',
          'f2a4b620-1d13-4000-8000-000000000001',
          'below-target', 'Below target', 'Positive achievement is below 100% of target.',
          '#e8a317', 0, 100, 'any', 2, true
        ),
        (
          'f2a4b620-1d13-4000-8000-000000000013',
          'f2a4b620-1d13-4000-8000-000000000001',
          'nil-achievement', 'Nil achievement', 'No achievement was reported against target.',
          '#d93025', 0, 0.0001, 'any', 3, true
        ),
        (
          'f2a4b620-1d13-4000-8000-000000000014',
          'f2a4b620-1d13-4000-8000-000000000001',
          'future-target', 'Future target', 'Calculation marks this indicator not due.',
          '#1a73e8', NULL, NULL, 'any', 4, true
        )
    """)
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT roles.id, permissions.id
        FROM roles CROSS JOIN permissions
        WHERE roles.code = 'executive' AND permissions.code = 'rulesets.read'
        ON CONFLICT DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM role_permissions
        WHERE role_id = (SELECT id FROM roles WHERE code = 'executive')
          AND permission_id = (SELECT id FROM permissions WHERE code = 'rulesets.read')
        """
    )
    op.execute(
        "DELETE FROM performance_rule_sets WHERE id = 'f2a4b620-1d13-4000-8000-000000000001'"
    )
    op.drop_index("ix_perf_classification_context", table_name="performance_classification_history")
    op.drop_table("performance_classification_history")
    op.drop_table("performance_classification_rules")
    op.drop_table("performance_rule_sets")
