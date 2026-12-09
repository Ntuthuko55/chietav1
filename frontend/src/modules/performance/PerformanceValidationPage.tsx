import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertCircle,
  Check,
  ChevronDown,
  CircleCheck,
  ClipboardCheck,
  Download,
  FileSpreadsheet,
  Filter,
  GitCompareArrows,
  LoaderCircle,
  LockKeyhole,
  MessageSquareText,
  Play,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import { catalogueRequest } from '../../api/client/catalogue';
import {
  performanceRequest,
  downloadPerformanceReport,
  type PerformanceDataset,
  type PerformanceDatasetVersion,
  type PerformanceFinding,
  type PerformanceValidationRun,
  type PerformanceValidationRunSummary,
} from '../../api/client/performance';
import { identityRequest } from '../../api/client/identity';
import { BarChart } from '../../components/charts/BarChart';
import { Button } from '../../components/buttons';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { useTheme } from '../../design/theme';
import { ValidationSummaryCards } from './ValidationSummaryCards';
import './performance.css';

interface PermissionSet {
  permissions: string[];
}

interface RunRequest {
  narrative_dataset_version_id?: string;
  reference_dataset_version_id?: string;
}

interface PerformanceReviewer {
  id: string;
  display_name: string;
}

const apiPath = (value: string) => encodeURIComponent(value);
const EMPTY_FINDINGS: PerformanceFinding[] = [];

function errorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'The APP service could not complete this request.';
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—';
  if (typeof value === 'number')
    return new Intl.NumberFormat('en-ZA', { maximumFractionDigits: 2 }).format(value);
  return String(value);
}

function formatDate(value?: string): string {
  if (!value) return '—';
  const parsed = new Date(value);
  return Number.isNaN(parsed.valueOf())
    ? value
    : new Intl.DateTimeFormat('en-ZA', {
        dateStyle: 'medium',
        timeStyle: 'short',
      }).format(parsed);
}

function readinessReasonLabel(reason: Record<string, unknown>): string {
  const count = typeof reason.count === 'number' ? reason.count : 0;
  switch (reason.code) {
    case 'MISSING_DEPENDENCY':
      return `Missing required source: ${String(reason.dependency ?? 'Unknown source')}`;
    case 'PUBLICATION_BLOCKING_FINDINGS':
      return `${count} unresolved publication-blocking critical finding(s)`;
    case 'UNRESOLVED_FINDINGS':
      return `${count} unresolved finding(s) require review`;
    case 'ACCEPTED_EXCEPTIONS':
      return `${count} accepted exception(s) require review`;
    case 'UNDECIDED_RECONCILIATION':
      return `${count} reconciliation measure(s) need a Data Owner decision`;
    default:
      return String(reason.code ?? 'Readiness requires review');
  }
}

function VersionSelect({
  label,
  value,
  onChange,
  versions,
  formats,
  disabled,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  versions?: PerformanceDatasetVersion[];
  formats?: string[];
  disabled?: boolean;
}) {
  const supported = formats
    ? versions?.filter((version) => formats.includes(version.file_format?.toLowerCase() ?? ''))
    : versions;
  return (
    <label className="app-field">
      <span>{label}</span>
      <select
        value={value}
        onChange={(event) => onChange(event.currentTarget.value)}
        disabled={disabled || !supported?.length}
      >
        <option value="">Select a version</option>
        {supported?.map((version) => (
          <option key={version.id} value={version.id}>
            v{version.version_number} · {version.original_filename} ·{' '}
            {version.validation_status?.replaceAll('_', ' ') ?? 'not validated'}
          </option>
        ))}
      </select>
    </label>
  );
}

function DatasetSelect({
  label,
  value,
  onChange,
  datasets,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  datasets?: PerformanceDataset[];
}) {
  return (
    <label className="app-field">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.currentTarget.value)}>
        <option value="">Select an authorised dataset</option>
        {datasets?.map((dataset) => (
          <option key={dataset.id} value={dataset.id}>
            {dataset.name} · {dataset.sensitivity}
          </option>
        ))}
      </select>
    </label>
  );
}

function FindingEvidence({ finding }: { finding: PerformanceFinding }) {
  if (!finding.evidence.length)
    return <p className="app-muted">This rule did not return a source excerpt.</p>;
  return (
    <ul className="app-evidence-list">
      {finding.evidence.map((item, index) => (
        <li
          key={`${item.worksheet_name ?? item.filename ?? 'source'}-${item.cell_address ?? item.paragraph_reference ?? index}`}
        >
          <div className="app-evidence-reference">
            {item.worksheet_name && <strong>{item.worksheet_name}</strong>}
            {item.cell_address && <code>{item.cell_address}</code>}
            {item.paragraph_reference && <span>Paragraph {item.paragraph_reference}</span>}
            {item.table_reference && <span>{item.table_reference}</span>}
          </div>
          {item.original_formula && (
            <code className="app-evidence-formula">{item.original_formula}</code>
          )}
          {item.original_text ? (
            <blockquote>{item.original_text}</blockquote>
          ) : (
            <p>
              <span>Source:</span> {formatValue(item.original_value)} <span>· Parsed:</span>{' '}
              {formatValue(item.parsed_value)}
            </p>
          )}
        </li>
      ))}
    </ul>
  );
}

export function PerformanceValidationPage() {
  const { validationRunId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { session } = useIdentity();
  const { theme } = useTheme();
  const [datasetId, setDatasetId] = useState('');
  const [versionId, setVersionId] = useState('');
  const [narrativeDatasetId, setNarrativeDatasetId] = useState('');
  const [narrativeVersionId, setNarrativeVersionId] = useState('');
  const [referenceDatasetId, setReferenceDatasetId] = useState('');
  const [referenceVersionId, setReferenceVersionId] = useState('');
  const [activeRunId, setActiveRunId] = useState(validationRunId ?? '');
  const [selectedFindingId, setSelectedFindingId] = useState('');
  const [severity, setSeverity] = useState('all');
  const [findingSearch, setFindingSearch] = useState('');
  const [comment, setComment] = useState('');
  const [rationale, setRationale] = useState('');
  const [actionMessage, setActionMessage] = useState('');
  const [exporting, setExporting] = useState<'pdf' | 'xlsx' | ''>('');

  const permissions = useQuery({
    queryKey: ['permissions'],
    queryFn: () => identityRequest<PermissionSet>('/me/permissions'),
  });
  const allowed = permissions.data?.permissions ?? [];
  const mayRead = allowed.includes('app.validation.read');
  const mayRun = allowed.includes('app.validation.run') && allowed.includes('app.ingest');
  const mayComment = allowed.includes('app.validation.comment');
  const mayAssign = allowed.includes('app.validation.assign');
  const mayResolve = allowed.includes('app.validation.resolve');
  const mayRequestException = allowed.includes('app.validation.exception.request');
  const mayDecideException = allowed.includes('app.validation.accept_exception');
  const mayDecideReconciliation = allowed.includes('reconciliation.decide');
  const mayExport = allowed.includes('app.validation.export');

  const datasets = useQuery({
    queryKey: ['performance-authorised-datasets'],
    queryFn: () => performanceRequest<PerformanceDataset[]>('/datasets'),
    enabled: mayRead,
    staleTime: 120_000,
  });
  const reviewers = useQuery({
    queryKey: ['performance-reviewers'],
    queryFn: () => performanceRequest<PerformanceReviewer[]>('/reviewers'),
    enabled: mayAssign && Boolean(selectedFindingId),
    staleTime: 120_000,
  });
  const versions = useQuery({
    queryKey: ['performance-dataset-versions', datasetId],
    queryFn: () =>
      catalogueRequest<PerformanceDatasetVersion[]>(`/datasets/${apiPath(datasetId)}/versions`),
    enabled: mayRead && Boolean(datasetId),
  });
  const narrativeVersions = useQuery({
    queryKey: ['performance-narrative-versions', narrativeDatasetId],
    queryFn: () =>
      catalogueRequest<PerformanceDatasetVersion[]>(
        `/datasets/${apiPath(narrativeDatasetId)}/versions`,
      ),
    enabled: mayRead && Boolean(narrativeDatasetId),
  });
  const referenceVersions = useQuery({
    queryKey: ['performance-reference-versions', referenceDatasetId],
    queryFn: () =>
      catalogueRequest<PerformanceDatasetVersion[]>(
        `/datasets/${apiPath(referenceDatasetId)}/versions`,
      ),
    enabled: mayRead && Boolean(referenceDatasetId),
  });
  const runs = useQuery({
    queryKey: ['performance-validation-runs', datasetId],
    queryFn: () =>
      performanceRequest<PerformanceValidationRunSummary[]>(
        `/datasets/${apiPath(datasetId)}/validation-runs`,
      ),
    enabled: mayRead && Boolean(datasetId),
  });
  const run = useQuery({
    queryKey: ['performance-validation-run', activeRunId],
    queryFn: () =>
      performanceRequest<PerformanceValidationRun>(`/validation-runs/${apiPath(activeRunId)}`),
    enabled: mayRead && Boolean(activeRunId),
  });

  useEffect(() => {
    setActiveRunId(validationRunId ?? '');
    setSelectedFindingId('');
  }, [validationRunId]);

  useEffect(() => {
    if (validationRunId && run.data?.id === validationRunId) {
      setDatasetId(run.data.dataset_id);
      setVersionId(run.data.dataset_version_id);
    }
  }, [validationRunId, run.data]);

  const runValidation = useMutation({
    mutationFn: () =>
      performanceRequest<PerformanceValidationRun>(
        `/dataset-versions/${apiPath(versionId)}/validate`,
        {
          method: 'POST',
          csrfToken: session?.csrf_token,
          body: {
            ...(narrativeVersionId ? { narrative_dataset_version_id: narrativeVersionId } : {}),
            ...(referenceVersionId ? { reference_dataset_version_id: referenceVersionId } : {}),
          } satisfies RunRequest,
        },
      ),
    onSuccess: async (result) => {
      setActiveRunId(result.id);
      setSelectedFindingId('');
      setActionMessage('Validation run completed. Results were saved to the dataset history.');
      queryClient.setQueryData(['performance-validation-run', result.id], result);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['performance-validation-runs', datasetId] }),
        queryClient.invalidateQueries({ queryKey: ['performance-dataset-versions', datasetId] }),
      ]);
    },
  });

  const selectedFinding = run.data?.findings.find((finding) => finding.id === selectedFindingId);
  const filteredFindings = useMemo(
    () =>
      (run.data?.findings ?? []).filter((finding) => {
        const matchesSeverity = severity === 'all' || finding.severity === severity;
        const searchable =
          `${finding.discrepancy_id} ${finding.rule_id} ${finding.indicator_id ?? ''} ${finding.programme ?? ''} ${finding.description}`.toLowerCase();
        return matchesSeverity && searchable.includes(findingSearch.trim().toLowerCase());
      }),
    [run.data?.findings, severity, findingSearch],
  );
  const chartFindings = run.data?.findings ?? EMPTY_FINDINGS;
  const findingsBySeverity = useMemo(
    () =>
      ['CRITICAL', 'WARNING', 'INFO'].map((label) => ({
        label,
        value: chartFindings.filter((finding) => finding.severity === label).length,
      })),
    [chartFindings],
  );
  const groupedFindings = useMemo(() => {
    const count = (key: 'programme' | 'dimension') => {
      const totals = new Map<string, number>();
      chartFindings.forEach((finding) => {
        const label = finding[key] || 'Unspecified';
        totals.set(label, (totals.get(label) ?? 0) + 1);
      });
      return [...totals].map(([label, value]) => ({ label, value }));
    };
    return { programme: count('programme'), dimension: count('dimension') };
  }, [chartFindings]);
  const findingsByRule = useMemo(
    () =>
      (run.data?.rule_results ?? []).map((result) => ({
        label: result.rule_id,
        value: result.finding_count,
      })),
    [run.data?.rule_results],
  );
  const validationHistory = useMemo(
    () =>
      (runs.data ?? []).map((item) => ({
        label: item.dataset_version_id.slice(0, 8),
        value: item.summary.finding_count,
      })),
    [runs.data],
  );

  function chooseDataset(value: string) {
    if (validationRunId) navigate('/performance/validation', { replace: true });
    setDatasetId(value);
    setVersionId('');
    setActiveRunId('');
    setSelectedFindingId('');
    setActionMessage('');
  }

  function chooseNarrativeDataset(value: string) {
    setNarrativeDatasetId(value);
    setNarrativeVersionId('');
  }

  function chooseReferenceDataset(value: string) {
    setReferenceDatasetId(value);
    setReferenceVersionId('');
  }

  async function refreshRun() {
    if (!activeRunId) return;
    await queryClient.invalidateQueries({ queryKey: ['performance-validation-run', activeRunId] });
    await queryClient.invalidateQueries({ queryKey: ['performance-validation-runs', datasetId] });
  }

  async function exportReport(format: 'pdf' | 'xlsx') {
    if (!activeRunId) return;
    setExporting(format);
    try {
      await downloadPerformanceReport(activeRunId, format);
      setActionMessage(`${format.toUpperCase()} validation report downloaded.`);
    } catch (error) {
      setActionMessage(errorMessage(error));
    } finally {
      setExporting('');
    }
  }

  const addComment = useMutation({
    mutationFn: () =>
      performanceRequest(`/validation-findings/${apiPath(selectedFindingId)}/comments`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
        body: { comment },
      }),
    onSuccess: async () => {
      setComment('');
      setActionMessage('Comment saved.');
      await refreshRun();
    },
  });

  const updateFinding = useMutation({
    mutationFn: (nextStatus: 'resolved' | 'correction_requested') =>
      performanceRequest(`/validation-findings/${apiPath(selectedFindingId)}/status`, {
        method: 'PATCH',
        csrfToken: session?.csrf_token,
        body: { status: nextStatus, rationale },
      }),
    onSuccess: async (_result, nextStatus) => {
      setRationale('');
      setActionMessage(
        nextStatus === 'resolved' ? 'Finding marked resolved.' : 'Correction requested.',
      );
      await refreshRun();
    },
  });

  const assignFinding = useMutation({
    mutationFn: ({ findingId, assignedTo }: { findingId: string; assignedTo: string | null }) =>
      performanceRequest(`/validation-findings/${apiPath(findingId)}/assignment`, {
        method: 'PUT',
        csrfToken: session?.csrf_token,
        body: { assigned_to: assignedTo },
      }),
    onSuccess: async () => {
      setActionMessage('Finding assignment saved.');
      await refreshRun();
    },
  });

  const requestException = useMutation({
    mutationFn: () =>
      performanceRequest<{ id: string }>(
        `/validation-findings/${apiPath(selectedFindingId)}/exceptions`,
        {
          method: 'POST',
          csrfToken: session?.csrf_token,
          body: { rationale },
        },
      ),
    onSuccess: async () => {
      setRationale('');
      setActionMessage('Exception request sent to the Data Owner.');
      await refreshRun();
    },
  });

  const decideException = useMutation({
    mutationFn: (decision: 'accepted' | 'rejected') =>
      performanceRequest(
        `/validation-exceptions/${apiPath(selectedFinding?.exception?.id ?? '')}/decision`,
        { method: 'POST', csrfToken: session?.csrf_token, body: { decision, rationale } },
      ),
    onSuccess: async () => {
      setRationale('');
      setActionMessage('Data Owner decision recorded.');
      await refreshRun();
    },
  });

  const decideMeasure = useMutation({
    mutationFn: ({
      measureId,
      decision,
    }: {
      measureId: string;
      decision: 'accept_source_a' | 'accept_source_b' | 'request_correction' | 'defer';
    }) =>
      performanceRequest(`/reconciliation-measures/${apiPath(measureId)}/decision`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
        body: { decision, rationale },
      }),
    onSuccess: async () => {
      setRationale('');
      setActionMessage('Reconciliation decision recorded.');
      await refreshRun();
    },
  });

  function submitComment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (comment.trim()) addComment.mutate();
  }

  if (permissions.isPending) {
    return (
      <main className="app-validation-page">
        <p role="status">
          <LoaderCircle size={17} className="app-spin" /> Checking APP access…
        </p>
      </main>
    );
  }
  if (permissions.error || !mayRead) {
    return (
      <main className="app-validation-page">
        <section className="app-access-card" role="status">
          <LockKeyhole size={24} aria-hidden="true" />
          <h1>APP validation is unavailable</h1>
          <p>
            {permissions.error
              ? errorMessage(permissions.error)
              : 'Your current role does not include access to APP validation.'}
          </p>
        </section>
      </main>
    );
  }

  return (
    <main className="app-validation-page">
      <header className="app-page-heading">
        <div>
          <p className="app-eyebrow">E-16 · CONTROLLED PERFORMANCE DATA</p>
          <h1>APP validation and reconciliation</h1>
          <p>
            Process an authorised APP workbook, compare its narrative, and review source backed
            quality findings.
          </p>
        </div>
        {run.data && (
          <div className="app-heading-actions">
            {mayExport && (
              <>
                <Button
                  variant="secondary"
                  onClick={() => void exportReport('xlsx')}
                  disabled={Boolean(exporting)}
                >
                  <Download size={15} /> {exporting === 'xlsx' ? 'Preparing…' : 'Excel report'}
                </Button>
                <Button
                  variant="secondary"
                  onClick={() => void exportReport('pdf')}
                  disabled={Boolean(exporting)}
                >
                  <Download size={15} /> {exporting === 'pdf' ? 'Preparing…' : 'PDF report'}
                </Button>
              </>
            )}
            <Button variant="secondary" onClick={() => void refreshRun()} disabled={run.isFetching}>
              <RefreshCw size={16} aria-hidden="true" /> Refresh results
            </Button>
          </div>
        )}
      </header>

      <section className="app-source-panel" aria-labelledby="app-source-title">
        <div className="app-section-heading">
          <div>
            <p className="app-eyebrow">SOURCE SELECTION</p>
            <h2 id="app-source-title">Choose governed source versions</h2>
          </div>
          <span className="app-source-badge">
            <LockKeyhole size={14} /> Authorised sources only
          </span>
        </div>
        {datasets.error ? (
          <p className="app-inline-error" role="alert">
            {errorMessage(datasets.error)}
          </p>
        ) : null}
        {datasets.isPending ? <p role="status">Loading permitted datasets…</p> : null}
        {datasets.data && datasets.data.length === 0 ? (
          <p className="app-empty-note">No approved datasets are available for your account.</p>
        ) : null}
        <div className="app-source-grid">
          <div className="app-source-group">
            <h3>
              <FileSpreadsheet size={17} /> APP workbook{' '}
              <span className="app-required">Required</span>
            </h3>
            <DatasetSelect
              label="Dataset"
              value={datasetId}
              onChange={chooseDataset}
              datasets={datasets.data}
            />
            <VersionSelect
              label="Workbook version"
              value={versionId}
              onChange={setVersionId}
              versions={versions.data}
              formats={['xlsx', 'xlsm']}
              disabled={!datasetId}
            />
            {datasetId && versions.isPending && (
              <small role="status">Loading workbook versions…</small>
            )}
          </div>
          <div className="app-source-group">
            <h3>
              <MessageSquareText size={17} /> Performance narrative{' '}
              <span className="app-required">Required for READY</span>
            </h3>
            <DatasetSelect
              label="Narrative dataset"
              value={narrativeDatasetId}
              onChange={chooseNarrativeDataset}
              datasets={datasets.data}
            />
            <VersionSelect
              label="Narrative version"
              value={narrativeVersionId}
              onChange={setNarrativeVersionId}
              versions={narrativeVersions.data}
              formats={['docx']}
              disabled={!narrativeDatasetId}
            />
          </div>
          <div className="app-source-group">
            <h3>
              <ClipboardCheck size={17} /> Indicator register{' '}
              <span className="app-required">Required for READY</span>
            </h3>
            <DatasetSelect
              label="Register dataset"
              value={referenceDatasetId}
              onChange={chooseReferenceDataset}
              datasets={datasets.data}
            />
            <VersionSelect
              label="Register version"
              value={referenceVersionId}
              onChange={setReferenceVersionId}
              versions={referenceVersions.data}
              formats={['xlsx', 'xlsm']}
              disabled={!referenceDatasetId}
            />
          </div>
        </div>
        <div className="app-source-actions">
          <p>
            Source checks include current owner approval, malware scan, file checksum, worksheet
            selection and mapping version.
          </p>
          <Button
            onClick={() => runValidation.mutate()}
            disabled={!mayRun || !versionId || runValidation.isPending}
          >
            {runValidation.isPending ? (
              <LoaderCircle size={16} className="app-spin" />
            ) : (
              <Play size={16} />
            )}
            {runValidation.isPending ? 'Processing source…' : 'Run validation'}
          </Button>
        </div>
        {!mayRun && (
          <p className="app-muted">
            Your role can review saved runs, but cannot start a new validation run.
          </p>
        )}
        {runValidation.error && (
          <p className="app-inline-error" role="alert">
            {errorMessage(runValidation.error)}
          </p>
        )}
      </section>

      <section className="app-results-section" aria-labelledby="app-results-title">
        <div className="app-section-heading">
          <div>
            <p className="app-eyebrow">VALIDATION HISTORY</p>
            <h2 id="app-results-title">Results from source files</h2>
          </div>
          <div className="app-run-picker">
            <label htmlFor="app-run-select">Run</label>
            <select
              id="app-run-select"
              value={activeRunId}
              onChange={(event) => {
                setActiveRunId(event.currentTarget.value);
                setSelectedFindingId('');
              }}
              disabled={!runs.data?.length}
            >
              <option value="">Select a saved run</option>
              {runs.data?.map((item) => (
                <option key={item.id} value={item.id}>
                  {formatDate(item.created_at)} · {item.summary.readiness} ·{' '}
                  {item.summary.finding_count} findings
                </option>
              ))}
            </select>
            <ChevronDown size={15} aria-hidden="true" />
          </div>
        </div>
        {runs.error && (
          <p className="app-inline-error" role="alert">
            {errorMessage(runs.error)}
          </p>
        )}
        {runs.isPending && datasetId && <p role="status">Loading saved validation runs…</p>}
        {!datasetId && (
          <p className="app-empty-note">Select an APP dataset to view its validation history.</p>
        )}
        {datasetId && runs.data?.length === 0 && (
          <p className="app-empty-note">This dataset has no saved validation runs yet.</p>
        )}
        {activeRunId && run.isPending && <p role="status">Loading saved validation results…</p>}
        {run.error && (
          <p className="app-inline-error" role="alert">
            {errorMessage(run.error)}
          </p>
        )}
        {run.data && (
          <>
            <div className="app-origin-banner">
              <ShieldAlert size={17} aria-hidden="true" />
              {run.data.summary.data_origin === 'SYNTHETIC'
                ? 'SYNTHETIC DATA — DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY'
                : `${run.data.summary.data_origin} source · confirm approval for use`}
            </div>
            <ValidationSummaryCards summary={run.data.summary} findings={run.data.findings} />
            {(run.data.summary.readiness_reasons?.length ?? 0) > 0 && (
              <div className="app-readiness-note" role="status">
                <strong>Readiness needs review</strong>
                <ul>
                  {run.data.summary.readiness_reasons?.map((reason, index) => (
                    <li key={`${String(reason.code)}-${index}`}>{readinessReasonLabel(reason)}</li>
                  ))}
                </ul>
              </div>
            )}
            <div className="app-run-meta">
              <span>{run.data.summary.dataset_name ?? 'Authorised APP dataset'}</span>
              <span>
                {run.data.summary.financial_year ?? 'Financial year unavailable'} ·{' '}
                {run.data.summary.reporting_period ?? 'Reporting period unavailable'}
              </span>
              <span>Dataset version {run.data.dataset_version_number ?? 'unavailable'}</span>
              <span>
                {run.data.rule_set_name} · v{run.data.rule_set_version}
              </span>
              <span>
                {run.data.summary.rules_passed} of {run.data.summary.rules_total} rules passed
              </span>
              <span>Completed {formatDate(run.data.completed_at)}</span>
              {run.data.source_sha256 && (
                <span>SHA-256 {run.data.source_sha256.slice(0, 12)}…</span>
              )}
            </div>
            <div className="app-severity-row" aria-label="Findings by severity">
              {(['CRITICAL', 'WARNING', 'INFO'] as const).map((level) => (
                <span key={level} data-severity={level.toLowerCase()}>
                  <i aria-hidden="true" /> {level.toLowerCase()}{' '}
                  {formatValue(run.data.summary.findings_by_severity[level] ?? 0)}
                </span>
              ))}
            </div>

            <section className="app-chart-grid" aria-label="Validation charts">
              <BarChart
                title="Findings by severity"
                description="Findings in this saved run, derived from persisted rule results."
                unit="Findings"
                data={findingsBySeverity}
                theme={theme}
              />
              <BarChart
                title="Findings by programme"
                description="Finding counts grouped by programme from this saved run."
                unit="Findings"
                data={groupedFindings.programme}
                theme={theme}
              />
              <BarChart
                title="Findings by quality dimension"
                description="Finding counts grouped by the backend quality dimension."
                unit="Findings"
                data={groupedFindings.dimension}
                theme={theme}
              />
              <BarChart
                title="Validation results by rule"
                description="Finding counts emitted by each executed rule in this run."
                unit="Findings"
                data={findingsByRule}
                theme={theme}
              />
              <BarChart
                title="Validation history"
                description="Finding counts recorded for saved runs on this dataset."
                unit="Findings"
                data={validationHistory}
                theme={theme}
              />
            </section>

            <section className="app-subsection" aria-labelledby="app-findings-title">
              <div className="app-section-heading app-section-heading-compact">
                <div>
                  <h3 id="app-findings-title">Validation findings</h3>
                  <p>Each finding includes the rule and source excerpt used to detect it.</p>
                </div>
                <div className="app-finding-filters">
                  <label className="app-search-field">
                    <Filter size={15} />
                    <span className="visually-hidden">Search findings</span>
                    <input
                      value={findingSearch}
                      onChange={(event) => setFindingSearch(event.currentTarget.value)}
                      placeholder="Search findings"
                    />
                  </label>
                  <label>
                    <span className="visually-hidden">Filter by severity</span>
                    <select
                      value={severity}
                      onChange={(event) => setSeverity(event.currentTarget.value)}
                    >
                      <option value="all">All severities</option>
                      <option value="CRITICAL">Critical</option>
                      <option value="WARNING">Warning</option>
                      <option value="INFO">Info</option>
                    </select>
                  </label>
                </div>
              </div>
              {filteredFindings.length === 0 ? (
                <div className="app-clean-state">
                  <CircleCheck size={22} />
                  <div>
                    <strong>No findings match this view</strong>
                    <p>
                      {run.data.findings.length === 0
                        ? 'The current source run completed without discrepancy findings.'
                        : 'Change the severity or search filter to see other findings.'}
                    </p>
                  </div>
                </div>
              ) : (
                <div className="app-finding-layout">
                  <div className="app-finding-list" role="list" aria-label="Validation findings">
                    {filteredFindings.map((finding) => (
                      <button
                        key={finding.id}
                        type="button"
                        className="app-finding-row"
                        data-selected={finding.id === selectedFindingId}
                        onClick={() => setSelectedFindingId(finding.id)}
                      >
                        <span
                          className="app-severity-icon"
                          data-severity={finding.severity.toLowerCase()}
                          aria-label={finding.severity}
                        >
                          <AlertCircle size={17} />
                        </span>
                        <span className="app-finding-copy">
                          <strong>
                            {finding.discrepancy_id} · {finding.rule_id}
                          </strong>
                          <span>{finding.description}</span>
                          <small>
                            {finding.programme ?? 'Workbook'}
                            {finding.indicator_id ? ` · ${finding.indicator_id}` : ''}
                          </small>
                        </span>
                        <span className="app-finding-status">
                          {finding.status.replaceAll('_', ' ').toLowerCase()}
                        </span>
                      </button>
                    ))}
                  </div>
                  <div className="app-finding-detail" aria-live="polite">
                    {selectedFinding ? (
                      <FindingDetail
                        finding={selectedFinding}
                        comment={comment}
                        rationale={rationale}
                        actionMessage={actionMessage}
                        mayComment={mayComment}
                        mayAssign={mayAssign}
                        reviewers={reviewers.data ?? []}
                        reviewersPending={reviewers.isPending}
                        reviewersError={reviewers.error}
                        mayResolve={mayResolve}
                        mayRequestException={mayRequestException}
                        mayDecideException={mayDecideException}
                        onCommentChange={setComment}
                        onAssign={(assignedTo) =>
                          assignFinding.mutate({ findingId: selectedFinding.id, assignedTo })
                        }
                        onRationaleChange={setRationale}
                        onCommentSubmit={submitComment}
                        onResolve={() => updateFinding.mutate('resolved')}
                        onRequestCorrection={() => updateFinding.mutate('correction_requested')}
                        onRequestException={() => requestException.mutate()}
                        onExceptionDecision={(decision) => decideException.mutate(decision)}
                        busy={
                          addComment.isPending ||
                          assignFinding.isPending ||
                          updateFinding.isPending ||
                          requestException.isPending ||
                          decideException.isPending
                        }
                        error={
                          addComment.error ??
                          assignFinding.error ??
                          updateFinding.error ??
                          requestException.error ??
                          decideException.error
                        }
                      />
                    ) : (
                      <div className="app-detail-empty">
                        <ClipboardCheck size={23} />
                        <p>
                          Select a finding to inspect source evidence and record a review action.
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </section>

            <section className="app-subsection" aria-labelledby="app-reconciliation-title">
              <div className="app-section-heading app-section-heading-compact">
                <div>
                  <h3 id="app-reconciliation-title">Reconciliation workspace</h3>
                  <p>Reported and recalculated measures retain their source references.</p>
                </div>
                <GitCompareArrows size={19} aria-hidden="true" />
              </div>
              {run.data.measures.length ? (
                <div className="app-table-scroll">
                  <table className="app-reconciliation-table">
                    <thead>
                      <tr>
                        <th scope="col">Measure</th>
                        <th scope="col">Programme</th>
                        <th scope="col">Source reported</th>
                        <th scope="col">Recalculated</th>
                        <th scope="col">Difference</th>
                        <th scope="col">Status</th>
                        <th scope="col">Owner decision</th>
                      </tr>
                    </thead>
                    <tbody>
                      {run.data.measures.map((measure) => (
                        <tr key={measure.id}>
                          <th scope="row">{measure.measure.replaceAll('_', ' ')}</th>
                          <td>{measure.programme ?? '—'}</td>
                          <td>{formatValue(measure.source_a)}</td>
                          <td>{formatValue(measure.source_b)}</td>
                          <td>{formatValue(measure.difference)}</td>
                          <td>
                            <span className="app-measure-status" data-status={measure.status}>
                              {measure.status.replaceAll('_', ' ')}
                            </span>
                          </td>
                          <td>
                            {measure.decisions.length ? (
                              measure.decisions.at(-1)?.decision.replaceAll('_', ' ')
                            ) : mayDecideReconciliation ? (
                              <div className="app-table-actions">
                                <button
                                  type="button"
                                  className="app-inline-action"
                                  disabled={rationale.trim().length < 10 || decideMeasure.isPending}
                                  onClick={() =>
                                    decideMeasure.mutate({
                                      measureId: measure.id,
                                      decision: 'accept_source_a',
                                    })
                                  }
                                >
                                  Accept A
                                </button>
                                <button
                                  type="button"
                                  className="app-inline-action"
                                  disabled={rationale.trim().length < 10 || decideMeasure.isPending}
                                  onClick={() =>
                                    decideMeasure.mutate({
                                      measureId: measure.id,
                                      decision: 'accept_source_b',
                                    })
                                  }
                                >
                                  Accept B
                                </button>
                                <button
                                  type="button"
                                  className="app-inline-action"
                                  disabled={rationale.trim().length < 10 || decideMeasure.isPending}
                                  onClick={() =>
                                    decideMeasure.mutate({
                                      measureId: measure.id,
                                      decision: 'request_correction',
                                    })
                                  }
                                >
                                  Correct
                                </button>
                              </div>
                            ) : (
                              'Pending'
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="app-empty-note">
                  No comparable summary measures were present in this source.
                </p>
              )}
              {mayDecideReconciliation && (
                <label className="app-field app-rationale-field">
                  <span>Decision rationale for the selected measure</span>
                  <textarea
                    value={rationale}
                    onChange={(event) => setRationale(event.currentTarget.value)}
                    rows={2}
                    maxLength={4000}
                    placeholder="Record why the Data Owner accepts a source or requests a correction"
                  />
                </label>
              )}
              {decideMeasure.error && (
                <p className="app-inline-error" role="alert">
                  {errorMessage(decideMeasure.error)}
                </p>
              )}
            </section>

            <section className="app-subsection" aria-labelledby="app-records-title">
              <div className="app-section-heading app-section-heading-compact">
                <div>
                  <h3 id="app-records-title">Canonical records</h3>
                  <p>Values calculated from the current uploaded workbook version.</p>
                </div>
                <span>{run.data.records.length} records</span>
              </div>
              <div className="app-table-scroll">
                <table className="app-reconciliation-table">
                  <thead>
                    <tr>
                      <th scope="col">Indicator</th>
                      <th scope="col">Programme</th>
                      <th scope="col">Target</th>
                      <th scope="col">Actual</th>
                      <th scope="col">Cumulative</th>
                      <th scope="col">Reported variance</th>
                      <th scope="col">Calculated variance</th>
                      <th scope="col">Calculation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {run.data.records.map((record) => (
                      <tr key={record.id}>
                        <th scope="row">
                          {record.indicator_id ?? record.indicator_name ?? 'Unlabelled'}
                        </th>
                        <td>{record.programme ?? '—'}</td>
                        <td>{formatValue(record.period_target)}</td>
                        <td>{formatValue(record.period_actual)}</td>
                        <td>{formatValue(record.cumulative_actual)}</td>
                        <td>{formatValue(record.reported_variance)}</td>
                        <td>{formatValue(record.calculated_variance)}</td>
                        <td>
                          <span
                            className="app-measure-status"
                            data-status={record.calculation_state}
                          >
                            {record.calculation_state.replaceAll('_', ' ')}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}
      </section>
      {actionMessage && (
        <p className="app-toast" role="status">
          <Check size={16} /> {actionMessage}
        </p>
      )}
    </main>
  );
}

function FindingDetail({
  finding,
  comment,
  rationale,
  actionMessage,
  mayComment,
  mayAssign,
  reviewers,
  reviewersPending,
  reviewersError,
  mayResolve,
  mayRequestException,
  mayDecideException,
  onCommentChange,
  onAssign,
  onRationaleChange,
  onCommentSubmit,
  onResolve,
  onRequestCorrection,
  onRequestException,
  onExceptionDecision,
  busy,
  error,
}: {
  finding: PerformanceFinding;
  comment: string;
  rationale: string;
  actionMessage: string;
  mayComment: boolean;
  mayAssign: boolean;
  reviewers: PerformanceReviewer[];
  reviewersPending: boolean;
  reviewersError: unknown;
  mayResolve: boolean;
  mayRequestException: boolean;
  mayDecideException: boolean;
  onCommentChange: (value: string) => void;
  onAssign: (assignedTo: string | null) => void;
  onRationaleChange: (value: string) => void;
  onCommentSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onResolve: () => void;
  onRequestCorrection: () => void;
  onRequestException: () => void;
  onExceptionDecision: (decision: 'accepted' | 'rejected') => void;
  busy: boolean;
  error: unknown;
}) {
  const exceptionBusy = busy;
  const isOpen = !['RESOLVED', 'EXCEPTION_ACCEPTED'].includes(finding.status.toUpperCase());
  return (
    <article>
      <div className="app-detail-heading">
        <span className="app-severity-icon" data-severity={finding.severity.toLowerCase()}>
          <AlertCircle size={18} />
        </span>
        <div>
          <p className="app-eyebrow">
            {finding.discrepancy_id} · {finding.rule_id}
          </p>
          <h3>{finding.description}</h3>
        </div>
      </div>
      <dl className="app-finding-metadata">
        <div>
          <dt>Severity</dt>
          <dd>{finding.severity.toLowerCase()}</dd>
        </div>
        <div>
          <dt>Quality dimension</dt>
          <dd>{finding.dimension}</dd>
        </div>
        <div>
          <dt>Programme</dt>
          <dd>{finding.programme ?? 'Workbook'}</dd>
        </div>
        <div>
          <dt>Indicator</dt>
          <dd>{finding.indicator_id ?? '—'}</dd>
        </div>
        <div>
          <dt>Publication blocking</dt>
          <dd>{finding.publication_blocking ? 'Yes' : 'No'}</dd>
        </div>
        <div>
          <dt>Status</dt>
          <dd>{finding.status.replaceAll('_', ' ').toLowerCase()}</dd>
        </div>
      </dl>
      <p className="app-recommended-action">
        <strong>Recommended action:</strong> {finding.recommended_action}
      </p>
      {mayAssign && (
        <label className="app-field app-assignee-field">
          <span>Responsible reviewer</span>
          <select
            value={finding.assigned_to ?? ''}
            onChange={(event) => onAssign(event.currentTarget.value || null)}
            disabled={busy || reviewersPending || reviewers.length === 0}
          >
            <option value="">Unassigned</option>
            {reviewers.map((reviewer) => (
              <option key={reviewer.id} value={reviewer.id}>
                {reviewer.display_name}
              </option>
            ))}
          </select>
          {reviewersPending && <small role="status">Loading reviewers…</small>}
          {reviewersError != null && (
            <small role="alert">Reviewer list unavailable: {errorMessage(reviewersError)}</small>
          )}
        </label>
      )}
      <section className="app-evidence-panel">
        <h4>Source evidence</h4>
        <FindingEvidence finding={finding} />
      </section>
      {finding.history.length > 0 && (
        <section className="app-history-panel">
          <h4>Decision history</h4>
          <ol>
            {finding.history.map((item) => (
              <li key={item.id}>
                {item.action.replaceAll('_', ' ')} · {formatDate(item.created_at)}
              </li>
            ))}
          </ol>
        </section>
      )}
      {finding.exception && (
        <section className="app-exception-panel">
          <h4>Exception request · {finding.exception.status}</h4>
          <p>{finding.exception.rationale}</p>
          {finding.exception.decision_rationale && <p>{finding.exception.decision_rationale}</p>}
          {mayDecideException && finding.exception.status === 'pending' && (
            <div className="app-action-row">
              <button
                type="button"
                className="app-inline-action"
                disabled={exceptionBusy || rationale.trim().length < 10}
                onClick={() => onExceptionDecision('accepted')}
              >
                Accept exception
              </button>
              <button
                type="button"
                className="app-inline-action"
                disabled={exceptionBusy || rationale.trim().length < 10}
                onClick={() => onExceptionDecision('rejected')}
              >
                Reject exception
              </button>
            </div>
          )}
        </section>
      )}
      {mayComment && (
        <form className="app-comment-form" onSubmit={onCommentSubmit}>
          <label className="app-field">
            <span>Add review comment</span>
            <textarea
              rows={2}
              value={comment}
              onChange={(event) => onCommentChange(event.currentTarget.value)}
              maxLength={4000}
              placeholder="Keep discussion focused on the cited source and proposed action"
            />
          </label>
          <Button variant="secondary" type="submit" disabled={busy || !comment.trim()}>
            <MessageSquareText size={15} /> Add comment
          </Button>
        </form>
      )}
      {finding.comments.length > 0 && (
        <section className="app-comments">
          <h4>Comments</h4>
          <ol>
            {finding.comments.map((item) => (
              <li key={item.id}>
                <p>{item.comment}</p>
                <small>{formatDate(item.created_at)}</small>
              </li>
            ))}
          </ol>
        </section>
      )}
      {(mayResolve || mayRequestException) && isOpen && !finding.exception && (
        <label className="app-field app-rationale-field">
          <span>Resolution or exception rationale</span>
          <textarea
            rows={2}
            value={rationale}
            onChange={(event) => onRationaleChange(event.currentTarget.value)}
            maxLength={4000}
            placeholder="Add enough context for the action to be reviewed later"
          />
        </label>
      )}
      <div className="app-action-row">
        {mayResolve && isOpen && (
          <>
            <button
              type="button"
              className="app-inline-action"
              disabled={busy || rationale.trim().length < 10}
              onClick={onRequestCorrection}
            >
              Request correction
            </button>
            <button
              type="button"
              className="app-resolve-action"
              disabled={busy || rationale.trim().length < 10}
              onClick={onResolve}
            >
              <Check size={14} /> Resolve
            </button>
          </>
        )}
        {mayRequestException && isOpen && !finding.exception && (
          <button
            type="button"
            className="app-inline-action"
            disabled={busy || rationale.trim().length < 10}
            onClick={onRequestException}
          >
            Request exception
          </button>
        )}
      </div>
      {actionMessage && (
        <p className="app-muted" role="status">
          {actionMessage}
        </p>
      )}
      {error ? (
        <p className="app-inline-error" role="alert">
          {errorMessage(error)}
        </p>
      ) : null}
      {finding.publication_blocking && isOpen && (
        <p className="app-blocking-note">
          <ShieldAlert size={15} /> This open finding blocks reporting readiness until resolved or
          accepted as an exception.
        </p>
      )}
    </article>
  );
}
