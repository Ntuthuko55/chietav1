# Phase 5 API reference

All routes are under `/api/v1/performance`, require an onboarded session, and enforce role permissions server-side.

| Method | Route | Permission / purpose |
|---|---|---|
| GET | `/overview/options` | `performance:read`; actual available filters |
| GET | `/overview` | E-01 shared aggregation |
| GET | `/overview/kpis` | E-01 KPI subset |
| GET | `/overview/programmes` | Programme summary |
| GET | `/overview/distribution` | Rule-based status counts |
| GET | `/overview/trends` | Comparable indicator history |
| GET | `/overview/attention` | Management attention records |
| GET | `/overview/export?format=xlsx\|pdf` | Overview export and audit event |
| GET | `/scorecard` | Filtered/paginated E-07 rows |
| GET | `/scorecard/indicators/{record_id}` | Indicator detail |
| GET | `/scorecard/indicators/{record_id}/history` | Classification history |
| GET | `/scorecard/indicators/{record_id}/evidence` | `app.evidence.read`; protected references |
| GET | `/scorecard/export?format=xlsx\|pdf` | Filtered scorecard export |
| GET/POST | `/status-rules` | Read versions; create immutable draft |
| GET | `/status-rules/{id}` | Rule-set detail |
| PUT | `/status-rules/{id}` | Create a new immutable version |
| GET | `/status-rules/{id}/versions` | Version history |
| POST | `/status-rules/{id}/test` | Isolated rule test |
| POST | `/status-rules/{id}/submit\|approve\|activate` | Role-gated workflow |
| GET | `/classifications[/{indicator_id}]` | Persisted results |
| POST | `/classifications/recalculate` | `app.validation.run`; append results |

Query filters include year, period, programme, origin, search, category, unit and classification. Overview and scorecard reject unselected mixed origins rather than combining synthetic and other records.
