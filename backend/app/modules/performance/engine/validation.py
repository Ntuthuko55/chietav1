"""Declarative APP-QPR checks; each finding is derived from extracted source data."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from app.modules.performance.engine.calculations import calculate

BASELINE_RULES = [
    {
        "id": f"R-{i:02}",
        "enabled": True,
        "severity": "WARNING" if i in {3, 7, 8} else "CRITICAL",
        "dimension": "validity"
        if i in {1, 2, 8}
        else "consistency"
        if i in {3, 4}
        else "uniqueness"
        if i == 5
        else "completeness"
        if i == 6
        else "timeliness",
        "scope": "ROW"
        if i in {1, 2, 4, 5, 8}
        else "CROSS_SHEET"
        if i == 3
        else "METADATA"
        if i == 7
        else "CROSS_DATASET",
        "publication_blocking": i in {1, 2, 4, 5, 6, 8},
        "tolerance": "0",
        "version": 1,
    }
    for i in range(1, 9)
]


def _number(value: object) -> Decimal | None:
    try:
        result = Decimal(str(value).replace(",", "").strip())
        return result if result.is_finite() else None
    except (InvalidOperation, ValueError, TypeError):
        return None


def _normalise_status(value: str) -> str:
    return " ".join(value.casefold().replace("_", " ").split())


def evaluate(
    workbook: dict[str, Any],
    narrative: dict[str, Any] | None = None,
    rules: list[dict[str, Any]] | None = None,
    reference_indicators: set[str] | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    records = workbook.get("records", [])
    summaries = workbook.get("summaries", [])
    claims = (narrative or {}).get("claims", [])
    configured = {rule["id"]: {**rule} for rule in (rules or BASELINE_RULES)}
    findings: list[dict[str, Any]] = []
    rule_results: list[dict[str, Any]] = []

    def differs(rule_id: str, left: Decimal, right: Decimal) -> bool:
        configured_tolerance = _number(configured.get(rule_id, {}).get("tolerance", "0"))
        return abs(left - right) > (configured_tolerance or Decimal(0))

    def issue(
        rule_id: str,
        category: str,
        description: str,
        record: dict[str, Any] | None = None,
        evidence: list[dict[str, Any]] | None = None,
        severity: str | None = None,
    ) -> None:
        rule = configured.get(rule_id, {})
        if not rule.get("enabled", True):
            return
        findings.append(
            {
                "rule_id": rule_id,
                "discrepancy_id": category,
                "severity": severity or rule.get("severity", "WARNING"),
                "dimension": rule.get("dimension", "consistency"),
                "description": description,
                "programme": (record or {}).get("programme"),
                "indicator_id": (record or {}).get("indicator_id"),
                "source": (record or {}).get("source"),
                "evidence": evidence or [],
                "recommended_action": "Review the cited source and record an "
                "authorised resolution.",
                "status": "OPEN",
                "publication_blocking": bool(rule.get("publication_blocking", False)),
                "data_origin": workbook.get("metadata", {}).get("data_origin", "UNCLASSIFIED"),
            }
        )

    def result(rule_id: str, *, applicable: bool = True) -> None:
        count = sum(finding["rule_id"] == rule_id for finding in findings)
        enabled = configured.get(rule_id, {}).get("enabled", True)
        rule_results.append(
            {
                "rule_id": rule_id,
                "status": "disabled"
                if not enabled
                else "not_applicable"
                if not applicable
                else "failed"
                if count
                else "passed",
                "finding_count": count,
            }
        )

    for record in records:
        errors = record.get("formula_errors", [])
        if errors:
            categories = {"#REF!": "D-01", "#DIV/0!": "D-02", "#VALUE!": "D-03"}
            grouped: dict[str, list[dict[str, Any]]] = {}
            for error in errors:
                value = str(error.get("value", "")).upper()
                category = next(
                    (name for token, name in categories.items() if token in value), "R-01"
                )
                grouped.setdefault(category, []).append(error)
            for category, evidence in grouped.items():
                issue(
                    "R-01",
                    category,
                    "The workbook contains an Excel error or a formula without a cached value.",
                    record,
                    evidence,
                    "CRITICAL",
                )
    result("R-01")
    for record in records:
        for field in (
            "annual_target",
            "q1_target",
            "q2_target",
            "q3_target",
            "q4_target",
            "q1_actual",
            "q2_actual",
            "q3_actual",
            "q4_actual",
            "cumulative_actual",
            "reported_cumulative_actual",
        ):
            value = record.get(field)
            if value not in (None, "") and _number(value) is None:
                issue(
                    "R-02",
                    "D-04",
                    f"{field.replace('_', ' ').title()} must be numeric.",
                    record,
                    [record.get("source", {}).get("cells", {}).get(field, {})],
                    "CRITICAL",
                )
    result("R-02")
    duplicate: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        key = str(record.get("indicator_id") or "").strip()
        if key:
            duplicate.setdefault(key, []).append(record)
    for key, group in duplicate.items():
        if len(group) > 1:
            issue(
                "R-05",
                "R-05",
                f"Indicator {key} appears {len(group)} times.",
                group[-1],
                [item.get("source", {}) for item in group],
                "CRITICAL",
            )
    result("R-05")
    if reference_indicators is not None:
        present = set(duplicate)
        for missing in sorted(reference_indicators - present):
            issue(
                "R-06",
                "R-06",
                f"Expected indicator {missing} is absent from the workbook.",
                None,
                [],
                "CRITICAL",
            )
    result("R-06", applicable=reference_indicators is not None)
    # R-04 is evaluated independently of the summary reconciliation rule.
    for record in records:
        method = str(record.get("calculation_method") or "sum").strip().lower()
        if method not in {"sum", "additive"}:
            continue
        q1 = _number(record.get("q1_actual"))
        q2 = _number(record.get("q2_actual"))
        reported = _number(record.get("reported_cumulative_actual"))
        if (
            q1 is not None
            and q2 is not None
            and reported is not None
            and differs("R-04", reported, q1 + q2)
        ):
            cells = record.get("source", {}).get("cells", {})
            issue(
                "R-04",
                "D-10",
                "Reported cumulative actual differs from the Q1 plus Q2 source values.",
                record,
                [
                    cells.get("q1_actual", {}),
                    cells.get("q2_actual", {}),
                    cells.get("reported_cumulative_actual", {}),
                ],
                "CRITICAL",
            )
    result("R-04")

    by_programme: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        by_programme.setdefault(str(record.get("programme") or "Unknown"), []).append(record)
    for summary in summaries:
        programme = str(summary.get("programme") or "")
        rows = by_programme.get(programme, [])
        expected_count = _number(summary.get("indicator_count"))
        if expected_count is not None and differs("R-03", expected_count, Decimal(len(rows))):
            issue(
                "R-03",
                "D-07",
                "Programme summary indicator count differs from its detail rows.",
                rows[0] if rows else None,
                [summary.get("source", {})],
                "CRITICAL",
            )
        baseline_reported = _number(summary.get("baseline_total"))
        baseline_total = sum(
            (_number(item.get("baseline_value")) or Decimal(0) for item in rows), Decimal(0)
        )
        if baseline_reported is not None and differs("R-03", baseline_reported, baseline_total):
            issue(
                "R-03",
                "D-05",
                "Programme baseline total differs from the sum of indicator baselines.",
                rows[0] if rows else None,
                [summary.get("source", {})],
            )
        cumulative_reported = _number(summary.get("cumulative_actual_total"))
        cumulative_total = sum(
            (_number(item.get("reported_cumulative_actual")) or Decimal(0) for item in rows),
            Decimal(0),
        )
        if cumulative_reported is not None and differs(
            "R-03", cumulative_reported, cumulative_total
        ):
            issue(
                "R-03",
                "D-06",
                "Programme cumulative actual differs from its indicator total.",
                rows[0] if rows else None,
                [summary.get("source", {})],
            )
    # Layout drift is surfaced as a distinct system finding; it cannot silently
    # convert unmapped rows into canonical data.
    for layout_issue in workbook.get("issues", []):
        issue(
            "APP-LAYOUT",
            "LAYOUT_DRIFT",
            "Workbook layout requires mapping review before it can be trusted.",
            None,
            [layout_issue],
            "CRITICAL",
        )
    unit_rows = [row for row in records if row.get("unit") and "%" in str(row.get("unit"))]
    for row in unit_rows:
        if str(row.get("calculation_method") or "").lower() not in {
            "percentage",
            "ratio",
            "average",
        }:
            issue(
                "R-08",
                "R-08",
                "Percentage units require a percentage, ratio or average methodology.",
                row,
            )
    result("R-08", applicable=bool(unit_rows))
    deadlines = (context or {}).get("deadlines", {})
    deadline_applicable = False
    for row in records:
        period = str((context or {}).get("reporting_period") or "")
        due = deadlines.get(period) if isinstance(deadlines, dict) else None
        submitted = (context or {}).get("submitted_at")
        if due and submitted:
            deadline_applicable = True
            if str(submitted) > str(due):
                issue(
                    "R-07",
                    "R-07",
                    f"Submission was recorded after the configured {period} deadline.",
                    row,
                )
                break
    result("R-07", applicable=deadline_applicable)
    narrative_by_id = {
        str(claim.get("indicator_id")): claim
        for claim in claims
        if claim.get("claim_type") == "indicator_status"
    }
    workbook_by_id = {str(row.get("indicator_id")): row for row in records}
    for key in set(narrative_by_id) & set(workbook_by_id):
        narrative_status = str(narrative_by_id[key].get("value") or "")
        workbook_status = str(workbook_by_id[key].get("reported_status") or "")
        if (
            workbook_status
            and narrative_status
            and _normalise_status(workbook_status) != _normalise_status(narrative_status)
        ):
            issue(
                "R-03",
                "D-08",
                f"Narrative and workbook statuses conflict for {key}.",
                workbook_by_id[key],
                [narrative_by_id[key].get("evidence", {}), workbook_by_id[key].get("source", {})],
            )
    for claim in claims:
        if (
            claim.get("claim_type") == "financial_year"
            and (context or {}).get("financial_year")
            and str(claim["value"]) != str(context["financial_year"])
        ):
            issue(
                "R-03",
                "D-11",
                "Narrative financial year differs from the selected reporting context.",
                None,
                [claim.get("evidence", {})],
            )
        if claim.get("claim_type") == "ahead_count":
            actual_ahead = sum(
                1
                for row in records
                if str(row.get("reported_status") or "").casefold()
                in {"ahead", "ahead of schedule"}
            )
            if int(claim["value"]) != actual_ahead:
                issue(
                    "R-03",
                    "D-09",
                    "Narrative ahead count differs from workbook indicator statuses.",
                    None,
                    [claim.get("evidence", {})],
                )
    definitions = [
        str(claim.get("value"))
        for claim in claims
        if claim.get("claim_type") == "status_definition"
    ]
    if len(set(definitions)) > 1:
        issue(
            "R-03",
            "D-12",
            "Narrative contains conflicting status definitions.",
            None,
            [
                claim.get("evidence", {})
                for claim in claims
                if claim.get("claim_type") == "status_definition"
            ],
        )
    result("R-03")

    # Attach calculated values to the extracted records while retaining reported
    # values and original evidence side by side.
    quarter = str(
        (context or {}).get("reporting_period")
        or workbook.get("metadata", {}).get("reporting_period")
        or "Q2"
    ).upper()
    actual_field = f"{quarter.lower()}_actual"
    target_field = f"{quarter.lower()}_target"
    for record in records:
        calculation_inputs = {
            "period_actual": record.get(actual_field),
            "period_target": record.get(target_field),
            "cumulative_actual": record.get(
                "reported_cumulative_actual", record.get("cumulative_actual")
            ),
            "annual_target": record.get("annual_target"),
            "baseline_value": record.get("baseline_value"),
            "invalid": bool(record.get("formula_errors")),
        }
        record["calculation"] = calculate(
            str(record.get("calculation_method") or "sum"), calculation_inputs
        )
    measures = []
    for summary in summaries:
        for field, reported in (
            ("baseline_total", summary.get("baseline_total")),
            ("cumulative_actual_total", summary.get("cumulative_actual_total")),
            ("indicator_count", summary.get("indicator_count")),
        ):
            rows = by_programme.get(str(summary.get("programme") or ""), [])
            derived = (
                sum((_number(row.get("baseline_value")) or Decimal(0) for row in rows), Decimal(0))
                if field == "baseline_total"
                else sum(
                    (_number(row.get("reported_cumulative_actual")) or Decimal(0) for row in rows),
                    Decimal(0),
                )
                if field == "cumulative_actual_total"
                else Decimal(len(rows))
            )
            value = _number(reported)
            measures.append(
                {
                    "measure": field,
                    "programme": summary.get("programme"),
                    "source_a": str(value) if value is not None else None,
                    "source_b": str(derived),
                    "source_c": None,
                    "difference": str(value - derived) if value is not None else None,
                    "unit": str(summary.get("unit")) if summary.get("unit") else None,
                    "status": "matched"
                    if value is not None and not differs("R-03", value, derived)
                    else "unreconciled",
                    "source_evidence": summary.get("source"),
                    "decision": None,
                    "data_origin": workbook.get("metadata", {}).get("data_origin", "UNCLASSIFIED"),
                }
            )
    for claim in claims:
        if claim.get("claim_type") == "ahead_count":
            reported = _number(claim.get("value"))
            calculated = Decimal(
                sum(
                    str(row.get("reported_status") or "").casefold()
                    in {"ahead", "ahead of schedule"}
                    for row in records
                )
            )
            measures.append(
                {
                    "measure": "narrative_ahead_count",
                    "programme": None,
                    "source_a": str(reported) if reported is not None else None,
                    "source_b": str(calculated),
                    "source_c": None,
                    "difference": str(reported - calculated) if reported is not None else None,
                    "unit": "indicators",
                    "status": "matched"
                    if reported is not None and not differs("R-03", reported, calculated)
                    else "unreconciled",
                    "source_evidence": {
                        "source_a_label": "Narrative claim",
                        "source_b_label": "Workbook indicator rows",
                        "narrative_evidence": claim.get("evidence"),
                        "calculation_methodology": "Count of workbook rows with an ahead status.",
                    },
                    "decision": None,
                    "data_origin": workbook.get("metadata", {}).get("data_origin", "UNCLASSIFIED"),
                }
            )
        if claim.get("claim_type") == "indicator_status":
            indicator_id = str(claim.get("indicator_id") or "")
            record = workbook_by_id.get(indicator_id)
            if not record:
                continue
            workbook_status = str(record.get("reported_status") or "")
            narrative_status = str(claim.get("value") or "")
            measures.append(
                {
                    "measure": "narrative_indicator_status",
                    "programme": record.get("programme"),
                    "source_a": None,
                    "source_b": None,
                    "source_c": narrative_status or None,
                    "difference": None,
                    "unit": None,
                    "status": "matched"
                    if workbook_status
                    and narrative_status
                    and _normalise_status(workbook_status) == _normalise_status(narrative_status)
                    else "unreconciled",
                    "source_evidence": {
                        "indicator_id": indicator_id,
                        "source_a_label": "Workbook status",
                        "source_a_value": workbook_status or None,
                        "source_b_label": "Narrative status",
                        "source_b_value": narrative_status or None,
                        "workbook_evidence": record.get("source"),
                        "narrative_evidence": claim.get("evidence"),
                        "calculation_methodology": "Case-insensitive normalized status comparison.",
                    },
                    "decision": None,
                    "data_origin": workbook.get("metadata", {}).get("data_origin", "UNCLASSIFIED"),
                }
            )
    severities = {
        name: sum(1 for finding in findings if finding["severity"] == name)
        for name in ("CRITICAL", "WARNING", "INFO")
    }
    return {
        "records": records,
        "findings": findings,
        "measures": measures,
        "rule_results": rule_results,
        "summary": {
            "indicator_count": len(records),
            "programme_count": len(by_programme),
            "finding_count": len(findings),
            "findings_by_severity": severities,
            "rules_passed": sum(result["status"] == "passed" for result in rule_results),
            "rules_total": sum(
                item["status"] not in {"not_applicable", "disabled"} for item in rule_results
            ),
            "rules_disabled": sum(item["status"] == "disabled" for item in rule_results),
            "rules_not_applicable": sum(
                item["status"] == "not_applicable" for item in rule_results
            ),
            "readiness": "BLOCKED"
            if any(f["publication_blocking"] and f["severity"] == "CRITICAL" for f in findings)
            else "REVIEW_REQUIRED"
            if findings
            else "READY",
            "data_origin": workbook.get("metadata", {}).get("data_origin", "UNCLASSIFIED"),
        },
    }
