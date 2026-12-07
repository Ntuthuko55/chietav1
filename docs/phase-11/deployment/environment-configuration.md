# Environment configuration

Use `backend/.env.example` as the application configuration reference; keep `.env` files and secret values out of source control, screenshots and logs. This table describes configuration classes, not production values.

| Configuration | Purpose | Production handling |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection | Secret manager; TLS and least-privilege database identity |
| `CHIETA_MFA_ENCRYPTION_KEY` | Protect MFA secrets | Generate strong persistent key; controlled rotation/recovery |
| Session/authentication and CSRF settings | Secure browser/API sessions | Set secure cookie, origin and HTTPS values for approved domains |
| OIDC issuer/client/callback | Organisational sign-in | Obtain approved identity-provider registration; client secret in secret store |
| `CHIETA_SEED_ENABLED` | Development seed control | Must be false outside isolated development bootstrap |
| Upload storage settings | Private catalogue file storage | Private bucket, scoped IAM, encryption, retention and lifecycle policy |
| Malware scanner host/port | ClamAV service | Private network path; require scanner health; fail closed on outage |
| S3-compatible credentials | Catalogue object storage | Secret store and least privilege; distinct from database backup credentials |
| Integration credentials | Approved source adapters | Add only after source approval; secret manager, rotation and audit |
| Worker interval/retry settings | Durable job processing | Set from capacity/operations policy and alert on stale heartbeat |
| Logging and telemetry | Application/operations evidence | JSON logs currently go to stdout; configure approved collector separately |

Before release, inspect the actual environment schema in `backend/app/core/config.py` and `.env.example`; this guide does not declare undocumented environment variables. Do not paste credentials into chat or commit them.
