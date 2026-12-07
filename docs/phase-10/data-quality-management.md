# Data quality management

Catalogue quality status and ingestion findings are reused. Administrators and Data Stewards can create rules that evaluate persisted profiles: required values, missing-percentage caps, uniqueness, minimum distinct counts, numeric ranges and spreadsheet error counts. The worker records immutable run history and issue rows without changing source files. Numeric extrema detect range violations but do not reveal their exact affected row count.

Rules requiring raw values, approved reference datasets or period-aware semantics are not yet executable. Existing `allowed_values` definitions are reported as unsupported, and new unsupported rule definitions are rejected. Accuracy, consistency, timeliness and referential-integrity coverage still need their governed reference data and execution path.

APP validation remains available through the existing Phase 4 APIs and screens; it is not silently merged with catalogue findings. Administrators and Data Stewards can assign or resolve both Phase 10 quality issues and original catalogue ingestion findings with comments. Each workflow change is audited; source data and finding evidence remain unchanged. Findings are paginated and access-checked against the caller's dataset permissions.
