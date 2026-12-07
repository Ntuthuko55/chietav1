import { useMemo } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Download } from 'lucide-react';
import { identityRequest } from '../../api/client/identity';
import { environment } from '../../config/environment';
import { useTheme } from '../../design/theme';
import { DistributionChart, PerformanceTrendChart } from './PerformanceVisuals';
import './performance-intelligence.css';

type Item = {
  id?: string; indicator_id?: string | null; indicator?: string | null; programme?: string | null;
  category?: string | null; unit?: string | null; reporting_period?: string | null;
  period_target?: string | null; period_actual?: string | null; variance?: string | null;
  achievement_percentage?: string | null; annual_achievement_percentage?: string | null;
  classification_label?: string | null; performance_status?: string | null;
  data_quality_status?: string | null; concern_reason?: string | null;
  trend?: string | null; readiness_proxy?: string | null;
  quarters?: Record<string, { target: string | null; actual: string | null; achievement: string | null; classification: string | null }>;
  [key: string]: unknown;
};
type Payload = { kind: string; data_origin: string; financial_year: string | null; reporting_period: string | null; total: number; page: number; page_size: number; metrics: Record<string, unknown>; distribution: Array<{status:string;label:string;colour:string;count:number}>; items: Item[] };
type Options = { financial_years: string[]; periods: string[]; programmes: string[]; categories: string[]; origins: string[]; versions: Array<{id:string;label:string}> };
const titles: Record<string, string> = {
  quarterly: 'Quarterly Comparison Dashboard',
  'six-monthly': 'Six-monthly Performance Report',
  'annual-progress': 'Annual Target Progress Dashboard',
  'ahead-of-schedule': 'Ahead-of-Schedule Dashboard',
  'upcoming-readiness': 'Upcoming Target Readiness Dashboard',
  variance: 'Performance Variance Dashboard',
  'high-achievement': 'High Achievement Dashboard',
};
const ids: Record<string, string> = { quarterly: 'E-09', 'six-monthly': 'E-10', 'annual-progress': 'E-11', 'ahead-of-schedule': 'E-12', 'upcoming-readiness': 'E-13', variance: 'E-14', 'high-achievement': 'E-15' };
const suffix = (query: URLSearchParams) => query.toString() ? `?${query.toString()}` : '';

export function AdvancedPerformanceDashboard({ kind }: { kind: keyof typeof titles }) {
  const [query, setQuery] = useSearchParams();
  const { theme } = useTheme();
  const options = useQuery({ queryKey: ['analytics-options'], queryFn: () => identityRequest<Options>('/performance/analytics/options') });
  const params = new URLSearchParams(query);
  const page = Number(params.get('page') ?? '1');
  const data = useQuery({ queryKey: ['advanced-analytics', kind, params.toString()], queryFn: () => identityRequest<Payload>(`/performance/analytics/${kind}${suffix(params)}`) });
  const update = (key: string, value: string) => { const next = new URLSearchParams(query); if (value) next.set(key,value); else next.delete(key); next.delete('page'); setQuery(next); };
  const items = useMemo(() => data.data?.items ?? [], [data.data?.items]);
  const trend = useMemo(() => {
    if (kind === 'quarterly') return items.filter((item) => item.quarters).map((item) => ({ indicator_id: item.indicator_id ?? '', indicator: item.indicator ?? null, values: ['Q1','Q2','Q3','Q4'].flatMap((period) => item.quarters?.[period]?.achievement ? [{period,achievement:item.quarters[period].achievement!}] : []) })).filter((series) => series.values.length > 0);
    return items.filter((item) => item.achievement_percentage || item.annual_achievement_percentage).slice(0,24).map((item) => ({ indicator_id:item.indicator_id ?? '', indicator:item.indicator ?? null, values:[{period:String(item.reporting_period ?? query.get('financial_year') ?? 'Selected period'),achievement:String(item.annual_achievement_percentage ?? item.achievement_percentage)}] }));
  },[items,kind,query]);
  const exportParams = new URLSearchParams(query); exportParams.set('format','xlsx');
  const kpis = Object.entries(data.data?.metrics ?? {});
  return <main className="performance-intelligence">
    <nav aria-label="Breadcrumb"><Link to="/performance/overview">Organisational Performance</Link> / Advanced monitoring / {titles[kind]}</nav>
    <header className="pi-heading"><div><p className="pi-eyebrow">{ids[kind]}</p><h1>{titles[kind]}</h1><p>Calculated from authorized persisted APP records using Phase 4 values and Phase 5 classifications.</p></div><div className="pi-actions"><a className="ds-button ds-button-secondary" href={`${environment.apiBase}/performance/analytics/${kind}/export${suffix(exportParams)}`}><Download size={16}/> Excel</a><a className="ds-button ds-button-secondary" href={`${environment.apiBase}/performance/analytics/${kind}/export${suffix(new URLSearchParams([...exportParams,['format','pdf']]))}`}><Download size={16}/> PDF</a></div></header>
    {data.data?.data_origin === 'SYNTHETIC' && <div className="pi-banner">SYNTHETIC DATA — DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY</div>}
    <div className="pi-filters" aria-label="Analytical filters">
      <label>Financial year<select value={query.get('financial_year') ?? ''} onChange={(e)=>update('financial_year',e.target.value)}><option value="">All years</option>{(options.data?.financial_years ?? []).map((v)=><option key={v}>{v}</option>)}</select></label>
      <label>Reporting period<select value={query.get('reporting_period') ?? ''} onChange={(e)=>update('reporting_period',e.target.value)}><option value="">All periods</option>{(options.data?.periods ?? []).map((v)=><option key={v}>{v}</option>)}</select></label>
      <label>Programme<select value={query.get('programme') ?? ''} onChange={(e)=>update('programme',e.target.value)}><option value="">All programmes</option>{(options.data?.programmes ?? []).map((v)=><option key={v}>{v}</option>)}</select></label>
      <label>Category<select value={query.get('category') ?? ''} onChange={(e)=>update('category',e.target.value)}><option value="">All categories</option>{(options.data?.categories ?? []).map((v)=><option key={v}>{v}</option>)}</select></label>
      <label>Classification<select value={query.get('status') ?? ''} onChange={(e)=>update('status',e.target.value)}><option value="">All classifications</option>{['achieved','below-target','nil-achievement','future-target','unclassified'].map((v)=><option key={v}>{v}</option>)}</select></label>
      <label>Indicator search<input value={query.get('search') ?? ''} onChange={(e)=>update('search',e.target.value)} placeholder="ID or description" /></label>
      <label>Data origin<select value={query.get('data_origin') ?? ''} onChange={(e)=>update('data_origin',e.target.value)}><option value="">Select origin</option>{(options.data?.origins ?? []).map((v)=><option key={v}>{v}</option>)}</select></label>
      <label>Dataset version<select value={query.get('dataset_version_id') ?? ''} onChange={(e)=>update('dataset_version_id',e.target.value)}><option value="">Latest available</option>{(options.data?.versions ?? []).map((v)=><option key={v.id} value={v.id}>{v.label}</option>)}</select></label>
      {kind === 'quarterly' && <><label>Compare first quarter<select value={query.get('first_period') ?? ''} onChange={(e)=>update('first_period',e.target.value)}><option value="">Choose period</option>{(options.data?.periods ?? []).filter((v)=>/^Q[1-4]$/i.test(v)).map((v)=><option key={v}>{v}</option>)}</select></label><label>Compare second quarter<select value={query.get('second_period') ?? ''} onChange={(e)=>update('second_period',e.target.value)}><option value="">Choose period</option>{(options.data?.periods ?? []).filter((v)=>/^Q[1-4]$/i.test(v)).map((v)=><option key={v}>{v}</option>)}</select></label></>}
    </div>
    {data.isPending && <p role="status">Loading analytical records…</p>}{data.isError && <p role="alert">{data.error.message}</p>}
    {data.data && <>
      <div className="pi-context"><span>Financial year: <strong>{data.data.financial_year ?? 'All available'}</strong></span><span>Period: <strong>{data.data.reporting_period ?? 'All available'}</strong></span><span>Origin: <strong>{data.data.data_origin}</strong></span><span>{data.data.total} matching indicator(s)</span></div>
      <section className="pi-kpis" aria-label="Analytical measures">{kpis.map(([key,value])=><article className="pi-kpi" key={key}><span>{key.replaceAll('_',' ')}</span><strong>{String(value)}</strong></article>)}</section>
      {typeof data.data.metrics.note === 'string' && <p className="pi-panel">{data.data.metrics.note}</p>}{typeof data.data.metrics.comparison_note === 'string' && <p className="pi-panel">{data.data.metrics.comparison_note}</p>}
      <div className="pi-chart-grid"><DistributionChart data={data.data.distribution.filter((item)=>item.count>0)} theme={theme} onSelect={(status)=>update('status',status)}/>{trend.length>0 && <PerformanceTrendChart data={trend} note="Only persisted results from the selected context are displayed." theme={theme}/>}</div>
      <section className="pi-panel"><h2>{kind === 'quarterly' ? 'Quarterly comparison' : titles[kind]}</h2><AnalyticalTable kind={kind} items={items}/><div className="pi-pagination"><button className="ds-button ds-button-secondary" disabled={page <= 1} onClick={()=>update('page',String(page-1))}>Previous</button><span>Page {page}</span><button className="ds-button ds-button-secondary" disabled={page*data.data.page_size >= data.data.total} onClick={()=>update('page',String(page+1))}>Next</button></div></section>
    </>}
  </main>;
}

function AnalyticalTable({kind,items}:{kind:string;items:Item[]}) {
  if (!items.length) return <p role="status">No matching persisted records are available for this selection.</p>;
  return <div className="pi-table-wrap"><table className="ds-table"><thead><tr>{kind === 'quarterly' ? <><th>Indicator ID</th><th>Indicator</th><th>Programme</th>{['Q1','Q2','Q3','Q4'].flatMap((q)=><><th key={`${q}-t`}>{q} target</th><th key={`${q}-a`}>{q} actual</th></>)}<th>Variance</th><th>Classification</th><th>Trend</th><th>Action</th></> : <><th>Indicator ID</th><th>Indicator</th><th>Programme</th><th>Category</th><th>Period target</th><th>Actual</th><th>Variance</th><th>Achievement</th><th>Classification / readiness</th><th>Data quality</th><th>Action</th></>}</tr></thead><tbody>{items.map((item,index)=><tr key={`${item.id ?? item.indicator_id}-${index}`}><td>{item.indicator_id ?? 'Unavailable'}</td><td>{item.indicator ?? 'Unavailable'}</td><td>{item.programme ?? 'Unavailable'}</td>{kind==='quarterly' ? <>{['Q1','Q2','Q3','Q4'].flatMap((q)=><><td key={`${q}-target`}>{item.quarters?.[q]?.target ?? '—'}</td><td key={`${q}-actual`}>{item.quarters?.[q]?.actual ?? '—'}</td></>)}<td>{String(item.variance ?? '—')}</td><td>{String(item.classification ?? '—')}</td><td>{String(item.trend ?? '—')}</td></> : <><td>{item.category ?? 'Unavailable'}</td><td>{String(item.period_target ?? 'Unavailable')}</td><td>{String(item.period_actual ?? 'Unavailable')}</td><td>{String(item.variance ?? 'Unavailable')}</td><td>{String(item.annual_achievement_percentage ?? item.achievement_percentage ?? 'Unavailable')}</td><td>{String(item.classification_label ?? item.readiness_proxy ?? 'Unclassified')}</td><td>{String(item.data_quality_status ?? 'Unavailable')}</td></>}<td>{item.indicator_id ? <Link to={`/performance/indicators/${encodeURIComponent(item.indicator_id)}${window.location.search}`}>Open E-08</Link> : 'Unavailable'}</td></tr>)}</tbody></table></div>;
}

export function FullIndicatorDrilldown() {
  const { indicatorId = '' } = useParams();
  const [query] = useSearchParams();
  const { theme } = useTheme();
  const params = new URLSearchParams(query);
  const detail = useQuery({ queryKey:['full-indicator-analysis',indicatorId,params.toString()],queryFn:()=>identityRequest<{indicator_id:string;records:Item[];evidence:Array<Record<string,string>>;findings:Array<Record<string,string>>;history:Array<Record<string,string>>;insights:string[];readiness:string;rule_set_version:number|null}>(`/performance/analytics/indicators/${encodeURIComponent(indicatorId)}${suffix(params)}`) });
  const trend = useMemo(()=>detail.data?.records.filter((r)=>r.achievement_percentage).map((r)=>({indicator_id:indicatorId,indicator:r.indicator ?? null,values:[{period:`${r.financial_year ?? ''} ${r.reporting_period ?? ''}`,achievement:r.achievement_percentage!}]})) ?? [],[detail.data,indicatorId]);
  return <main className="performance-intelligence"><nav aria-label="Breadcrumb"><Link to="/performance/scorecard">Master APP Indicator Scorecard</Link> / E-08 Full Indicator Drill-down</nav><header className="pi-heading"><div><p className="pi-eyebrow">E-08</p><h1>{detail.data?.records[0]?.indicator ?? `Indicator ${indicatorId}`}</h1><p>{indicatorId} · {detail.data?.records[0]?.programme ?? 'Programme unavailable'}</p></div></header>
    {detail.data?.records[0]?.data_origin === 'SYNTHETIC' && <div className="pi-banner">SYNTHETIC DATA — DEVELOPMENT AND DEMONSTRATION PURPOSES ONLY</div>}
    {detail.isPending && <p role="status">Loading indicator history…</p>}{detail.isError && <p role="alert">{detail.error.message}</p>}
    {detail.data && <><section className="pi-kpis">{[['Readiness',detail.data.readiness],['Records',detail.data.records.length],['Rule set version',detail.data.rule_set_version ?? 'Unavailable']].map(([label,value])=><article className="pi-kpi" key={String(label)}><span>{label}</span><strong>{value}</strong></article>)}</section><section className="pi-panel"><h2>Explainable observations</h2><ul>{detail.data.insights.map((insight)=><li key={insight}>{insight}</li>)}</ul></section>{trend.length>0 && <PerformanceTrendChart data={trend} note="Persisted indicator achievement by reporting context." theme={theme}/>}<section className="pi-panel"><h2>Period history and calculation</h2><AnalyticalTable kind="indicator" items={detail.data.records}/></section><section className="pi-panel"><h2>Source evidence</h2>{detail.data.evidence.length ? detail.data.evidence.map((e,i)=><p key={i}>{e.filename} · {e.worksheet} · {e.cell} · {e.field} · row {e.row} · dataset version {e.dataset_version_id}</p>) : <p>Evidence is unavailable or your role cannot access it.</p>}</section><section className="pi-panel"><h2>Validation findings</h2>{detail.data.findings.length ? detail.data.findings.map((f,i)=><p key={i}>{f.severity} · {f.status}: {f.description}</p>) : <p>No saved findings for these records.</p>}</section><section className="pi-panel"><h2>Classification history</h2>{detail.data.history.length ? detail.data.history.map((h,i)=><p key={i}>{h.financial_year} {h.reporting_period}: {h.classification} — {h.explanation}</p>) : <p>No persisted classification history.</p>}</section></>}
  </main>;
}
