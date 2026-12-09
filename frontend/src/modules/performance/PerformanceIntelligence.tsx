import { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, RefreshCw, Search, ShieldAlert } from 'lucide-react';
import { environment } from '../../config/environment';
import { identityRequest } from '../../api/client/identity';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { performanceRequest } from '../../api/client/performance';
import { Button } from '../../components/buttons';
import { DistributionChart, PerformanceTrendChart, ProgrammeStatusChart, TargetActualChart } from './PerformanceVisuals';
import { Sheet } from '../../components/overlays';
import { useTheme } from '../../design/theme';
import './performance-intelligence.css';

type RecordRow = {
  id: string; indicator_id: string | null; indicator: string | null; programme: string | null;
  category: string | null; unit: string | null; period_target: string | null; period_actual: string | null;
  baseline?: string | null; annual_target?: string | null; cumulative_target?: string | null; cumulative_actual?: string | null;
  variance: string | null; achievement_percentage: string | null; performance_status: string;
  calculation_method?: string | null;
  classification_label: string; classification_explanation: string; data_quality_status: string;
  concern_reason?: string | null;
  data_origin: string; source?: { worksheet?: string; row?: number };
};
type Overview = {
  data_origin: string; financial_year: string | null; reporting_period: string | null; last_updated_at: string | null;
  total_indicators: number; valid_reported: number; meeting_target: number; below_target: number;
  ahead_of_schedule: number; data_quality_concerns: number; readiness: string;
  distribution: Array<{ status: string; label: string; colour: string; count: number }>;
  programmes: Array<{ programme: string; total_indicators: number; valid_reported: number; additive_target: string | null; additive_actual: string | null; meeting_target: number; below_target: number; aggregation_note: string; performance_classification: string; distribution: Record<string, number> }>;
  target_actual_by_unit: Array<{ unit: string; programmes: Array<{ programme: string; target: string | null; actual: string | null }> }>;
  attention: RecordRow[]; programmes_available: string[];
};
type Scorecard = { items: RecordRow[]; total: number; page: number; page_size: number; data_origin: string | null };
type RuleConfig = { id?: string; robot_id: string; label: string; description: string; colour: string; minimum: string | null; maximum: string | null; direction: string; methodology?: string | null; priority: number; enabled: boolean };
type RuleSet = { id: string; version: number; status: string; provisional: boolean; change_rationale: string; effective_financial_year?: string | null; effective_reporting_period?: string | null; rules: RuleConfig[] };
const fmt = (v: unknown) => {
  if (v === null || v === undefined || v === '') return '—';
  const value = String(v);
  return /^[+-]?0(?:\.0+)?e[+-]?\d+$/i.test(value) ? '0' : value;
};
const querySuffix = (params: URLSearchParams) => params.toString() ? `?${params.toString()}` : '';

function usePerformanceFilters() {
  const [query, setQuery] = useSearchParams();
  const values = { financial_year: query.get('financial_year') ?? '', reporting_period: query.get('reporting_period') ?? '', programme: query.get('programme') ?? '', data_origin: query.get('data_origin') ?? '', dataset_version_id: query.get('dataset_version_id') ?? '' };
  const set = (key: keyof typeof values, value: string) => { const next = new URLSearchParams(query); if (value) next.set(key, value); else next.delete(key); next.delete('page'); setQuery(next); };
  return { values, set };
}

function Filters({ values, set, programmes }: { values: ReturnType<typeof usePerformanceFilters>['values']; set: ReturnType<typeof usePerformanceFilters>['set']; programmes: string[] }) {
  const options = useQuery({ queryKey: ['performance-filter-options'], queryFn: () => performanceRequest<{ financial_years: string[]; periods: string[]; programmes: string[]; origins: string[]; versions: Array<{ id: string; label: string }> }>('/overview/options') });
  return <div className="pi-filters" aria-label="Performance filters">
    <label>Financial year<select value={values.financial_year} onChange={(e) => set('financial_year', e.target.value)}><option value="">All years</option>{(options.data?.financial_years ?? []).map((name) => <option key={name}>{name}</option>)}</select></label>
    <label>Reporting period<select value={values.reporting_period} onChange={(e) => set('reporting_period', e.target.value)}><option value="">All periods</option>{(options.data?.periods ?? []).map((name, index) => <option key={`${name}-${index}`}>{name}</option>)}</select></label>
    <label>Strategic programme<select value={values.programme} onChange={(e) => set('programme', e.target.value)}><option value="">All programmes</option>{(programmes.length ? programmes : options.data?.programmes ?? []).map((name) => <option key={name}>{name}</option>)}</select></label>
    <label>Data origin<select value={values.data_origin} onChange={(e) => set('data_origin', e.target.value)}><option value="">Choose if origins are mixed</option>{(options.data?.origins ?? []).map((origin) => <option key={origin} value={origin}>{origin === 'SYNTHETIC' ? 'Synthetic' : origin === 'OPERATIONAL' ? 'Operational' : `Unclassified (${origin})`}</option>)}</select></label>
    <label>Dataset version<select value={values.dataset_version_id} onChange={(e) => set('dataset_version_id', e.target.value)}><option value="">Latest available</option>{(options.data?.versions ?? []).map((version) => <option key={version.id} value={version.id}>{version.label}</option>)}</select></label>
  </div>;
}

function useFiltersParams(values: ReturnType<typeof usePerformanceFilters>['values']) {
  return useMemo(() => { const q = new URLSearchParams(); Object.entries(values).forEach(([key, value]) => { if (value) q.set(key, value); }); return q; }, [values]);
}

export function OrganisationalPerformanceOverview() {
  const filters = usePerformanceFilters(); const params = useFiltersParams(filters.values); const { theme } = useTheme(); const client = useQueryClient(); const { csrfToken } = useCsrfToken();
  const data = useQuery({ queryKey: ['performance-overview', params.toString()], queryFn: () => performanceRequest<Overview>(`/overview${querySuffix(params)}`) });
  const permissions = useQuery({ queryKey: ['performance-permissions'], queryFn: () => identityRequest<{ permissions: string[] }>('/me/permissions') });
  const recalculate = useMutation({ mutationFn: () => performanceRequest<{ created: number }>('/classifications/recalculate', { method: 'POST', csrfToken, body: filters.values }), onSuccess: () => { void client.invalidateQueries({ queryKey: ['performance-overview'] }); void client.invalidateQueries({ queryKey: ['performance-scorecard'] }); } });
  const trendParams = new URLSearchParams(); if (filters.values.financial_year) trendParams.set('financial_year', filters.values.financial_year); if (filters.values.data_origin) trendParams.set('data_origin', filters.values.data_origin); if (filters.values.dataset_version_id) trendParams.set('dataset_version_id', filters.values.dataset_version_id);
  const trends = useQuery({ queryKey: ['performance-trends', trendParams.toString()], queryFn: () => performanceRequest<{ series: Array<{ indicator_id: string; indicator: string | null; values: Array<{ period: string; achievement: string }> }>; note: string }>(`/overview/trends${querySuffix(trendParams)}`) });
  const statusColours = useMemo(() => Object.fromEntries((data.data?.distribution ?? []).map((item) => [item.status, { label: item.label, colour: item.colour }])), [data.data?.distribution]);
  const result = data.data;
  const goScorecard = (key: string, value: string) => { const next = new URLSearchParams(params); if (value) next.set(key, value); window.location.assign(`/performance/scorecard?${next.toString()}`); };
  return <main className="performance-intelligence">
    <header className="pi-heading"><div><p className="pi-eyebrow">E-01 · DB-25A</p><h1>Organisational Performance Overview</h1><p>Performance calculated from authorised APP records in the selected reporting context.</p></div><div className="pi-actions"><Button variant="secondary" onClick={() => void data.refetch()}><RefreshCw size={16}/> Refresh</Button>{permissions.data?.permissions.includes('app.validation.run') && <Button variant="secondary" onClick={() => recalculate.mutate()} disabled={!filters.values.data_origin || recalculate.isPending}>Recalculate classifications</Button>}<a className="ds-button ds-button-secondary" href={`${environment.apiBase}/performance/overview/export${querySuffix(params)}`}><Download size={16}/> Excel</a><a className="ds-button ds-button-secondary" href={`${environment.apiBase}/performance/overview/export${querySuffix(new URLSearchParams([...params, ['format', 'pdf']]))}`}><Download size={16}/> PDF</a></div></header>
    {result?.data_origin === 'SYNTHETIC' && <div className="pi-banner" role="status">SYNTHETIC DATA — DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY</div>}
    <Filters values={filters.values} set={filters.set} programmes={result?.programmes_available ?? []}/>
    {data.isPending && <p role="status">Loading performance records…</p>}{data.isError && <div className="pi-error" role="alert">{data.error.message}. If the API reports mixed data origins, select Synthetic or Operational above.</div>}
    {result && <>
      {recalculate.isSuccess && <p role="status">Saved {recalculate.data.created} classification result(s).</p>}{recalculate.isError && <p role="alert">{recalculate.error.message}</p>}
      <div className="pi-context"><span>Last imported {result.last_updated_at ? new Date(result.last_updated_at).toLocaleString('en-ZA') : 'Unavailable'}</span><span>Reporting readiness: <strong>{result.readiness}</strong></span><span>Origin: <strong>{result.data_origin}</strong></span></div>
      <section className="pi-kpis" aria-label="Executive performance indicators">
        {[["APP indicators", result.total_indicators, 'All distinct indicators in this selection', ''], ["Valid reported", result.valid_reported, 'Records with comparable calculation results', ''], ["Meeting target", result.meeting_target, 'Achievement of at least 100%', 'min_achievement=100'], ["Below target", result.below_target, 'Achievement below 100%', 'max_achievement=100'], ["Ahead of target", result.ahead_of_schedule, 'Achievement above 100%', 'min_achievement=100.0001'], ["Data concerns", result.data_quality_concerns, 'Separate from performance classification', 'data_quality_concerns=true'], ["Overall achievement", 'Not comparable', 'Different units and methods are not combined', ''], ["Reporting readiness", result.readiness, 'Based on available record quality states', '']].map(([label, value, help, filter]) => <button className="pi-kpi" key={String(label)} onClick={() => { const [key, val] = String(filter).split('='); if (key) goScorecard(key, val); }}><span>{label}</span><strong>{fmt(value)}</strong><small>{help}</small></button>)}
      </section>
      <div className="pi-chart-grid"><DistributionChart data={result.distribution.filter((item) => item.count > 0)} theme={theme} onSelect={(status) => goScorecard('status', status)}/><ProgrammeStatusChart programmes={result.programmes} statusColours={statusColours} theme={theme} onSelect={(programme) => goScorecard('programme', programme)}/>{result.target_actual_by_unit.map((comparison) => <TargetActualChart key={comparison.unit} data={comparison.programmes.map((p) => ({ programme: p.programme, additive_target: p.target, additive_actual: p.actual }))} theme={theme} onSelect={(programme) => goScorecard('programme', programme)}/>)}</div>
      {trends.data && <PerformanceTrendChart data={trends.data.series} note={trends.data.note} theme={theme} onSelect={(indicatorId) => goScorecard('search', indicatorId)}/>}
      <section className="pi-panel"><h2>Programme performance</h2><div className="pi-table-wrap"><table className="ds-table"><thead><tr><th>Programme</th><th>Indicators</th><th>Valid</th><th>Additive target</th><th>Additive actual</th><th>Meeting target</th><th>Below target</th><th>Classification</th><th>Aggregation note</th></tr></thead><tbody>{result.programmes.map((p) => <tr key={p.programme}><th><button className="pi-text-button" onClick={() => goScorecard('programme', p.programme)}>{p.programme}</button></th><td>{p.total_indicators}</td><td>{p.valid_reported}</td><td>{fmt(p.additive_target)}</td><td>{fmt(p.additive_actual)}</td><td>{p.meeting_target}</td><td>{p.below_target}</td><td>{p.performance_classification.replaceAll('-', ' ')}</td><td>{p.aggregation_note}</td></tr>)}</tbody></table></div></section>
      <section className="pi-panel"><h2>Management Attention Required</h2><p>Performance concerns and data-quality concerns are displayed as separate columns.</p><RecordTable rows={result.attention} onSelect={(row) => goScorecard('search', row.indicator_id ?? '')}/></section>
    </>}
  </main>;
}

function RecordTable({ rows, onSelect }: { rows: RecordRow[]; onSelect?: (row: RecordRow) => void }) {
  if (!rows.length) return <p role="status">No matching indicator records.</p>;
  return <div className="pi-table-wrap"><table className="ds-table"><thead><tr><th>Indicator ID</th><th>Indicator</th><th>Programme</th><th>Unit</th><th>Baseline</th><th>Annual target</th><th>Period target</th><th>Period actual</th><th>Cumulative target</th><th>Cumulative actual</th><th>Variance</th><th>Achievement</th><th>Performance status</th><th>Data quality</th><th>Concern reason</th><th>Action</th></tr></thead><tbody>{rows.map((row) => <tr key={row.id}><td>{fmt(row.indicator_id)}</td><td>{fmt(row.indicator)}</td><td>{fmt(row.programme)}</td><td>{fmt(row.unit)}</td><td>{fmt(row.baseline)}</td><td>{fmt(row.annual_target)}</td><td>{fmt(row.period_target)}</td><td>{fmt(row.period_actual)}</td><td>{fmt(row.cumulative_target)}</td><td>{fmt(row.cumulative_actual)}</td><td>{fmt(row.variance)}</td><td>{fmt(row.achievement_percentage)}%</td><td><span className={`pi-status pi-${row.performance_status}`}>{fmt(row.classification_label)}</span></td><td>{fmt(row.data_quality_status)}</td><td>{fmt(row.concern_reason)}</td><td><button className="pi-text-button" onClick={() => onSelect?.(row)}>View</button></td></tr>)}</tbody></table></div>;
}

export function MasterAppScorecard() {
  const filters = usePerformanceFilters(); const params = useFiltersParams(filters.values); const [search, setSearch] = useState(''); const [category, setCategory] = useState(''); const [unit, setUnit] = useState(''); const [status, setStatus] = useState(''); const [page, setPage] = useState(1); const [selected, setSelected] = useState<RecordRow | null>(null);
  const requestParams = new URLSearchParams(params); requestParams.set('page', String(page)); requestParams.set('search', search); if (category) requestParams.set('category', category); if (unit) requestParams.set('unit', unit); if (status) requestParams.set('status', status);
  const query = useQuery({ queryKey: ['performance-scorecard', requestParams.toString()], queryFn: () => performanceRequest<Scorecard>(`/scorecard${querySuffix(requestParams)}`) });
  const details = useQuery({ queryKey: ['performance-indicator', selected?.id], enabled: !!selected, queryFn: () => performanceRequest<RecordRow & { dataset_id: string; findings?: Array<{ id: string; severity: string; description: string }>; rule_set_version?: number }>(`/scorecard/indicators/${selected!.id}`) });
  const evidence = useQuery({ queryKey: ['performance-indicator-evidence', selected?.id], enabled: !!selected, queryFn: () => performanceRequest<Array<{ id: string; filename: string; worksheet: string; cell: string; field: string | null; row: number }>>(`/scorecard/indicators/${selected!.id}/evidence`) });
  const history = useQuery({ queryKey: ['performance-indicator-history', selected?.id], enabled: !!selected, queryFn: () => performanceRequest<Array<{ financial_year: string | null; reporting_period: string | null; classification: string; explanation: string; classified_at: string }>>(`/scorecard/indicators/${selected!.id}/history`) });
  const download = (format: string) => { const exportParams = new URLSearchParams(requestParams); exportParams.set('format', format); const link = document.createElement('a'); link.href = `${environment.apiBase}/performance/scorecard/export${querySuffix(exportParams)}`; link.download = `chieta-scorecard.${format}`; link.click(); };
  return <main className="performance-intelligence"><header className="pi-heading"><div><p className="pi-eyebrow">E-07 · DB-25F</p><h1>Master APP Indicator Scorecard</h1><p>Search and inspect persisted APP indicator achievements.</p></div><div className="pi-actions"><Button variant="secondary" onClick={() => download('xlsx')}><Download size={16}/> Excel</Button><Button variant="secondary" onClick={() => download('pdf')}><Download size={16}/> PDF</Button></div></header>
    {query.data?.data_origin === 'SYNTHETIC' && <div className="pi-banner">SYNTHETIC DATA — DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY</div>}
    <Filters values={filters.values} set={filters.set} programmes={query.data ? [...new Set(query.data.items.map((r) => r.programme).filter((v): v is string => !!v))] : []}/>
    <label className="pi-search"><Search size={16}/><input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} placeholder="Search indicator ID or description"/></label>
    <div className="pi-filters" aria-label="Scorecard detail filters"><label>Category<input value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }} /></label><label>Measurement unit<input value={unit} onChange={(e) => { setUnit(e.target.value); setPage(1); }} /></label><label>Performance status<select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}><option value="">All statuses</option><option value="achieved">Achieved</option><option value="below-target">Below target</option><option value="nil-achievement">Nil achievement</option><option value="future-target">Future target</option><option value="unclassified">Unclassified</option></select></label></div>
    {query.isPending && <p role="status">Loading scorecard…</p>}{query.isError && <p role="alert">{query.error.message}. Select a data origin if the API reports mixed origins.</p>}
    {query.data && <><p>{query.data.total} indicator record(s) · Page {page}</p><RecordTable rows={query.data.items} onSelect={setSelected}/><div className="pi-pagination"><Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button><Button variant="secondary" disabled={page * query.data.page_size >= query.data.total} onClick={() => setPage(page + 1)}>Next</Button></div></>}
    <Sheet title={selected?.indicator ? `${selected.indicator_id}: ${selected.indicator}` : 'Indicator details'} description="APP performance record and protected source references." open={!!selected} onOpenChange={(open) => { if (!open) setSelected(null); }} className="pi-detail-sheet">{selected && (details.isPending ? <p role="status">Loading indicator details…</p> : details.data && <><p>{details.data.programme} · {details.data.category} · {details.data.unit}</p><h3>Performance classification</h3><p><strong>{details.data.classification_label}</strong> — {details.data.classification_explanation}</p><h3>Target and achievement</h3><dl className="pi-details"><dt>Baseline</dt><dd>{fmt(details.data.baseline)}</dd><dt>Annual target</dt><dd>{fmt(details.data.annual_target)}</dd><dt>Period target</dt><dd>{fmt(details.data.period_target)}</dd><dt>Period actual</dt><dd>{fmt(details.data.period_actual)}</dd><dt>Cumulative target</dt><dd>{fmt(details.data.cumulative_target)}</dd><dt>Cumulative actual</dt><dd>{fmt(details.data.cumulative_actual)}</dd><dt>Variance</dt><dd>{fmt(details.data.variance)}</dd><dt>Achievement</dt><dd>{fmt(details.data.achievement_percentage)}%</dd><dt>Rule set</dt><dd>v{fmt(details.data.rule_set_version)}</dd></dl><h3>Classification history</h3>{history.isPending ? <p>Loading classification history…</p> : history.data?.length ? <ul>{history.data.map((item, index) => <li key={`${item.classified_at}-${index}`}>{item.financial_year} {item.reporting_period}: {item.classification} — {item.explanation}</li>)}</ul> : <p>No saved recalculation history is available for this record.</p>}<h3>Source evidence</h3><Link to={`/catalogue/${details.data.dataset_id}`}>Open source dataset</Link>{evidence.isPending ? <p>Loading evidence references…</p> : evidence.isError ? <p>Evidence references are restricted for this account.</p> : <ul>{evidence.data?.map((item) => <li key={item.id}>{item.filename} · {item.worksheet} · {item.cell} ({item.field})</li>)}</ul>}<h3>Validation findings</h3><p>{details.data.findings?.length ?? 0} related validation finding(s)</p>{details.data.findings?.map((f) => <p key={f.id}>{f.severity}: {f.description}</p>)}</>)}</Sheet>
  </main>;
}

const defaultRules: RuleConfig[] = [
  { robot_id: 'achieved', label: 'Achieved', description: 'Achievement is at or above the configured threshold.', colour: '#1e8e3e', minimum: '100', maximum: null, direction: 'any', priority: 1, enabled: true },
  { robot_id: 'below-target', label: 'Below target', description: 'Positive achievement is below target.', colour: '#e8a317', minimum: '0.0001', maximum: '100', direction: 'any', priority: 2, enabled: true },
  { robot_id: 'nil-achievement', label: 'Nil achievement', description: 'No achievement was reported.', colour: '#d93025', minimum: '0', maximum: '0.0001', direction: 'any', priority: 3, enabled: true },
  { robot_id: 'future-target', label: 'Future target', description: 'Indicator is not due in this reporting period.', colour: '#1a73e8', minimum: null, maximum: null, direction: 'any', priority: 4, enabled: true },
];

export function StatusRulesConfiguration() {
  const client = useQueryClient(); const { csrfToken } = useCsrfToken(); const sets = useQuery({ queryKey: ['performance-status-rules'], queryFn: () => performanceRequest<RuleSet[]>('/status-rules') });
  const active = sets.data?.[0]; const [value, setValue] = useState(''); const [result, setResult] = useState(''); const [rationale, setRationale] = useState('Provisional development threshold adjustment.'); const [effectiveYear, setEffectiveYear] = useState(''); const [effectivePeriod, setEffectivePeriod] = useState(''); const [testDirection, setTestDirection] = useState('higher_is_better'); const [testMethod, setTestMethod] = useState('sum'); const [editableRules, setEditableRules] = useState(defaultRules);
  useEffect(() => { if (active?.rules.length) setEditableRules(active.rules); }, [active]);
  const updateRule = (index: number, field: string, value: string) => setEditableRules((current) => current.map((rule, i) => i === index ? { ...rule, [field]: value } : rule));
  const create = useMutation({ mutationFn: () => performanceRequest('/status-rules', { method: 'POST', csrfToken, body: { change_rationale: rationale, effective_financial_year: effectiveYear || null, effective_reporting_period: effectivePeriod || null, rules: editableRules } }), onSuccess: () => void client.invalidateQueries({ queryKey: ['performance-status-rules'] }) });
  const workflow = useMutation({ mutationFn: (action: string) => performanceRequest(`/status-rules/${active!.id}/${action}`, { method: 'POST', csrfToken, body: {} }), onSuccess: () => void client.invalidateQueries({ queryKey: ['performance-status-rules'] }) });
  const test = useMutation({ mutationFn: () => performanceRequest<{ label: string; explanation: string; threshold: { minimum: string | null; maximum: string | null }; provisional: boolean }>(`/status-rules/${active!.id}/test`, { method: 'POST', csrfToken, body: { achievement_percentage: value, direction: testDirection, methodology: testMethod } }), onSuccess: (data) => setResult(`${data.label}: ${data.explanation}`) });
  return <main className="performance-intelligence"><header className="pi-heading"><div><p className="pi-eyebrow">E-20</p><h1>Status Rules and Four-Robot Configuration</h1><p>Rule versions preserve their thresholds and approval history.</p></div></header>
    {sets.isPending && <p role="status">Loading rule sets…</p>}{sets.isError && <p role="alert">{sets.error.message}</p>}
    {active && <><div className="pi-banner"><ShieldAlert size={18}/> {active.provisional ? 'PROVISIONAL DEVELOPMENT RULES — NOT APPROVED CHIETA POLICY' : 'Approved rule set'}</div><section className="pi-panel"><h2>Latest rule set · v{active.version}</h2><p>Status: {active.status}. Effective year: {fmt(active.effective_financial_year)} · period: {fmt(active.effective_reporting_period)}. {active.change_rationale}</p><div className="pi-rule-grid">{active.rules.map((r, index) => <article key={r.id ?? r.robot_id} className="pi-rule" style={{ borderInlineStartColor: editableRules[index]?.colour ?? r.colour }}><label>Classification label<input value={editableRules[index]?.label ?? r.label} onChange={(e) => updateRule(index, 'label', e.target.value)} /></label><label>Description<input value={editableRules[index]?.description ?? r.description} onChange={(e) => updateRule(index, 'description', e.target.value)} /></label><label>Display colour<input type="color" value={editableRules[index]?.colour ?? r.colour} onChange={(e) => updateRule(index, 'colour', e.target.value)} /></label><label>Minimum achievement %<input type="number" step="any" value={editableRules[index]?.minimum ?? ''} onChange={(e) => updateRule(index, 'minimum', e.target.value)} placeholder="No minimum" /></label><label>Maximum achievement %<input type="number" step="any" value={editableRules[index]?.maximum ?? ''} onChange={(e) => updateRule(index, 'maximum', e.target.value)} placeholder="No maximum" /></label><label>Indicator direction<select value={editableRules[index]?.direction ?? r.direction} onChange={(e) => updateRule(index, 'direction', e.target.value)}><option value="any">Any direction</option><option value="higher_is_better">Higher is better</option><option value="lower_is_better">Lower is better</option></select></label><label>Calculation methodology<input value={editableRules[index]?.methodology ?? ''} onChange={(e) => updateRule(index, 'methodology', e.target.value)} placeholder="All methods" /></label></article>)}</div></section>
      <section className="pi-panel"><h2>Test a rule</h2><p>Test values run in an isolated request and do not change APP records.</p><label>Achievement percentage<input type="number" step="any" value={value} onChange={(e) => setValue(e.target.value)}/></label><label>Direction<select value={testDirection} onChange={(e) => setTestDirection(e.target.value)}><option value="higher_is_better">Higher is better</option><option value="lower_is_better">Lower is better</option></select></label><label>Methodology<input value={testMethod} onChange={(e) => setTestMethod(e.target.value)} /></label><Button disabled={!value || test.isPending} onClick={() => test.mutate()}>{test.isPending ? 'Testing…' : 'Run rule test'}</Button>{result && <p role="status">{result}</p>}{test.isError && <p role="alert">{test.error.message}</p>}</section>
      <section className="pi-panel"><h2>Create a new immutable version</h2><p>Use a change rationale. Save the threshold edits below as a new draft version.</p><label>Effective financial year<input value={effectiveYear} onChange={(e) => setEffectiveYear(e.target.value)} /></label><label>Effective reporting period<input value={effectivePeriod} onChange={(e) => setEffectivePeriod(e.target.value)} /></label><label>Change rationale<input value={rationale} onChange={(e) => setRationale(e.target.value)}/></label><Button disabled={create.isPending} onClick={() => create.mutate()}>Create draft version</Button>{create.isError && <p role="alert">{create.error.message}</p>}</section>
      <section className="pi-panel"><h2>Approval workflow</h2><div className="pi-actions">{active.status === 'draft' && <Button onClick={() => workflow.mutate('submit')}>Submit for review</Button>}{active.status === 'under_review' && <Button onClick={() => workflow.mutate('approve')}>Approve</Button>}{active.status === 'approved' && <Button onClick={() => workflow.mutate('activate')}>Activate</Button>}</div>{workflow.isError && <p role="alert">{workflow.error.message}</p>}</section></>}
    {!active && <section className="pi-panel"><h2>No rule set found</h2><p>Apply the Phase 5 migration to create provisional development rules.</p></section>}
  </main>;
}

function useCsrfToken() {
  const { session } = useIdentity();
  return { csrfToken: session?.csrf_token };
}
