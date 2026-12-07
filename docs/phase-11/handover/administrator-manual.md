# Administrator manual

Administrators manage users/permissions and configured governance functions through protected application routes. Access is permission-checked by the backend; do not grant broader access to make a screen visible. Validate role assignments with CHIETA before production.

For local development, see `docs/development/README.md`. Apply migrations only using the database guide and a disposable database during development. Configure persistent MFA keys, OIDC, storage, scanner and integrations through the approved secret/configuration system. Disable development seed behavior outside isolated development. Check the governance health/readiness panels, but interpret an unavailable provider as a real gap; the dashboard does not provision it.

No production administrator account, escalation contact, deployment process or backup service is defined in this repository. These must be assigned and documented by operations before handover.
