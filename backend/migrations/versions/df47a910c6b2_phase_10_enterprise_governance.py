"""Phase 10 governance metadata, source registry and processing history."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "df47a910c6b2"
down_revision = "c91de24b7a60"
branch_labels = None
depends_on = None


def _user_fk():
    return sa.Column(
        "created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")
    )


def upgrade() -> None:
    op.create_table(
        "governance_data_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False, unique=True),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("owner", sa.String(160), nullable=False, server_default=""),
        sa.Column(
            "integration_method", sa.String(32), nullable=False, server_default="manual_upload"
        ),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("secret_reference", sa.String(240)),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        _user_fk(),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_table(
        "governance_dictionary_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
        ),
        sa.Column("field_name", sa.String(160), nullable=False),
        sa.Column("display_name", sa.String(160), nullable=False),
        sa.Column("data_type", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("business_definition", sa.Text(), nullable=False, server_default=""),
        sa.Column("validation_rules", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("mandatory", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sensitivity", sa.String(24), nullable=False, server_default="UNCLASSIFIED"),
        sa.Column("owner", sa.String(160), nullable=False, server_default=""),
        sa.Column(
            "updated_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_governance_dictionary_dataset_field",
        "governance_dictionary_entries",
        ["dataset_id", "field_name"],
        unique=True,
    )
    op.create_table(
        "governance_quality_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("dimension", sa.String(32), nullable=False),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
        ),
        sa.Column("field_name", sa.String(160)),
        sa.Column("rule_type", sa.String(32), nullable=False),
        sa.Column("configuration", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        _user_fk(),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_table(
        "governance_job_definitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("schedule_expression", sa.String(120)),
        sa.Column("handler_key", sa.String(64), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        _user_fk(),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_table(
        "governance_job_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "job_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("governance_job_definitions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("attempt", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "requested_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_governance_job_runs_job_created", "governance_job_runs", ["job_id", "created_at"]
    )

    permissions = {
        "governance:read": (
            "View governance dashboards and operational evidence.",
            ("data_steward", "auditor", "administrator"),
        ),
        "governance:quality.manage": (
            "Manage and inspect data quality rules and findings.",
            ("data_steward", "administrator"),
        ),
        "governance:metadata.manage": (
            "Manage enterprise data dictionary metadata.",
            ("data_steward", "administrator"),
        ),
        "governance:integrations.manage": (
            "Manage registered data sources and integrations.",
            ("administrator",),
        ),
        "governance:operations.manage": (
            "Manage governed processing and operational records.",
            ("administrator",),
        ),
    }
    for code, (description, roles) in permissions.items():
        op.execute(
            sa.text(
                "INSERT INTO permissions(id, code, description) "
                "VALUES (gen_random_uuid(), :code, :description) "
                "ON CONFLICT (code) DO UPDATE SET description=EXCLUDED.description"
            ).bindparams(code=code, description=description)
        )
        for role in roles:
            op.execute(
                sa.text(
                    "INSERT INTO role_permissions(role_id, permission_id) "
                    "SELECT roles.id, permissions.id FROM roles CROSS JOIN permissions "
                    "WHERE roles.code=:role AND permissions.code=:permission "
                    "ON CONFLICT DO NOTHING"
                ).bindparams(role=role, permission=code)
            )


def downgrade() -> None:
    for code in (
        "governance:read",
        "governance:quality.manage",
        "governance:metadata.manage",
        "governance:integrations.manage",
        "governance:operations.manage",
    ):
        op.execute(
            sa.text(
                "DELETE FROM role_permissions WHERE permission_id IN "
                "(SELECT id FROM permissions WHERE code=:code)"
            ).bindparams(code=code)
        )
        op.execute(sa.text("DELETE FROM permissions WHERE code=:code").bindparams(code=code))
    op.drop_index("ix_governance_job_runs_job_created", table_name="governance_job_runs")
    op.drop_table("governance_job_runs")
    op.drop_table("governance_job_definitions")
    op.drop_table("governance_quality_rules")
    op.drop_index(
        "ix_governance_dictionary_dataset_field", table_name="governance_dictionary_entries"
    )
    op.drop_table("governance_dictionary_entries")
    op.drop_table("governance_data_sources")
