# Predictive analytics API

All routes are under `/api/v1/predictive-analytics` and require an onboarded authenticated session plus a Phase 8 permission. Writes require the existing CSRF dependency. Query values use configured financial-year labels, reporting-period codes and explicit `data_origin` values.

| Method and route | Permission | Purpose |
| --- | --- | --- |
| `GET /options` | `predictive:read` | Visible calendar years, origins, programmes and indicators. |
| `GET /dashboard` | `predictive:read` | Most recent visible run and summary. |
| `POST /forecasts/run` | `predictive:run` | Persist a versioned forecast run. Query: `financial_year`, `through_period`, `data_origin`. |
| `POST /indicators/{indicator_id}/forecast/run` | `predictive:run` | Generate a run and return one indicator result. |
| `GET /indicators/{indicator_id}/forecast` | `predictive:read` | Read visible saved result. |
| `POST /programmes/{programme_id}/forecast/run` | `predictive:run` | Generate a run filtered to one programme. |
| `GET /programmes/{programme_id}/forecast` | `predictive:read` | Read additive matching-unit aggregation or an unavailable reason. |
| `GET /annual-achievement` | `predictive:read` | Paginated target predictions. |
| `GET /risks`, `POST /risks/detect` | read / run | Read alerts and create performance/data-quality alerts from a saved run. |
| `GET /scenarios`, `POST /scenarios`, `GET /scenarios/{id}`, `POST /scenarios/{id}/run`, `DELETE /scenarios/{id}` | `predictive:scenario` | Manage caller-owned scenarios. |
| `GET /insights`, `POST /insights/generate` | read / insights | Read or persist deterministic traceable insights. |
| `POST /reports/generate` | `predictive:export` | Return PDF or XLSX export (`format=pdf|xlsx`). |

Errors follow the existing FastAPI problem detail shape. All export/view/generate actions use the existing audit-event service. Source rows are re-authorised when persisted predictive results are read.
