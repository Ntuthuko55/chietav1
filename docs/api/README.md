# API contract

The FastAPI service is named **CHIETA Data Lab API** and starts locally on port 8000. The application version is `0.2.0` and the versioned API uses `/api/v1`.

| Method and path      | Purpose                                                     |
| -------------------- | ----------------------------------------------------------- |
| `GET /`              | API entry point and service metadata                        |
| `GET /api/v1/health` | API process liveness, service name, version and environment |
| `GET /api/v1/status` | Public application metadata and configured identity/database capabilities |
| `/api/v1/auth/*` | Login, OIDC, session, MFA, local-development MFA setup deferral, recovery and sign-out |
| `/api/v1/me/*` | Own profile, role context, preferences, onboarding and saved navigation |
| `/api/v1/notifications` | In-app notifications and per-category preferences        |
| `/api/v1/navigation`, `/api/v1/search` | Permission-filtered application navigation and search |
| `/api/v1/workspace/*`, `/api/v1/reporting/*` | Personal workspace and reporting context          |
| `/api/v1/catalogue/*` | Governed catalogue, upload sessions, mapping, evidence and owner authorisation |
| `/api/v1/performance/*` | Permission-checked APP validation, source evidence, findings, reconciliation decisions, readiness and report exports |
| `/api/v1/administration/audit` | Permission-checked audit evidence                        |
| `GET /docs`          | Swagger UI                                                  |
| `GET /redoc`         | ReDoc                                                       |
| `GET /openapi.json`  | OpenAPI schema                                              |

Health is scoped to the running API process. The public status route separately reports configuration without exposing connection strings. Identity and application routes use PostgreSQL and return unavailable when no database is configured. They do not fall back to process memory or SQLite. Development password auth is disabled outside development/test. OIDC is only available after CHIETA provides issuer, client, callback and MFA claim configuration.

## Generate TypeScript types

FastAPI response schemas drive the OpenAPI contract. The export script writes `docs/api/openapi.json`. The generation command reads that snapshot and writes `frontend/src/api/generated/schema.ts` using `openapi-typescript`. Run both commands after changing a route or schema.

From the repository root in Windows PowerShell:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\export_openapi.py --output ..\docs\api\openapi.json
cd ..\frontend
npm.cmd run api:generate
```

From the repository root in Bash:

```bash
cd backend
.venv/bin/python scripts/export_openapi.py --output ../docs/api/openapi.json
cd ../frontend
npm run api:generate
```

Commit the schema snapshot and generated types together. CI regenerates both files and checks for drift. Use the central frontend API client and TanStack Query hook for calls and health state.

## Responses and errors

Success responses use JSON. Failures use `application/problem+json` and the relevant HTTP status. A validation response has this shape.

```json
{
  "type": "about:blank",
  "title": "Request validation failed",
  "status": 422,
  "detail": "The supplied request is invalid.",
  "code": "VALIDATION_ERROR",
  "traceId": "cf3f4d23-d72b-4df4-bcbc-bac263d0d20f"
}
```

Use the trace ID when reporting an API error. The structured server log records request metadata and the correlation identifier to support troubleshooting.

## Catalogue and controlled ingestion

The catalogue router provides paginated catalogue filters, dataset detail/schema/profile, lineage, versions and collections. `GET /api/v1/datasets` is available as the specified catalogue-list alias; the browser uses `/api/v1/catalogue/datasets`. Uploads use `POST /api/v1/catalogue/uploads`, `PUT /api/v1/catalogue/uploads/{id}/chunks/{index}` and `POST /api/v1/catalogue/uploads/{id}/complete`; sessions can be resumed or cancelled. Worksheet selection, profiling, draft persistence, evidence upload, submission, owner decisions, mapping template creation/versioning and authenticated evidence download are separate endpoints. Files must pass the configured malware scanner before profiling; scanner unavailability is fail-closed. See [Phase 3 requirements](../requirements/phase-3.md) for the implementation boundary and acceptance status.

Regenerate `openapi.json` and the generated TypeScript schema together after changing any catalogue route or request/response schema.

APP endpoint details and the current implementation boundary are in [APP performance API](app-performance-api.md). The generic OpenAPI snapshot is regenerated with the same export and TypeScript generation commands above.

## Conventions for future endpoints

| Topic                | Convention                                                                                                       |
| -------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Dates and timestamps | ISO 8601. Use UTC timestamps for generated metadata.                                                             |
| Monetary values      | Decimal strings to preserve precision across the JSON boundary.                                                  |
| Pagination           | `?page=&size=` with `{items,total,page}` for standard lists. Use cursor pagination for future audit-log streams. |
| Concurrency          | Use `ETag` on editable resources and `If-Match` on writes when editing endpoints arrive.                         |
| Reproducibility      | Figure responses will include `datasetId`, `version` and `generatedAt` metadata.                                 |
