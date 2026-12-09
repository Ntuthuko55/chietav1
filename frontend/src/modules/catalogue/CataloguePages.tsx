import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  ArrowRight,
  Check,
  ChevronRight,
  CircleAlert,
  Database,
  FileSpreadsheet,
  FileText,
  FolderOpen,
  RefreshCw,
  ShieldCheck,
  UploadCloud,
} from 'lucide-react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { identityRequest } from '../../api/client/identity';
import {
  catalogueRequest,
  CatalogueRequestError,
  downloadCatalogueEvidence,
  uploadCatalogueChunk,
  uploadCatalogueEvidence,
} from '../../api/client/catalogue';
import { Button } from '../../components/buttons';
import { Tabs } from '../../components/navigation';
import { useTheme } from '../../design/theme';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { CatalogueProfileCharts } from './CatalogueProfileCharts';
import './catalogue.css';

const CatalogueCsvPerformancePreview = lazy(() =>
  import('../performance/PerformanceCsvVisualisations').then((module) => ({
    default: module.CatalogueCsvPerformancePreview,
  })),
);

interface Category {
  id: string;
  code: string;
  name: string;
  description: string;
}
interface Purpose {
  id: string;
  code: string;
  name: string;
  description: string;
}
interface FinancialYearOption {
  id: string;
  label: string;
  starts_at: string;
  ends_at: string;
}
interface ReportingPeriodOption {
  id: string;
  code: string;
  label: string;
  starts_at: string;
  ends_at: string;
}
interface DataOwner {
  id: string;
  display_name: string;
  email: string;
}
interface TemplateField {
  canonical_field: string;
  aliases: string[];
  expected_type: string;
  required: boolean;
  position: number;
}
interface MappingTemplate {
  id: string;
  code: string;
  name: string;
  version: number;
  fields: TemplateField[];
}
interface CatalogueItem {
  id: string;
  name: string;
  description: string;
  category: string | null;
  owner: string;
  sensitivity: string;
  quality_status: string;
  authorisation_status: string;
  lifecycle_status: string;
  record_count: number;
  worksheet_count: number;
  column_count: number;
  extract_date?: string | null;
  updated_at: string;
}
interface Worksheet {
  id: string;
  sheet_name: string;
  sheet_index: number;
  selected: boolean;
  hidden: boolean;
  row_count: number;
  column_count: number;
  header_row: number | null;
  merged_cell_count: number;
  formula_count: number;
  processing_status: string;
}
interface ProfileColumn {
  position: number;
  original_name: string;
  canonical_field_name: string | null;
  inferred_type: string;
  total_records: number;
  missing_values: number;
  missing_percent: number;
  distinct_count: number;
  duplicate_values: number;
  minimum_value: number | null;
  maximum_value: number | null;
  numeric_mean: number | null;
  numeric_median: number | null;
  sensitivity: string;
  treatment: string;
  sensitivity_suggestions: string[];
  profiling_flags: string[];
  formula_count: number;
}
interface ProfileSheet {
  worksheet_name: string;
  worksheet_index: number;
  header_row: number;
  record_count: number;
  blank_rows: number;
  column_count: number;
  columns: ProfileColumn[];
  excel_error_count: number;
}

const SUMMARY_WORKSHEET_NAMES = new Set([
  'dashboard',
  'dashboard summary',
  'summary',
  'programme summary',
]);

function isSummaryWorksheet(name: string): boolean {
  return SUMMARY_WORKSHEET_NAMES.has(name.trim().toLocaleLowerCase().replace(/\s+/g, ' '));
}
interface UploadSession {
  id: string;
  filename: string;
  file_size: number;
  chunk_size: number;
  total_chunks: number;
  received_chunks: number[];
  missing_chunks: number[];
  status: string;
  current_step: number;
  expires_at: string;
  worksheets: Worksheet[];
  draft_data: UploadDraftData;
}
interface DatasetDetail {
  dataset: DatasetRecord;
  authorisation_evidence: EvidenceSummary | null;
  versions: DatasetVersionSummary[];
  worksheets: Worksheet[];
  columns: Array<
    ProfileColumn & {
      id: string;
      worksheet_id: string;
      profile?: { sensitivity_suggestions: string[]; excel_errors: Record<string, number> };
    }
  >;
  profile: {
    record_count: number;
    worksheet_count: number;
    column_count: number;
    structural_status: string;
    findings: unknown[];
  } | null;
}
interface QueueItem {
  id: string;
  dataset_id: string;
  dataset_name: string;
  requester: string;
  owner: string;
  purpose_id: string;
  lawful_basis: string;
  reference: string;
  student_access: string;
  conditions: string;
  valid_from: string;
  valid_until: string;
  status: string;
  comments: string;
  submitted_at: string;
  dataset_sensitivity: string;
  record_count: number;
  waiting_days: number;
  evidence: EvidenceSummary | null;
  can_decide: boolean;
}
interface ProfileResponse {
  sheets: ProfileSheet[];
  record_count: number;
  worksheet_count: number;
  column_count: number;
  excel_error_count: number;
  structural_status: string;
}
interface EvidenceSummary {
  filename: string;
  scan_status: string;
  file_size: number;
  sha256: string;
}
interface UploadDraftData extends Partial<WizardDraft> {
  profile?: ProfileResponse;
  evidence?: EvidenceSummary;
}
interface DatasetVersionSummary {
  id: string;
  version_number: number;
  original_filename: string;
  file_size: number;
  file_format: string;
  validation_status: string;
  uploaded_at: string;
  uploaded_by?: string | null;
  record_count?: number;
  sha256?: string;
  extract_date?: string | null;
  authorisation_status?: string | null;
  publication_status?: string;
}
interface LineageItem {
  id: string;
  parent_id: string | null;
  node_type: string;
  label: string;
  details: Record<string, unknown>;
  created_at: string;
}
interface DatasetRecord extends CatalogueItem {
  category_id: string;
  owner_user_id: string;
  source_organisation: string;
  source_description: string;
  source_reference?: string | null;
  lawful_basis?: string;
  permitted_purpose_name?: string;
  permitted_purpose_id?: string;
  financial_year_id?: string | null;
  reporting_period_id?: string | null;
  extract_date?: string | null;
  authorisation?: {
    reference: string;
    valid_from: string;
    valid_until: string;
    student_access: string;
    conditions: string;
  } | null;
  archived_at?: string | null;
}
interface WizardDraft {
  overview: Record<string, string>;
  source: Record<string, string>;
  authorisation: Record<string, string>;
  mapping: { template_id: string; values: Record<string, string> };
  sensitivity: { classifications: Record<string, string>; treatments: Record<string, string> };
}

const blankDraft: WizardDraft = {
  overview: { name: '', description: '', category_id: '', owner_user_id: '' },
  source: {
    source_organisation: '',
    source_description: '',
    source_reference: '',
    extract_date: '',
    financial_year_id: '',
    reporting_period_id: '',
  },
  authorisation: {
    purpose_id: '',
    lawful_basis: 'public_function',
    reference: '',
    student_access: 'no_access',
    conditions: '',
    valid_from: '',
    valid_until: '',
    uploader_declaration: 'false',
    synthetic_test_mode: 'false',
  },
  mapping: { template_id: '', values: {} },
  sensitivity: { classifications: {}, treatments: {} },
};

const syntheticTestMarker = '[CHIETA_SYNTHETIC_DEVELOPMENT_TEST_ONLY]';

function errorMessage(error: unknown) {
  if (error instanceof CatalogueRequestError) return error.message;
  if (error instanceof Error) return error.message;
  return 'The catalogue could not complete this request.';
}

function formatDate(value: string) {
  return value
    ? new Intl.DateTimeFormat('en-ZA', { dateStyle: 'medium' }).format(
        new Date(`${value.slice(0, 10)}T12:00:00`),
      )
    : 'Not recorded';
}

function formatBytes(value: number) {
  return value >= 1024 * 1024
    ? `${(value / 1024 / 1024).toFixed(1)} MiB`
    : `${Math.ceil(value / 1024)} KiB`;
}

async function saveAuthorisationEvidence(authorisationId: string, filename: string) {
  const objectUrl = await downloadCatalogueEvidence(authorisationId);
  const link = document.createElement('a');
  link.href = objectUrl;
  link.download = filename || 'authorisation-evidence.pdf';
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
}

function StatusPill({ value }: { value: string }) {
  const label = value.replaceAll('_', ' ');
  return <span className={`catalogue-status catalogue-status-${value}`}>{label}</span>;
}

function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <header className="catalogue-heading">
      <div>
        <p className="catalogue-eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action}
    </header>
  );
}

function RequestAlert({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <div className="catalogue-alert" role="alert">
      <CircleAlert size={18} />
      <span>{errorMessage(error)}</span>
    </div>
  );
}

export function CatalogueEmptyState({
  icon = 'database',
  title,
  body,
  action,
}: {
  icon?: 'database' | 'folder' | 'shield';
  title: string;
  body: string;
  action?: ReactNode;
}) {
  const Icon = icon === 'folder' ? FolderOpen : icon === 'shield' ? ShieldCheck : Database;
  return (
    <section className="catalogue-empty">
      <span className="catalogue-empty-icon">
        <Icon size={24} aria-hidden="true" />
      </span>
      <h2>{title}</h2>
      <p>{body}</p>
      {action}
    </section>
  );
}

function usePermissions() {
  return useQuery({
    queryKey: ['permissions'],
    queryFn: () => identityRequest<{ permissions: string[] }>('/me/permissions'),
  });
}

export function CataloguePage() {
  const [term, setTerm] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [owner, setOwner] = useState('');
  const [sensitivity, setSensitivity] = useState('');
  const [quality, setQuality] = useState('');
  const [lifecycle, setLifecycle] = useState('');
  const [sort, setSort] = useState('name');
  const [order, setOrder] = useState('asc');
  const [page, setPage] = useState(1);
  const permissions = usePermissions();
  const query = new URLSearchParams({ page: String(page), page_size: '25' });
  if (term.trim()) query.set('q', term.trim());
  if (categoryId) query.set('category', categoryId);
  if (owner.trim()) query.set('owner', owner.trim());
  if (sensitivity) query.set('sensitivity', sensitivity);
  if (quality) query.set('quality', quality);
  if (lifecycle) query.set('status', lifecycle);
  query.set('sort', sort);
  query.set('order', order);
  const categories = useQuery({
    queryKey: ['catalogue-categories'],
    queryFn: () => catalogueRequest<Category[]>('/categories'),
  });
  const datasets = useQuery({
    queryKey: [
      'catalogue-datasets',
      term,
      categoryId,
      owner,
      sensitivity,
      quality,
      lifecycle,
      sort,
      order,
      page,
    ],
    queryFn: () =>
      catalogueRequest<{ items: CatalogueItem[]; total: number; page: number; page_size: number }>(
        `/datasets?${query}`,
      ),
  });
  const mayUpload = permissions.data?.permissions.includes('datasets:upload');
  return (
    <main className="catalogue-page">
      <PageHeading
        eyebrow="B-01 · GOVERNED DATA"
        title="Data Catalogue"
        description="Find approved datasets, inspect their structure and see the conditions that govern their use."
        action={
          mayUpload ? (
            <Button asChild>
              <Link to="/catalogue/upload?step=1">
                <UploadCloud size={16} />
                Upload dataset
              </Link>
            </Button>
          ) : undefined
        }
      />
      <section className="catalogue-filter-bar" aria-label="Catalogue filters">
        <label className="catalogue-search">
          <span>Search datasets</span>
          <input
            type="search"
            value={term}
            placeholder="Name or description"
            onChange={(event) => {
              setTerm(event.currentTarget.value);
              setPage(1);
            }}
          />
        </label>
        <label>
          <span>Category</span>
          <select
            value={categoryId}
            onChange={(event) => {
              setCategoryId(event.currentTarget.value);
              setPage(1);
            }}
          >
            <option value="">All categories</option>
            {categories.data?.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>Data Owner</span>
          <input
            value={owner}
            placeholder="Name or email"
            onChange={(event) => {
              setOwner(event.currentTarget.value);
              setPage(1);
            }}
          />
        </label>
        <label>
          <span>Sensitivity</span>
          <select
            value={sensitivity}
            onChange={(event) => {
              setSensitivity(event.currentTarget.value);
              setPage(1);
            }}
          >
            <option value="">All levels</option>
            {['public', 'internal', 'restricted', 'highly_restricted'].map((value) => (
              <option key={value} value={value}>
                {value.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>Quality</span>
          <select
            value={quality}
            onChange={(event) => {
              setQuality(event.currentTarget.value);
              setPage(1);
            }}
          >
            <option value="">All results</option>
            {['passed', 'passed_with_warnings', 'failed', 'not_assessed'].map((value) => (
              <option key={value} value={value}>
                {value.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>Lifecycle status</span>
          <select
            value={lifecycle}
            onChange={(event) => {
              setLifecycle(event.currentTarget.value);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            <option value="active">Active</option>
            <option value="draft">Draft</option>
            <option value="superseded">Superseded</option>
          </select>
        </label>
        <label>
          <span>Sort by</span>
          <select
            value={sort}
            onChange={(event) => {
              setSort(event.currentTarget.value);
              setPage(1);
            }}
          >
            <option value="name">Name</option>
            <option value="created_at">Recently added</option>
            <option value="record_count">Record count</option>
          </select>
        </label>
        <label>
          <span>Order</span>
          <select
            value={order}
            onChange={(event) => {
              setOrder(event.currentTarget.value);
              setPage(1);
            }}
          >
            <option value="asc">Ascending</option>
            <option value="desc">Descending</option>
          </select>
        </label>
        <span className="catalogue-result-count">
          {datasets.data?.total ?? 0} approved datasets
        </span>
      </section>
      {datasets.isPending ? (
        <p className="catalogue-loading" role="status">
          Loading approved datasets…
        </p>
      ) : datasets.error ? (
        <>
          <RequestAlert error={datasets.error} />
          <Button variant="secondary" onClick={() => void datasets.refetch()}>
            <RefreshCw size={15} />
            Retry
          </Button>
        </>
      ) : datasets.data.items.length ? (
        <>
          <div className="catalogue-table-wrap">
            <table className="catalogue-table">
              <thead>
                <tr>
                  <th scope="col">Dataset</th>
                  <th scope="col">Category</th>
                  <th scope="col">Owner</th>
                  <th scope="col">Sensitivity</th>
                  <th scope="col">Quality</th>
                  <th scope="col">Records</th>
                  <th scope="col">Extract date</th>
                  <th scope="col">Status</th>
                  <th scope="col">
                    <span className="visually-hidden">Open dataset</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {datasets.data.items.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <Link className="catalogue-dataset-link" to={`/catalogue/${item.id}`}>
                        {item.name}
                      </Link>
                      <small>{item.description}</small>
                    </td>
                    <td>{item.category ?? 'Uncategorised'}</td>
                    <td>{item.owner}</td>
                    <td>
                      <StatusPill value={item.sensitivity} />
                    </td>
                    <td>
                      <StatusPill value={item.quality_status} />
                    </td>
                    <td>{item.record_count.toLocaleString('en-ZA')}</td>
                    <td>{item.extract_date ? formatDate(item.extract_date) : 'Not recorded'}</td>
                    <td>
                      <StatusPill value={item.lifecycle_status} />
                    </td>
                    <td>
                      <Link
                        className="catalogue-open-link"
                        to={`/catalogue/${item.id}`}
                        aria-label={`Open ${item.name}`}
                      >
                        <ChevronRight size={18} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <nav className="catalogue-pagination" aria-label="Dataset pages">
            <span>
              Page {datasets.data.page} of{' '}
              {Math.max(1, Math.ceil(datasets.data.total / datasets.data.page_size))}
            </span>
            <div>
              <Button
                variant="secondary"
                disabled={page <= 1}
                onClick={() => setPage((value) => value - 1)}
              >
                Previous
              </Button>
              <Button
                variant="secondary"
                disabled={page * datasets.data.page_size >= datasets.data.total}
                onClick={() => setPage((value) => value + 1)}
              >
                Next
              </Button>
            </div>
          </nav>
        </>
      ) : (
        <CatalogueEmptyState
          title="No approved datasets match"
          body="Approved datasets will appear here after their Data Owner records an authorisation decision."
          action={
            mayUpload ? (
              <Button asChild variant="secondary">
                <Link to="/catalogue/upload?step=1">Submit a dataset for review</Link>
              </Button>
            ) : undefined
          }
        />
      )}
    </main>
  );
}

const datasetTabs = [
  ['overview', 'Overview'],
  ['schema', 'Schema'],
  ['quality', 'Quality profile'],
  ['lineage', 'Lineage'],
  ['access', 'Access conditions'],
  ['versions', 'Versions'],
  ['usage', 'Usage'],
  ['activity', 'Activity'],
] as const;

export function DatasetDetailTabs({
  tab,
  onTabChange,
  children,
}: {
  tab: string;
  onTabChange: (value: string) => void;
  children: ReactNode;
}) {
  return (
    <Tabs
      label="Dataset details"
      className="catalogue-detail-tabs"
      value={tab}
      onValueChange={onTabChange}
      items={datasetTabs.map(([value, label]) => ({
        value,
        label,
        content: value === tab ? children : null,
      }))}
    />
  );
}

export function DatasetDetailPage() {
  const { theme } = useTheme();
  const { pathname } = useLocation();
  const datasetId = pathname.split('/').filter(Boolean).at(-1) ?? '';
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedTab = searchParams.get('tab');
  const tab = datasetTabs.find(([value]) => value === requestedTab)?.[0] ?? 'overview';
  const setTab = (value: string) => {
    const next = new URLSearchParams(searchParams);
    next.set('tab', value);
    setSearchParams(next);
  };
  const [selectedWorksheetId, setSelectedWorksheetId] = useState('');
  const detail = useQuery({
    queryKey: ['catalogue-dataset', datasetId],
    queryFn: () => catalogueRequest<DatasetDetail>(`/datasets/${encodeURIComponent(datasetId)}`),
  });
  const versions = useQuery({
    queryKey: ['catalogue-versions', datasetId],
    queryFn: () =>
      catalogueRequest<DatasetVersionSummary[]>(
        `/datasets/${encodeURIComponent(datasetId)}/versions`,
      ),
    enabled: tab === 'versions',
  });
  const lineage = useQuery({
    queryKey: ['catalogue-lineage', datasetId],
    queryFn: () =>
      catalogueRequest<LineageItem[]>(`/datasets/${encodeURIComponent(datasetId)}/lineage`),
    enabled: tab === 'lineage',
  });
  const profileColumns = useMemo(
    () =>
      (detail.data?.columns ?? []).map((column) => ({
        original_name: column.original_name,
        worksheet_id: column.worksheet_id,
        missing_percent: column.missing_percent,
        distinct_count: column.distinct_count,
      })),
    [detail.data?.columns],
  );
  const [archiveMessage, setArchiveMessage] = useState('');
  const { session } = useIdentity();
  const queryClient = useQueryClient();
  const permissions = usePermissions();
  const archive = useMutation({
    mutationFn: () =>
      catalogueRequest(`/datasets/${encodeURIComponent(datasetId)}/archive`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
      }),
    onSuccess: () => {
      setArchiveMessage('Dataset archived and its active access grants were revoked.');
      void queryClient.invalidateQueries({ queryKey: ['catalogue-dataset', datasetId] });
    },
  });
  if (detail.isPending)
    return (
      <main className="catalogue-page">
        <p role="status">Loading dataset details…</p>
      </main>
    );
  if (detail.error || !detail.data)
    return (
      <main className="catalogue-page">
        <PageHeading
          eyebrow="B-02 · DATASET DETAIL"
          title="Dataset unavailable"
          description="This dataset may be restricted or no longer available."
        />
        <RequestAlert error={detail.error} />
        <Button asChild variant="secondary">
          <Link to="/catalogue">Back to catalogue</Link>
        </Button>
      </main>
    );
  const { dataset, columns, worksheets, profile } = detail.data;
  const selectedSheet = selectedWorksheetId || worksheets[0]?.id;
  const shownColumns = columns.filter((column) => column.worksheet_id === selectedSheet);
  const mayArchive = permissions.data?.permissions.includes('datasets:archive');
  const mayUploadVersion = permissions.data?.permissions.includes('datasets:upload');
  return (
    <main className="catalogue-page">
      <Link className="catalogue-back" to="/catalogue">
        <ArrowLeft size={15} />
        Data Catalogue
      </Link>
      <PageHeading
        eyebrow="B-02 · DATASET DETAIL"
        title={dataset.name}
        description={dataset.description}
        action={
          mayArchive || mayUploadVersion ? (
            <div className="catalogue-button-row">
              {mayUploadVersion && !dataset.archived_at && (
                <Button asChild variant="secondary">
                  <Link to={`/catalogue/upload?dataset_id=${encodeURIComponent(datasetId)}&step=1`}>
                    Upload new version
                  </Link>
                </Button>
              )}
              {mayArchive && !dataset.archived_at && (
                <Button
                  variant="secondary"
                  onClick={() => {
                    if (window.confirm('Archive this dataset and revoke its active grants?'))
                      archive.mutate();
                  }}
                >
                  Archive dataset
                </Button>
              )}
            </div>
          ) : undefined
        }
      />
      <RequestAlert error={archive.error} />
      {archiveMessage && (
        <p className="catalogue-success" role="status">
          {archiveMessage}
        </p>
      )}
      <div className="catalogue-detail-meta">
        <span>
          <strong>Category</strong>
          {dataset.category ?? 'Uncategorised'}
        </span>
        <span>
          <strong>Data Owner</strong>
          {dataset.owner}
        </span>
        <span>
          <strong>Authorisation</strong>
          <StatusPill value={dataset.authorisation_status} />
        </span>
        <span>
          <strong>Sensitivity</strong>
          <StatusPill value={dataset.sensitivity} />
        </span>
      </div>
      <DatasetDetailTabs tab={tab} onTabChange={setTab}>
        <section className="catalogue-detail-panel">
          {tab === 'overview' && (
            <div className="catalogue-overview-grid">
              <article>
                <p className="catalogue-eyebrow">SOURCE</p>
                <h2>{dataset.source_organisation}</h2>
                <p>{dataset.source_description}</p>
                {dataset.source_reference && <p>Reference: {dataset.source_reference}</p>}
                <p>
                  Extract date:{' '}
                  {dataset.extract_date ? formatDate(dataset.extract_date) : 'Not recorded'}
                </p>
              </article>
              <article>
                <p className="catalogue-eyebrow">LATEST PROFILE</p>
                <div className="catalogue-stat-grid">
                  <span>
                    <strong>{profile?.record_count.toLocaleString('en-ZA') ?? '—'}</strong>records
                  </span>
                  <span>
                    <strong>{profile?.worksheet_count ?? '—'}</strong>worksheets
                  </span>
                  <span>
                    <strong>{profile?.column_count ?? '—'}</strong>columns
                  </span>
                </div>
                <StatusPill value={profile?.structural_status ?? dataset.quality_status} />
              </article>
            </div>
          )}
          {tab === 'schema' && (
            <>
              <div className="catalogue-section-heading">
                <div>
                  <h2>Column schema</h2>
                  <p>
                    Column names, inferred types and summaries only. Cell values are not exposed
                    here.
                  </p>
                </div>
                <label className="catalogue-worksheet-filter">
                  <span>Worksheet</span>
                  <select
                    aria-label="Worksheet"
                    value={selectedSheet ?? ''}
                    onChange={(event) => setSelectedWorksheetId(event.currentTarget.value)}
                  >
                    {worksheets.map((sheet) => (
                      <option key={sheet.id} value={sheet.id}>
                        {sheet.sheet_name}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="catalogue-table-wrap">
                <table className="catalogue-table">
                  <thead>
                    <tr>
                      <th>Column</th>
                      <th>Type</th>
                      <th>Rows</th>
                      <th>Missing</th>
                      <th>Distinct</th>
                      <th>Sensitivity</th>
                      <th>Treatment</th>
                    </tr>
                  </thead>
                  <tbody>
                    {shownColumns.map((column) => (
                      <tr key={column.id}>
                        <td>
                          {column.original_name}
                          {column.profile?.sensitivity_suggestions.length ? (
                            <small>
                              Review:{' '}
                              {column.profile.sensitivity_suggestions
                                .join(', ')
                                .replaceAll('_', ' ')}
                            </small>
                          ) : null}
                        </td>
                        <td>{column.inferred_type}</td>
                        <td>{column.total_records.toLocaleString('en-ZA')}</td>
                        <td>
                          {column.missing_values.toLocaleString('en-ZA')} ({column.missing_percent}
                          %)
                        </td>
                        <td>{column.distinct_count.toLocaleString('en-ZA')}</td>
                        <td>
                          <StatusPill value={column.sensitivity} />
                        </td>
                        <td>{column.treatment}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
          {tab === 'quality' && (
            <>
              <h2>Structural quality profile</h2>
              <p>Business validation not yet assessed.</p>
              <div className="catalogue-stat-grid">
                <span>
                  <strong>{profile?.record_count.toLocaleString('en-ZA') ?? '—'}</strong>records
                </span>
                <span>
                  <strong>{profile?.column_count ?? '—'}</strong>columns
                </span>
                <span>
                  <strong>{profile?.findings.length ?? 0}</strong>findings shown
                </span>
              </div>
              <p>
                Excel errors found:{' '}
                {columns.reduce(
                  (sum, column) =>
                    sum +
                    Object.values(column.profile?.excel_errors ?? {}).reduce(
                      (count, value) => count + value,
                      0,
                    ),
                  0,
                )}
                . Detailed source cell contents are never returned.
              </p>
              <CatalogueProfileCharts
                columns={profileColumns}
                worksheets={worksheets}
                theme={theme}
              />
            </>
          )}
          {tab === 'lineage' &&
            (lineage.isPending ? (
              <p role="status">Loading lineage…</p>
            ) : lineage.error ? (
              <RequestAlert error={lineage.error} />
            ) : lineage.data?.length ? (
              <ol className="catalogue-lineage">
                {lineage.data.map((item) => (
                  <li key={item.id}>
                    <strong>{item.label}</strong>
                    <span>{item.node_type.replaceAll('_', ' ')}</span>
                  </li>
                ))}
              </ol>
            ) : (
              <CatalogueEmptyState
                icon="folder"
                title="No lineage steps yet"
                body="Version lineage is recorded when data is ingested and transformed."
              />
            ))}
          {tab === 'access' && (
            <>
              <h2>Authorisation and use</h2>
              <dl className="catalogue-definition-list">
                <div>
                  <dt>Permitted purpose</dt>
                  <dd>{dataset.permitted_purpose_name ?? 'Approved purpose recorded'}</dd>
                </div>
                <div>
                  <dt>Lawful basis</dt>
                  <dd>{dataset.lawful_basis?.replaceAll('_', ' ') ?? 'Not recorded'}</dd>
                </div>
                <div>
                  <dt>Current access</dt>
                  <dd>
                    {dataset.authorisation_status === 'approved' ||
                    dataset.authorisation_status === 'approved_with_conditions'
                      ? 'Restricted by the approved request and its validity dates'
                      : 'No analytical access until approval'}
                  </dd>
                </div>
                <div>
                  <dt>Authorisation reference</dt>
                  <dd>{dataset.authorisation?.reference || 'Not recorded'}</dd>
                </div>
                <div>
                  <dt>Valid from</dt>
                  <dd>{formatDate(dataset.authorisation?.valid_from ?? '')}</dd>
                </div>
                <div>
                  <dt>Valid until</dt>
                  <dd>{formatDate(dataset.authorisation?.valid_until ?? '')}</dd>
                </div>
                <div>
                  <dt>Student access</dt>
                  <dd>
                    {dataset.authorisation?.student_access.replaceAll('_', ' ') ?? 'Not recorded'}
                  </dd>
                </div>
                <div>
                  <dt>Access conditions</dt>
                  <dd>
                    {dataset.authorisation?.conditions || 'No additional conditions recorded'}
                  </dd>
                </div>
              </dl>
              <p className="catalogue-note">
                This catalogue view contains metadata only. It does not provide a file download or
                expose source records.
              </p>
              {detail.data.authorisation_evidence && (
                <p className="catalogue-note">
                  Scanned evidence attached: {detail.data.authorisation_evidence.filename} ·{' '}
                  {formatBytes(detail.data.authorisation_evidence.file_size)}
                </p>
              )}
            </>
          )}
          {tab === 'versions' &&
            (versions.isPending ? (
              <p role="status">Loading versions…</p>
            ) : versions.error ? (
              <RequestAlert error={versions.error} />
            ) : (
              <div className="catalogue-version-list">
                {versions.data?.map((version) => (
                  <article key={version.id}>
                    <div>
                      <strong>Version {version.version_number}</strong>
                      <span>{version.original_filename}</span>
                      <span>Uploaded by: {version.uploaded_by ?? 'Not recorded'}</span>
                      <span>
                        Records: {version.record_count?.toLocaleString('en-ZA') ?? 'Not recorded'}
                      </span>
                      <span>Extract date: {formatDate(version.extract_date ?? '')}</span>
                      {version.sha256 && (
                        <small className="catalogue-checksum">SHA-256: {version.sha256}</small>
                      )}
                    </div>
                    <div>
                      <StatusPill value={version.validation_status} />
                      {version.authorisation_status && (
                        <span>
                          Authorisation: <StatusPill value={version.authorisation_status} />
                        </span>
                      )}
                      {version.publication_status && (
                        <span>
                          Publication: <StatusPill value={version.publication_status} />
                        </span>
                      )}
                      <span>{formatDate(version.uploaded_at)}</span>
                      <small>
                        {formatBytes(version.file_size)} · {version.file_format.toUpperCase()}
                      </small>
                    </div>
                  </article>
                ))}
              </div>
            ))}
          {tab === 'usage' && (
            <CatalogueEmptyState
              icon="folder"
              title="Usage information is not available yet"
              body="Dataset usage will appear when analytical workflows record it. No usage records are currently provided by this service."
            />
          )}
          {tab === 'activity' && (
            <p>
              Dataset submission and authorisation events are retained in the restricted audit
              record.
            </p>
          )}
        </section>
      </DatasetDetailTabs>
    </main>
  );
}

export function MyDatasetsPage() {
  const mine = useQuery({
    queryKey: ['my-datasets'],
    queryFn: () => catalogueRequest<Array<CatalogueItem>>('/my-datasets'),
  });
  return (
    <main className="catalogue-page">
      <PageHeading
        eyebrow="B-02 · YOUR WORK"
        title="My datasets"
        description="Track submissions and dataset versions connected to your account."
        action={
          <Button asChild>
            <Link to="/catalogue/upload?step=1">
              <UploadCloud size={16} />
              Upload dataset
            </Link>
          </Button>
        }
      />
      {mine.isPending ? (
        <p role="status">Loading your datasets…</p>
      ) : mine.error ? (
        <RequestAlert error={mine.error} />
      ) : mine.data?.length ? (
        <div className="catalogue-table-wrap">
          <table className="catalogue-table">
            <thead>
              <tr>
                <th>Dataset</th>
                <th>Authorisation</th>
                <th>Quality</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody>
              {mine.data.map((item) => (
                <tr key={item.id}>
                  <td>
                    <Link to={`/catalogue/${item.id}`}>{item.name}</Link>
                  </td>
                  <td>
                    <StatusPill value={item.authorisation_status} />
                  </td>
                  <td>
                    <StatusPill value={item.quality_status} />
                  </td>
                  <td>{formatDate(item.updated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <CatalogueEmptyState
          title="No submissions yet"
          body="Your dataset submissions and Data Owner decisions will be listed here."
          action={
            <Button asChild variant="secondary">
              <Link to="/catalogue/upload?step=1">Start an upload</Link>
            </Button>
          }
        />
      )}
    </main>
  );
}

export function AuthorisationQueuePage() {
  const [queueParams, setQueueParams] = useSearchParams();
  const requestedStatus = queueParams.get('status') ?? 'pending';
  const statusFilter = ['pending', 'approved', 'approved_with_conditions', 'changes_requested',
    'rejected', 'expiring_30d', 'all'].includes(requestedStatus) ? requestedStatus : 'pending';
  const setStatusFilter = (value: string) => {
    const next = new URLSearchParams(queueParams);
    next.set('status', value);
    setQueueParams(next, { replace: true });
  };
  const queueLocation = useLocation();
  const [evidenceError, setEvidenceError] = useState('');
  const queue = useQuery({
    queryKey: ['catalogue-authorisations', statusFilter],
    queryFn: () =>
      catalogueRequest<QueueItem[]>(`/authorisations?status=${encodeURIComponent(statusFilter)}`),
  });
  const queryClient = useQueryClient();
  const { session } = useIdentity();
  const [activeId, setActiveId] = useState('');
  const [comments, setComments] = useState<Record<string, string>>({});
  const [conditions, setConditions] = useState<Record<string, string>>({});
  const decision = useMutation({
    mutationFn: ({ id, value }: { id: string; value: string }) =>
      catalogueRequest(`/authorisations/${encodeURIComponent(id)}/decision`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
        body: { decision: value, comments: comments[id] ?? '', conditions: conditions[id] ?? '' },
      }),
    onSuccess: () => {
      setActiveId('');
      void queryClient.invalidateQueries({ queryKey: ['catalogue-authorisations'] });
      void queryClient.invalidateQueries({ queryKey: ['catalogue-datasets'] });
      void queryClient.invalidateQueries({ queryKey: ['workspace-documents'] });
      void queryClient.invalidateQueries({ queryKey: ['workspace-performance'] });
    },
  });
  useEffect(() => {
    if (queue.data && queueLocation.hash.startsWith('#request-')) {
      document.getElementById(queueLocation.hash.slice(1))?.scrollIntoView?.({ block: 'center' });
    }
  }, [queue.data, queueLocation.hash]);
  return (
    <main className="catalogue-page">
      <PageHeading
        eyebrow="B-09 · GOVERNANCE"
        title="Authorisation requests"
        description="Review dataset purpose, lawful basis, conditions and supporting evidence before recording a decision."
      />
      <RequestAlert error={queue.error ?? decision.error} />
      {evidenceError && <p role="alert">{evidenceError}</p>}
      <label className="catalogue-filter">
        <span>Queue status</span>
        <select
          value={statusFilter}
          onChange={(event) => setStatusFilter(event.currentTarget.value)}
        >
          <option value="pending">Pending</option>
          <option value="approved">Approved</option>
          <option value="approved_with_conditions">Approved with conditions</option>
          <option value="changes_requested">Changes requested</option>
          <option value="rejected">Rejected</option>
          <option value="expiring_30d">Expiring in 30 days</option>
          <option value="all">All</option>
        </select>
      </label>
      {queue.isPending ? (
        <p role="status">Loading authorisation requests…</p>
      ) : queue.data?.length ? (
        <div className="catalogue-queue-list">
          {queue.data.map((item) => (
            <article className="catalogue-queue-card" key={item.id} id={`request-${item.id}`}>
              <header>
                <div>
                  <p className="catalogue-eyebrow">REQUEST {item.reference}</p>
                  <h2>
                    <Link to={`/catalogue/${item.dataset_id}`}>{item.dataset_name}</Link>
                  </h2>
                  <p>
                    Submitted by {item.requester} · {formatDate(item.submitted_at)}
                  </p>
                </div>
                <StatusPill value={item.status} />
              </header>
              <dl className="catalogue-definition-list">
                <div>
                  <dt>Data Owner</dt>
                  <dd>{item.owner}</dd>
                </div>
                <div>
                  <dt>Lawful basis</dt>
                  <dd>{item.lawful_basis.replaceAll('_', ' ')}</dd>
                </div>
                <div>
                  <dt>Validity</dt>
                  <dd>
                    {formatDate(item.valid_from)} to {formatDate(item.valid_until)}
                  </dd>
                </div>
                <div>
                  <dt>Student access</dt>
                  <dd>{item.student_access.replaceAll('_', ' ')}</dd>
                </div>
                <div>
                  <dt>Sensitivity</dt>
                  <dd>{item.dataset_sensitivity.replaceAll('_', ' ')}</dd>
                </div>
                <div>
                  <dt>Records and waiting</dt>
                  <dd>
                    {item.record_count.toLocaleString('en-ZA')} · {item.waiting_days} days
                  </dd>
                </div>
              </dl>
              {item.evidence?.scan_status === 'passed' && (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setEvidenceError('');
                    void saveAuthorisationEvidence(item.id, item.evidence!.filename).catch(() =>
                      setEvidenceError('The evidence attachment could not be downloaded.'),
                    );
                  }}
                >
                  View scanned approval PDF
                </Button>
              )}
              {item.conditions && (
                <p className="catalogue-note">
                  <strong>Requested conditions:</strong> {item.conditions}
                </p>
              )}
              {item.can_decide ? (
                <>
                  <button
                    className="catalogue-secondary-action"
                    aria-expanded={activeId === item.id}
                    onClick={() => setActiveId(activeId === item.id ? '' : item.id)}
                  >
                    {activeId === item.id ? 'Close decision form' : 'Review and decide'}
                  </button>
                  {activeId === item.id && (
                    <div className="catalogue-decision-form">
                      <label>
                        <span>Decision comments</span>
                        <textarea
                          rows={3}
                          minLength={5}
                          value={comments[item.id] ?? ''}
                          onChange={(event) => {
                            const value = event.currentTarget.value;
                            setComments((values) => ({
                              ...values,
                              [item.id]: value,
                            }));
                          }}
                        />
                      </label>
                      <label>
                        <span>Approval conditions, if applicable</span>
                        <textarea
                          rows={2}
                          value={conditions[item.id] ?? ''}
                          onChange={(event) => {
                            const value = event.currentTarget.value;
                            setConditions((values) => ({
                              ...values,
                              [item.id]: value,
                            }));
                          }}
                        />
                      </label>
                      <div className="catalogue-button-row">
                        <Button
                          variant="secondary"
                          disabled={
                            (comments[item.id] ?? '').trim().length < 5 || decision.isPending
                          }
                          onClick={() =>
                            decision.mutate({ id: item.id, value: 'changes_requested' })
                          }
                        >
                          Request changes
                        </Button>
                        <Button
                          variant="secondary"
                          disabled={
                            (comments[item.id] ?? '').trim().length < 5 || decision.isPending
                          }
                          onClick={() => decision.mutate({ id: item.id, value: 'rejected' })}
                        >
                          Reject
                        </Button>
                        <Button
                          variant="secondary"
                          disabled={
                            (comments[item.id] ?? '').trim().length < 5 ||
                            !conditions[item.id]?.trim() ||
                            decision.isPending
                          }
                          onClick={() =>
                            decision.mutate({ id: item.id, value: 'approved_with_conditions' })
                          }
                        >
                          Approve with conditions
                        </Button>
                        <Button
                          disabled={
                            (comments[item.id] ?? '').trim().length < 5 || decision.isPending
                          }
                          onClick={() => decision.mutate({ id: item.id, value: 'approved' })}
                        >
                          Approve
                        </Button>
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <p className="catalogue-note">
                  Read-only queue access. Only the assigned Data Owner can record a decision.
                </p>
              )}
            </article>
          ))}
        </div>
      ) : (
        <CatalogueEmptyState
          icon="shield"
          title="No requests are waiting"
          body="New dataset authorisation requests assigned to your role will appear here."
        />
      )}
    </main>
  );
}

export function CollectionsPage() {
  const queryClient = useQueryClient();
  const { session } = useIdentity();
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [error, setError] = useState<unknown>(null);
  const collections = useQuery({
    queryKey: ['catalogue-collections'],
    queryFn: () =>
      catalogueRequest<
        Array<{
          id: string;
          name: string;
          description: string;
          dataset_count: number;
          created_at: string;
        }>
      >('/collections'),
  });
  async function createCollection(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await catalogueRequest('/collections', {
        method: 'POST',
        csrfToken: session?.csrf_token,
        body: { name, description },
      });
      setName('');
      setDescription('');
      await queryClient.invalidateQueries({ queryKey: ['catalogue-collections'] });
    } catch (caught) {
      setError(caught);
    }
  }
  return (
    <main className="catalogue-page">
      <PageHeading
        eyebrow="B-01 · YOUR LIBRARY"
        title="Collections"
        description="Group approved catalogue entries for repeat analysis and review."
      />
      <RequestAlert error={error ?? collections.error} />
      <form
        className="catalogue-collection-form"
        onSubmit={(event) => void createCollection(event)}
      >
        <label>
          <span>Collection name</span>
          <input
            required
            minLength={2}
            maxLength={160}
            value={name}
            onChange={(event) => setName(event.currentTarget.value)}
          />
        </label>
        <label>
          <span>Description</span>
          <input
            maxLength={2000}
            value={description}
            onChange={(event) => setDescription(event.currentTarget.value)}
          />
        </label>
        <Button type="submit" disabled={!name.trim()}>
          Create collection
        </Button>
      </form>
      {collections.isPending ? (
        <p role="status">Loading collections…</p>
      ) : collections.data?.length ? (
        <div className="catalogue-collection-grid">
          {collections.data.map((item) => (
            <article key={item.id}>
              <FolderOpen size={21} />
              <h2>{item.name}</h2>
              <p>{item.description || 'No description provided.'}</p>
              <span>{item.dataset_count} datasets</span>
            </article>
          ))}
        </div>
      ) : (
        <CatalogueEmptyState
          icon="folder"
          title="No collections yet"
          body="Create a collection above to organise approved datasets."
        />
      )}
    </main>
  );
}

export function CatalogueUploadDraftsPage() {
  const uploads = useQuery({
    queryKey: ['catalogue-upload-drafts'],
    queryFn: () => catalogueRequest<UploadSession[]>('/uploads'),
  });
  const drafts = (uploads.data ?? []).filter(
    (upload) => !['submitted', 'cancelled', 'expired'].includes(upload.status),
  );
  const stepNames = [
    'Upload file',
    'Select worksheets',
    'Map columns',
    'Access and sensitivity',
    'Review',
  ];

  return (
    <main className="catalogue-page">
      <PageHeading
        eyebrow="B-04 · CONTROLLED INGESTION"
        title="My upload drafts"
        description="Resume an upload you started with this account. Drafts are private to their uploader."
        action={
          <Button asChild>
            <Link to="/catalogue/upload?step=1">
              <UploadCloud size={16} aria-hidden="true" />
              Upload data
            </Link>
          </Button>
        }
      />
      {uploads.isPending && (
        <p className="catalogue-loading" role="status">
          Loading your uploads…
        </p>
      )}
      {uploads.isError && <RequestAlert error={uploads.error} />}
      {!uploads.isPending && !uploads.isError && drafts.length === 0 && (
        <CatalogueEmptyState
          icon="folder"
          title="No saved uploads"
          body="Uploads you start or save will appear here. Sign in with the same account that created the upload to resume it."
          action={
            <Link className="catalogue-open-link" to="/catalogue/upload?step=1">
              Start an upload
            </Link>
          }
        />
      )}
      {drafts.length > 0 && (
        <section className="catalogue-queue-list" aria-label="Saved uploads">
          {drafts.map((upload) => (
            <article className="catalogue-queue-card catalogue-upload-draft-card" key={upload.id}>
              <header>
                <div>
                  <p className="catalogue-eyebrow">SAVED UPLOAD</p>
                  <h2>{upload.filename}</h2>
                  <p>
                    {formatBytes(upload.file_size)} · Step {upload.current_step} of 5 ·{' '}
                    {stepNames[upload.current_step - 1] ?? 'Upload file'}
                  </p>
                </div>
                <StatusPill value={upload.status} />
              </header>
              <div className="catalogue-upload-draft-actions">
                <span>Session expires {formatDate(upload.expires_at)}</span>
                <Button asChild>
                  <Link
                    to={`/catalogue/upload?upload_id=${encodeURIComponent(upload.id)}&step=${upload.current_step}`}
                  >
                    <FileText size={16} aria-hidden="true" />
                    Resume draft
                  </Link>
                </Button>
              </div>
            </article>
          ))}
        </section>
      )}
    </main>
  );
}

export function CatalogueUploadPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<unknown>(null);
  const [success, setSuccess] = useState('');
  const [draftSaveStatus, setDraftSaveStatus] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle');
  const [savingDraft, setSavingDraft] = useState(false);
  const [selectedSheets, setSelectedSheets] = useState<number[]>([]);
  const [headerRows, setHeaderRows] = useState<Record<number, number>>({});
  const [draft, setDraft] = useState<WizardDraft>(blankDraft);
  const hydratedUploadId = useRef<string | null>(null);
  const [mappingSuggestions, setMappingSuggestions] = useState<Record<string, string>>({});
  const [templateCode, setTemplateCode] = useState('');
  const [templateName, setTemplateName] = useState('');
  const [templateCategory, setTemplateCategory] = useState('generic');
  const [bulkSensitivity, setBulkSensitivity] = useState('');
  const [bulkTreatment, setBulkTreatment] = useState('');
  const [evidenceFile, setEvidenceFile] = useState<File | null>(null);
  const [submitted, setSubmitted] = useState<{ dataset_id: string; version_number: number } | null>(
    null,
  );
  const uploadId = searchParams.get('upload_id');
  const datasetId = searchParams.get('dataset_id');
  const urlStep = Math.max(1, Math.min(5, Number(searchParams.get('step') || '1')));
  const [step, setStep] = useState(urlStep);
  const { session } = useIdentity();
  const permissions = usePermissions();
  const queryClient = useQueryClient();
  const uploadQuery = useQuery({
    queryKey: ['catalogue-upload', uploadId],
    queryFn: () => catalogueRequest<UploadSession>(`/uploads/${encodeURIComponent(uploadId!)}`),
    enabled: Boolean(uploadId),
  });
  const categories = useQuery({
    queryKey: ['catalogue-categories'],
    queryFn: () => catalogueRequest<Category[]>('/categories'),
    enabled: step >= 4,
    staleTime: 60_000,
  });
  const purposes = useQuery({
    queryKey: ['catalogue-purposes'],
    queryFn: () => catalogueRequest<Purpose[]>('/purposes'),
    enabled: step >= 4,
    staleTime: 60_000,
  });
  const owners = useQuery({
    queryKey: ['catalogue-owners'],
    queryFn: () => catalogueRequest<DataOwner[]>('/owners'),
    enabled: step >= 4,
    staleTime: 60_000,
  });
  const templates = useQuery({
    queryKey: ['catalogue-mapping-templates'],
    queryFn: () => catalogueRequest<MappingTemplate[]>('/mapping-templates'),
    enabled: step >= 3,
    staleTime: 60_000,
  });
  const financialYears = useQuery({
    queryKey: ['financial-years'],
    queryFn: () => identityRequest<FinancialYearOption[]>('/reporting/financial-years'),
    enabled: step >= 4,
    staleTime: 60_000,
  });
  const reportingPeriods = useQuery({
    queryKey: ['catalogue-reporting-periods', draft.source.financial_year_id],
    queryFn: () =>
      identityRequest<ReportingPeriodOption[]>(
        `/reporting/periods?financial_year_id=${encodeURIComponent(draft.source.financial_year_id)}`,
      ),
    enabled: step >= 4 && Boolean(draft.source.financial_year_id),
    staleTime: 60_000,
  });
  const versionTarget = useQuery({
    queryKey: ['catalogue-version-target', datasetId],
    queryFn: () => catalogueRequest<DatasetDetail>(`/datasets/${encodeURIComponent(datasetId!)}`),
    enabled: Boolean(datasetId && !uploadId),
    staleTime: 60_000,
  });
  const upload = uploadQuery.data;
  const uploadWorksheets = upload?.worksheets;
  const canAutosaveDraft = Boolean(
    uploadId &&
      upload?.id === uploadId &&
      hydratedUploadId.current === uploadId &&
      ['scanned', 'profiled'].includes(upload?.status ?? ''),
  );
  const profile = upload?.draft_data?.profile as ProfileResponse | undefined;
  const chosenTemplate = templates.data?.find(
    (template) => template.id === draft.mapping.template_id,
  );
  const syntheticTestMode = draft.authorisation.synthetic_test_mode === 'true';
  const selectedPurpose = purposes.data?.find(
    (purpose) => purpose.id === draft.authorisation.purpose_id,
  );
  const submissionBlockers: string[] = [];
  if (
    syntheticTestMode &&
    (!import.meta.env.DEV || selectedPurpose?.code !== 'synthetic_development_qa')
  )
    submissionBlockers.push(
      'Synthetic test mode is available only in local development with the synthetic development purpose.',
    );
  if (!draft.overview.name.trim()) submissionBlockers.push('Enter a dataset name.');
  if (!draft.overview.category_id) submissionBlockers.push('Choose a dataset category.');
  if (!draft.overview.owner_user_id) submissionBlockers.push('Assign a Data Owner.');
  if (!draft.overview.description.trim()) submissionBlockers.push('Enter a dataset description.');
  if (!draft.source.source_organisation.trim())
    submissionBlockers.push('Enter the source organisation.');
  if (!draft.source.source_description.trim())
    submissionBlockers.push('Enter the source description.');
  if (!draft.authorisation.purpose_id) submissionBlockers.push('Choose an approved data purpose.');
  if (!syntheticTestMode && !draft.authorisation.reference.trim())
    submissionBlockers.push('Enter the genuine authorisation reference.');
  if (!syntheticTestMode && (!draft.authorisation.valid_from || !draft.authorisation.valid_until))
    submissionBlockers.push('Enter both authorisation validity dates.');
  else if (
    !syntheticTestMode &&
    (draft.authorisation.valid_until < draft.authorisation.valid_from ||
      draft.authorisation.valid_until < new Date().toISOString().slice(0, 10))
  )
    submissionBlockers.push('Use valid authorisation dates that have not expired.');
  if (!draft.source.financial_year_id || !draft.source.reporting_period_id)
    submissionBlockers.push('Choose the financial year and reporting period.');
  if (!syntheticTestMode && upload?.draft_data.evidence?.scan_status !== 'passed')
    submissionBlockers.push('Attach an authorisation evidence PDF that passed the malware scan.');
  if (!syntheticTestMode && draft.authorisation.uploader_declaration !== 'true')
    submissionBlockers.push('Confirm the declaration only if it is true.');
  const profileColumns =
    profile?.sheets.flatMap((sheet) =>
      sheet.columns.map((column) => ({
        key: `${sheet.worksheet_index}:${column.position}`,
        name: column.original_name,
      })),
    ) ?? [];
  const unclassifiedColumns = profileColumns.filter(
    ({ key }) =>
      !draft.sensitivity.classifications[key] ||
      draft.sensitivity.classifications[key] === 'unclassified',
  ).length;
  if (unclassifiedColumns && !syntheticTestMode)
    submissionBlockers.push(
      `Classify the sensitivity of all columns; ${unclassifiedColumns} remain unclassified.`,
    );
  const untreatedColumns = profileColumns.filter(
    ({ key }) => !draft.sensitivity.treatments[key],
  ).length;
  if (untreatedColumns && !syntheticTestMode)
    submissionBlockers.push(`Choose a treatment for all columns; ${untreatedColumns} remain.`);
  if (chosenTemplate) {
    const requiredFields = chosenTemplate.fields
      .filter(
        (field) =>
          field.required && !['financial_year', 'reporting_period'].includes(field.canonical_field),
      )
      .map((field) => field.canonical_field);
    const sheetsWithMissingFields =
      profile?.sheets.flatMap((sheet) => {
        if (isSummaryWorksheet(sheet.worksheet_name)) return [];
        const prefix = `${sheet.worksheet_index}:`;
        const sheetMappings = Object.entries(draft.mapping.values).filter(
          ([key, value]) => key.startsWith(prefix) && value,
        );
        const mappedValues = sheetMappings.map(([, value]) => value!);
        const mappedFields = new Set(mappedValues);
        const missingFields = requiredFields.filter((field) => !mappedFields.has(field));
        const duplicates = [
          ...new Set(
            mappedValues.filter(
              (value, index) =>
                !['period_target', 'period_actual'].includes(value) &&
                mappedValues.indexOf(value) !== index,
            ),
          ),
        ];
        return [
          ...(missingFields.length
            ? [`${sheet.worksheet_name}: missing ${missingFields.join(', ')}`]
            : []),
          ...(duplicates.length
            ? [`${sheet.worksheet_name}: duplicate mappings for ${duplicates.join(', ')}`]
            : []),
        ];
      }) ?? [];
    if (sheetsWithMissingFields.length)
      submissionBlockers.push(`Fix worksheet mappings: ${sheetsWithMissingFields.join('; ')}.`);
  }
  const csvPreviewSheet = profile?.sheets.find((sheet) => sheet.worksheet_index === 0);
  const csvPreviewMappings = Object.fromEntries(
    Object.entries(draft.mapping.values).flatMap(([key, canonicalField]) => {
      const [sheetIndex, position] = key.split(':').map(Number);
      return sheetIndex === (csvPreviewSheet?.worksheet_index ?? 0) && canonicalField
        ? [[position, canonicalField] as const]
        : [];
    }),
  );

  useEffect(() => {
    if (!upload || hydratedUploadId.current === upload.id) return;
    hydratedUploadId.current = upload.id;
    const saved = upload.draft_data ?? {};
    setDraft({
      overview: { ...blankDraft.overview, ...(saved.overview ?? {}) },
      source: { ...blankDraft.source, ...(saved.source ?? {}) },
      authorisation: { ...blankDraft.authorisation, ...(saved.authorisation ?? {}) },
      mapping: {
        ...blankDraft.mapping,
        ...(saved.mapping ?? {}),
        values: { ...(saved.mapping?.values ?? {}) },
      },
      sensitivity: {
        ...blankDraft.sensitivity,
        ...(saved.sensitivity ?? {}),
        classifications: { ...(saved.sensitivity?.classifications ?? {}) },
        treatments: { ...(saved.sensitivity?.treatments ?? {}) },
      },
    });
  }, [upload]);

  useEffect(() => {
    if (!uploadWorksheets) return;
    setSelectedSheets(
      uploadWorksheets.filter((sheet) => sheet.selected).map((sheet) => sheet.sheet_index),
    );
    setHeaderRows(
      Object.fromEntries(
        uploadWorksheets
          .filter((sheet) => sheet.header_row)
          .map((sheet) => [sheet.sheet_index, sheet.header_row as number]),
      ),
    );
  }, [uploadWorksheets]);

  useEffect(() => {
    const target = versionTarget.data?.dataset;
    if (!target || uploadId) return;
    setDraft((current) => ({
      ...current,
      overview: {
        ...current.overview,
        name: target.name,
        description: target.description,
        category_id: target.category_id,
        owner_user_id: target.owner_user_id,
      },
      source: {
        ...current.source,
        source_organisation: target.source_organisation,
        source_description: target.source_description,
        source_reference: target.source_reference ?? '',
        financial_year_id: target.financial_year_id ?? '',
        reporting_period_id: target.reporting_period_id ?? '',
      },
      authorisation: {
        ...current.authorisation,
        purpose_id: target.permitted_purpose_id ?? '',
        lawful_basis: target.lawful_basis ?? 'public_function',
        valid_from: target.authorisation?.valid_from ?? '',
        valid_until: target.authorisation?.valid_until ?? '',
      },
    }));
  }, [versionTarget.data, uploadId]);

  const setRoute = (nextStep: number, id = uploadId) => {
    const params = new URLSearchParams({ step: String(nextStep) });
    if (id) params.set('upload_id', id);
    if (datasetId) params.set('dataset_id', datasetId);
    setStep(nextStep);
    setSearchParams(params, { replace: true });
  };
  const saveDraft = useCallback(async (nextStep: number, refreshDraftLists = true) => {
    if (!uploadId) return;
    const draftData = {
      overview: draft.overview,
      source: draft.source,
      authorisation: draft.authorisation,
      mapping: draft.mapping,
      sensitivity: draft.sensitivity,
    };
    await catalogueRequest(`/uploads/${encodeURIComponent(uploadId)}/draft`, {
      method: 'PUT',
      csrfToken: session?.csrf_token,
      body: { current_step: nextStep, draft_data: draftData },
    });
    if (refreshDraftLists) {
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload', uploadId] });
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload-drafts'] });
    }
  }, [draft, queryClient, session?.csrf_token, uploadId]);

  useEffect(() => {
    if (!canAutosaveDraft) return;
    const timer = window.setTimeout(() => {
      setDraftSaveStatus('saving');
      void saveDraft(step, false)
        .then(() => setDraftSaveStatus('saved'))
        .catch((caught) => {
          setDraftSaveStatus('error');
          setError(caught);
        });
    }, 700);
    return () => window.clearTimeout(timer);
  }, [canAutosaveDraft, draft, saveDraft, step]);

  const saveCurrentDraft = async () => {
    setError(null);
    setSuccess('');
    setSavingDraft(true);
    try {
      await saveDraft(step);
      setSuccess('Draft saved. You can return to this upload and continue later.');
    } catch (caught) {
      setError(caught);
    } finally {
      setSavingDraft(false);
    }
  };
  const setText = (section: 'overview' | 'source' | 'authorisation', key: string, value: string) =>
    setDraft((current) => ({ ...current, [section]: { ...current[section], [key]: value } }));

  async function beginUpload() {
    if (!selectedFile || !session?.csrf_token) return;
    setError(null);
    setSuccess('');
    setProgress(0);
    if (selectedFile.size > 100 * 1024 * 1024) {
      setError(new Error('The selected file exceeds the 100 MiB upload limit.'));
      return;
    }
    if (!/\.(csv|xlsx)$/i.test(selectedFile.name)) {
      setError(new Error('Choose a .csv or .xlsx file.'));
      return;
    }
    try {
      const created = uploadId
        ? await catalogueRequest<UploadSession>(`/uploads/${encodeURIComponent(uploadId)}`)
        : await catalogueRequest<UploadSession>('/uploads', {
            method: 'POST',
            csrfToken: session.csrf_token,
            headers: { 'Idempotency-Key': crypto.randomUUID() },
            body: {
              filename: selectedFile.name,
              file_size: selectedFile.size,
              dataset_id: datasetId,
            },
          });
      if (created.filename !== selectedFile.name || created.file_size !== selectedFile.size)
        throw new Error('Choose the same file that started this saved upload.');
      setRoute(1, created.id);
      const missing = new Set(created.missing_chunks);
      for (let index = 0; index < created.total_chunks; index += 1) {
        if (!missing.has(index)) continue;
        const start = index * created.chunk_size;
        const slice = selectedFile.slice(
          start,
          Math.min(selectedFile.size, start + created.chunk_size),
        );
        await uploadCatalogueChunk(
          `/uploads/${encodeURIComponent(created.id)}/chunks/${index}`,
          slice,
          session.csrf_token,
        );
        setProgress(Math.round(((index + 1) / created.total_chunks) * 75));
      }
      setProgress(80);
      const completed = await catalogueRequest<UploadSession>(
        `/uploads/${encodeURIComponent(created.id)}/complete`,
        { method: 'POST', csrfToken: session.csrf_token },
      );
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload', created.id] });
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload-drafts'] });
      setProgress(100);
      if (completed.status === 'scanned') {
        setSuccess('File uploaded, scanned and ready for worksheet selection.');
        setRoute(2, created.id);
      } else
        setSuccess(
          'The file is stored in quarantine. A configured ClamAV scanner must pass it before you can continue.',
        );
    } catch (caught) {
      setError(caught);
      setProgress(0);
      if (uploadId)
        await queryClient.invalidateQueries({ queryKey: ['catalogue-upload', uploadId] });
    }
  }

  async function retryScan() {
    if (!uploadId || !session?.csrf_token) return;
    setError(null);
    try {
      const result = await catalogueRequest<UploadSession>(
        `/uploads/${encodeURIComponent(uploadId)}/retry-scan`,
        { method: 'POST', csrfToken: session.csrf_token },
      );
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload', uploadId] });
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload-drafts'] });
      if (result.status === 'scanned') setRoute(2, uploadId);
    } catch (caught) {
      setError(caught);
    }
  }

  async function cancelCurrentUpload() {
    if (!uploadId || !session?.csrf_token) return;
    setError(null);
    try {
      await catalogueRequest(`/uploads/${encodeURIComponent(uploadId)}`, {
        method: 'DELETE',
        csrfToken: session.csrf_token,
      });
      setSelectedFile(null);
      setProgress(0);
      setRoute(1, null);
      setSuccess('The upload was cancelled and its temporary files were removed.');
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload', uploadId] });
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload-drafts'] });
    } catch (caught) {
      setError(caught);
    }
  }

  async function profileWorksheets() {
    if (!uploadId || !session?.csrf_token) return;
    setError(null);
    try {
      await catalogueRequest(`/uploads/${encodeURIComponent(uploadId)}/worksheets`, {
        method: 'PUT',
        csrfToken: session.csrf_token,
        body: { selected_sheet_indexes: selectedSheets, header_rows: headerRows },
      });
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload', uploadId] });
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload-drafts'] });
      setRoute(3, uploadId);
    } catch (caught) {
      setError(caught);
    }
  }

  async function applyMappingSuggestions(templateId: string) {
    setDraft((current) => ({
      ...current,
      mapping: { ...current.mapping, template_id: templateId, values: {} },
    }));
    setMappingSuggestions({});
    if (!uploadId || !templateId) return;
    try {
      const suggestions = await catalogueRequest<{
        sheets: Array<{
          worksheet_index: number;
          mappings: Array<{
            source_column: string;
            canonical_field: string | null;
            status: string;
          }>;
        }>;
      }>(
        `/uploads/${encodeURIComponent(uploadId)}/mapping-suggestions?template_id=${encodeURIComponent(templateId)}`,
      );
      const values: Record<string, string> = {};
      const suggested: Record<string, string> = {};
      for (const sheet of suggestions.sheets)
        for (const item of sheet.mappings) {
          const column = profile?.sheets
            .find((entry) => entry.worksheet_index === sheet.worksheet_index)
            ?.columns.find((entry) => entry.original_name === item.source_column);
          if (!column || !item.canonical_field) continue;
          const key = `${sheet.worksheet_index}:${column.position}`;
          values[key] = item.canonical_field;
          suggested[key] = item.canonical_field;
        }
      setDraft((current) => ({ ...current, mapping: { ...current.mapping, values } }));
      setMappingSuggestions(suggested);
    } catch (caught) {
      setError(caught);
    }
  }

  async function saveMappingTemplate() {
    if (!chosenTemplate || !profile || !session?.csrf_token) return;
    setError(null);
    try {
      const fields = chosenTemplate.fields.map((field) => {
        const aliases = profile.sheets.filter((sheet) => !isSummaryWorksheet(sheet.worksheet_name)).flatMap((sheet) =>
          sheet.columns
            .filter(
              (column) =>
                draft.mapping.values[`${sheet.worksheet_index}:${column.position}`] ===
                field.canonical_field,
            )
            .map((column) => column.original_name),
        );
        return { ...field, aliases: [...new Set([...field.aliases, ...aliases])] };
      });
      await catalogueRequest('/mapping-templates', {
        method: 'POST',
        csrfToken: session.csrf_token,
        body: {
          code: templateCode
            .trim()
            .toLowerCase()
            .replace(/[^a-z0-9]+/g, '_'),
          category: templateCategory,
          name: templateName.trim(),
          fields,
        },
      });
      setSuccess('A new mapping template was saved with the confirmed column aliases.');
      await queryClient.invalidateQueries({ queryKey: ['catalogue-mapping-templates'] });
    } catch (caught) {
      setError(caught);
    }
  }

  async function saveMappingTemplateVersion() {
    if (!chosenTemplate || !profile || !templateName.trim() || !session?.csrf_token) return;
    setError(null);
    try {
      const fields = chosenTemplate.fields.map((field) => {
        const aliases = profile.sheets.filter((sheet) => !isSummaryWorksheet(sheet.worksheet_name)).flatMap((sheet) =>
          sheet.columns
            .filter(
              (column) =>
                draft.mapping.values[`${sheet.worksheet_index}:${column.position}`] ===
                field.canonical_field,
            )
            .map((column) => column.original_name),
        );
        return { ...field, aliases: [...new Set([...field.aliases, ...aliases])] };
      });
      await catalogueRequest(
        `/mapping-templates/${encodeURIComponent(chosenTemplate.id)}/versions`,
        {
          method: 'POST',
          csrfToken: session.csrf_token,
          body: { category: templateCategory, name: templateName.trim(), fields },
        },
      );
      setSuccess(
        'A new mapping template version was saved; the previous version remains in history.',
      );
      await queryClient.invalidateQueries({ queryKey: ['catalogue-mapping-templates'] });
    } catch (caught) {
      setError(caught);
    }
  }

  async function uploadEvidence() {
    if (!uploadId || !evidenceFile || !session?.csrf_token) return;
    setError(null);
    try {
      await uploadCatalogueEvidence(uploadId, evidenceFile.name, evidenceFile, session.csrf_token);
      setSuccess('Evidence PDF passed the malware scan and was saved with the upload draft.');
      await queryClient.invalidateQueries({ queryKey: ['catalogue-upload', uploadId] });
    } catch (caught) {
      setError(caught);
    }
  }

  async function submitDataset() {
    if (!uploadId || !session?.csrf_token) return;
    setError(null);
    try {
      const columnKeys =
        profile?.sheets.flatMap((sheet) =>
          sheet.columns.map((column) => `${sheet.worksheet_index}:${column.position}`),
        ) ?? [];
      const testFrom = new Date();
      const testUntil = new Date(testFrom.getTime() + 30 * 24 * 60 * 60 * 1000);
      const testConditions =
        `${syntheticTestMarker} I am using a manifest-verified synthetic fixture for local workflow testing. ${draft.authorisation.conditions}`.trim();
      const result = await catalogueRequest<{ dataset_id: string; version_number: number }>(
        `/uploads/${encodeURIComponent(uploadId)}/submit`,
        {
          method: 'POST',
          csrfToken: session.csrf_token,
          headers: { 'Idempotency-Key': crypto.randomUUID() },
          body: {
            name: draft.overview.name,
            description: draft.overview.description,
            category_id: draft.overview.category_id,
            owner_user_id: draft.overview.owner_user_id,
            source_organisation: draft.source.source_organisation,
            source_description: draft.source.source_description,
            source_reference: draft.source.source_reference || null,
            extract_date: draft.source.extract_date || null,
            financial_year_id: draft.source.financial_year_id,
            reporting_period_id: draft.source.reporting_period_id,
            purpose_id: draft.authorisation.purpose_id,
            lawful_basis: syntheticTestMode ? 'not_applicable' : draft.authorisation.lawful_basis,
            reference: syntheticTestMode ? 'SYNTHETIC-DEV-TEST' : draft.authorisation.reference,
            student_access: draft.authorisation.student_access,
            conditions: syntheticTestMode ? testConditions : draft.authorisation.conditions,
            valid_from: syntheticTestMode
              ? testFrom.toISOString().slice(0, 10)
              : draft.authorisation.valid_from,
            valid_until: syntheticTestMode
              ? testUntil.toISOString().slice(0, 10)
              : draft.authorisation.valid_until,
            uploader_declaration: syntheticTestMode
              ? false
              : draft.authorisation.uploader_declaration === 'true',
            mapping_template_id: draft.mapping.template_id || null,
            mappings: draft.mapping.values,
            classifications: syntheticTestMode
              ? Object.fromEntries(columnKeys.map((key) => [key, 'internal']))
              : draft.sensitivity.classifications,
            treatments: syntheticTestMode
              ? Object.fromEntries(columnKeys.map((key) => [key, 'review']))
              : draft.sensitivity.treatments,
          },
        },
      );
      setSubmitted(result);
      setSuccess(
        syntheticTestMode
          ? 'Synthetic development test submitted for Data Owner workflow review. It is not an operational authorisation.'
          : 'Dataset submitted. It remains unavailable for analysis until the assigned Data Owner decides.',
      );
      await queryClient.invalidateQueries({ queryKey: ['my-datasets'] });
      await queryClient.invalidateQueries({ queryKey: ['workspace-documents'] });
    } catch (caught) {
      setError(caught);
    }
  }

  const steps = [
    'Upload file',
    'Select worksheets',
    'Map columns',
    'Access and sensitivity',
    'Review',
  ];
  const progressStep = async (next: number) => {
    setError(null);
    setSuccess('');
    setSavingDraft(true);
    try {
      await saveDraft(next);
      setRoute(next);
    } catch (caught) {
      setError(caught);
    } finally {
      setSavingDraft(false);
    }
  };

  if (submitted)
    return (
      <main className="catalogue-page">
        <div className="catalogue-complete">
          <span>
            <Check size={27} />
          </span>
          <p className="catalogue-eyebrow">SUBMISSION RECEIVED</p>
          <h1>Dataset sent to its Data Owner</h1>
          <p>
            Version {submitted.version_number} is stored as a draft and remains unavailable for
            analysis while authorisation is pending.
          </p>
          <div>
            <Button asChild>
              <Link to={`/catalogue/${submitted.dataset_id}`}>View dataset record</Link>
            </Button>
            <Button asChild variant="secondary">
              <Link to="/catalogue">Return to catalogue</Link>
            </Button>
          </div>
        </div>
      </main>
    );

  return (
    <main className="catalogue-page catalogue-wizard-page">
      <Link className="catalogue-back" to="/catalogue">
        <ArrowLeft size={15} />
        Data Catalogue
      </Link>
      <PageHeading
        eyebrow="B-04 · CONTROLLED INGESTION"
        title="Upload a dataset"
        description="Save progress between steps. File contents stay server-side and are scanned before they can be profiled."
        action={
          <Button asChild variant="secondary">
            <Link to="/catalogue/drafts">My upload drafts</Link>
          </Button>
        }
      />
      <nav className="catalogue-stepper" aria-label="Upload steps">
        {steps.map((label, index) => {
          const number = index + 1;
          return (
            <button
              key={label}
              type="button"
              aria-current={step === number ? 'step' : undefined}
              disabled={number > step && (!uploadId || upload?.status !== 'profiled')}
              onClick={() => number <= step && setRoute(number)}
            >
              <span>{number < step ? <Check size={14} /> : number}</span>
              <small>{label}</small>
            </button>
          );
        })}
      </nav>
      <RequestAlert error={error} />
      {success && (
        <p className="catalogue-success" role="status">
          {success}
        </p>
      )}
      {draftSaveStatus !== 'idle' && uploadId && (
        <p
          className={draftSaveStatus === 'error' ? 'catalogue-alert' : 'catalogue-success'}
          role={draftSaveStatus === 'error' ? 'alert' : 'status'}
        >
          {draftSaveStatus === 'saving'
            ? 'Saving upload progress…'
            : draftSaveStatus === 'saved'
              ? 'Upload progress saved.'
              : 'Upload progress could not be saved. Check your session, then save the draft again.'}
        </p>
      )}
      {uploadQuery.isFetching && uploadId && <p role="status">Restoring your saved upload…</p>}
      {selectedFile?.name.toLowerCase().endsWith('.csv') &&
        step !== 3 &&
        (!uploadId || (upload && selectedFile.name === upload.filename)) && (
          <Suspense fallback={<p role="status">Loading performance charts…</p>}>
            <CatalogueCsvPerformancePreview
              key={`${selectedFile.name}-${selectedFile.lastModified}`}
              file={selectedFile}
              headerRow={csvPreviewSheet?.header_row ?? headerRows[0] ?? 1}
              mappedColumns={csvPreviewMappings}
            />
          </Suspense>
        )}
      {!uploadId && step === 1 && (
        <section className="catalogue-wizard-card">
          <div className="catalogue-wizard-intro">
            <span className="catalogue-empty-icon">
              <FileSpreadsheet size={24} />
            </span>
            <h2>Choose a source file</h2>
            <p>
              Upload one CSV or Excel workbook. Maximum size 100 MiB. Excel macro files and external
              workbook links are blocked.
            </p>
          </div>
          <label className="catalogue-file-picker">
            <input
              type="file"
              accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              onChange={(event) => setSelectedFile(event.currentTarget.files?.[0] ?? null)}
            />
            <UploadCloud size={22} />
            <strong>{selectedFile?.name ?? 'Choose a CSV or XLSX file'}</strong>
            <span>
              {selectedFile
                ? formatBytes(selectedFile.size)
                : 'The upload resumes from its saved server-side session.'}
            </span>
          </label>
          <div className="catalogue-security-note">
            <ShieldCheck size={17} />
            <p>
              The file is quarantined until the malware scanner reports clean. Source records are
              never shown in the profiling screen.
            </p>
          </div>
          <Button
            disabled={!selectedFile || (progress > 0 && progress < 100)}
            onClick={() => void beginUpload()}
          >
            <UploadCloud size={16} />
            {progress > 0 && progress < 100 ? `Uploading… ${progress}%` : 'Upload and scan'}
          </Button>
          {progress > 0 && (
            <progress className="catalogue-progress" max={100} value={progress}>
              {progress}%
            </progress>
          )}
        </section>
      )}
      {uploadId &&
        upload &&
        step === 1 &&
        upload.status !== 'scanned' &&
        upload.status !== 'profiled' && (
          <section className="catalogue-wizard-card">
            <h2>Upload status</h2>
            <p>
              <strong>{upload.filename}</strong> · {formatBytes(upload.file_size)}
            </p>
            <StatusPill value={upload.status} />
            <p>
              {upload.status === 'scan_unavailable'
                ? 'The scanner is not available. This file remains quarantined; scanning cannot be bypassed.'
                : upload.status === 'scan_failed'
                  ? 'The scanner did not return a clean result. The file remains quarantined.'
                  : `Received ${upload.received_chunks.length} of ${upload.total_chunks} chunks.`}
            </p>
            {upload.status.startsWith('scan_') ? (
              <Button variant="secondary" onClick={() => void retryScan()}>
                <RefreshCw size={15} />
                Retry malware scan
              </Button>
            ) : (
              <>
                <label className="catalogue-file-picker">
                  <input
                    type="file"
                    accept=".csv,.xlsx"
                    onChange={(event) => setSelectedFile(event.currentTarget.files?.[0] ?? null)}
                  />
                  <UploadCloud size={20} />
                  <strong>{selectedFile?.name ?? 'Choose the same source file to resume'}</strong>
                  <span>
                    {selectedFile
                      ? formatBytes(selectedFile.size)
                      : 'Existing chunks are kept in your upload session.'}
                  </span>
                </label>
                <Button disabled={!selectedFile} onClick={() => void beginUpload()}>
                  Resume upload
                </Button>
              </>
            )}
            <Button variant="secondary" onClick={() => void cancelCurrentUpload()}>
              Cancel upload
            </Button>
          </section>
        )}
      {uploadId &&
        upload &&
        step === 1 &&
        (upload.status === 'scanned' || upload.status === 'profiled') && (
          <section className="catalogue-wizard-card">
            <h2>File checks complete</h2>
            <p>
              {upload.filename} passed the configured malware scan. Continue to select worksheets
              and confirm the header row.
            </p>
            <Button onClick={() => setRoute(upload.status === 'profiled' ? 3 : 2)}>
              Continue to step {upload.status === 'profiled' ? 3 : 2}
              <ArrowRight size={15} />
            </Button>
          </section>
        )}
      {uploadId && upload && step === 2 && (
        <section className="catalogue-wizard-card">
          <h2>Select worksheets and confirm headers</h2>
          <p>
            Hidden worksheets and formula cells are identified for review. Select only the sheets
            that belong in this dataset.
          </p>
          <div className="catalogue-sheet-list">
            {upload.worksheets.map((sheet) => (
              <article key={sheet.id}>
                <label className="catalogue-checkbox">
                  <input
                    type="checkbox"
                    checked={selectedSheets.includes(sheet.sheet_index)}
                    onChange={(event) => {
                      const checked = event.currentTarget.checked;
                      setSelectedSheets((current) =>
                        checked
                          ? [...current, sheet.sheet_index]
                          : current.filter((index) => index !== sheet.sheet_index),
                      );
                    }}
                  />
                  <span>
                    <strong>{sheet.sheet_name}</strong>
                    <small>
                      {sheet.row_count.toLocaleString('en-ZA')} rows · {sheet.column_count} columns
                      {sheet.hidden ? ' · hidden sheet' : ''}
                      {sheet.formula_count ? ` · ${sheet.formula_count} formulas` : ''}
                      {sheet.merged_cell_count ? ` · ${sheet.merged_cell_count} merged cells` : ''}
                    </small>
                  </span>
                </label>
                <label className="catalogue-header-row">
                  <span>Header row</span>
                  <input
                    type="number"
                    min={1}
                    max={Math.max(sheet.row_count, 1)}
                    value={headerRows[sheet.sheet_index] ?? sheet.header_row ?? 1}
                    onChange={(event) => {
                      const headerRow = Number(event.currentTarget.value);
                      setHeaderRows((current) => ({
                        ...current,
                        [sheet.sheet_index]: headerRow,
                      }));
                    }}
                  />
                </label>
              </article>
            ))}
          </div>
          <div className="catalogue-wizard-actions">
            <Button variant="secondary" onClick={() => setRoute(1)}>
              Back
            </Button>
            <Button disabled={!selectedSheets.length} onClick={() => void profileWorksheets()}>
              Profile selected sheets
              <ArrowRight size={15} />
            </Button>
          </div>
        </section>
      )}
      {uploadId && upload && step === 3 && profile && (
        <section className="catalogue-wizard-card">
          <h2>Review structure and map columns</h2>
          <p>
            {profile.record_count.toLocaleString('en-ZA')} rows · {profile.column_count} columns ·{' '}
            {profile.excel_error_count} Excel errors. Values stay private; only structural summaries
            appear here.
          </p>
          <label>
            <span>Mapping template</span>
            <select
              value={draft.mapping.template_id}
              onChange={(event) => void applyMappingSuggestions(event.currentTarget.value)}
            >
              <option value="">No mapping template</option>
              {templates.data?.map((template) => (
                <option key={template.id} value={template.id}>
                  {template.name} · v{template.version}
                </option>
              ))}
            </select>
          </label>
          {chosenTemplate && (
            <>
              <p className="catalogue-note">
                Suggestions are generated from column names. Review every choice before submission;
                they do not imply approval of the template.
              </p>
              {chosenTemplate.fields.some((field) => field.canonical_field === 'indicator_id') && (
                <p className="catalogue-note">
                  Wide APP workbooks are supported: map each quarter’s target and actual columns
                  to the matching fields. The processor keeps their quarter labels distinct, and
                  summary tabs do not need indicator ID or name mappings.
                </p>
              )}
            </>
          )}
          <div className="catalogue-profile-list">
            {profile.sheets.map((sheet) => (
              <section key={sheet.worksheet_index}>
                <h3>
                  {sheet.worksheet_name}
                  <small>
                    {sheet.record_count.toLocaleString('en-ZA')} records · header row{' '}
                    {sheet.header_row}
                  </small>
                </h3>
                <div className="catalogue-table-wrap">
                  <table className="catalogue-table">
                    <thead>
                      <tr>
                        <th>Source column</th>
                        <th>Detected type</th>
                        <th>Missing</th>
                        <th>Suggested sensitivity</th>
                        <th>Canonical field</th>
                      </tr>
                    </thead>
                    <tbody>
                      {sheet.columns.map((column) => {
                        const key = `${sheet.worksheet_index}:${column.position}`;
                        return (
                          <tr key={key}>
                            <td>
                              {column.original_name}
                              {column.formula_count > 0 && (
                                <small>{column.formula_count} formulas</small>
                              )}
                            </td>
                            <td>{column.inferred_type}</td>
                            <td>
                              {column.missing_values.toLocaleString('en-ZA')} (
                              {column.missing_percent}%)
                            </td>
                            <td>
                              {column.sensitivity_suggestions.length
                                ? column.sensitivity_suggestions.join(', ').replaceAll('_', ' ')
                                : 'No suggestion'}
                            </td>
                            <td>
                              <select
                                aria-label={`Map ${column.original_name}`}
                                value={draft.mapping.values[key] ?? ''}
                                disabled={!chosenTemplate}
                                onChange={(event) => {
                                  const canonicalField = event.currentTarget.value;
                                  setDraft((current) => ({
                                    ...current,
                                    mapping: {
                                      ...current.mapping,
                                      values: {
                                        ...current.mapping.values,
                                        [key]: canonicalField,
                                      },
                                    },
                                  }));
                                }}
                              >
                                <option value="">Unmapped</option>
                                {chosenTemplate?.fields.map((field) => (
                                  <option key={field.canonical_field} value={field.canonical_field}>
                                    {field.canonical_field}
                                    {field.required ? ' · required' : ''}
                                  </option>
                                ))}
                              </select>
                              {mappingSuggestions[key] && (
                                <small>Suggested · confirm or change</small>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </section>
            ))}
          </div>
          {permissions.data?.permissions.includes('datasets:prepare') && chosenTemplate && (
            <fieldset className="catalogue-template-save">
              <legend>Save these confirmed column names as a template</legend>
              <div className="catalogue-form-grid">
                <label>
                  <span>Template name</span>
                  <input
                    required
                    maxLength={180}
                    value={templateName}
                    onChange={(event) => setTemplateName(event.currentTarget.value)}
                  />
                </label>
                <label>
                  <span>Template code</span>
                  <input
                    required
                    maxLength={64}
                    pattern="[a-z][a-z0-9_]*"
                    value={templateCode}
                    onChange={(event) => setTemplateCode(event.currentTarget.value)}
                  />
                </label>
                <label>
                  <span>Template category</span>
                  <select
                    value={templateCategory}
                    onChange={(event) => setTemplateCategory(event.currentTarget.value)}
                  >
                    {[
                      ['app', 'APP'],
                      ['dg', 'DG'],
                      ['mg', 'MG'],
                      ['learning_programmes', 'Learning programmes'],
                      ['strategic_projects', 'Strategic projects'],
                      ['learners', 'Learners'],
                      ['reference_data', 'Reference data'],
                      ['generic', 'Generic'],
                    ].map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <Button
                variant="secondary"
                disabled={!templateName.trim() || !templateCode.trim()}
                onClick={() => void saveMappingTemplate()}
              >
                Save as new template
              </Button>
              <Button
                variant="secondary"
                disabled={!templateName.trim()}
                onClick={() => void saveMappingTemplateVersion()}
              >
                Save new version of selected template
              </Button>
            </fieldset>
          )}
          {upload.filename.toLowerCase().endsWith('.csv') && (
            <section className="catalogue-csv-preview-area">
              <h3>Preview this uploaded CSV</h3>
              <p>
                Select the same CSV from this device to preview its performance values. If the
                column names are different, map the target and actual fields above first. This
                preview stays in your browser and does not publish APP records.
              </p>
              <label className="catalogue-csv-preview-file">
                <span>Original CSV file</span>
                <input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(event) => setSelectedFile(event.currentTarget.files?.[0] ?? null)}
                />
                <small>{selectedFile?.name ?? 'Choose the CSV used for this upload'}</small>
              </label>
              {selectedFile && selectedFile.name !== upload.filename && (
                <p className="catalogue-csv-preview-error" role="alert">
                  Choose the same file name as the uploaded source ({upload.filename}) to preview
                  it.
                </p>
              )}
              {selectedFile && selectedFile.name === upload.filename && (
                <Suspense fallback={<p role="status">Loading performance charts…</p>}>
                  <CatalogueCsvPerformancePreview
                    key={`${selectedFile.name}-${selectedFile.lastModified}`}
                    file={selectedFile}
                    headerRow={csvPreviewSheet?.header_row ?? headerRows[0] ?? 1}
                    mappedColumns={csvPreviewMappings}
                  />
                </Suspense>
              )}
            </section>
          )}
          <div className="catalogue-wizard-actions">
            <Button variant="secondary" onClick={() => setRoute(2)}>
              Back
            </Button>
            <Button loading={savingDraft} onClick={() => void progressStep(4)}>
              Continue
              <ArrowRight size={15} />
            </Button>
          </div>
        </section>
      )}
      {uploadId && upload && step === 4 && profile && (
        <section className="catalogue-wizard-card">
          <h2>Dataset details and access conditions</h2>
          <p>
            Assign an active Data Owner. The request is not available for analysis until that owner
            approves it.
          </p>
          {import.meta.env.DEV && selectedPurpose?.code === 'synthetic_development_qa' && (
            <label className="catalogue-synthetic-test-toggle">
              <input
                type="checkbox"
                checked={syntheticTestMode}
                onChange={(event) =>
                  setText(
                    'authorisation',
                    'synthetic_test_mode',
                    String(event.currentTarget.checked),
                  )
                }
              />
              <span>
                <strong>Local synthetic workflow test</strong>
                <small>
                  Available only for a hash-verified repository fixture. It skips real authorisation
                  evidence, dates and column decisions, labels the request as synthetic and still
                  sends it to the assigned Data Owner for review.
                </small>
              </span>
            </label>
          )}
          {syntheticTestMode && (
            <div className="catalogue-synthetic-test-note" role="note">
              Test mode does not create an operational authorisation. The server applies a short
              local test window and conservative column handling after verifying the fixture.
            </div>
          )}
          <div className="catalogue-form-grid">
            <label>
              <span>Dataset name *</span>
              <input
                required
                maxLength={240}
                value={draft.overview.name}
                onChange={(event) => setText('overview', 'name', event.currentTarget.value)}
              />
            </label>
            <label>
              <span>Category *</span>
              <select
                required
                value={draft.overview.category_id}
                onChange={(event) => setText('overview', 'category_id', event.currentTarget.value)}
              >
                <option value="">Choose a category</option>
                {categories.data?.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="span-two">
              <span>Description *</span>
              <textarea
                required
                minLength={10}
                maxLength={5000}
                rows={3}
                value={draft.overview.description}
                onChange={(event) => setText('overview', 'description', event.currentTarget.value)}
              />
            </label>
            <label>
              <span>Data Owner *</span>
              <select
                required
                value={draft.overview.owner_user_id}
                onChange={(event) =>
                  setText('overview', 'owner_user_id', event.currentTarget.value)
                }
              >
                <option value="">Assign a Data Owner</option>
                {owners.data?.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.display_name} · {item.email}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Source organisation *</span>
              <input
                required
                maxLength={200}
                value={draft.source.source_organisation}
                onChange={(event) =>
                  setText('source', 'source_organisation', event.currentTarget.value)
                }
              />
            </label>
            <label className="span-two">
              <span>Source description *</span>
              <textarea
                required
                minLength={10}
                maxLength={5000}
                rows={3}
                value={draft.source.source_description}
                onChange={(event) =>
                  setText('source', 'source_description', event.currentTarget.value)
                }
              />
            </label>
            <label>
              <span>Source reference</span>
              <input
                maxLength={300}
                value={draft.source.source_reference}
                onChange={(event) =>
                  setText('source', 'source_reference', event.currentTarget.value)
                }
              />
            </label>
            <label>
              <span>Extract date</span>
              <input
                type="date"
                value={draft.source.extract_date}
                onChange={(event) => setText('source', 'extract_date', event.currentTarget.value)}
              />
            </label>
            <label>
              <span>Financial year *</span>
              <select
                required
                value={draft.source.financial_year_id}
                onChange={(event) => {
                  setText('source', 'financial_year_id', event.currentTarget.value);
                  setText('source', 'reporting_period_id', '');
                }}
              >
                <option value="">Choose a financial year</option>
                {financialYears.data?.map((year) => (
                  <option key={year.id} value={year.id}>
                    {year.label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Reporting period *</span>
              <select
                required
                value={draft.source.reporting_period_id}
                disabled={!draft.source.financial_year_id}
                onChange={(event) =>
                  setText('source', 'reporting_period_id', event.currentTarget.value)
                }
              >
                <option value="">Choose a reporting period</option>
                {reportingPeriods.data?.map((period) => (
                  <option key={period.id} value={period.id}>
                    {period.label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Approved data purpose *</span>
              <select
                required
                value={draft.authorisation.purpose_id}
                onChange={(event) =>
                  setText('authorisation', 'purpose_id', event.currentTarget.value)
                }
              >
                <option value="">Choose an approved purpose</option>
                {purposes.data?.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
              {!purposes.isPending && !purposes.data?.length && (
                <small>No approved purposes are configured for this environment.</small>
              )}
            </label>
            {!syntheticTestMode && (
              <>
                <label>
                  <span>Lawful basis *</span>
                  <select
                    value={draft.authorisation.lawful_basis}
                    onChange={(event) =>
                      setText('authorisation', 'lawful_basis', event.currentTarget.value)
                    }
                  >
                    <option value="not_applicable">Not applicable</option>
                    <option value="public_function">Public function</option>
                    <option value="consent">Consent</option>
                    <option value="legal_obligation">Legal obligation</option>
                    <option value="contract">Contract</option>
                  </select>
                </label>
                <label>
                  <span>Authorisation reference *</span>
                  <input
                    required
                    maxLength={120}
                    value={draft.authorisation.reference}
                    onChange={(event) =>
                      setText('authorisation', 'reference', event.currentTarget.value)
                    }
                  />
                </label>
              </>
            )}
            <label>
              <span>Student access</span>
              <select
                value={draft.authorisation.student_access}
                onChange={(event) =>
                  setText('authorisation', 'student_access', event.currentTarget.value)
                }
              >
                <option value="no_access">No access</option>
                <option value="masked_copy_only">Masked copy only</option>
                <option value="aggregated_only">Aggregated only</option>
              </select>
            </label>
            {!syntheticTestMode && (
              <>
                <label>
                  <span>Access valid from *</span>
                  <input
                    type="date"
                    required
                    value={draft.authorisation.valid_from}
                    onChange={(event) =>
                      setText('authorisation', 'valid_from', event.currentTarget.value)
                    }
                  />
                  <small>Use the start date recorded in the authorisation.</small>
                </label>
                <label>
                  <span>Access valid until *</span>
                  <input
                    type="date"
                    required
                    value={draft.authorisation.valid_until}
                    onChange={(event) =>
                      setText('authorisation', 'valid_until', event.currentTarget.value)
                    }
                  />
                  <small>Use the expiry date recorded in the authorisation.</small>
                </label>
              </>
            )}
            <label className="span-two">
              <span>Requested access conditions</span>
              <textarea
                rows={2}
                maxLength={5000}
                value={draft.authorisation.conditions}
                onChange={(event) =>
                  setText('authorisation', 'conditions', event.currentTarget.value)
                }
              />
            </label>
          </div>
          <h3>Classify each column</h3>
          {syntheticTestMode ? (
            <p className="catalogue-synthetic-test-note">
              The server will set all columns to internal sensitivity and review treatment for this
              verified synthetic workflow test.
            </p>
          ) : (
            <>
              <p>
                Automatic detection is advisory. Confirm a sensitivity level and treatment for each
                field.
              </p>
              <fieldset className="catalogue-bulk-classification">
                <legend>Apply one decision to every column</legend>
                <p>
                  Use this only when the same sensitivity and treatment genuinely apply to all
                  columns. You can still set individual columns below.
                </p>
                <label>
                  <span>Sensitivity for all columns</span>
                  <select
                    aria-label="Sensitivity for all columns"
                    value={bulkSensitivity}
                    onChange={(event) => setBulkSensitivity(event.currentTarget.value)}
                  >
                    <option value="">Choose sensitivity</option>
                    {['public', 'internal', 'restricted', 'highly_restricted'].map((value) => (
                      <option key={value} value={value}>
                        {value.replaceAll('_', ' ')}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  <span>Treatment for all columns</span>
                  <select
                    aria-label="Treatment for all columns"
                    value={bulkTreatment}
                    onChange={(event) => setBulkTreatment(event.currentTarget.value)}
                  >
                    <option value="">Choose treatment</option>
                    {['review', 'mask', 'pseudonymise', 'generalise', 'drop', 'show'].map(
                      (value) => (
                        <option key={value} value={value}>
                          {value}
                        </option>
                      ),
                    )}
                  </select>
                </label>
                <Button
                  variant="secondary"
                  disabled={!bulkSensitivity || !bulkTreatment}
                  onClick={() => {
                    const keys = profile.sheets.flatMap((sheet) =>
                      sheet.columns.map((column) => `${sheet.worksheet_index}:${column.position}`),
                    );
                    setDraft((current) => ({
                      ...current,
                      sensitivity: {
                        classifications: {
                          ...current.sensitivity.classifications,
                          ...Object.fromEntries(keys.map((key) => [key, bulkSensitivity])),
                        },
                        treatments: {
                          ...current.sensitivity.treatments,
                          ...Object.fromEntries(keys.map((key) => [key, bulkTreatment])),
                        },
                      },
                    }));
                    const columnLabel = keys.length === 1 ? 'column' : 'columns';
                    setSuccess(
                      `Applied ${bulkSensitivity.replaceAll('_', ' ')} and ${bulkTreatment} to ${keys.length} ${columnLabel}. Review the individual rows before continuing.`,
                    );
                  }}
                >
                  Apply to all columns
                </Button>
              </fieldset>
              <div className="catalogue-treatment-list">
                {profile.sheets.flatMap((sheet) =>
                  sheet.columns.map((column) => {
                    const key = `${sheet.worksheet_index}:${column.position}`;
                    return (
                      <div key={key}>
                        <span>
                          <strong>{column.original_name}</strong>
                          <small>
                            {sheet.worksheet_name} ·{' '}
                            {column.sensitivity_suggestions.length
                              ? `Suggested: ${column.sensitivity_suggestions.join(', ').replaceAll('_', ' ')}`
                              : 'No automatic suggestion'}
                          </small>
                        </span>
                        <label>
                          <span>Sensitivity</span>
                          <select
                            value={draft.sensitivity.classifications[key] ?? 'unclassified'}
                            onChange={(event) => {
                              const classification = event.currentTarget.value;
                              setDraft((current) => ({
                                ...current,
                                sensitivity: {
                                  ...current.sensitivity,
                                  classifications: {
                                    ...current.sensitivity.classifications,
                                    [key]: classification,
                                  },
                                },
                              }));
                            }}
                          >
                            {[
                              'unclassified',
                              'public',
                              'internal',
                              'restricted',
                              'highly_restricted',
                            ].map((value) => (
                              <option key={value} value={value}>
                                {value.replaceAll('_', ' ')}
                              </option>
                            ))}
                          </select>
                        </label>
                        <label>
                          <span>Treatment</span>
                          <select
                            value={draft.sensitivity.treatments[key] ?? 'review'}
                            onChange={(event) => {
                              const treatment = event.currentTarget.value;
                              setDraft((current) => ({
                                ...current,
                                sensitivity: {
                                  ...current.sensitivity,
                                  treatments: {
                                    ...current.sensitivity.treatments,
                                    [key]: treatment,
                                  },
                                },
                              }));
                            }}
                          >
                            {['review', 'mask', 'pseudonymise', 'generalise', 'drop', 'show'].map(
                              (value) => (
                                <option key={value} value={value}>
                                  {value}
                                </option>
                              ),
                            )}
                          </select>
                        </label>
                      </div>
                    );
                  }),
                )}
              </div>
            </>
          )}
          <fieldset className="catalogue-evidence">
            <legend>Authorisation evidence</legend>
            {syntheticTestMode ? (
              <p className="catalogue-synthetic-test-note">
                Not collected in synthetic test mode. Do not attach a mock PDF as real approval
                evidence.
              </p>
            ) : (
              <>
                <p>A scanned approval PDF is required for every submission.</p>
                <label>
                  <span>PDF evidence (maximum 10 MiB)</span>
                  <input
                    type="file"
                    accept="application/pdf,.pdf"
                    onChange={(event) => setEvidenceFile(event.currentTarget.files?.[0] ?? null)}
                  />
                </label>
                {evidenceFile && (
                  <Button variant="secondary" onClick={() => void uploadEvidence()}>
                    Upload and scan evidence
                  </Button>
                )}
                {upload.draft_data.evidence && (
                  <p className="catalogue-success">
                    Scanned evidence attached: {upload.draft_data.evidence.filename}
                  </p>
                )}
              </>
            )}
          </fieldset>
          <div className="catalogue-wizard-actions">
            <Button variant="secondary" onClick={() => setRoute(3)}>
              Back
            </Button>
            <Button
              variant="secondary"
              loading={savingDraft}
              onClick={() => void saveCurrentDraft()}
            >
              Save draft
            </Button>
            <Button loading={savingDraft} onClick={() => void progressStep(5)}>
              Review submission
              <ArrowRight size={15} />
            </Button>
          </div>
        </section>
      )}
      {uploadId && upload && step === 5 && profile && (
        <section className="catalogue-wizard-card">
          <h2>Review before submission</h2>
          <p>
            Confirm the dataset details, source, selected worksheets and owner request. Submission
            creates a draft version and sends an approval request; it does not publish data.
          </p>
          <div className="catalogue-review-grid">
            <article>
              <p className="catalogue-eyebrow">DATASET</p>
              <strong>{draft.overview.name || 'Name required'}</strong>
              <span>{draft.overview.description || 'Description required'}</span>
              <small>
                {categories.data?.find((item) => item.id === draft.overview.category_id)?.name ??
                  'Category required'}
              </small>
            </article>
            <article>
              <p className="catalogue-eyebrow">SOURCE</p>
              <strong>{draft.source.source_organisation || 'Source organisation required'}</strong>
              <span>{draft.source.source_description || 'Source description required'}</span>
              <small>
                {upload.filename} · {formatBytes(upload.file_size)}
              </small>
            </article>
            <article>
              <p className="catalogue-eyebrow">DATA OWNER AND PURPOSE</p>
              <strong>
                {owners.data?.find((item) => item.id === draft.overview.owner_user_id)
                  ?.display_name ?? 'Data Owner required'}
              </strong>
              <span>
                {purposes.data?.find((item) => item.id === draft.authorisation.purpose_id)?.name ??
                  'Approved purpose required'}
              </span>
              <small>
                {syntheticTestMode
                  ? 'Synthetic development test; no operational authorisation'
                  : draft.authorisation.reference || 'Authorisation reference required'}
              </small>
            </article>
            <article>
              <p className="catalogue-eyebrow">STRUCTURE</p>
              <strong>
                {profile.record_count.toLocaleString('en-ZA')} records · {profile.column_count}{' '}
                columns
              </strong>
              <span>
                {profile.worksheet_count} selected worksheets · {profile.excel_error_count} Excel
                errors
              </span>
              <small>{chosenTemplate?.name ?? 'No mapping template'}</small>
            </article>
          </div>
          <div className="catalogue-security-note">
            <ShieldCheck size={17} />
            <p>
              Only metadata, column structure and quality summaries are visible to catalogue users.
              Raw files remain in private storage, and this record stays pending until an authorised
              Data Owner decides.
            </p>
          </div>
          {syntheticTestMode && (
            <div className="catalogue-synthetic-test-note" role="note">
              This submission is a synthetic local workflow test. It will be clearly marked and
              routed for Data Owner review; it does not assert legal approval or permit operational
              data use.
            </div>
          )}
          {submissionBlockers.length > 0 && (
            <div className="catalogue-alert catalogue-submission-blockers" role="status">
              <CircleAlert size={18} aria-hidden="true" />
              <div>
                <strong>Complete these items before submitting</strong>
                <ul>
                  {submissionBlockers.map((blocker) => (
                    <li key={blocker}>{blocker}</li>
                  ))}
                </ul>
                <Button variant="secondary" onClick={() => setRoute(4)}>
                  Return to access and sensitivity
                </Button>
              </div>
            </div>
          )}
          <div className="catalogue-wizard-actions">
            <Button variant="secondary" onClick={() => setRoute(4)}>
              Back
            </Button>
            <Button disabled={submissionBlockers.length > 0} onClick={() => void submitDataset()}>
              Submit for Data Owner review
              <ArrowRight size={15} />
            </Button>
          </div>
          {syntheticTestMode ? (
            <p className="catalogue-synthetic-test-note">
              The real Data Owner attestation is not made or recorded for this synthetic test.
            </p>
          ) : (
            <label className="catalogue-checkbox catalogue-declaration">
              <input
                type="checkbox"
                checked={draft.authorisation.uploader_declaration === 'true'}
                onChange={(event) =>
                  setText(
                    'authorisation',
                    'uploader_declaration',
                    String(event.currentTarget.checked),
                  )
                }
              />
              <span>
                I confirm that the authorised Data Owner supplied this extract and that it is
                complete for the stated reporting period.
              </span>
            </label>
          )}
        </section>
      )}
      {uploadId && upload && upload.status === 'scanned' && step > 1 && (
        <p className="catalogue-note">
          The source passed malware scanning. Continue to select worksheets before profiling.
        </p>
      )}
    </main>
  );
}
