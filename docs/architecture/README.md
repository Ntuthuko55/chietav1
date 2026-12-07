# Architecture

CHIETA Data Lab uses a modular monolith. The React client calls one FastAPI application over HTTP. FastAPI owns the public API contract and mediates database, storage, identity and catalogue access; future analytical integrations will use the same boundary.

```mermaid
flowchart LR
  Browser["React routes and components"] --> State["TanStack Query and typed API client"]
  State -->|JSON over /api/v1| API["FastAPI routes and response schemas"]
  API --> Core["Configuration, request tracing and error handling"]
  API --> Services["Identity, shell, catalogue and ingestion services"]
  Services --> Data["PostgreSQL via SQLAlchemy and Alembic"]
  Services --> Storage["Private local or S3-compatible file storage"]
  Services --> Scanner["Configured malware scanner"]
  Services -. future .-> Analytics["Governed analytical outputs"]
```

## Presentation and application

| Path                                                  | Responsibility                                                                                             |
| ----------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `frontend/src/app`                                    | Providers, routing and reserved application shell slots                                                    |
| `frontend/src/design`                                 | Brand and semantic tokens, typography and chart defaults                                                   |
| `frontend/src/components` and `frontend/src/patterns` | Reusable interface primitives and compositions                                                             |
| `frontend/src/api`                                    | Typed transport, generated API contracts and query hooks                                                   |
| `frontend/src/pages`                                  | Identity, profile/settings, notifications and system routes                                                |
| `frontend/src/modules`                                | Catalogue and controlled ingestion; Phase 4 APP validation/reconciliation; Phase 5 E-01 overview, E-07 scorecard and E-20 classification configuration; remaining preparation, workbench, dashboards, lab and administration features |

The protected shell filters navigation and workspace actions from server-provided permissions. It provides global search, saved reporting context, in-app notifications, user settings, responsive mobile navigation and access to the Phase 3 catalogue. Remaining analytical modules are permission-labelled placeholders.

TanStack Query owns server state. As features add period- or version-specific data, include the resource, filter parameters, financial year, period and version in the query key. Keep shareable, non-sensitive view state in URL parameters. Apply theme preferences to the document so components and portalled overlays inherit the same tokens. The local theme preference stores a theme name only.

## API and services

| Path                                                                                        | Responsibility                                                         |
| ------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| `backend/app/api/v1`                                                                        | HTTP entry points and versioned routing                                |
| `backend/app/core` and `backend/app/middleware`                                             | Typed settings, structured logs, problem responses and correlation IDs |
| `backend/app/schemas`                                                                       | Public request and response shapes                                     |
| `backend/app/services` and `backend/app/modules`                                            | Identity, shell, catalogue and controlled-ingestion orchestration       |
| `backend/app/repositories`, `backend/app/db`, `backend/app/models` and `backend/migrations` | PostgreSQL data access, identity/catalogue models and Alembic schema evolution |

Phase 2 implements database-backed accounts and role assignments, server-side permission checks, audit events, cookie sessions with CSRF protection, TOTP MFA with single-use recovery codes, approved-policy acknowledgement records, preferences, notifications and reporting period context. Development password sign-in and synthetic seeds are for local use only. Production requires CHIETA's OIDC provider, approved policy text, a persistent session signing secret, an MFA encryption key and disabled API docs. User-facing application data is served through the API; CHIETA operational systems remain the systems of record.

Phase 3 provides the governed catalogue and controlled-ingestion workflows: private chunked uploads, scanner-gated profiling, human-confirmed mappings, authorisation evidence and owner decisions. Phase 4 adds APP processing over currently authorised, malware-scanned catalogue versions. It retains source checksums and cell evidence, and rejects mixed synthetic/non-synthetic sources. Phase 5 aggregates those persisted records for E-01 and E-07, and stores immutable four-robot rule versions and append-only classification history. Phase 6 provides E-02 to E-06 shared programme and Programme 3 category views. Phase 7 adds E-08 to E-15 comparative monitoring over the same persisted records and Phase 5 classifications. Phase 8 adds versioned forecasts, source re-authorisation, scenario and insight records over the same APP data and configured calendar. See the [Phase 3 requirements](../requirements/phase-3.md), [Phase 4 status](../requirements/phase-4.md), [Phase 5 architecture](../phase-5/phase-5-architecture.md), [Phase 6 architecture](../phase-6/phase-6-architecture.md), [Phase 7 architecture](../phase-7/phase-7-architecture.md), and [Phase 8 overview](../phase-8/phase-8-overview.md).

Identity and catalogue modules do not create SQLite or in-memory persistence fallbacks. Public health and configuration status work without PostgreSQL; account, role, audit, notification, workspace, catalogue and persisted APP operations require the configured database. Phase 3 uses private local storage by default, with optional S3-compatible storage and scanner-gated file profiling. APP processing is currently synchronous. General background-job processing and governed analytical outputs remain future work; the catalogue cleanup command can be scheduled externally.

The specification places permission checks and masking before analytical data reaches the browser. Its production verification also calls for a strict Content Security Policy, integrity checks for static assets and agreed performance budgets. These checks apply when the deployment and analytical integrations are available.
