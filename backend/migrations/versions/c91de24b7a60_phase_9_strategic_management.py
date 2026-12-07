# ruff: noqa: E501
"""Phase 9 strategic interventions, action tracking and governance."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "c91de24b7a60"
down_revision = "8a2f1c7e4b90"
branch_labels = None
depends_on = None


def _json(name: str, default: str = "[]"):
    return sa.Column(name, postgresql.JSONB(), nullable=False, server_default=default)


def _user_fk(name: str, *, nullable: bool = False):
    return sa.Column(
        name,
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=nullable,
    )


def upgrade() -> None:
    op.create_table(
        "strategic_management_options",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("category", sa.String(48), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("label", sa.String(120), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("category", "code", name="uq_strategic_option_category_code"),
    )
    op.create_index(
        "ix_strategic_management_options_category", "strategic_management_options", ["category"]
    )
    op.create_table(
        "management_interventions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("reference", sa.String(40), nullable=False, unique=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("intervention_type", sa.String(48), nullable=False),
        sa.Column("programme", sa.String(240), nullable=False),
        sa.Column("indicator_id", sa.String(120)),
        sa.Column("performance_issue", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        _json("evidence"),
        sa.Column("objective", sa.Text(), nullable=False),
        _json("proposed_activities"),
        _user_fk("responsible_manager_id"),
        _json("assigned_team"),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("target_completion_date", sa.Date(), nullable=False),
        sa.Column("priority", sa.String(24), nullable=False),
        sa.Column("expected_outcome", sa.Text(), nullable=False),
        sa.Column("success_measurement", sa.Text(), nullable=False),
        sa.Column(
            "forecast_result_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("forecast_results.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "risk_alert_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("performance_risk_alerts.id", ondelete="SET NULL"),
        ),
        sa.Column("related_decision_reference", sa.String(48)),
        _json("performance_snapshot", "{}"),
        sa.Column("status", sa.String(24), nullable=False, server_default="DRAFT"),
        _json("status_history"),
        _user_fk("created_by"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_management_interventions_programme_status",
        "management_interventions",
        ["programme", "status"],
    )
    op.create_index(
        "ix_management_interventions_deadline",
        "management_interventions",
        ["target_completion_date", "status"],
    )

    op.create_table(
        "intervention_milestones",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "intervention_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("management_interventions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="NOT_STARTED"),
        _json("status_history"),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        _user_fk("created_by"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_intervention_milestones_due", "intervention_milestones", ["due_date", "status"]
    )

    op.create_table(
        "intervention_progress_updates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "intervention_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("management_interventions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("challenge", sa.Text()),
        sa.Column("support_request", sa.Text()),
        _json("evidence"),
        _user_fk("created_by"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_intervention_updates_intervention",
        "intervention_progress_updates",
        ["intervention_id", "created_at"],
    )

    op.create_table(
        "corrective_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("reference", sa.String(40), nullable=False, unique=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "intervention_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("management_interventions.id", ondelete="SET NULL"),
        ),
        sa.Column("indicator_id", sa.String(120)),
        sa.Column("programme", sa.String(240), nullable=False),
        _user_fk("assigned_user_id"),
        _user_fk("responsible_manager_id"),
        sa.Column("priority", sa.String(24), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("expected_deliverable", sa.Text(), nullable=False),
        sa.Column("completion_criteria", sa.Text(), nullable=False),
        _json("evidence_requirements"),
        sa.Column("status", sa.String(24), nullable=False, server_default="NOT_STARTED"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        _user_fk("created_by"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_corrective_actions_status_due", "corrective_actions", ["status", "due_date"]
    )
    op.create_index(
        "ix_corrective_actions_assignee_status",
        "corrective_actions",
        ["assigned_user_id", "status"],
    )

    op.create_table(
        "corrective_action_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "action_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("corrective_actions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("from_status", sa.String(24)),
        sa.Column("to_status", sa.String(24)),
        sa.Column("comment", sa.Text(), nullable=False, server_default=""),
        _json("evidence"),
        _user_fk("created_by"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_corrective_action_events_action",
        "corrective_action_events",
        ["action_id", "created_at"],
    )

    op.create_table(
        "performance_improvement_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("reference", sa.String(40), nullable=False, unique=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("programme", sa.String(240), nullable=False),
        _json("indicator_ids"),
        sa.Column("baseline_performance", sa.String(80)),
        sa.Column("current_performance", sa.String(80)),
        sa.Column("approved_target", sa.String(80)),
        sa.Column("performance_gap", sa.String(80)),
        sa.Column("root_cause_assessment", sa.Text(), nullable=False),
        sa.Column(
            "root_cause_source", sa.String(24), nullable=False, server_default="USER_PROVIDED"
        ),
        sa.Column("improvement_objective", sa.Text(), nullable=False),
        _json("activities"),
        _user_fk("responsible_manager_id"),
        _json("supporting_team"),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        _json("expected_outcomes"),
        sa.Column("success_criteria", sa.Text(), nullable=False),
        sa.Column("monitoring_schedule", sa.Text(), nullable=False, server_default=""),
        sa.Column("evaluation_criteria", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(24), nullable=False, server_default="DRAFT"),
        _json("review_comments"),
        _json("history"),
        _user_fk("created_by"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_improvement_plans_programme_status",
        "performance_improvement_plans",
        ["programme", "status"],
    )
    op.create_table(
        "improvement_plan_milestones",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("performance_improvement_plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="NOT_STARTED"),
        _json("history"),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        _user_fk("created_by"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_improvement_plan_milestones_due",
        "improvement_plan_milestones",
        ["due_date", "status"],
    )

    op.create_table(
        "responsibility_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("target_type", sa.String(32), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=False),
        _user_fk("assigned_user_id"),
        _user_fk("responsible_manager_id", nullable=True),
        _json("supporting_team"),
        sa.Column("due_date", sa.Date()),
        sa.Column("status", sa.String(24), nullable=False, server_default="ACTIVE"),
        _json("history"),
        _user_fk("assigned_by"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_responsibility_assignments_user",
        "responsibility_assignments",
        ["assigned_user_id", "status"],
    )

    op.create_table(
        "management_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("reference", sa.String(40), nullable=False, unique=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(48), nullable=False),
        sa.Column("programme", sa.String(240)),
        sa.Column("indicator_id", sa.String(120)),
        sa.Column(
            "intervention_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("management_interventions.id", ondelete="SET NULL"),
        ),
        sa.Column("meeting_reference", sa.String(120)),
        sa.Column("decision_date", sa.Date(), nullable=False),
        _user_fk("decision_owner_id"),
        _user_fk("approving_authority_id", nullable=True),
        _json("evidence"),
        _json("follow_up_actions"),
        sa.Column("review_date", sa.Date()),
        sa.Column("status", sa.String(24), nullable=False, server_default="DRAFT"),
        sa.Column(
            "implementation_status", sa.String(24), nullable=False, server_default="NOT_STARTED"
        ),
        _json("history"),
        _user_fk("created_by"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_management_decisions_status_date", "management_decisions", ["status", "decision_date"]
    )

    op.create_table(
        "performance_escalations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("reference", sa.String(40), nullable=False, unique=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source", sa.String(48), nullable=False),
        sa.Column("programme", sa.String(240)),
        sa.Column("indicator_id", sa.String(120)),
        sa.Column(
            "intervention_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("management_interventions.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "risk_alert_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("performance_risk_alerts.id", ondelete="SET NULL"),
        ),
        sa.Column("risk_level", sa.String(24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("management_level", sa.String(80), nullable=False),
        _user_fk("responsible_manager_id"),
        sa.Column("escalation_date", sa.Date(), nullable=False),
        sa.Column("resolution_date", sa.Date(), nullable=False),
        _json("evidence"),
        sa.Column("status", sa.String(24), nullable=False, server_default="OPEN"),
        _json("history"),
        _user_fk("created_by"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_performance_escalations_status_due",
        "performance_escalations",
        ["status", "resolution_date"],
    )

    op.create_table(
        "intervention_effectiveness_assessments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "intervention_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("management_interventions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("baseline_value", sa.String(80)),
        sa.Column("before_value", sa.String(80)),
        sa.Column("during_value", sa.String(80)),
        sa.Column("after_value", sa.String(80)),
        sa.Column("target_value", sa.String(80)),
        sa.Column("unit", sa.String(80)),
        sa.Column("measurement_method", sa.String(120), nullable=False),
        sa.Column("period_comparison", sa.String(120), nullable=False),
        sa.Column("findings", sa.Text(), nullable=False),
        _json("evidence_reviewed"),
        sa.Column("observed_change", sa.String(80)),
        sa.Column("remaining_gap", sa.String(80)),
        sa.Column("outcome", sa.String(24), nullable=False),
        _user_fk("reviewer_id"),
        sa.Column(
            "assessed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_effectiveness_intervention_date",
        "intervention_effectiveness_assessments",
        ["intervention_id", "assessed_at"],
    )

    configured_options = {
        "INTERVENTION_TYPE": [
            ("CORRECTIVE", "Corrective intervention"),
            ("PERFORMANCE_IMPROVEMENT", "Performance improvement"),
            ("PREVENTIVE", "Preventive intervention"),
            ("RISK_MITIGATION", "Risk mitigation"),
            ("OPERATIONAL_SUPPORT", "Operational support"),
            ("MANAGEMENT_ESCALATION", "Management escalation"),
        ],
        "DECISION_CATEGORY": [
            ("CORRECTIVE_ACTION", "Corrective action decision"),
            ("RESOURCE_ALLOCATION", "Resource allocation decision"),
            ("PROGRAMME_ADJUSTMENT", "Programme adjustment"),
            ("PERFORMANCE_IMPROVEMENT", "Performance improvement decision"),
            ("RISK_MITIGATION", "Risk mitigation decision"),
            ("ESCALATION", "Escalation decision"),
            ("MONITORING", "Monitoring decision"),
        ],
        "EFFECTIVENESS_OUTCOME": [
            ("EFFECTIVE", "Effective"),
            ("PARTIALLY_EFFECTIVE", "Partially effective"),
            ("NOT_EFFECTIVE", "Not effective"),
            ("INCONCLUSIVE", "Inconclusive"),
            ("NOT_ASSESSED", "Not assessed"),
        ],
    }
    for category, options in configured_options.items():
        for order, (code, label) in enumerate(options):
            op.execute(
                sa.text(
                    "INSERT INTO strategic_management_options(id, category, code, label, sort_order) "
                    "VALUES (gen_random_uuid(), :category, :code, :label, :sort_order)"
                ).bindparams(category=category, code=code, label=label, sort_order=order)
            )

    permissions = {
        "strategic:read": (
            "View strategic management records and oversight dashboards.",
            ("board", "executive", "analyst", "performance_officer", "auditor"),
        ),
        "strategic:intervention.create": (
            "Create performance interventions.",
            ("executive", "performance_officer"),
        ),
        "strategic:intervention.manage": (
            "Manage intervention drafts, progress and milestones.",
            ("executive", "performance_officer"),
        ),
        "strategic:action.manage": (
            "Create and manage corrective actions.",
            ("executive", "performance_officer"),
        ),
        "strategic:action.verify": (
            "Review and verify corrective action evidence.",
            ("executive", "performance_officer"),
        ),
        "strategic:plan.manage": (
            "Create, update and review improvement plans.",
            ("executive", "performance_officer"),
        ),
        "strategic:assign": (
            "Assign and reassign management responsibilities.",
            ("executive", "performance_officer"),
        ),
        "strategic:decision.manage": (
            "Create and submit management decisions.",
            ("executive", "performance_officer"),
        ),
        "strategic:approve": (
            "Approve authorised management decisions and workflows.",
            ("executive",),
        ),
        "strategic:escalation.manage": (
            "Create and resolve performance escalations.",
            ("executive", "performance_officer"),
        ),
        "strategic:effectiveness.assess": (
            "Record intervention effectiveness assessments.",
            ("executive", "performance_officer"),
        ),
        "strategic:export": (
            "Export corrective action and management reports.",
            ("executive", "performance_officer"),
        ),
    }
    for code, (description, roles) in permissions.items():
        op.execute(
            sa.text(
                "INSERT INTO permissions(id, code, description) VALUES (gen_random_uuid(), :code, :description) ON CONFLICT (code) DO UPDATE SET description = EXCLUDED.description"
            ).bindparams(code=code, description=description)
        )
        for role in roles:
            op.execute(
                sa.text(
                    "INSERT INTO role_permissions(role_id, permission_id) SELECT roles.id, permissions.id FROM roles CROSS JOIN permissions WHERE roles.code=:role AND permissions.code=:permission ON CONFLICT DO NOTHING"
                ).bindparams(role=role, permission=code)
            )


def downgrade() -> None:
    codes = (
        "strategic:read",
        "strategic:intervention.create",
        "strategic:intervention.manage",
        "strategic:action.manage",
        "strategic:action.verify",
        "strategic:plan.manage",
        "strategic:assign",
        "strategic:decision.manage",
        "strategic:approve",
        "strategic:escalation.manage",
        "strategic:effectiveness.assess",
        "strategic:export",
    )
    for code in codes:
        op.execute(
            sa.text(
                "DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code=:code)"
            ).bindparams(code=code)
        )
        op.execute(sa.text("DELETE FROM permissions WHERE code=:code").bindparams(code=code))
    op.drop_index(
        "ix_strategic_management_options_category", table_name="strategic_management_options"
    )
    op.drop_table("strategic_management_options")
    op.drop_index(
        "ix_effectiveness_intervention_date", table_name="intervention_effectiveness_assessments"
    )
    op.drop_table("intervention_effectiveness_assessments")
    op.drop_index("ix_performance_escalations_status_due", table_name="performance_escalations")
    op.drop_table("performance_escalations")
    op.drop_index("ix_management_decisions_status_date", table_name="management_decisions")
    op.drop_table("management_decisions")
    op.drop_index("ix_responsibility_assignments_user", table_name="responsibility_assignments")
    op.drop_table("responsibility_assignments")
    op.drop_index("ix_improvement_plan_milestones_due", table_name="improvement_plan_milestones")
    op.drop_table("improvement_plan_milestones")
    op.drop_index(
        "ix_improvement_plans_programme_status", table_name="performance_improvement_plans"
    )
    op.drop_table("performance_improvement_plans")
    op.drop_index("ix_corrective_action_events_action", table_name="corrective_action_events")
    op.drop_table("corrective_action_events")
    op.drop_index("ix_corrective_actions_assignee_status", table_name="corrective_actions")
    op.drop_index("ix_corrective_actions_status_due", table_name="corrective_actions")
    op.drop_table("corrective_actions")
    op.drop_index(
        "ix_intervention_updates_intervention", table_name="intervention_progress_updates"
    )
    op.drop_table("intervention_progress_updates")
    op.drop_index("ix_intervention_milestones_due", table_name="intervention_milestones")
    op.drop_table("intervention_milestones")
    op.drop_index("ix_management_interventions_deadline", table_name="management_interventions")
    op.drop_index(
        "ix_management_interventions_programme_status", table_name="management_interventions"
    )
    op.drop_table("management_interventions")
