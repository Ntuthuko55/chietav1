"""Reporting-readiness assessment shared by ingestion and persisted workflows."""

from __future__ import annotations

from typing import Any


def assess_readiness(
    findings: list[dict[str, Any]],
    dependencies: list[dict[str, Any]],
    measures: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    unresolved = [
        finding
        for finding in findings
        if str(finding.get("status", "OPEN")).casefold() not in {"resolved", "exception_accepted"}
    ]
    blockers = [
        finding
        for finding in unresolved
        if finding.get("publication_blocking") and finding.get("severity") == "CRITICAL"
    ]
    missing = [
        item.get("name", "Required source")
        for item in dependencies
        if item.get("required") and item.get("status") != "available"
    ]
    accepted = sum(
        str(finding.get("status", "")).casefold() == "exception_accepted" for finding in findings
    )
    unresolved_measures = [
        measure
        for measure in measures or []
        if str(measure.get("status", "")).casefold() != "matched"
        and measure.get("decision") not in {"accept_source_a", "accept_source_b", "keep_both"}
    ]
    if blockers:
        readiness = "BLOCKED"
    elif unresolved or missing or accepted or unresolved_measures:
        readiness = "REVIEW_REQUIRED"
    else:
        readiness = "READY"

    reasons: list[dict[str, Any]] = []
    if blockers:
        reasons.append({"code": "PUBLICATION_BLOCKING_FINDINGS", "count": len(blockers)})
    if unresolved:
        reasons.append({"code": "UNRESOLVED_FINDINGS", "count": len(unresolved)})
    reasons.extend({"code": "MISSING_DEPENDENCY", "dependency": name} for name in missing)
    if accepted:
        reasons.append({"code": "ACCEPTED_EXCEPTIONS", "count": accepted})
    if unresolved_measures:
        reasons.append({"code": "UNDECIDED_RECONCILIATION", "count": len(unresolved_measures)})
    return {"readiness": readiness, "readiness_reasons": reasons}
