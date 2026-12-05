"""Single registry for the official role catalogue and granular permissions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RoleDefinition:
    code: str
    name: str
    description: str


ROLES = (
    RoleDefinition("viewer", "Viewer", "View published analytical resources."),
    RoleDefinition("board", "Board", "Access approved Board packs and presentation views."),
    RoleDefinition("executive", "Executive", "Executive monitoring and authorised approvals."),
    RoleDefinition("analyst", "Analyst", "Data preparation, analysis and dashboard development."),
    RoleDefinition(
        "performance_officer",
        "Performance Officer",
        "Performance reporting and narrative management.",
    ),
    RoleDefinition("data_owner", "Data Owner", "Dataset authorisation and publication decisions."),
    RoleDefinition("data_steward", "Data Steward", "Data quality, preparation and masking rules."),
    RoleDefinition("student", "Student", "Supervised analytical and development activities."),
    RoleDefinition("auditor", "Auditor", "Read-only audit and governance evidence."),
    RoleDefinition("administrator", "Administrator", "User, role and application administration."),
)

PERMISSIONS: dict[str, str] = {
    "workspace:read": "View the personal workspace.",
    "navigation:read": "View permitted application navigation.",
    "search:read": "Search permitted application resources.",
    "profile:read": "View own profile and assigned access.",
    "profile:update": "Update own profile preferences.",
    "notifications:read": "View own in-app notifications.",
    "notifications:update": "Update own notification state and preferences.",
    "reporting:read": "View configured financial years and periods.",
    "reporting:update": "Save own reporting period preference.",
    "favourites:update": "Manage own navigation favourites.",
    "users:read": "View provisioned account directory.",
    "users:manage": "Provision and administer user access.",
    "roles:read": "View roles and permission registry.",
    "roles:manage": "Assign roles and update permission mappings.",
    "audit:read": "View restricted audit evidence.",
    "settings:manage": "Change approved application settings.",
    "data:view_published": "View published analytical resources.",
    "datasets:view_approved": "View approved datasets.",
    "datasets:upload": "Start a governed CSV or XLSX upload.",
    "datasets:authorize": "Decide authorisation requests assigned to the Data Owner.",
    "datasets:prepare": "Prepare and validate dataset schemas and metadata.",
    "datasets:publish": "Publish approved dataset versions under role policy.",
    "datasets:archive": "Archive datasets governed by the assigned Data Owner.",
    "datasets:configure": "Configure catalogue categories and mapping reference data.",
    "datasets:authorization_queue:read": (
        "Read the dataset authorisation queue without decision access."
    ),
    "analysis:create": "Create analyses when the workbench is implemented.",
    "dashboards:create": "Create dashboards when that module is implemented.",
    "performance:read": "View authorised performance reporting resources.",
    "performance:edit": "Edit performance reporting narratives.",
    "app.ingest": "Process an eligible authorised APP dataset version.",
    "app.records.read": "Read canonical records for permitted APP datasets.",
    "app.evidence.read": "Read source-cell evidence for permitted APP datasets.",
    "app.validation.read": "Read APP validation runs and findings.",
    "app.validation.run": "Run APP validation on an eligible dataset version.",
    "app.validation.assign": "Assign APP validation findings for resolution.",
    "app.validation.comment": "Comment on APP validation findings.",
    "app.validation.resolve": "Resolve APP validation findings.",
    "app.validation.exception.request": "Request a documented APP validation exception.",
    "app.validation.accept_exception": "Request or decide APP validation exceptions by role.",
    "app.validation.export": "Export APP validation reports.",
    "rulesets.read": "Read versioned APP validation rule sets.",
    "rulesets.test": "Test APP validation rules against permitted examples.",
    "rulesets.create": "Create a draft APP validation rule set.",
    "rulesets.update": "Update or version an APP validation rule set.",
    "reconciliation.read": "Read APP reconciliation measures.",
    "reconciliation.prepare": "Prepare APP reconciliation measures for decision.",
    "reconciliation.decide": "Record an authorised APP reconciliation decision.",
    "reconciliation.export": "Export APP reconciliation reports.",
    "app.readiness.read": "Read APP reporting readiness assessments.",
    "reports:review": "Review reports when reporting workflows are implemented.",
    "reports:approve": "Approve eligible reports when approval workflows are implemented.",
    "experiments:create": "Create supervised experiments when the lab is implemented.",
    "training:read": "View help and training resources.",
    "incidents:report": "Report a data or security incident for review.",
}

_COMMON = {
    "workspace:read",
    "navigation:read",
    "search:read",
    "profile:read",
    "profile:update",
    "notifications:read",
    "notifications:update",
    "reporting:read",
    "reporting:update",
    "favourites:update",
    "training:read",
    "incidents:report",
}

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "viewer": frozenset(_COMMON | {"data:view_published", "datasets:view_approved"}),
    "board": frozenset(_COMMON | {"data:view_published", "performance:read", "reports:review"}),
    "executive": frozenset(
        _COMMON | {"data:view_published", "performance:read", "reports:review", "reports:approve"}
    ),
    "analyst": frozenset(
        _COMMON
        | {
            "data:view_published",
            "datasets:view_approved",
            "datasets:upload",
            "datasets:prepare",
            "analysis:create",
            "dashboards:create",
            "experiments:create",
            "app.ingest",
            "app.records.read",
            "app.evidence.read",
            "app.validation.read",
            "app.validation.run",
            "app.validation.export",
            "rulesets.read",
            "rulesets.test",
            "reconciliation.read",
            "reconciliation.prepare",
            "app.readiness.read",
        }
    ),
    "performance_officer": frozenset(
        _COMMON
        | {
            "data:view_published",
            "performance:read",
            "performance:edit",
            "reports:review",
            "datasets:upload",
            "app.ingest",
            "app.records.read",
            "app.evidence.read",
            "app.validation.read",
            "app.validation.run",
            "app.validation.assign",
            "app.validation.comment",
            "app.validation.resolve",
            "app.validation.exception.request",
            "app.validation.export",
            "rulesets.read",
            "reconciliation.read",
            "reconciliation.prepare",
            "reconciliation.export",
            "app.readiness.read",
        }
    ),
    "data_owner": frozenset(
        _COMMON
        | {
            "data:view_published",
            "datasets:view_approved",
            "datasets:authorization_queue:read",
            "datasets:upload",
            "datasets:authorize",
            "datasets:publish",
            "datasets:archive",
            "reports:review",
            "app.records.read",
            "app.evidence.read",
            "app.validation.read",
            "app.validation.assign",
            "app.validation.comment",
            "app.validation.resolve",
            "app.validation.accept_exception",
            "rulesets.read",
            "reconciliation.read",
            "reconciliation.decide",
            "app.readiness.read",
        }
    ),
    "data_steward": frozenset(
        _COMMON
        | {
            "data:view_published",
            "datasets:view_approved",
            "datasets:authorization_queue:read",
            "datasets:prepare",
            "datasets:authorize",
            "datasets:upload",
            "app.ingest",
            "app.records.read",
            "app.evidence.read",
            "app.validation.read",
            "app.validation.run",
            "app.validation.assign",
            "app.validation.comment",
            "app.validation.exception.request",
            "rulesets.read",
            "rulesets.test",
            "rulesets.create",
            "rulesets.update",
            "reconciliation.read",
            "reconciliation.prepare",
            "app.readiness.read",
        }
    ),
    "student": frozenset(_COMMON | {"data:view_published", "experiments:create"}),
    "auditor": frozenset(_COMMON | {"audit:read"}),
    # Administration is intentionally not a grant of restricted-data access.
    "administrator": frozenset(
        _COMMON
        | {
            "users:read",
            "users:manage",
            "roles:read",
            "roles:manage",
            "audit:read",
            "settings:manage",
            "datasets:authorization_queue:read",
            "datasets:configure",
        }
    ),
}


ROLE_BY_CODE = {role.code: role for role in ROLES}
ROLE_BY_NAME = {role.name: role for role in ROLES}


def role_requires_mfa(role_names: set[str], configured: list[str]) -> bool:
    return bool(role_names.intersection(configured))
