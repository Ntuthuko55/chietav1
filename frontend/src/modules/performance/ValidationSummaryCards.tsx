export interface ValidationSummary {
  indicator_count: number;
  programme_count: number;
  finding_count: number;
  readiness: string;
  rules_passed?: number;
  rules_total?: number;
}

export function ValidationSummaryCards({
  summary,
  findings = [],
}: {
  summary: ValidationSummary;
  findings?: Array<{
    severity: string;
    status: string;
    rule_id: string;
    discrepancy_id: string;
    evidence: Array<{ filename?: string; worksheet_name?: string; cell_address?: string }>;
  }>;
}) {
  const errorCells = new Set(
    findings
      .filter(
        (finding) =>
          finding.rule_id === 'R-01' || ['D-01', 'D-02', 'D-03'].includes(finding.discrepancy_id),
      )
      .flatMap((finding) =>
        finding.evidence.map(
          (evidence) =>
            `${evidence.filename ?? ''}:${evidence.worksheet_name ?? ''}:${evidence.cell_address ?? ''}`,
        ),
      ),
  );
  const unresolvedCritical = findings.filter(
    (finding) =>
      finding.severity === 'CRITICAL' &&
      !['RESOLVED', 'EXCEPTION_ACCEPTED'].includes(finding.status.toUpperCase()),
  ).length;
  const warnings = findings.filter((finding) => finding.severity === 'WARNING').length;
  return (
    <div className="app-kpi-grid" aria-label="Validation summary">
      <article>
        <span>Excel error cells</span>
        <strong>{errorCells.size}</strong>
      </article>
      <article>
        <span>Critical findings</span>
        <strong>{unresolvedCritical}</strong>
      </article>
      <article>
        <span>Warnings</span>
        <strong>{warnings}</strong>
      </article>
      <article>
        <span>Rules passed</span>
        <strong>
          {summary.rules_passed ?? 0} / {summary.rules_total ?? 0}
        </strong>
      </article>
      <article data-state={summary.readiness.toLowerCase()}>
        <span>Reporting readiness</span>
        <strong>{summary.readiness.replaceAll('_', ' ')}</strong>
      </article>
    </div>
  );
}
