"""Explicit, idempotent local data seed and synthetic test-account provisioning."""

import argparse
from datetime import date
from getpass import getpass

from sqlalchemy import select

from app.core.config import get_settings
from app.core.permissions import PERMISSIONS, ROLE_PERMISSIONS, ROLES
from app.core.security import hash_password, password_policy_errors
from app.db.session import DatabaseNotConfigured, get_session_factory
from app.models.identity import (
    FinancialYear,
    NotificationPreference,
    Permission,
    PolicyDocument,
    ReportingPeriod,
    Role,
    RolePermission,
    User,
    UserPreference,
    UserRole,
)
from app.modules.catalogue.models import (
    DataPurpose,
    DatasetCategory,
    MappingTemplate,
    MappingTemplateField,
)
from app.modules.catalogue.services.mapping_service import (
    APP_MAPPING_FIELDS,
    GENERIC_MAPPING_FIELDS,
)

ACCOUNTS = (
    ("viewer@example.test", "Development Viewer", "viewer"),
    ("board@example.test", "Development Board Member", "board"),
    ("executive@example.test", "Development Executive", "executive"),
    ("analyst@example.test", "Development Analyst", "analyst"),
    ("performance.officer@example.test", "Development Performance Officer", "performance_officer"),
    ("data.owner@example.test", "Development Data Owner", "data_owner"),
    ("data.steward@example.test", "Development Data Steward", "data_steward"),
    ("student@example.test", "Development Student", "student"),
    ("auditor@example.test", "Development Auditor", "auditor"),
    ("administrator@example.test", "Development Administrator", "administrator"),
)

POLICIES = (
    (
        "confidentiality",
        "Confidentiality — development draft",
        (
            "Draft for CHIETA review. Use only data approved for this development workspace. "
            "Do not upload confidential or personal information. This prototype wording is not "
            "an approved CHIETA policy."
        ),
    ),
    (
        "intellectual_property",
        "Intellectual property — development draft",
        (
            "Draft for CHIETA review. Work in this prototype must follow the terms supplied by "
            "the authorised project owner. This text does not establish or replace CHIETA "
            "intellectual-property terms."
        ),
    ),
    (
        "popia",
        "Personal information handling — development draft",
        (
            "Draft for CHIETA review. Do not enter personal information into this prototype. "
            "Use only approved, de-identified development data. This is not a legal notice or "
            "a POPIA compliance statement."
        ),
    ),
)

PERIODS = (
    ("Q1", "Quarter 1", 4, 1, 6, 30),
    ("Q2", "Quarter 2", 7, 1, 9, 30),
    ("Q3", "Quarter 3", 10, 1, 12, 31),
    ("Q4", "Quarter 4", 1, 1, 3, 31),
    ("SIX_MONTHLY", "Six-monthly", 4, 1, 9, 30),
    ("NINE_MONTHLY", "Nine-monthly", 4, 1, 12, 31),
    ("ANNUAL", "Annual", 4, 1, 3, 31),
)


def _read_password(email: str) -> str:
    while True:
        password = getpass(f"Set a unique development password for {email}: ")
        errors = password_policy_errors(password)
        if errors:
            print(" ".join(errors))
            continue
        if password != getpass("Confirm password: "):
            print("The passwords did not match. Try again.")
            continue
        return password


def _seed_roles(db) -> dict[str, Role]:
    role_rows = {
        role.code: role
        for role in db.scalars(select(Role).where(Role.code.in_([item.code for item in ROLES])))
    }
    for definition in ROLES:
        if definition.code not in role_rows:
            role = Role(
                code=definition.code, name=definition.name, description=definition.description
            )
            db.add(role)
            role_rows[definition.code] = role

    permission_rows = {
        permission.code: permission
        for permission in db.scalars(
            select(Permission).where(Permission.code.in_(list(PERMISSIONS)))
        )
    }
    for code, description in PERMISSIONS.items():
        if code not in permission_rows:
            permission = Permission(code=code, description=description)
            db.add(permission)
            permission_rows[code] = permission
        else:
            permission_rows[code].description = description

    db.flush()
    existing_pairs = set(
        db.execute(
            select(RolePermission.role_id, RolePermission.permission_id).where(
                RolePermission.role_id.in_([role.id for role in role_rows.values()]),
                RolePermission.permission_id.in_(
                    [permission.id for permission in permission_rows.values()]
                ),
            )
        ).all()
    )

    for role_code, permission_codes in ROLE_PERMISSIONS.items():
        role = role_rows[role_code]
        for code in permission_codes:
            permission = permission_rows[code]
            if (role.id, permission.id) not in existing_pairs:
                db.add(RolePermission(role_id=role.id, permission_id=permission.id))
    return role_rows


def _seed_years(db) -> None:
    labels = [f"FY {year}/{str(year + 1)[-2:]}" for year in (2025, 2026)]
    years = {
        year.label: year
        for year in db.scalars(select(FinancialYear).where(FinancialYear.label.in_(labels)))
    }
    for start_year in (2025, 2026):
        label = f"FY {start_year}/{str(start_year + 1)[-2:]}"
        if label not in years:
            years[label] = FinancialYear(
                label=label,
                starts_at=date(start_year, 4, 1),
                ends_at=date(start_year + 1, 3, 31),
                enabled=True,
                position=start_year,
            )
            db.add(years[label])
    db.flush()
    periods = {
        (period.financial_year_id, period.code): period
        for period in db.scalars(
            select(ReportingPeriod).where(
                ReportingPeriod.financial_year_id.in_([year.id for year in years.values()]),
                ReportingPeriod.code.in_([item[0] for item in PERIODS]),
            )
        )
    }
    for start_year in (2025, 2026):
        year = years[f"FY {start_year}/{str(start_year + 1)[-2:]}"]
        for position, (code, title, start_month, start_day, end_month, end_day) in enumerate(
            PERIODS
        ):
            if (year.id, code) not in periods:
                db.add(
                    ReportingPeriod(
                        financial_year_id=year.id,
                        code=code,
                        label=title,
                        starts_at=date(
                            start_year + (1 if start_month < 4 else 0), start_month, start_day
                        ),
                        ends_at=date(start_year + (1 if end_month <= 3 else 0), end_month, end_day),
                        position=position,
                    )
                )


def _seed_policies(db) -> None:
    documents = {
        document.code: document
        for document in db.scalars(
            select(PolicyDocument).where(
                PolicyDocument.code.in_([item[0] for item in POLICIES]),
                PolicyDocument.version == "draft-1",
            )
        )
    }
    for code, title, body in POLICIES:
        document = documents.get(code)
        if code not in documents:
            document = PolicyDocument(
                code=code,
                version="draft-1",
                title=title,
                body=body,
                status="draft",
                is_current=True,
            )
            db.add(document)
        else:
            document.title = title
            document.body = body
            document.status = "draft"
            document.is_current = True


def _seed_catalogue_reference(db) -> None:
    categories = (
        (
            "performance",
            "Sector performance",
            "Performance indicators and APP reporting datasets.",
        ),
        (
            "discretionary_grants",
            "Discretionary grants",
            "Discretionary grant datasets.",
        ),
        (
            "mandatory_grants",
            "Mandatory grants",
            "Mandatory grant datasets.",
        ),
        ("learning_programmes", "Learning programmes", "Learning programme datasets."),
        ("strategic_projects", "Strategic projects", "Strategic project datasets."),
        ("learners", "Learners", "Learner-related datasets."),
        ("facilities", "Facilities", "Facilities and provider site datasets."),
        (
            "labour_market_intelligence",
            "Labour market intelligence",
            "Labour market and sector intelligence datasets.",
        ),
        ("quality_assurance", "Quality assurance", "Quality assurance datasets."),
        ("reference_data", "Reference data", "Controlled reference datasets."),
    )
    legacy_codes = ("skills", "finance", "governance", "other")
    existing_categories = {
        category.code: category
        for category in db.scalars(
            select(DatasetCategory).where(
                DatasetCategory.code.in_(
                    [category[0] for category in categories] + list(legacy_codes)
                )
            )
        )
    }
    for position, (code, name, description) in enumerate(categories, start=1):
        if code in existing_categories:
            existing_categories[code].name = name
            existing_categories[code].description = description
            existing_categories[code].active = True
            existing_categories[code].position = position
        else:
            db.add(
                DatasetCategory(
                    code=code, name=name, description=description, active=True, position=position
                )
            )
    for code in legacy_codes:
        if code in existing_categories:
            existing_categories[code].active = False
    purpose = db.scalar(select(DataPurpose).where(DataPurpose.code == "synthetic_development_qa"))
    if purpose is None:
        db.add(
            DataPurpose(
                code="synthetic_development_qa",
                name="Synthetic development validation",
                description=(
                    "Use only generated, non-personal synthetic examples for development testing. "
                    "This purpose is not an approval to upload CHIETA operational data."
                ),
                approved=True,
                active=True,
            )
        )
    template = db.scalar(select(MappingTemplate).where(MappingTemplate.code == "app_development"))
    created_template = template is None
    if template is None:
        template = MappingTemplate(
            code="app_development",
            category="performance",
            name="APP development mapping (not CHIETA approved)",
            version=1,
            active=True,
        )
        db.add(template)
        db.flush()
    existing_fields = {
        field.canonical_field: field
        for field in db.scalars(
            select(MappingTemplateField).where(MappingTemplateField.template_id == template.id)
        )
    }
    changed = False
    for field in APP_MAPPING_FIELDS:
        existing = existing_fields.get(str(field["canonical_field"]))
        if existing is None:
            db.add(
                MappingTemplateField(
                    template_id=template.id,
                    canonical_field=field["canonical_field"],
                    aliases=field["aliases"],
                    expected_type=field["expected_type"],
                    required=field["required"],
                    position=field["position"],
                )
            )
            changed = True
            continue
        values = {
            "aliases": field["aliases"],
            "expected_type": field["expected_type"],
            "required": field["required"],
            "position": field["position"],
        }
        for name, value in values.items():
            if getattr(existing, name) != value:
                setattr(existing, name, value)
                changed = True
    legacy_actual = existing_fields.get("actual_value")
    if legacy_actual and legacy_actual.required:
        legacy_actual.required = False
        legacy_actual.position = 14
        changed = True
    if changed and not created_template:
        template.version += 1
    generic = db.scalar(
        select(MappingTemplate).where(MappingTemplate.code == "generic_development")
    )
    if generic is None:
        generic = MappingTemplate(
            code="generic_development",
            category="generic",
            name="Generic development mapping (configurable)",
            version=1,
            active=True,
        )
        db.add(generic)
        db.flush()
    generic_fields = {
        field.canonical_field: field
        for field in db.scalars(
            select(MappingTemplateField).where(MappingTemplateField.template_id == generic.id)
        )
    }
    for field in GENERIC_MAPPING_FIELDS:
        if field["canonical_field"] not in generic_fields:
            db.add(
                MappingTemplateField(
                    template_id=generic.id,
                    canonical_field=field["canonical_field"],
                    aliases=field["aliases"],
                    expected_type=field["expected_type"],
                    required=field["required"],
                    position=field["position"],
                )
            )


def _provision_accounts(db, roles: dict[str, Role]) -> None:
    categories = ("validation", "authorisation", "review", "sharing", "security", "system")
    for email, display_name, role_code in ACCOUNTS:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                email=email,
                display_name=display_name,
                status="active",
                auth_source="local",
                password_hash=hash_password(_read_password(email)),
                password_history=[],
                must_change_password=True,
            )
            db.add(user)
            db.flush()
        existing = db.scalar(
            select(UserRole).where(
                UserRole.user_id == user.id,
                UserRole.role_id == roles[role_code].id,
            )
        )
        if not existing:
            db.add(UserRole(user_id=user.id, role_id=roles[role_code].id))
        if not db.get(UserPreference, user.id):
            db.add(UserPreference(user_id=user.id))
        for category in categories:
            existing_preference = db.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == user.id,
                    NotificationPreference.category == category,
                )
            )
            if not existing_preference:
                db.add(
                    NotificationPreference(
                        user_id=user.id,
                        category=category,
                        in_app_enabled=True,
                        email_enabled=False,
                        digest_frequency="immediately",
                    )
                )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reference-only",
        action="store_true",
        help="Seed roles, permissions, draft policies and reporting periods without user accounts.",
    )
    args = parser.parse_args()
    settings = get_settings()
    if settings.environment != "development" or not settings.seed_enabled:
        raise SystemExit(
            "Set CHIETA_ENVIRONMENT=development and CHIETA_SEED_ENABLED=true before seeding."
        )
    try:
        factory = get_session_factory()
    except DatabaseNotConfigured as exc:
        raise SystemExit("Set DATABASE_URL and run alembic upgrade head before seeding.") from exc
    with factory() as db:
        try:
            roles = _seed_roles(db)
            _seed_years(db)
            _seed_policies(db)
            _seed_catalogue_reference(db)
            if not args.reference_only:
                _provision_accounts(db, roles)
            db.commit()
        except Exception:
            db.rollback()
            raise
    print("Development reference data seeded. Draft policies still require CHIETA approval.")
    if not args.reference_only:
        print(
            "Synthetic accounts are ready. Each new account must choose a new password "
            "and complete onboarding."
        )


if __name__ == "__main__":
    main()
