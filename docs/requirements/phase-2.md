# Phase 2 requirements

Phase 2 implements identity, application shell and navigation foundations from the supplied CHIETA Data Lab prompt and UI/UX Design Specification v1.0. It stops before analytical catalogue, workbench, dashboard, APP calculation, or production integrations.

| Requirement | Implementation | Status / boundary |
| --- | --- | --- |
| A-01 sign-in and recovery | Local development sign-in and no-email password reset, password lockout, rate limiting, generic errors, OIDC authorization/callback, validated redirect to the configured OIDC recovery URL | Local password reset is limited to development/test with local auth enabled; OIDC provider and mail delivery are not configured |
| A-02 multi-factor auth | Six-digit TOTP, QR setup, paste support, role-required MFA, recovery codes, attempt lockout, remembered-device token for eligible roles | Requires persistent `CHIETA_MFA_ENCRYPTION_KEY`; local development sign-in can defer setup until the next sign-in, while staging and production keep role-required MFA enforced |
| A-03 onboarding | Password change and versioned confidentiality, IP and personal-information acknowledgement records | Seeded copy is clearly marked a development draft; requires CHIETA legal approval |
| A-04 application shell | Permission-filtered desktop/mobile navigation, search, reporting context, notifications, user menu and role switch | Future analytical destinations remain explicitly planned and disabled |
| A-05 workspace | Role-specific personal workspace summary and task empty states | No programme-performance or operational data is fabricated |
| A-06 user settings | Profile, password, theme, text scale, locale, accessibility and notification settings; session and trusted-device controls | Email and push delivery are not claimed |
| Server access control | Central role/permission registry, actor/session dependencies, CSRF/origin enforcement, permission-filtered APIs and audit records | CHIETA must validate role-to-permission assignments before production use |
| Database foundation | PostgreSQL-only SQLAlchemy sessions, 20 identity/application tables, Alembic migration chain and local PostgreSQL Compose option | Database-backed journey passed against isolated local PostgreSQL; current Supabase connection and application database dependency are reachable |
| Testing and operational docs | Backend unit tests, frontend interaction tests, OpenAPI snapshot/types, local setup and acceptance walkthrough | Local checks pass; production OIDC, legal approval and deployment CSP/integrity/performance checks remain outstanding |

## Verified local development state (2 December 2026)

- Read-only Supabase checks passed on 2 December: `SELECT 1` succeeded, the Alembic head is `c0843803cce8`, and the previously checked seed contained 10 synthetic accounts. The navigation endpoint that had returned 503 now reaches its authentication guard and returns the expected 401 for an invalid diagnostic session.
- All 10 synthetic accounts require a password change at first sign-in. `CHIETA_SEED_ENABLED` is `false`.
- The synthetic accounts currently share a temporary development password. Replace it per account during the required onboarding password change; do not reuse it outside this local environment.
- Backend checks passed (24 unit tests; the database integration test is skipped unless an isolated review database is configured). The complete database-backed Phase 3 journey passed separately against isolated local PostgreSQL.
- Frontend checks passed (29 unit tests and 14 serial browser/accessibility tests). Production and Storybook builds, lint, TypeScript, OpenAPI type generation, and both licence gates passed. npm audit found no known vulnerabilities; pip-audit found none among 81 exact installed application and development package versions.

## Production readiness prerequisites

The 3 December 2026 recheck confirmed Supabase connectivity, the expected migration head, and rejection of invalid sessions by navigation and catalogue endpoints. The current backend suite has 28 passing unit tests plus a separately passing isolated integration journey; the frontend has 36 passing unit tests and 15 browser/accessibility checks. See the [Phase 3 verification record](phase-3.md#local-verification-3-december-2026) for the current scope, repairs and limitations.

1. Obtain CHIETA's approved OIDC issuer, client and callback configuration, and approved onboarding policy text.
2. Configure separate strong persistent production database, session and MFA secrets. Keep local environment files and credentials out of version control; do not carry synthetic accounts into production.
3. Disable local authentication and API docs in production, validate the role-permission matrix with CHIETA, and run the deployment CSP, static asset integrity and performance checks.

Phase 2 implementation is complete for the local development scope. Its database-backed behavior was verified against isolated PostgreSQL and the current Supabase connection is reachable. Production integrations and approvals remain prerequisites for deployment.
