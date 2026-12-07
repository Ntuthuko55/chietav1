# Troubleshooting guide

| Symptom | Likely cause | Action |
|---|---|---|
| Sign-in returns 401 | Invalid credentials/session, expired token, wrong backend or browser state | Confirm configured environment and account; sign out/in; inspect API health without sharing tokens |
| MFA/onboarding appears repeatedly | Required setup incomplete or session/profile state not persisted | Complete setup; check backend logs with secrets redacted; verify target DB migration |
| Upload remains quarantined / Scan Unavailable | ClamAV endpoint is not configured/reachable/healthy | Ask administrator to configure scanner and retry; scanning cannot be bypassed |
| Submit button disabled | Required declaration, PDF evidence, file scan or form fields incomplete | Review validation messages and scanner status; owner evidence must be genuine and authorized |
| Dashboard empty/unavailable | No permitted records for selected period, or source fields absent | Confirm period, access grants and source ingestion; do not treat empty as zero |
| API reports database error | DB unreachable, wrong URL, migration mismatch | Check health and Alembic revision in the intended environment; never test with shared DB URL |
| Job remains queued/stale | Worker stopped or database lease/heartbeat stale | Check worker process and health; use operations procedure; avoid manual DB edits |
| Integration says unavailable | No approved external adapter configured | Configure only after approved spec, network and credentials exist |
| Build/test failure | Dependency/runtime mismatch or code regression | Follow `docs/development/README.md`; capture failing command and redacted output |

Do not paste passwords, tokens, MFA keys, database URLs or sensitive source data into support requests.
