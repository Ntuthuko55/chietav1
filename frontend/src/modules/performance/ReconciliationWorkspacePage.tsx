import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { identityRequest } from '../../api/client/identity';
import {
  downloadReconciliationExport,
  performanceRequest,
  type PerformanceDataset,
  type PerformanceReconciliationItem,
  type PerformanceReconciliationPage,
  type PerformanceValidationRunSummary,
} from '../../api/client/performance';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { BarChart } from '../../components/charts/BarChart';
import { Button } from '../../components/buttons';
import { useTheme } from '../../design/theme';
import './performance.css';
import './reconciliation-workspace.css';

interface PermissionSet {
  permissions: string[];
}

const pageSize = 50;
const path = (value: string) => encodeURIComponent(value);
const comparisonTypes = [
  { value: 'summary_rows', label: 'Workbook summary vs indicator rows' },
  { value: 'indicator_narrative', label: 'Indicator rows vs narrative' },
  { value: 'summary_rows_narrative', label: 'Workbook, rows and narrative' },
  { value: 'current_previous', label: 'Current vs previous version' },
];

function valueFor(item: PerformanceReconciliationItem, source: 'a' | 'b'): string | number {
  const direct = source === 'a' ? item.source_a : item.source_b;
  if (direct !== null && direct !== undefined) return direct;
  const key = source === 'a' ? 'source_a_value' : 'source_b_value';
  const evidence = item.source_evidence?.[key];
  return typeof evidence === 'string' || typeof evidence === 'number' ? evidence : 'Not supplied';
}

function displayDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.valueOf())
    ? value
    : new Intl.DateTimeFormat('en-ZA', { dateStyle: 'medium', timeStyle: 'short' }).format(date);
}

export function ReconciliationWorkspacePage() {
  const queryClient = useQueryClient();
  const { session } = useIdentity();
  const { theme } = useTheme();
  const [datasetId, setDatasetId] = useState('');
  const [runId, setRunId] = useState('');
  const [financialYear, setFinancialYear] = useState('');
  const [reportingPeriod, setReportingPeriod] = useState('');
  const [comparisonType, setComparisonType] = useState('summary_rows');
  const [programme, setProgramme] = useState('');
  const [search, setSearch] = useState('');
  const [measureStatus, setMeasureStatus] = useState('all');
  const [offset, setOffset] = useState(0);
  const [decision, setDecision] = useState('accept_source_a');
  const [rationale, setRationale] = useState('');
  const [commentDrafts, setCommentDrafts] = useState<Record<string, string>>({});
  const [message, setMessage] = useState('');

  const permissions = useQuery({
    queryKey: ['permissions'],
    queryFn: () => identityRequest<PermissionSet>('/me/permissions'),
  });
  const allowed = permissions.data?.permissions ?? [];
  const mayRead = allowed.includes('reconciliation.read');
  const mayDecide = allowed.includes('reconciliation.decide');
  const mayComment = allowed.includes('reconciliation.prepare');
  const mayExport = allowed.includes('reconciliation.export');
  const datasets = useQuery({
    queryKey: ['performance-authorised-datasets'],
    queryFn: () => performanceRequest<PerformanceDataset[]>('/datasets'),
    enabled: mayRead,
  });
  const runs = useQuery({
    queryKey: ['performance-validation-runs', datasetId],
    queryFn: () =>
      performanceRequest<PerformanceValidationRunSummary[]>(
        `/datasets/${path(datasetId)}/validation-runs`,
      ),
    enabled: mayRead && Boolean(datasetId),
  });

  const availableYears = useMemo(
    () =>
      [
        ...new Set(
          (runs.data ?? [])
            .map((run) => run.summary.financial_year)
            .filter((year): year is string => Boolean(year)),
        ),
      ].sort(),
    [runs.data],
  );
  const availablePeriods = useMemo(
    () =>
      [
        ...new Set(
          (runs.data ?? [])
            .filter((run) => !financialYear || run.summary.financial_year === financialYear)
            .map((run) => run.summary.reporting_period)
            .filter((period): period is string => Boolean(period)),
        ),
      ].sort(),
    [financialYear, runs.data],
  );
  const filteredRuns = useMemo(
    () =>
      (runs.data ?? []).filter(
        (run) =>
          (!financialYear || run.summary.financial_year === financialYear) &&
          (!reportingPeriod || run.summary.reporting_period === reportingPeriod),
      ),
    [financialYear, reportingPeriod, runs.data],
  );
  useEffect(() => {
    if (filteredRuns.some((run) => run.id === runId)) return;
    setRunId(filteredRuns[0]?.id ?? '');
    setOffset(0);
  }, [filteredRuns, runId]);

  const measures = useQuery({
    queryKey: [
      'app-reconciliation-measures',
      datasetId,
      runId,
      comparisonType,
      programme,
      search,
      measureStatus,
      offset,
    ],
    queryFn: () => {
      const query = new URLSearchParams({
        validation_run_id: runId,
        comparison_type: comparisonType,
        measure_status: measureStatus,
        limit: String(pageSize),
        offset: String(offset),
      });
      if (programme) query.set('programme', programme);
      if (search.trim()) query.set('search', search.trim());
      return performanceRequest<PerformanceReconciliationPage>(
        `/datasets/${path(datasetId)}/reconciliation-measures?${query.toString()}`,
      );
    },
    enabled: mayRead && Boolean(datasetId) && Boolean(runId),
  });
  const saveDecision = useMutation({
    mutationFn: (measureId: string) =>
      performanceRequest(`/reconciliation-measures/${path(measureId)}/decision`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
        body: { decision, rationale },
      }),
    onSuccess: async () => {
      setMessage('Data Owner decision recorded and readiness recalculated.');
      setRationale('');
      await queryClient.invalidateQueries({ queryKey: ['app-reconciliation-measures', datasetId] });
      await queryClient.invalidateQueries({ queryKey: ['performance-validation-run', runId] });
    },
    onError: (error) =>
      setMessage(error instanceof Error ? error.message : 'The decision could not be saved.'),
  });
  const addComment = useMutation({
    mutationFn: ({ measureId, comment }: { measureId: string; comment: string }) =>
      performanceRequest(`/reconciliation-measures/${path(measureId)}/comments`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
        body: { comment },
      }),
    onSuccess: async (_result, variables) => {
      setCommentDrafts((current) => ({ ...current, [variables.measureId]: '' }));
      setMessage('Reconciliation comment saved.');
      await queryClient.invalidateQueries({ queryKey: ['app-reconciliation-measures', datasetId] });
    },
    onError: (error) =>
      setMessage(error instanceof Error ? error.message : 'The comment could not be saved.'),
  });
  const exportMeasures = useMutation({
    mutationFn: () =>
      downloadReconciliationExport(datasetId, {
        validation_run_id: runId,
        measure_status: measureStatus,
        comparison_type: comparisonType,
        programme,
        search,
      }),
    onSuccess: () => setMessage('Reconciliation CSV downloaded.'),
    onError: (error) =>
      setMessage(error instanceof Error ? error.message : 'The reconciliation export failed.'),
  });

  if (permissions.isPending) {
    return (
      <main className="app-validation-page">
        <p role="status">Loading reconciliation access…</p>
      </main>
    );
  }
  if (!mayRead) {
    return (
      <main className="app-validation-page">
        <section className="app-access-card">
          <h1>Reconciliation workspace is unavailable</h1>
          <p>Your role does not include access to APP reconciliation measures.</p>
        </section>
      </main>
    );
  }

  const page = measures.data;
  const items = page?.items ?? [];
  const availableProgrammes = page?.available_programmes ?? [];
  const hasPrevious = offset > 0;
  const hasNext = Boolean(page && offset + page.limit < page.total);

  return (
    <main className="app-validation-page app-reconciliation-workspace">
      <header className="app-page-heading">
        <div>
          <p className="app-eyebrow">C-06 · APP-QPR</p>
          <h1>Reconciliation workspace</h1>
          <p>
            Investigate reported and recalculated APP measures, inspect source evidence and record
            Data Owner decisions.
          </p>
        </div>
      </header>
      {message && (
        <p className="app-toast" role="status">
          {message}
        </p>
      )}
      {datasets.isError && <p role="alert">{datasets.error.message}</p>}
      {runs.isError && <p role="alert">{runs.error.message}</p>}
      {measures.isError && <p role="alert">{measures.error.message}</p>}

      <section className="app-source-panel" aria-labelledby="reconciliation-filters-title">
        <div className="app-section-heading">
          <div>
            <p className="app-eyebrow">Saved validation data</p>
            <h2 id="reconciliation-filters-title">Choose comparison sources</h2>
          </div>
        </div>
        <div className="app-reconciliation-filters">
          <label className="app-field">
            <span>Authorised APP dataset</span>
            <select
              value={datasetId}
              onChange={(event) => {
                setDatasetId(event.currentTarget.value);
                setRunId('');
                setFinancialYear('');
                setReportingPeriod('');
                setProgramme('');
                setOffset(0);
              }}
            >
              <option value="">Select a dataset</option>
              {datasets.data?.map((dataset: PerformanceDataset) => (
                <option key={dataset.id} value={dataset.id}>
                  {dataset.name} · {dataset.sensitivity}
                </option>
              ))}
            </select>
          </label>
          <label className="app-field">
            <span>Financial year</span>
            <select
              value={financialYear}
              disabled={!availableYears.length}
              onChange={(event) => {
                setFinancialYear(event.currentTarget.value);
                setReportingPeriod('');
                setOffset(0);
              }}
            >
              <option value="">All available years</option>
              {availableYears.map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
            </select>
          </label>
          <label className="app-field">
            <span>Reporting period</span>
            <select
              value={reportingPeriod}
              disabled={!availablePeriods.length}
              onChange={(event) => {
                setReportingPeriod(event.currentTarget.value);
                setOffset(0);
              }}
            >
              <option value="">All available periods</option>
              {availablePeriods.map((period) => (
                <option key={period} value={period}>
                  {period}
                </option>
              ))}
            </select>
          </label>
          <label className="app-field">
            <span>Dataset version / saved run</span>
            <select
              value={runId}
              disabled={!datasetId || runs.isPending || !filteredRuns.length}
              onChange={(event) => {
                setRunId(event.currentTarget.value);
                setOffset(0);
              }}
            >
              <option value="">Select a saved version</option>
              {filteredRuns.map((run) => (
                <option key={run.id} value={run.id}>
                  v{run.dataset_version_number ?? '?'} ·{' '}
                  {run.summary.financial_year ?? 'Year unavailable'}{' '}
                  {run.summary.reporting_period ?? ''} · {displayDate(run.created_at)}
                </option>
              ))}
            </select>
          </label>
          <label className="app-field">
            <span>Comparison type</span>
            <select
              value={comparisonType}
              onChange={(event) => {
                setComparisonType(event.currentTarget.value);
                setOffset(0);
              }}
            >
              {comparisonTypes.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <label className="app-field">
            <span>Programme</span>
            <select
              value={programme}
              onChange={(event) => {
                setProgramme(event.currentTarget.value);
                setOffset(0);
              }}
            >
              <option value="">All programmes</option>
              {availableProgrammes.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
          <label className="app-field">
            <span>Reconciliation status</span>
            <select
              value={measureStatus}
              onChange={(event) => {
                setMeasureStatus(event.currentTarget.value);
                setOffset(0);
              }}
            >
              <option value="all">All measures</option>
              <option value="unreconciled">Unreconciled</option>
              <option value="matched">Matched</option>
            </select>
          </label>
          <label className="app-field">
            <span>Search</span>
            <input
              type="search"
              value={search}
              placeholder="Measure or programme"
              onChange={(event) => {
                setSearch(event.currentTarget.value);
                setOffset(0);
              }}
            />
          </label>
          {mayExport && (
            <div className="app-reconciliation-export">
              <Button
                type="button"
                variant="secondary"
                onClick={() => exportMeasures.mutate()}
                disabled={!runId || exportMeasures.isPending}
              >
                {exportMeasures.isPending ? 'Preparing CSV…' : 'Export CSV'}
              </Button>
            </div>
          )}
        </div>
      </section>

      {runs.isPending && datasetId && <p role="status">Loading saved validation runs…</p>}
      {!runs.isPending && datasetId && !filteredRuns.length && (
        <section className="app-access-card">
          <h2>No saved runs for these filters</h2>
          <p>Run APP validation for a dataset version and reporting period first.</p>
        </section>
      )}
      {measures.isPending && runId && <p role="status">Loading reconciliation measures…</p>}
      {page && (
        <>
          <section className="app-summary-grid" aria-label="Reconciliation summary">
            <article>
              <span>Measures compared</span>
              <strong>{page.summary.measure_count}</strong>
            </article>
            <article>
              <span>Matched</span>
              <strong>{page.summary.matched_count}</strong>
            </article>
            <article>
              <span>Unreconciled</span>
              <strong>{page.summary.unreconciled_count}</strong>
            </article>
            <article>
              <span>Definition confirmation</span>
              <strong>{page.summary.definition_confirmation_count}</strong>
            </article>
          </section>

          <section
            className="app-results-section app-reconciliation-charts"
            aria-label="Reconciliation charts"
          >
            <BarChart
              title="Source comparison differences"
              description="Absolute difference between reported and recalculated numeric source values. Values come from the selected saved run."
              unit="Difference"
              data={page.charts.source_comparison}
              theme={theme}
            />
            <BarChart
              title="Reconciliation status"
              description="Measure counts by current reconciliation status."
              unit="Measures"
              data={page.charts.status_distribution}
              theme={theme}
            />
            <BarChart
              title="Discrepancies by programme"
              description="Unmatched reconciliation measures grouped by programme."
              unit="Measures"
              data={page.charts.discrepancies_by_programme}
              theme={theme}
            />
            <BarChart
              title="Discrepancies by quality dimension"
              description="Unresolved findings grouped by the validation dimension from the selected run."
              unit="Findings"
              data={page.charts.discrepancies_by_dimension}
              theme={theme}
            />
          </section>

          <section className="app-results-section" aria-labelledby="reconciliation-measures-title">
            <div className="app-section-heading">
              <div>
                <p className="app-eyebrow">{page.total} measure(s)</p>
                <h2 id="reconciliation-measures-title">Source comparisons</h2>
              </div>
              <p className="app-muted">
                Showing {page.total === 0 ? 0 : offset + 1}–
                {Math.min(offset + items.length, page.total)} of {page.total}
              </p>
            </div>
            {comparisonType === 'current_previous' && !page.previous_version_available && (
              <p className="app-empty-note">
                A previous validated dataset version is not available for comparison.
              </p>
            )}
            {!items.length ? (
              <p className="app-empty-note">There are no measures in this view.</p>
            ) : (
              <div className="app-reconciliation-table-wrap">
                <table className="app-reconciliation-table">
                  <thead>
                    <tr>
                      <th scope="col">Programme</th>
                      <th scope="col">Measure and evidence</th>
                      <th scope="col">Source A</th>
                      <th scope="col">Source B</th>
                      <th scope="col">Source C</th>
                      <th scope="col">Difference</th>
                      <th scope="col">Unit</th>
                      <th scope="col">Status</th>
                      <th scope="col">Owner and decision</th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((item) => {
                      const latestDecision = item.decisions[item.decisions.length - 1];
                      const evidence = item.source_evidence ?? {};
                      return (
                        <tr key={item.id}>
                          <th scope="row">{item.programme ?? 'Unassigned'}</th>
                          <td>
                            {item.measure}
                            <details className="app-reconciliation-evidence">
                              <summary>Measure details and discussion</summary>
                              <p>
                                {String(
                                  evidence.calculation_methodology ??
                                    'The values are retained from the selected validation run.',
                                )}
                              </p>
                              <pre>{JSON.stringify(evidence, null, 2)}</pre>
                              <h4>Comments</h4>
                              {item.comments?.length ? (
                                <ol>
                                  {item.comments.map((comment) => (
                                    <li key={comment.id}>
                                      <strong>{comment.author_name}</strong> ·{' '}
                                      {displayDate(comment.created_at)}
                                      <p>{comment.comment}</p>
                                    </li>
                                  ))}
                                </ol>
                              ) : (
                                <p className="app-muted">No comments yet.</p>
                              )}
                              {mayComment && (
                                <div className="app-reconciliation-comment-form">
                                  <label className="app-field">
                                    <span>Add a comment</span>
                                    <textarea
                                      value={commentDrafts[item.id] ?? ''}
                                      maxLength={4000}
                                      rows={2}
                                      onChange={(event) => {
                                        const value = event.currentTarget.value;
                                        setCommentDrafts((current) => ({
                                          ...current,
                                          [item.id]: value,
                                        }));
                                      }}
                                    />
                                  </label>
                                  <Button
                                    type="button"
                                    variant="secondary"
                                    onClick={() =>
                                      addComment.mutate({
                                        measureId: item.id,
                                        comment: commentDrafts[item.id]?.trim() ?? '',
                                      })
                                    }
                                    disabled={
                                      !commentDrafts[item.id]?.trim() || addComment.isPending
                                    }
                                  >
                                    {addComment.isPending ? 'Saving…' : 'Add comment'}
                                  </Button>
                                </div>
                              )}
                            </details>
                            <small>
                              {item.data_origin === 'SYNTHETIC'
                                ? 'Synthetic example'
                                : 'Catalogue source'}{' '}
                              · {displayDate(item.run_created_at)}
                            </small>
                          </td>
                          <td>{valueFor(item, 'a')}</td>
                          <td>{valueFor(item, 'b')}</td>
                          <td>{item.source_c ?? 'Not supplied'}</td>
                          <td>{item.difference ?? 'Not comparable'}</td>
                          <td>{item.unit ?? 'Unit not supplied'}</td>
                          <td>
                            <span className={`app-reconciliation-status ${item.status}`}>
                              {item.status.replaceAll('_', ' ')}
                            </span>
                          </td>
                          <td>
                            <strong>{item.owner}</strong>
                            {latestDecision ? (
                              <>
                                <p>
                                  {latestDecision.decision.replaceAll('_', ' ')}:{' '}
                                  {latestDecision.rationale}
                                </p>
                                <small>{displayDate(latestDecision.created_at)}</small>
                              </>
                            ) : (
                              <p className="app-muted">No decision recorded</p>
                            )}
                            {mayDecide && (
                              <div className="app-reconciliation-decision-form">
                                <label className="app-field">
                                  <span>Decision</span>
                                  <select
                                    value={decision}
                                    onChange={(event) => setDecision(event.currentTarget.value)}
                                  >
                                    <option value="accept_source_a">Source A is correct</option>
                                    <option value="accept_source_b">Source B is correct</option>
                                    <option value="owner_to_confirm">Owner to confirm</option>
                                    <option value="keep_both">
                                      Different definitions — keep both
                                    </option>
                                    <option value="request_correction">Request correction</option>
                                    <option value="defer">Defer decision</option>
                                  </select>
                                </label>
                                <label className="app-field">
                                  <span>Rationale (at least 10 characters)</span>
                                  <textarea
                                    value={rationale}
                                    rows={2}
                                    maxLength={4000}
                                    onChange={(event) => setRationale(event.currentTarget.value)}
                                  />
                                </label>
                                <Button
                                  type="button"
                                  onClick={() => saveDecision.mutate(item.id)}
                                  disabled={rationale.trim().length < 10 || saveDecision.isPending}
                                >
                                  {saveDecision.isPending ? 'Saving…' : 'Record decision'}
                                </Button>
                              </div>
                            )}
                            {item.decisions.length > 1 && (
                              <details>
                                <summary>Decision history ({item.decisions.length})</summary>
                                <ol>
                                  {item.decisions.map((entry) => (
                                    <li key={entry.id}>
                                      <strong>{entry.decision.replaceAll('_', ' ')}</strong> —{' '}
                                      {entry.rationale}
                                    </li>
                                  ))}
                                </ol>
                              </details>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            <div className="app-action-row">
              <Button
                type="button"
                variant="secondary"
                onClick={() => setOffset((value) => Math.max(0, value - pageSize))}
                disabled={!hasPrevious}
              >
                Previous
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => setOffset((value) => value + pageSize)}
                disabled={!hasNext}
              >
                Next
              </Button>
            </div>
          </section>
        </>
      )}
    </main>
  );
}
