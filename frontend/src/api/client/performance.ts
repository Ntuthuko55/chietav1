import { identityRequest } from './identity';
import { environment } from '../../config/environment';

export interface PerformanceDataset {
  id: string;
  name: string;
  description: string;
  sensitivity: string;
  authorisation_status: string;
  lifecycle_status: string;
}

export interface PerformanceDatasetVersion {
  id: string;
  version_number: number;
  original_filename: string;
  file_format: string;
  validation_status: string;
  uploaded_at: string;
  sha256?: string;
}

export interface PerformanceFindingEvidence {
  filename?: string;
  worksheet_name?: string;
  worksheet_index?: number;
  cell_address?: string;
  row_number?: number;
  column_number?: number;
  original_value?: unknown;
  original_formula?: string | null;
  parsed_value?: unknown;
  paragraph_reference?: number | null;
  table_reference?: string | null;
  original_text?: string;
}

export interface PerformanceFinding {
  id: string;
  rule_id: string;
  discrepancy_id: string;
  severity: 'INFO' | 'WARNING' | 'CRITICAL';
  dimension: string;
  description: string;
  recommended_action: string;
  programme?: string | null;
  indicator_id?: string | null;
  status: string;
  assigned_to?: string | null;
  publication_blocking: boolean;
  evidence: PerformanceFindingEvidence[];
  comments: Array<{ id: string; comment: string; author_id: string; created_at: string }>;
  history: Array<{ id: string; action: string; created_at: string }>;
  exception?: {
    id: string;
    status: string;
    rationale: string;
    decision_rationale?: string | null;
  } | null;
}

export interface PerformanceMeasure {
  id: string;
  measure: string;
  programme?: string | null;
  source_a?: string | number | null;
  source_b?: string | number | null;
  source_c?: string | null;
  difference?: string | number | null;
  unit?: string | null;
  status: string;
  source_evidence?: Record<string, unknown> | null;
  data_origin: string;
  decisions: Array<{ id: string; decision: string; rationale: string; created_at: string }>;
  comments?: Array<{
    id: string;
    author_id: string;
    author_name: string;
    comment: string;
    created_at: string;
  }>;
}

export interface PerformanceReconciliationItem extends PerformanceMeasure {
  validation_run_id: string;
  dataset_version_id: string;
  run_created_at: string;
  owner: string;
}

export interface PerformanceReconciliationPage {
  items: PerformanceReconciliationItem[];
  total: number;
  limit: number;
  offset: number;
  summary: {
    measure_count: number;
    matched_count: number;
    unreconciled_count: number;
    definition_confirmation_count: number;
  };
  charts: {
    source_comparison: Array<{ label: string; value: number }>;
    status_distribution: Array<{ label: string; value: number }>;
    discrepancies_by_programme: Array<{ label: string; value: number }>;
    discrepancies_by_dimension: Array<{ label: string; value: number }>;
  };
  comparison_type: string;
  previous_version_available: boolean;
  available_programmes: string[];
}

export interface PerformanceValidationRun {
  id: string;
  validation_run_id?: string;
  dataset_id: string;
  dataset_version_id: string;
  narrative_dataset_version_id?: string | null;
  reference_dataset_version_id?: string | null;
  dataset_version_number?: number | null;
  source_sha256?: string | null;
  rule_set_name: string;
  rule_set_version: number;
  status: string;
  summary: {
    indicator_count: number;
    programme_count: number;
    finding_count: number;
    findings_by_severity: Record<string, number>;
    rules_passed: number;
    rules_total: number;
    readiness: string;
    data_origin: string;
    dataset_name?: string | null;
    dataset_version?: number | null;
    financial_year?: string | null;
    reporting_period?: string | null;
    dependencies?: Array<{ name: string; required: boolean; status: string }>;
    readiness_reasons?: Array<Record<string, unknown>>;
  };
  started_at?: string;
  completed_at?: string;
  created_at?: string;
  rule_results: Array<{ rule_id: string; status: string; finding_count: number }>;
  findings: PerformanceFinding[];
  records: Array<{
    id: string;
    indicator_id?: string | null;
    indicator_name?: string | null;
    programme?: string | null;
    financial_year?: string | null;
    reporting_period?: string | null;
    annual_target?: string | number | null;
    period_target?: string | number | null;
    period_actual?: string | number | null;
    cumulative_actual?: string | number | null;
    baseline_value?: string | number | null;
    reported_variance?: string | number | null;
    calculated_variance?: string | number | null;
    reported_achievement_percentage?: string | number | null;
    calculated_achievement_percentage?: string | number | null;
    reported_status?: string | null;
    calculation_state: string;
    validation_status: string;
    worksheet_name: string;
    source_row_number: number;
    data_origin: string;
  }>;
  measures: PerformanceMeasure[];
}

export interface PerformanceValidationRunSummary {
  id: string;
  dataset_version_id: string;
  dataset_version_number?: number | null;
  narrative_dataset_version_id?: string | null;
  reference_dataset_version_id?: string | null;
  rule_set_name: string;
  rule_set_version: number;
  status: string;
  summary: PerformanceValidationRun['summary'];
  created_at: string;
}

export function performanceRequest<Data>(
  path: `/${string}`,
  options: { method?: string; body?: unknown; csrfToken?: string | null } = {},
): Promise<Data> {
  return identityRequest<Data>(`/performance${path}`, options);
}

export async function downloadPerformanceReport(
  validationRunId: string,
  format: 'pdf' | 'xlsx',
): Promise<void> {
  const response = await fetch(
    `${environment.apiBase}/performance/validation-runs/${encodeURIComponent(validationRunId)}/export.${format}`,
    {
      credentials: 'include',
      cache: 'no-store',
      headers: {
        Accept:
          format === 'pdf'
            ? 'application/pdf'
            : 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      },
    },
  );
  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => undefined);
    const detail =
      typeof payload === 'object' && payload !== null && 'detail' in payload
        ? payload.detail
        : undefined;
    const message =
      typeof detail === 'object' &&
      detail !== null &&
      'message' in detail &&
      typeof detail.message === 'string'
        ? detail.message
        : `The validation report could not be exported (${response.status}).`;
    throw new Error(message);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `app-validation-${validationRunId}.${format}`;
  link.click();
  URL.revokeObjectURL(url);
}

export async function downloadReconciliationExport(
  datasetId: string,
  filters: {
    validation_run_id?: string;
    measure_status: string;
    comparison_type: string;
    programme?: string;
    search?: string;
  },
): Promise<void> {
  const query = new URLSearchParams({
    measure_status: filters.measure_status,
    comparison_type: filters.comparison_type,
  });
  if (filters.validation_run_id) query.set('validation_run_id', filters.validation_run_id);
  if (filters.programme) query.set('programme', filters.programme);
  if (filters.search) query.set('search', filters.search);
  const response = await fetch(
    `${environment.apiBase}/performance/datasets/${encodeURIComponent(datasetId)}/reconciliation-measures/export.csv?${query.toString()}`,
    { credentials: 'include', cache: 'no-store', headers: { Accept: 'text/csv' } },
  );
  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => undefined);
    const detail =
      typeof payload === 'object' && payload !== null && 'detail' in payload
        ? payload.detail
        : undefined;
    const message =
      typeof detail === 'object' &&
      detail !== null &&
      'message' in detail &&
      typeof detail.message === 'string'
        ? detail.message
        : `The reconciliation export could not be downloaded (${response.status}).`;
    throw new Error(message);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `app-reconciliation-${datasetId}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}
