"""Central permission-aware navigation catalogue for the Phase 2 application shell."""

from dataclasses import dataclass


@dataclass(frozen=True)
class NavigationItem:
    id: str
    screen_id: str
    label: str
    route: str
    icon: str
    permission: str
    status: str = "planned"
    children: tuple["NavigationItem", ...] = ()


def _item(
    item_id: str,
    screen_id: str,
    label: str,
    route: str,
    icon: str,
    permission: str,
    *,
    status: str = "planned",
    children: tuple[NavigationItem, ...] = (),
) -> NavigationItem:
    return NavigationItem(item_id, screen_id, label, route, icon, permission, status, children)


NAVIGATION = (
    _item(
        "home",
        "S-03",
        "Home",
        "/",
        "House",
        "workspace:read",
        status="implemented",
        children=(
            _item(
                "workspace",
                "S-03",
                "My workspace",
                "/",
                "House",
                "workspace:read",
                status="implemented",
            ),
            _item(
                "recent",
                "S-03",
                "Recent items",
                "/recent",
                "Clock3",
                "workspace:read",
                status="implemented",
            ),
            _item(
                "favourites",
                "S-03",
                "Favourites",
                "/favourites",
                "Star",
                "workspace:read",
                status="implemented",
            ),
            _item(
                "tasks",
                "S-03",
                "Tasks and approvals",
                "/tasks",
                "ListTodo",
                "workspace:read",
                status="implemented",
            ),
        ),
    ),
    _item(
        "data-catalogue",
        "B-01",
        "Data Catalogue",
        "/catalogue",
        "Database",
        "navigation:read",
        status="implemented",
        children=(
            _item(
                "browse-datasets",
                "B-01",
                "Browse datasets",
                "/catalogue",
                "Search",
                "datasets:view_approved",
                status="implemented",
            ),
            _item(
                "upload-data",
                "B-04",
                "Upload data",
                "/catalogue/upload?step=1",
                "Upload",
                "datasets:upload",
                status="implemented",
            ),
            _item(
                "authorisation-requests",
                "B-09",
                "Authorisation requests",
                "/catalogue/authorisations",
                "ShieldCheck",
                "datasets:authorization_queue:read",
                status="implemented",
            ),
            _item(
                "my-datasets",
                "B-02",
                "My datasets",
                "/catalogue/mine",
                "FolderOpen",
                "datasets:view_approved",
                status="implemented",
            ),
            _item(
                "collections",
                "B-01",
                "Collections",
                "/catalogue/collections",
                "Library",
                "datasets:view_approved",
                status="implemented",
            ),
        ),
    ),
    _item(
        "data-preparation",
        "C-01",
        "Data Preparation",
        "/data-preparation",
        "WandSparkles",
        "datasets:prepare",
        children=(
            _item(
                "recipes",
                "C-01",
                "Preparation recipes",
                "/data-preparation/recipes",
                "ListChecks",
                "datasets:prepare",
            ),
            _item(
                "validation-rules",
                "C-02",
                "Validation rules",
                "/data-preparation/validation",
                "ListChecks",
                "rulesets.read",
            ),
            _item(
                "masking-privacy",
                "C-03",
                "Masking and privacy",
                "/data-preparation/privacy",
                "Shield",
                "datasets:prepare",
            ),
            _item(
                "data-quality",
                "C-04",
                "Data quality",
                "/data-preparation/quality",
                "BadgeCheck",
                "datasets:prepare",
            ),
            _item(
                "reconciliation",
                "C-05",
                "Reconciliation",
                "/data-preparation/reconciliation",
                "GitCompare",
                "reconciliation.read",
                status="implemented",
            ),
            _item(
                "lineage",
                "C-06",
                "Lineage",
                "/data-preparation/lineage",
                "Workflow",
                "datasets:view_approved",
            ),
            _item(
                "versions-publishing",
                "C-07",
                "Versions and publishing",
                "/data-preparation/versions",
                "GitBranch",
                "datasets:publish",
            ),
        ),
    ),
    _item(
        "analytics-workbench",
        "D-01",
        "Analytics Workbench",
        "/analytics",
        "ChartNoAxesCombined",
        "analysis:create",
        children=(
            _item(
                "data-explorer",
                "D-01",
                "Data explorer",
                "/analytics/explorer",
                "Search",
                "datasets:view_approved",
            ),
            _item(
                "chart-builder",
                "D-02",
                "Chart builder",
                "/analytics/charts",
                "ChartColumn",
                "analysis:create",
            ),
            _item(
                "sql-editor", "D-03", "SQL editor", "/analytics/sql", "CodeXml", "analysis:create"
            ),
            _item(
                "notebooks",
                "D-04",
                "Notebooks",
                "/analytics/notebooks",
                "NotebookPen",
                "analysis:create",
            ),
            _item(
                "saved-analyses",
                "D-05",
                "Saved analyses",
                "/analytics/saved",
                "Bookmark",
                "analysis:create",
            ),
            _item(
                "business-glossary",
                "D-06",
                "Business glossary",
                "/analytics/glossary",
                "BookOpen",
                "datasets:view_approved",
            ),
        ),
    ),
    _item(
        "performance",
        "E-01",
        "Performance Intelligence",
        "/performance",
        "Gauge",
        "performance:read",
        children=(
            _item(
                "organisation-overview",
                "E-01",
                "Organisational overview",
                "/performance/overview",
                "Building2",
                "performance:read",
            ),
            _item(
                "strategic-programmes",
                "E-02",
                "Strategic programmes",
                "/performance/programmes",
                "Layers3",
                "performance:read",
                children=tuple(
                    _item(
                        f"programme-{number}",
                        f"E-{number:02}",
                        f"Programme {number} — {name}",
                        f"/performance/programmes/{number}",
                        "Folder",
                        "performance:read",
                    )
                    for number, name in enumerate(
                        (
                            "Administration",
                            "Research and Skills Planning",
                            "Occupationally Directed Programmes",
                            "ETQA",
                        ),
                        start=1,
                    )
                ),
            ),
            _item(
                "app-scorecard",
                "E-07",
                "APP indicator scorecard",
                "/performance/app-scorecard",
                "ListChecks",
                "performance:read",
            ),
            _item(
                "quarterly-six-monthly",
                "E-08",
                "Quarterly and six-monthly",
                "/performance/periodic",
                "CalendarRange",
                "performance:read",
                children=(
                    _item(
                        "quarterly-comparison",
                        "E-09",
                        "Quarterly comparison",
                        "/performance/quarterly",
                        "ChartNoAxesCombined",
                        "performance:read",
                    ),
                    _item(
                        "six-monthly-report",
                        "E-10",
                        "Six-monthly report",
                        "/performance/six-monthly",
                        "FileText",
                        "performance:read",
                    ),
                ),
            ),
            _item(
                "annual-target-progress",
                "E-11",
                "Annual target progress",
                "/performance/annual-progress",
                "ChartColumnIncreasing",
                "performance:read",
            ),
            _item(
                "ahead-of-schedule",
                "E-12",
                "Ahead of schedule",
                "/performance/ahead",
                "CircleCheck",
                "performance:read",
            ),
            _item(
                "upcoming-targets",
                "E-13",
                "Upcoming targets",
                "/performance/upcoming",
                "CalendarClock",
                "performance:read",
            ),
            _item(
                "variance-high-achievement",
                "E-14",
                "Variance and high achievement",
                "/performance/variance",
                "ChartNoAxesCombined",
                "performance:read",
                children=(
                    _item(
                        "variance-explanations",
                        "E-14",
                        "Variance and explanations",
                        "/performance/variance/explanations",
                        "MessageSquareText",
                        "performance:read",
                    ),
                    _item(
                        "high-achievement",
                        "E-15",
                        "High achievement",
                        "/performance/high-achievement",
                        "BadgeCheck",
                        "performance:read",
                    ),
                ),
            ),
            _item(
                "narrative-builder",
                "E-16",
                "Narrative report builder",
                "/performance/narratives",
                "FileEdit",
                "performance:edit",
            ),
            _item(
                "board-report-centre",
                "E-17",
                "Board report centre",
                "/performance/board-reports",
                "Presentation",
                "performance:read",
            ),
            _item(
                "performance-settings",
                "E-19",
                "Settings",
                "/performance/settings",
                "Settings2",
                "settings:manage",
                children=(
                    _item(
                        "status-rules",
                        "E-19",
                        "Status rules and robot settings",
                        "/performance/settings/status-rules",
                        "Bot",
                        "settings:manage",
                    ),
                ),
            ),
        ),
    ),
    _item(
        "app-validation",
        "E-16",
        "APP validation and reconciliation",
        "/performance/validation",
        "ClipboardCheck",
        "app.validation.read",
        status="implemented",
    ),
    _item(
        "dashboards",
        "F-01",
        "Dashboards",
        "/dashboards",
        "LayoutDashboard",
        "data:view_published",
        children=(
            _item(
                "dashboard-library",
                "F-01",
                "Dashboard library",
                "/dashboards",
                "Library",
                "data:view_published",
            ),
            _item(
                "executive-board",
                "F-02",
                "Executive and Board",
                "/dashboards/executive",
                "Presentation",
                "data:view_published",
            ),
            _item(
                "funding-finance",
                "F-03",
                "Funding and finance",
                "/dashboards/funding",
                "Landmark",
                "data:view_published",
            ),
            _item(
                "programme-delivery",
                "F-04",
                "Programme delivery",
                "/dashboards/programmes",
                "PanelsTopLeft",
                "data:view_published",
            ),
            _item(
                "sector-stakeholders",
                "F-05",
                "Sector and stakeholders",
                "/dashboards/sector",
                "UsersRound",
                "data:view_published",
            ),
            _item(
                "data-governance",
                "F-06",
                "Data governance",
                "/dashboards/governance",
                "ShieldCheck",
                "audit:read",
            ),
            _item(
                "dashboard-builder",
                "F-07",
                "Build a dashboard",
                "/dashboards/build",
                "LayoutTemplate",
                "dashboards:create",
            ),
            _item(
                "exports-schedules",
                "F-08",
                "Exports and schedules",
                "/dashboards/exports",
                "CalendarArrowDown",
                "data:view_published",
            ),
        ),
    ),
    _item(
        "experiment-lab",
        "G-01",
        "Experiment Lab",
        "/experiments",
        "FlaskConical",
        "experiments:create",
        children=(
            _item(
                "experiment-registry",
                "G-01",
                "Experiment registry",
                "/experiments",
                "Library",
                "experiments:create",
            ),
            _item(
                "hypothesis-tests",
                "G-02",
                "Hypothesis tests",
                "/experiments/hypotheses",
                "ChartScatter",
                "experiments:create",
            ),
            _item(
                "scenario-comparison",
                "G-03",
                "Scenario comparison",
                "/experiments/scenarios",
                "GitCompareArrows",
                "experiments:create",
            ),
            _item(
                "model-trials",
                "G-04",
                "Model trials",
                "/experiments/models",
                "BrainCircuit",
                "experiments:create",
            ),
            _item(
                "bias-explainability",
                "G-05",
                "Bias and explainability",
                "/experiments/bias",
                "Scale",
                "experiments:create",
            ),
            _item(
                "approval-gate",
                "G-06",
                "Approval gate",
                "/experiments/approval",
                "ShieldCheck",
                "reports:review",
            ),
        ),
    ),
    _item(
        "administration",
        "H-01",
        "Administration",
        "/administration",
        "Shield",
        "users:read",
        children=(
            _item(
                "users-roles",
                "H-01",
                "Users and roles",
                "/administration/users",
                "UsersRound",
                "users:read",
            ),
            _item(
                "permission-matrix",
                "H-02",
                "Permission matrix",
                "/administration/permissions",
                "KeyRound",
                "roles:read",
            ),
            _item(
                "audit-log",
                "H-03",
                "Audit log",
                "/administration/audit",
                "ScrollText",
                "audit:read",
            ),
            _item(
                "popia-register",
                "H-04",
                "POPIA register",
                "/administration/popia",
                "ShieldCheck",
                "audit:read",
            ),
            _item(
                "incidents",
                "H-05",
                "Incidents",
                "/administration/incidents",
                "TriangleAlert",
                "incidents:report",
            ),
            _item(
                "student-co-development",
                "H-06",
                "Student co-development",
                "/administration/students",
                "GraduationCap",
                "users:manage",
            ),
            _item(
                "licences-dependencies",
                "H-07",
                "Licences and dependencies",
                "/administration/dependencies",
                "Scale",
                "settings:manage",
            ),
            _item(
                "system-settings",
                "H-08",
                "System settings",
                "/administration/settings",
                "Settings2",
                "settings:manage",
            ),
            _item(
                "help-training",
                "H-09",
                "Help and training",
                "/help",
                "CircleHelp",
                "training:read",
                status="implemented",
            ),
        ),
    ),
)


def filter_navigation(
    items: tuple[NavigationItem, ...], permissions: frozenset[str]
) -> list[dict[str, object]]:
    visible: list[dict[str, object]] = []
    for item in items:
        if item.permission not in permissions:
            continue
        children = filter_navigation(item.children, permissions)
        if item.children and not children:
            continue
        visible.append(
            {
                "id": item.id,
                "screen_id": item.screen_id,
                "label": item.label,
                "route": item.route,
                "icon": item.icon,
                "status": item.status,
                "children": children,
            }
        )
    return visible


def flatten_navigation(items: list[dict[str, object]]) -> list[dict[str, object]]:
    flattened: list[dict[str, object]] = []
    for item in items:
        flattened.append(item)
        flattened.extend(flatten_navigation(item["children"]))
    return flattened


ROLE_SHORTCUTS: dict[str, tuple[str, ...]] = {
    "Executive": (
        "organisation-overview",
        "executive-board",
        "board-report-centre",
        "app-scorecard",
    ),
    "Board": ("executive-board", "board-report-centre", "app-scorecard"),
    "Analyst": (
        "browse-datasets",
        "upload-data",
        "recipes",
        "data-explorer",
        "saved-analyses",
        "dashboard-builder",
    ),
    "Performance Officer": (
        "organisation-overview",
        "app-scorecard",
        "quarterly-comparison",
        "narrative-builder",
        "board-report-centre",
    ),
    "Data Owner": ("authorisation-requests", "my-datasets", "versions-publishing"),
    "Data Steward": ("browse-datasets", "validation-rules", "masking-privacy", "data-quality"),
    "Student": ("data-explorer", "experiment-registry", "help-training"),
    "Auditor": ("audit-log", "data-governance", "browse-datasets"),
    "Administrator": ("users-roles", "permission-matrix", "audit-log", "system-settings"),
    "Viewer": ("dashboard-library", "executive-board"),
}
