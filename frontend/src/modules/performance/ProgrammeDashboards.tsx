import { useState } from 'react';
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Download } from 'lucide-react';
import { environment } from '../../config/environment';
import { identityRequest } from '../../api/client/identity';
import { Sheet } from '../../components/overlays';
import { useTheme } from '../../design/theme';
import { DistributionChart, PerformanceTrendChart, TargetActualChart } from './PerformanceVisuals';
import './performance-intelligence.css';

type Item = { id: string; indicator_id: string | null; indicator: string | null; programme: string | null; category: string | null; unit: string | null; baseline: string | null; annual_target: string | null; period_target: string | null; period_actual: string | null; cumulative_target: string | null; cumulative_actual: string | null; variance: string | null; achievement_percentage: string | null; performance_status: string; classification_label: string; classification_explanation: string; data_quality_status: string; concern_reason: string | null; data_origin: string };
type Dashboard = { programme_id: number; programme: string; description_status: string; total_indicators: number; valid_reported: number; meeting_target: number; below_target: number; ahead_of_schedule: number; data_quality_concerns: number; readiness: string; data_origin: string; last_updated_at: string | null; distribution: Array<{ status: string; label: string; colour: string; count: number }>; target_actual_by_unit: Array<{ unit: string; programmes: Array<{ programme: string; target: string | null; actual: string | null }> }>; categories: Array<{ name: string; total_indicators: number; valid_reported: number; below_target: number; readiness: string }>; attention: Item[]; records: Item[] };
const names = ['', 'Administration', 'Research and Skills Planning', 'Occupationally Directed Programmes', 'Education and Training Quality Assurance'];
const suffix = (p: URLSearchParams) => p.toString() ? `?${p}` : '';

export function ProgrammePerformanceDashboard({ programmeNumber: propNumber }: { programmeNumber?: number }) {
  const paramsRoute = useParams();
  const location = useLocation();
  const programmeNumber = propNumber ?? Number(paramsRoute.programmeId);
  const categoryPage = location.pathname.endsWith('/categories');
  const [query, setQuery] = useSearchParams();
  const [search, setSearch] = useState(query.get('search') ?? '');
  const [status, setStatus] = useState(query.get('status') ?? '');
  const [selected, setSelected] = useState<Item | null>(null);
  const { theme } = useTheme();
  const params = new URLSearchParams(query);
  if (search) params.set('search', search); else params.delete('search');
  if (status) params.set('status', status); else params.delete('status');
  const dashboard = useQuery({ queryKey: ['programme-dashboard', programmeNumber, params.toString()], queryFn: () => identityRequest<Dashboard>(`/programmes/${programmeNumber}/overview${suffix(params)}`) });
  const options = useQuery({ queryKey: ['performance-filter-options'], queryFn: () => identityRequest<{ financial_years: string[]; periods: string[]; origins: string[]; versions: Array<{ id: string; label: string }> }>('/performance/overview/options') });
  const categories = dashboard.data?.categories ?? [];
  const update = (key: string, value: string) => { const next = new URLSearchParams(query); if (value) next.set(key, value); else next.delete(key); setQuery(next); };
  const chosenCategory = query.get('category') ?? '';
  const exportParams = new URLSearchParams(params); exportParams.set('format', 'xlsx');
  const exportUrl = `${environment.apiBase}/programmes/${programmeNumber}/${programmeNumber === 3 && chosenCategory ? `categories/${encodeURIComponent(chosenCategory)}/` : ''}export${suffix(exportParams)}`;
  const visible = dashboard.data?.records ?? [];
  const programmeName = names[programmeNumber] ?? 'Strategic Programme';
  return <main className="performance-intelligence">
    <nav aria-label="Breadcrumb"><Link to="/performance/overview">Organisational Performance</Link> / <Link to="/performance/overview">Strategic Programmes</Link> / {programmeName}</nav>
    <header className="pi-heading"><div><p className="pi-eyebrow">{categoryPage ? 'E-05 · Programme category' : `E-${programmeNumber === 4 ? '06' : String(programmeNumber + 1).padStart(2, '0')} · Strategic Programme`}</p><h1>{categoryPage ? 'Programme 3 Category Dashboard' : `Programme ${programmeNumber}: ${programmeName}`}</h1><p>{dashboard.data?.description_status ?? 'Programme context is based on persisted APP records.'}</p></div><div className="pi-actions"><a className="ds-button ds-button-secondary" href={exportUrl}><Download size={16}/> Excel report</a><a className="ds-button ds-button-secondary" href={exportUrl.replace('format=xlsx','format=pdf')}>PDF report</a></div></header>
    {dashboard.data?.data_origin === 'SYNTHETIC' && <div className="pi-banner">SYNTHETIC DATA — DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY</div>}
    <div className="pi-filters" aria-label="Programme reporting filters">
      <label>Financial year<select value={query.get('financial_year') ?? ''} onChange={(e) => update('financial_year', e.target.value)}><option value="">All years</option>{(options.data?.financial_years ?? []).map((v) => <option key={v}>{v}</option>)}</select></label>
      <label>Reporting period<select value={query.get('reporting_period') ?? ''} onChange={(e) => update('reporting_period', e.target.value)}><option value="">All periods</option>{(options.data?.periods ?? []).map((v, i) => <option key={`${v}-${i}`}>{v}</option>)}</select></label>
      <label>Data origin<select value={query.get('data_origin') ?? ''} onChange={(e) => update('data_origin', e.target.value)}><option value="">Select origin</option>{(options.data?.origins ?? []).map((v) => <option key={v}>{v}</option>)}</select></label>
      <label>Dataset version<select value={query.get('dataset_version_id') ?? ''} onChange={(e) => update('dataset_version_id', e.target.value)}><option value="">Latest available</option>{(options.data?.versions ?? []).map((v) => <option key={v.id} value={v.id}>{v.label}</option>)}</select></label>
      {programmeNumber === 3 && <label>Programme category<select value={chosenCategory} onChange={(e) => update('category', e.target.value)}><option value="">All categories</option>{categories.map((c) => <option key={c.name}>{c.name}</option>)}</select></label>}
      <label>Indicator search<input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="ID or description" /></label>
      <label>Classification<select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All classifications</option>{['achieved','below-target','nil-achievement','future-target','unclassified'].map((v) => <option key={v} value={v}>{v.replaceAll('-', ' ')}</option>)}</select></label>
    </div>
    {dashboard.isPending && <p role="status">Loading programme performance…</p>}{dashboard.isError && <p role="alert">{dashboard.error.message}</p>}
    {dashboard.data && <>
      <div className="pi-context"><span>Last updated: {dashboard.data.last_updated_at ? new Date(dashboard.data.last_updated_at).toLocaleString('en-ZA') : 'Unavailable'}</span><span>Readiness: <strong>{dashboard.data.readiness}</strong></span><span>Origin: <strong>{dashboard.data.data_origin}</strong></span></div>
      <section className="pi-kpis" aria-label="Programme performance indicators">{[['Total APP indicators',dashboard.data.total_indicators],['Valid reported',dashboard.data.valid_reported],['Meeting target',dashboard.data.meeting_target],['Below target',dashboard.data.below_target],['Ahead of target',dashboard.data.ahead_of_schedule],['Management attention',dashboard.data.attention.length],['Overall achievement','Not comparable'],['Reporting readiness',dashboard.data.readiness]].map(([label,value]) => <article className="pi-kpi" key={String(label)}><span>{label}</span><strong>{value}</strong><small>{label === 'Overall achievement' ? 'Units and methodologies are not combined.' : `Selected reporting context · ${query.get('reporting_period') ?? 'all available periods'}`}</small></article>)}</section>
      {programmeNumber === 3 && <section className="pi-panel"><h2>Programme 3 categories</h2>{categories.length ? <div className="pi-table-wrap"><table className="ds-table"><thead><tr><th>Category</th><th>Indicators</th><th>Valid</th><th>Below target</th><th>Readiness</th><th>Action</th></tr></thead><tbody>{categories.map((c) => <tr key={c.name}><th>{c.name}</th><td>{c.total_indicators}</td><td>{c.valid_reported}</td><td>{c.below_target}</td><td>{c.readiness}</td><td><Link to={`/performance/programmes/3/categories?${new URLSearchParams([...query,['category',c.name]])}`}>Analyse category</Link></td></tr>)}</tbody></table></div> : <p role="status">No categories are present in the selected APP records.</p>}</section>}
      <div className="pi-chart-grid"><DistributionChart data={dashboard.data.distribution.filter((v) => v.count > 0)} theme={theme} onSelect={(v) => setStatus(v)}/>{dashboard.data.target_actual_by_unit.map((v) => <TargetActualChart key={v.unit} data={v.programmes.map((p) => ({programme:p.programme,additive_target:p.target,additive_actual:p.actual}))} theme={theme}/> )}</div>
      <PerformanceTrend query={params} category={chosenCategory} programmeNumber={programmeNumber} theme={theme}/>
      <section className="pi-panel"><h2>Programme Management Attention</h2>{dashboard.data.attention.length ? <IndicatorTable rows={dashboard.data.attention} onSelect={setSelected}/> : <p role="status">No indicators currently require attention in this selection.</p>}</section>
      <section className="pi-panel"><h2>Programme indicator scorecard</h2><IndicatorTable rows={visible} onSelect={setSelected}/></section>
    </>}
    <IndicatorDetails selected={selected} onClose={() => setSelected(null)}/>
  </main>;
}

function PerformanceTrend({ query, category, programmeNumber, theme }: { query: URLSearchParams; category: string; programmeNumber: number; theme: ReturnType<typeof useTheme>['theme'] }) {
  const params = new URLSearchParams(query); params.delete('reporting_period'); params.delete('search'); params.delete('status');
  const trends = useQuery({ queryKey: ['programme-trends', programmeNumber, params.toString(), category], queryFn: () => identityRequest<{series:Array<{indicator_id:string;indicator:string|null;values:Array<{period:string;achievement:string}>}>;note:string}>(`/programmes/${programmeNumber}/trends${suffix(params)}`) });
  return trends.data?.series.length ? <PerformanceTrendChart data={trends.data.series} note={trends.data.note} theme={theme}/> : <p role="status">No comparable historical periods are available yet.</p>;
}

function IndicatorTable({ rows, onSelect }: { rows: Item[]; onSelect: (item: Item) => void }) {
  if (!rows.length) return <p role="status">No matching indicator records.</p>;
  return <div className="pi-table-wrap"><table className="ds-table"><thead><tr><th>ID</th><th>Indicator</th><th>Category</th><th>Unit</th><th>Annual target</th><th>Period target</th><th>Period actual</th><th>Cumulative target</th><th>Cumulative actual</th><th>Variance</th><th>Achievement</th><th>Classification</th><th>Data quality</th><th>Action</th></tr></thead><tbody>{rows.map((r) => <tr key={r.id}><td>{r.indicator_id}</td><td>{r.indicator}</td><td>{r.category ?? 'Unavailable'}</td><td>{r.unit ?? 'Unavailable'}</td><td>{r.annual_target ?? 'Unavailable'}</td><td>{r.period_target ?? 'Unavailable'}</td><td>{r.period_actual ?? 'Unavailable'}</td><td>{r.cumulative_target ?? 'Unavailable'}</td><td>{r.cumulative_actual ?? 'Unavailable'}</td><td>{r.variance ?? 'Unavailable'}</td><td>{r.achievement_percentage ? `${r.achievement_percentage}%` : 'Unavailable'}</td><td>{r.classification_label}</td><td>{r.data_quality_status}</td><td><button className="pi-text-button" onClick={() => onSelect(r)}>View details</button></td></tr>)}</tbody></table></div>;
}

function IndicatorDetails({ selected, onClose }: { selected: Item | null; onClose: () => void }) {
  const detail = useQuery({ queryKey: ['performance-indicator', selected?.id], enabled: !!selected, queryFn: () => identityRequest<Record<string, unknown>>(`/performance/scorecard/indicators/${selected!.id}`) });
  const evidence = useQuery({ queryKey: ['performance-indicator-evidence', selected?.id], enabled: !!selected, queryFn: () => identityRequest<Array<{filename:string;worksheet:string;cell:string;field:string|null;row:number}>>(`/performance/scorecard/indicators/${selected!.id}/evidence`) });
  const history = useQuery({ queryKey: ['performance-indicator-history', selected?.id], enabled: !!selected, queryFn: () => identityRequest<Array<{financial_year:string|null;reporting_period:string|null;classification:string;explanation:string}>>(`/performance/scorecard/indicators/${selected!.id}/history`) });
  return <Sheet title={selected?.indicator ?? 'Indicator details'} description="APP record, classification and protected source references." open={!!selected} onOpenChange={(open) => { if (!open) onClose(); }} className="pi-detail-sheet">{selected && <>{detail.isPending ? <p role="status">Loading indicator details…</p> : detail.data && <><h3>Classification</h3><p>{String(detail.data.classification_label)} — {String(detail.data.classification_explanation)}</p><h3>Calculation and validation</h3><p>{selected.unit ?? 'Unit unavailable'} · {String(detail.data.calculation_method ?? 'Method unavailable')} · {selected.data_quality_status}</p><h3>Source evidence</h3>{evidence.data?.map((e,i) => <p key={`${e.filename}-${e.cell}-${i}`}>{e.filename} · {e.worksheet} · {e.cell} · {e.field ?? 'Source'} · row {e.row}</p>) ?? <p>Evidence unavailable or not permitted.</p>}<h3>Classification history</h3>{history.data?.length ? history.data.map((v,i)=><p key={i}>{v.financial_year} {v.reporting_period}: {v.classification} — {v.explanation}</p>) : <p>No saved classification history.</p>}</>}</>}</Sheet>;
}
