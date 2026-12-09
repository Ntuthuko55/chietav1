import { useEffect, useMemo, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { LineChart } from 'echarts/charts';
import {
  AriaComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components';
import { init, use as register } from 'echarts/core';
import { CanvasRenderer } from 'echarts/renderers';
import { identityRequest } from '../../api/client/identity';
import { environment } from '../../config/environment';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { Button } from '../../components/buttons';
import './predictive-analytics.css';

register([
  LineChart,
  AriaComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
  CanvasRenderer,
]);

type Period = { id: string; code: string; label: string };
type Options = {
  financial_years: Array<{ label: string; starts_at: string; ends_at: string }>;
  origins: string[];
  programmes: string[];
  indicators: string[];
  categories: string[];
};
type Forecast = {
  id?: string;
  indicator_id: string;
  indicator?: string | null;
  programme?: string | null;
  unit?: string | null;
  annual_target?: string | null;
  current_actual?: string | null;
  forecast_value?: string | null;
  achievement_percentage?: string | null;
  shortfall_or_surplus?: string | null;
  forecast_status: string;
  method: string;
  method_reason: string;
  sufficiency: string;
  data_completeness: string;
  periods_remaining: number;
  historical_points: Array<{ period: string; value: string; kind: 'actual' }>;
  forecast_points: Array<{ period: string; value: string; kind: 'forecast' }>;
  evaluation: {
    observations: number;
    mae: number | null;
    rmse: number | null;
    mape: number | null;
  };
};
type ResultList = {
  available?: boolean;
  message?: string;
  items: Forecast[];
  total?: number;
  summary?: Record<string, number>;
};

const base = '/predictive-analytics';
const query = (values: Record<string, string | undefined>) => {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value) params.set(key, value);
  });
  return params.toString();
};

function ForecastTable({ items }: { items: Forecast[] }) {
  if (!items.length)
    return (
      <p role="status">
        No forecast results. Generate a forecast for a configured financial year, reporting period
        and data origin.
      </p>
    );
  return (
    <div className="ds-table-scroll">
      <table className="ds-table">
        <thead>
          <tr>
            <th>Indicator</th>
            <th>Programme</th>
            <th>Current actual</th>
            <th>Approved annual target</th>
            <th>Forecast</th>
            <th>Predicted achievement</th>
            <th>Forecast status</th>
            <th>Method</th>
            <th>Data sufficiency</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.indicator_id}>
              <th>
                <Link
                  to={`/predictive-analytics/indicators/${encodeURIComponent(item.indicator_id)}`}
                >
                  {item.indicator ?? item.indicator_id}
                </Link>
              </th>
              <td>{item.programme ?? 'Unassigned'}</td>
              <td>{item.current_actual ?? 'Unavailable'}</td>
              <td>{item.annual_target ?? 'Unavailable'}</td>
              <td>{item.forecast_value ?? 'Unavailable'}</td>
              <td>
                {item.achievement_percentage
                  ? `${Number(item.achievement_percentage).toFixed(1)}%`
                  : 'Unavailable'}
              </td>
              <td>{item.forecast_status.replaceAll('_', ' ')}</td>
              <td>{item.method.replaceAll('_', ' ')}</td>
              <td>{item.sufficiency}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ForecastTrend({ item }: { item: Forecast }) {
  const points = useMemo(
    () => [...item.historical_points, ...item.forecast_points],
    [item.historical_points, item.forecast_points],
  );
  const periods = useMemo(() => [...new Set(points.map((point) => point.period))], [points]);
  const chartRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!chartRef.current || !periods.length) return;
    const chart = init(chartRef.current);
    const labels = periods;
    const lastActual = item.historical_points.length - 1;
    chart.setOption({
      aria: { enabled: true, decal: { show: true } },
      tooltip: { trigger: 'axis' },
      legend: { data: ['Recorded actual', 'Forecast estimate', 'Approved annual target'] },
      grid: { left: 52, right: 24, bottom: 60, top: 54, containLabel: true },
      xAxis: { type: 'category', data: labels, axisLabel: { rotate: 24 } },
      yAxis: { type: 'value', name: item.unit ?? 'Value' },
      series: [
        {
          name: 'Recorded actual',
          type: 'line',
          data: [
            ...item.historical_points.map((point) => Number(point.value)),
            ...item.forecast_points.map(() => null),
          ],
          connectNulls: false,
        },
        {
          name: 'Forecast estimate',
          type: 'line',
          data: [
            ...item.historical_points.map((_point, index) =>
              index === lastActual ? Number(item.historical_points[index].value) : null,
            ),
            ...item.forecast_points.map((point) => Number(point.value)),
          ],
          lineStyle: { type: 'dashed', width: 3 },
          connectNulls: true,
        },
        {
          name: 'Approved annual target',
          type: 'line',
          data: labels.map(() => (item.annual_target === null ? null : Number(item.annual_target))),
          symbol: 'none',
          lineStyle: { type: 'dotted' },
        },
      ],
    });
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(chartRef.current);
    return () => {
      resize.disconnect();
      chart.dispose();
    };
  }, [item, periods]);
  return (
    <section className="predictive-chart" aria-label="Historical actual and forecast values">
      <h2>Actual and forecast trend</h2>
      <p>
        Actual values use a solid line; forecast estimates use a dashed line; the target is dotted.
        Forecast estimates are not approved results.
      </p>
      {points.length ? (
        <div ref={chartRef} className="predictive-chart-plot" aria-hidden="true" />
      ) : null}
      {points.length ? (
        <details>
          <summary>Show data table</summary>
          <div className="ds-table-scroll">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Period</th>
                  <th>Recorded actual</th>
                  <th>Forecast estimate</th>
                  <th>Approved annual target</th>
                </tr>
              </thead>
              <tbody>
                {periods.map((period) => (
                  <tr key={period}>
                    <th>{period}</th>
                    <td>
                      {item.historical_points.find((point) => point.period === period)?.value ??
                        'Unavailable'}
                    </td>
                    <td>
                      {item.forecast_points.find((point) => point.period === period)?.value ??
                        'Unavailable'}
                    </td>
                    <td>{item.annual_target ?? 'Unavailable'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      ) : (
        <p>No trend points are available.</p>
      )}
    </section>
  );
}

function downloadReport(
  format: 'pdf' | 'xlsx',
  financialYear: string,
  dataOrigin: string,
  reportingPeriod: string,
  csrf?: string | null,
) {
  const params = query({
    format,
    financial_year: financialYear,
    data_origin: dataOrigin,
    reporting_period: reportingPeriod,
  });
  return fetch(`${environment.apiBase}${base}/reports/generate?${params}`, {
    method: 'POST',
    credentials: 'include',
    headers: { Accept: '*/*', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) },
  }).then(async (response) => {
    if (!response.ok) throw new Error(`Report export failed (${response.status}).`);
    const objectUrl = URL.createObjectURL(await response.blob());
    const anchor = document.createElement('a');
    anchor.href = objectUrl;
    anchor.download = `predictive-report.${format}`;
    anchor.click();
    URL.revokeObjectURL(objectUrl);
  });
}

export function PredictiveAnalyticsPage({ view = 'dashboard' }: { view?: string }) {
  const params = useParams();
  const navigate = useNavigate();
  const { session } = useIdentity();
  const cache = useQueryClient();
  const [financialYear, setFinancialYear] = useState('');
  const [period, setPeriod] = useState('');
  const [origin, setOrigin] = useState('');
  const [programmeFilter, setProgrammeFilter] = useState('');
  const [indicatorFilter, setIndicatorFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [scenarioIndicator, setScenarioIndicator] = useState('');
  const [scenarioTargetType, setScenarioTargetType] = useState<'indicator' | 'programme'>(
    'indicator',
  );
  const [scenarioType, setScenarioType] = useState('continue_trend');
  const [scenarioValue, setScenarioValue] = useState('5');
  const options = useQuery({
    queryKey: ['predictive-options'],
    queryFn: () => identityRequest<Options>(`${base}/options`),
  });
  const years = useQuery({
    queryKey: ['predictive-calendar-years'],
    queryFn: () =>
      identityRequest<Array<{ id: string; label: string }>>('/reporting/financial-years'),
  });
  const selectedYear = years.data?.find((item) => item.label === financialYear)?.id;
  const periods = useQuery({
    queryKey: ['predictive-calendar-periods', selectedYear],
    queryFn: () =>
      identityRequest<Period[]>(`/reporting/periods?financial_year_id=${selectedYear}`),
    enabled: Boolean(selectedYear),
  });
  const queryValues = useMemo(
    () => ({
      financial_year: financialYear,
      reporting_period: period,
      data_origin: origin,
      programme: programmeFilter,
      indicator_id: indicatorFilter,
      category: categoryFilter,
    }),
    [financialYear, period, origin, programmeFilter, indicatorFilter, categoryFilter],
  );
  const riskQueryValues = useMemo(
    () => ({
      financial_year: financialYear,
      reporting_period: period,
      data_origin: origin,
      programme: programmeFilter,
      indicator_id: indicatorFilter,
    }),
    [financialYear, period, origin, programmeFilter, indicatorFilter],
  );
  const insightQueryValues = useMemo(
    () => ({ financial_year: financialYear, reporting_period: period, data_origin: origin }),
    [financialYear, period, origin],
  );
  const dashboard = useQuery({
    queryKey: ['predictive-dashboard', queryValues],
    queryFn: () =>
      identityRequest<
        ResultList & {
          run?: {
            id: string;
            generated_at: string;
            reporting_period: string;
            method_version: string;
          };
          summary?: Record<string, number>;
        }
      >(`${base}/dashboard?${query(queryValues)}`),
  });
  const annual = useQuery({
    queryKey: ['predictive-annual', queryValues],
    queryFn: () => identityRequest<ResultList>(`${base}/annual-achievement?${query(queryValues)}`),
    enabled: view === 'annual',
  });
  const riskList = useQuery({
    queryKey: ['predictive-risks', riskQueryValues],
    queryFn: () =>
      identityRequest<{ items: Array<Record<string, unknown>> }>(
        `${base}/risks?${query(riskQueryValues)}`,
      ),
    enabled: view === 'risks',
  });
  const insights = useQuery({
    queryKey: ['predictive-insights', insightQueryValues],
    queryFn: () =>
      identityRequest<{ items: Array<Record<string, unknown>> }>(
        `${base}/insights?${query(insightQueryValues)}`,
      ),
    enabled: view === 'insights',
  });
  const scenarios = useQuery({
    queryKey: ['predictive-scenarios'],
    queryFn: () => identityRequest<{ items: Array<Record<string, unknown>> }>(`${base}/scenarios`),
    enabled: view === 'scenarios',
  });
  const scenarioDetail = useQuery({
    queryKey: ['predictive-scenario', params.scenarioId],
    queryFn: () =>
      identityRequest<Record<string, unknown>>(`${base}/scenarios/${params.scenarioId}`),
    enabled: view === 'scenario-detail' && Boolean(params.scenarioId),
  });
  const detail = useQuery({
    queryKey: ['predictive-indicator', params.indicatorId, queryValues],
    queryFn: () =>
      identityRequest<Forecast>(
        `${base}/indicators/${encodeURIComponent(params.indicatorId ?? '')}/forecast?${query(queryValues)}`,
      ),
    enabled: view === 'indicator' && Boolean(params.indicatorId),
  });
  const programme = useQuery({
    queryKey: ['predictive-programme', params.programmeId, queryValues],
    queryFn: () =>
      identityRequest<Record<string, unknown>>(
        `${base}/programmes/${encodeURIComponent(params.programmeId ?? '')}/forecast?${query(queryValues)}`,
      ),
    enabled: view === 'programme' && Boolean(params.programmeId),
  });
  const run = useMutation({
    mutationFn: () =>
      identityRequest<{ result_count: number }>(
        `${base}/forecasts/run?${query({ financial_year: financialYear, through_period: period, data_origin: origin })}`,
        { method: 'POST', csrfToken: session?.csrf_token },
      ),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ['predictive-dashboard'] });
      await cache.invalidateQueries({ queryKey: ['predictive-annual'] });
    },
  });
  const detect = useMutation({
    mutationFn: () =>
      identityRequest(`${base}/risks/detect?${query(insightQueryValues)}`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
      }),
    onSuccess: () => cache.invalidateQueries({ queryKey: ['predictive-risks'] }),
  });
  const generateInsights = useMutation({
    mutationFn: () =>
      identityRequest(`${base}/insights/generate?${query(insightQueryValues)}`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
      }),
    onSuccess: () => cache.invalidateQueries({ queryKey: ['predictive-insights'] }),
  });
  const createScenario = useMutation({
    mutationFn: async () => {
      const created = await identityRequest<{ id: string }>(`${base}/scenarios`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
        body: {
          title: `${scenarioType.replaceAll('_', ' ')} scenario`,
          target_type: scenarioTargetType,
          target_id: scenarioIndicator,
          financial_year: financialYear,
          data_origin: origin,
          scenario_type: scenarioType,
          value: scenarioType === 'improvement_per_period' ? Number(scenarioValue) : null,
        },
      });
      return identityRequest(`${base}/scenarios/${created.id}/run`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
      });
    },
    onSuccess: () => cache.invalidateQueries({ queryKey: ['predictive-scenarios'] }),
  });
  const runSavedScenario = useMutation({
    mutationFn: () =>
      identityRequest(`${base}/scenarios/${params.scenarioId}/run`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
      }),
    onSuccess: () =>
      cache.invalidateQueries({ queryKey: ['predictive-scenario', params.scenarioId] }),
  });
  const deleteSavedScenario = useMutation({
    mutationFn: () =>
      identityRequest(`${base}/scenarios/${params.scenarioId}`, {
        method: 'DELETE',
        csrfToken: session?.csrf_token,
      }),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ['predictive-scenarios'] });
      navigate('/predictive-analytics/scenarios');
    },
  });
  const report = useMutation({
    mutationFn: (format: 'pdf' | 'xlsx') =>
      downloadReport(format, financialYear, origin, period, session?.csrf_token),
  });

  const selectedItem = detail.data;
  const listItems = view === 'annual' ? (annual.data?.items ?? []) : (dashboard.data?.items ?? []);
  const headings: Record<string, string> = {
    dashboard: 'Predictive performance',
    annual: 'Annual target achievement predictions',
    risks: 'Early warnings and performance risk',
    scenarios: 'Scenario modelling',
    'scenario-detail': 'Saved scenario',
    insights: 'Performance insights',
    reports: 'Predictive reports',
    indicator: 'Indicator forecast',
    programme: 'Programme forecast',
  };

  return (
    <main className="predictive-page">
      <p className="ds-eyebrow">PHASE 8 · PREDICTIVE ANALYTICS</p>
      <h1>{headings[view] ?? headings.dashboard}</h1>
      <p>
        Forecasts are analytical estimates. They are separate from recorded actuals and approved
        targets.
      </p>
      <section className="predictive-filters" aria-label="Forecast filters">
        <label>
          Financial year
          <select
            value={financialYear}
            onChange={(event) => {
              setFinancialYear(event.target.value);
              setPeriod('');
            }}
          >
            <option value="">Select year</option>
            {(years.data ?? []).map((item) => (
              <option key={item.id} value={item.label}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Current reporting period
          <select
            value={period}
            onChange={(event) => setPeriod(event.target.value)}
            disabled={!selectedYear}
          >
            <option value="">Select period</option>
            {(periods.data ?? []).map((item) => (
              <option key={item.id} value={item.code}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Data origin
          <select value={origin} onChange={(event) => setOrigin(event.target.value)}>
            <option value="">Select origin</option>
            {(options.data?.origins ?? []).map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          Programme
          <select
            value={programmeFilter}
            onChange={(event) => setProgrammeFilter(event.target.value)}
          >
            <option value="">All programmes</option>
            {(options.data?.programmes ?? []).map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          Indicator
          <select
            value={indicatorFilter}
            onChange={(event) => setIndicatorFilter(event.target.value)}
          >
            <option value="">All indicators</option>
            {(options.data?.indicators ?? []).map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          Performance category
          <select
            value={categoryFilter}
            onChange={(event) => setCategoryFilter(event.target.value)}
          >
            <option value="">All categories</option>
            {(options.data?.categories ?? []).map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <Button
          variant="gold"
          disabled={!financialYear || !period || !origin || run.isPending}
          loading={run.isPending}
          onClick={() => run.mutate()}
        >
          Generate forecast
        </Button>
      </section>
      {options.isError || dashboard.isError ? (
        <p role="alert">
          Predictive data could not be loaded. Check your access and API connection, then retry.
        </p>
      ) : null}
      {run.isError ? (
        <p role="alert">
          Forecast generation failed. Check that the selected period and source records are
          available.
        </p>
      ) : null}
      {dashboard.isLoading ? <p role="status">Loading forecast results…</p> : null}
      {dashboard.data?.available === false ? <p role="status">{dashboard.data.message}</p> : null}
      {view === 'dashboard' || view === 'annual' ? (
        <>
          {view === 'dashboard' && dashboard.data?.summary ? (
            <section className="predictive-kpis" aria-label="Forecast summary">
              {Object.entries(dashboard.data.summary).map(([label, value]) => (
                <article className="predictive-card" key={label}>
                  <span>{label.replaceAll('_', ' ')}</span>
                  <strong>{value}</strong>
                </article>
              ))}
            </section>
          ) : null}
          {dashboard.data?.run ? (
            <p>
              Last generated {new Date(dashboard.data.run.generated_at).toLocaleString()} ·{' '}
              {dashboard.data.run.method_version} · through {dashboard.data.run.reporting_period}
            </p>
          ) : null}
          <ForecastTable items={listItems} />
        </>
      ) : null}
      {view === 'indicator' ? (
        selectedItem ? (
          <>
            <section className="predictive-card">
              <h2>{selectedItem.indicator ?? selectedItem.indicator_id}</h2>
              <p>
                {selectedItem.programme ?? 'Programme unavailable'} ·{' '}
                {selectedItem.unit ?? 'Unit unavailable'}
              </p>
              <p>
                Annual target: {selectedItem.annual_target ?? 'Unavailable'} · Current actual:{' '}
                {selectedItem.current_actual ?? 'Unavailable'} · Forecast year-end:{' '}
                {selectedItem.forecast_value ?? 'Unavailable'}
              </p>
              <p>
                Method: {selectedItem.method.replaceAll('_', ' ')}. {selectedItem.method_reason}
              </p>
              <p>
                Data sufficiency: {selectedItem.sufficiency}. {selectedItem.data_completeness}
              </p>
              <p>
                Backtest: {selectedItem.evaluation.observations} predictions · MAE{' '}
                {selectedItem.evaluation.mae ?? 'Unavailable'} · RMSE{' '}
                {selectedItem.evaluation.rmse ?? 'Unavailable'} · MAPE{' '}
                {selectedItem.evaluation.mape ?? 'Unavailable'}
              </p>
            </section>
            <ForecastTrend item={selectedItem} />
          </>
        ) : (
          <p role="status">
            {detail.isLoading
              ? 'Loading indicator forecast…'
              : 'No saved forecast exists for this indicator and scope.'}
          </p>
        )
      ) : null}
      {view === 'programme' ? (
        <section className="predictive-card">
          <h2>Programme projection</h2>
          {programme.data?.available ? (
            <>
              <p>
                Current actual: {String(programme.data.current_actual)} · Forecast:{' '}
                {String(programme.data.forecast_value)} · Target:{' '}
                {String(programme.data.annual_target)} {String(programme.data.unit)}
              </p>
              <p>Aggregation: {String(programme.data.aggregation)}</p>
              <ForecastTable items={(programme.data.items as Forecast[]) ?? []} />
            </>
          ) : (
            <p>{String(programme.data?.reason ?? 'No saved programme forecast is available.')}</p>
          )}
        </section>
      ) : null}
      {view === 'risks' ? (
        <>
          <Button
            variant="secondary"
            disabled={!financialYear || !origin || detect.isPending}
            loading={detect.isPending}
            onClick={() => detect.mutate()}
          >
            Detect risks
          </Button>
          <p>
            Performance risk and data-quality warnings are classified separately. Missing
            information is not treated as poor performance.
          </p>
          <section className="predictive-list">
            {(riskList.data?.items ?? []).map((item, index) => (
              <article className="predictive-card" key={String(item.id ?? index)}>
                <h2>
                  {String(item.indicator_id ?? 'Programme warning')} ·{' '}
                  {String(item.risk_level ?? '')}
                </h2>
                <p>{String(item.reason ?? '')}</p>
                <p>
                  {String(item.risk_type ?? '')} · {String(item.financial_year ?? '')} ·{' '}
                  {String(item.data_origin ?? '')}
                </p>
                {item.risk_type === 'performance' ? (
                  <Link
                    to={`/management/interventions?risk_id=${encodeURIComponent(String(item.id))}&forecast_result_id=${encodeURIComponent(String(item.forecast_result_id ?? ''))}&indicator_id=${encodeURIComponent(String(item.indicator_id ?? ''))}&programme=${encodeURIComponent(String(item.programme ?? ''))}`}
                  >
                    Start a management intervention
                  </Link>
                ) : null}
              </article>
            ))}
          </section>
        </>
      ) : null}
      {view === 'scenarios' ? (
        <>
          <section className="predictive-card">
            <h2>Create a hypothetical scenario</h2>
            <label>
              Forecast target
              <select
                value={scenarioTargetType}
                onChange={(event) => {
                  setScenarioTargetType(event.target.value as 'indicator' | 'programme');
                  setScenarioIndicator('');
                }}
              >
                <option value="indicator">Indicator</option>
                <option value="programme">Programme</option>
              </select>
            </label>
            <label>
              {scenarioTargetType === 'indicator' ? 'Indicator' : 'Programme'}
              <select
                value={scenarioIndicator}
                onChange={(event) => setScenarioIndicator(event.target.value)}
              >
                <option value="">Select {scenarioTargetType}</option>
                {(scenarioTargetType === 'indicator'
                  ? options.data?.indicators
                  : options.data?.programmes
                )?.map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </label>
            <label>
              Scenario type
              <select
                value={scenarioType}
                onChange={(event) => setScenarioType(event.target.value)}
              >
                <option value="continue_trend">Continue baseline trend</option>
                <option value="historical_average">Use historical average baseline</option>
                <option value="improvement_per_period">
                  Assumed percent change per remaining period
                </option>
                <option value="required_rate">Required rate to reach annual target</option>
              </select>
            </label>
            {scenarioType === 'improvement_per_period' ? (
              <label>
                Assumed percentage per period
                <input
                  type="number"
                  min="-100"
                  max="1000"
                  value={scenarioValue}
                  onChange={(event) => setScenarioValue(event.target.value)}
                />
              </label>
            ) : null}
            <Button
              variant="gold"
              disabled={!scenarioIndicator || !financialYear || !origin || createScenario.isPending}
              loading={createScenario.isPending}
              onClick={() => createScenario.mutate()}
            >
              Save and run scenario
            </Button>
            <p>Scenario values are hypothetical and do not change actuals or approved targets.</p>
          </section>
          <h2>Saved scenarios</h2>
          <section className="predictive-list">
            {(scenarios.data?.items ?? []).map((item, index) => {
              const result = item.result as Record<string, unknown>;
              return (
                <article className="predictive-card" key={String(item.id ?? index)}>
                  <h3>
                    <Link to={`/predictive-analytics/scenarios/${item.id}`}>
                      {String(item.title ?? 'Scenario')}
                    </Link>
                  </h3>
                  <p>
                    {String(item.target_id ?? '')} ·{' '}
                    {String(item.scenario_type ?? '').replaceAll('_', ' ')} · hypothetical
                  </p>
                  <p>
                    {String(
                      result?.explanation ??
                        'Run this scenario when a matching baseline forecast is available.',
                    )}
                  </p>
                  <p>Scenario forecast: {String(result?.scenario_forecast ?? 'Unavailable')}</p>
                </article>
              );
            })}
          </section>
        </>
      ) : null}
      {view === 'scenario-detail' ? (
        <section className="predictive-card">
          <h2>{String(scenarioDetail.data?.title ?? 'Scenario')}</h2>
          <p>
            {String(scenarioDetail.data?.target_id ?? '')} · hypothetical ·{' '}
            {String(scenarioDetail.data?.data_origin ?? '')}
          </p>
          <p>
            {String(
              (scenarioDetail.data?.result as Record<string, unknown> | undefined)?.explanation ??
                'No scenario result has been saved yet.',
            )}
          </p>
          <p>
            Baseline:{' '}
            {String(
              (scenarioDetail.data?.result as Record<string, unknown> | undefined)
                ?.baseline_forecast ?? 'Unavailable',
            )}{' '}
            · Scenario estimate:{' '}
            {String(
              (scenarioDetail.data?.result as Record<string, unknown> | undefined)
                ?.scenario_forecast ?? 'Unavailable',
            )}
          </p>
          <Button
            variant="secondary"
            loading={runSavedScenario.isPending}
            onClick={() => runSavedScenario.mutate()}
          >
            Run again
          </Button>{' '}
          <Button
            variant="danger"
            loading={deleteSavedScenario.isPending}
            onClick={() => deleteSavedScenario.mutate()}
          >
            Delete scenario
          </Button>
        </section>
      ) : null}
      {view === 'insights' ? (
        <>
          <Button
            variant="gold"
            disabled={!financialYear || !origin || generateInsights.isPending}
            loading={generateInsights.isPending}
            onClick={() => generateInsights.mutate()}
          >
            Generate deterministic insights
          </Button>
          <p>Insights describe observed data and do not claim causes or approved decisions.</p>
          <section className="predictive-list">
            {(insights.data?.items ?? []).map((item, index) => (
              <article className="predictive-card" key={String(item.id ?? index)}>
                <h2>{String(item.title ?? 'Insight')}</h2>
                <p>{String(item.summary ?? '')}</p>
                <Link
                  to={`/predictive-analytics/indicators/${encodeURIComponent(String(item.subject_id ?? ''))}`}
                >
                  Open indicator forecast
                </Link>
              </article>
            ))}
          </section>
        </>
      ) : null}
      {view === 'reports' ? (
        <section className="predictive-card">
          <h2>Predictive performance report</h2>
          <p>Includes actuals, targets, estimates, method, data sufficiency and source origin.</p>
          <Button
            variant="secondary"
            disabled={!financialYear || !origin || report.isPending}
            loading={report.isPending}
            onClick={() => report.mutate('pdf')}
          >
            Export PDF
          </Button>{' '}
          <Button
            variant="secondary"
            disabled={!financialYear || !origin || report.isPending}
            loading={report.isPending}
            onClick={() => report.mutate('xlsx')}
          >
            Export Excel
          </Button>
          {report.isError ? <p role="alert">The report could not be generated.</p> : null}
        </section>
      ) : null}
    </main>
  );
}
