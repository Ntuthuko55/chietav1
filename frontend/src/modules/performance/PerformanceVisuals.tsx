import { BarChart as EBarChart, LineChart, PieChart } from 'echarts/charts';
import { AriaComponent, GridComponent, LegendComponent, TooltipComponent } from 'echarts/components';
import { init, use as register } from 'echarts/core';
import { CanvasRenderer } from 'echarts/renderers';
import { useEffect, useId, useMemo, useRef } from 'react';
import { getChartTheme } from '../../design/charts/theme';
import type { Theme } from '../../design/theme';
import './performance-intelligence.css';

register([EBarChart, LineChart, PieChart, AriaComponent, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer]);

type DistributionItem = { status: string; label: string; colour: string; count: number };
type ProgrammeValue = { programme: string; additive_target: string | null; additive_actual: string | null };

export function DistributionChart({
  data,
  theme,
  onSelect,
}: {
  data: DistributionItem[];
  theme: Theme;
  onSelect?: (status: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const id = useId();
  useEffect(() => {
    if (!ref.current || !data.length) return;
    const el = ref.current;
    const chart = init(el, getChartTheme(theme));
    chart.setOption({
      aria: { enabled: true, decal: { show: true } },
      tooltip: { trigger: 'item' },
      legend: { bottom: 0 },
      series: [{
        type: 'pie',
        radius: ['42%', '72%'],
        data: data.map((item) => ({
          name: item.label,
          value: item.count,
          status: item.status,
          itemStyle: { color: item.colour },
        })),
      }],
    });
    chart.on('click', (params) => {
      const status = (params.data as { status?: string } | undefined)?.status;
      if (status) onSelect?.(status);
    });
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(el);
    return () => {
      resize.disconnect();
      chart.dispose();
    };
  }, [data, onSelect, theme]);
  return (
    <figure className="ds-chart" aria-labelledby={`${id}-title`}>
      <figcaption id={`${id}-title`} className="ds-type-h2">Performance distribution</figcaption>
      <p>Indicators by configured classification. Select a segment to filter the scorecard.</p>
      {data.length ? (
        <>
          <div ref={ref} className="ds-chart-plot" aria-hidden="true" />
          <details>
            <summary>Show data table</summary>
            <ul>{data.map((item) => <li key={item.status}>{item.label}: {item.count}</li>)}</ul>
          </details>
        </>
      ) : <p role="status">No values to display.</p>}
    </figure>
  );
}

export function TargetActualChart({
  data,
  theme,
  onSelect,
}: {
  data: ProgrammeValue[];
  theme: Theme;
  onSelect?: (programme: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const id = useId();
  useEffect(() => {
    if (!ref.current || !data.length) return;
    const el = ref.current;
    const chart = init(el, getChartTheme(theme));
    chart.setOption({
      aria: { enabled: true, decal: { show: true } },
      tooltip: { trigger: 'axis' },
      legend: { top: 0 },
      grid: { left: 24, right: 20, bottom: 28, top: 45, containLabel: true },
      xAxis: { type: 'category', data: data.map((item) => item.programme.replace(/^Programme [0-9]+\s*[-–:]?\s*/i, 'P')) },
      yAxis: { type: 'value', name: 'APP units' },
      series: [
        { name: 'Additive target', type: 'bar', data: data.map((item) => item.additive_target === null ? null : Number(item.additive_target)) },
        { name: 'Additive actual', type: 'bar', data: data.map((item) => item.additive_actual === null ? null : Number(item.additive_actual)) },
      ],
    });
    chart.on('click', (params) => {
      const programme = data[params.dataIndex]?.programme;
      if (programme) onSelect?.(programme);
    });
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(el);
    return () => {
      resize.disconnect();
      chart.dispose();
    };
  }, [data, onSelect, theme]);
  return (
    <figure className="ds-chart" aria-labelledby={`${id}-title`}>
      <figcaption id={`${id}-title`} className="ds-type-h2">Target versus actual by programme</figcaption>
      <p>Only additive indicators are combined, grouped by measurement unit. Select a programme to open its scorecard.</p>
      {data.length ? (
        <>
          <div ref={ref} className="ds-chart-plot" aria-hidden="true" />
          <details>
            <summary>Show data table</summary>
            <table className="ds-table">
              <thead><tr><th>Programme</th><th>Target</th><th>Actual</th></tr></thead>
              <tbody>{data.map((item) => <tr key={item.programme}><th>{item.programme}</th><td>{item.additive_target ?? 'Unavailable'}</td><td>{item.additive_actual ?? 'Unavailable'}</td></tr>)}</tbody>
            </table>
          </details>
        </>
      ) : <p role="status">No values to display.</p>}
    </figure>
  );
}

export function ProgrammeStatusChart({
  programmes,
  statusColours,
  theme,
  onSelect,
}: {
  programmes: Array<{ programme: string; distribution: Record<string, number> }>;
  statusColours: Record<string, { label: string; colour: string }>;
  theme: Theme;
  onSelect?: (programme: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const id = useId();
  const statuses = useMemo(() => Object.keys(statusColours), [statusColours]);
  useEffect(() => {
    if (!ref.current || !programmes.length || !statuses.length) return;
    const el = ref.current;
    const chart = init(el, getChartTheme(theme));
    chart.setOption({
      aria: { enabled: true, decal: { show: true } },
      tooltip: { trigger: 'axis' },
      legend: { type: 'scroll' },
      grid: { left: 24, right: 20, bottom: 32, top: 48, containLabel: true },
      xAxis: { type: 'category', data: programmes.map((item) => item.programme.replace(/^Programme [0-9]+\s*[-–:]?\s*/i, 'P')) },
      yAxis: { type: 'value', name: 'Indicators' },
      series: statuses.map((status) => ({
        name: statusColours[status].label,
        type: 'bar',
        stack: 'performance',
        itemStyle: { color: statusColours[status].colour },
        data: programmes.map((programme) => programme.distribution[status] ?? 0),
      })),
    });
    chart.on('click', (params) => {
      const programme = programmes[params.dataIndex]?.programme;
      if (programme) onSelect?.(programme);
    });
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(el);
    return () => {
      resize.disconnect();
      chart.dispose();
    };
  }, [onSelect, programmes, statusColours, statuses, theme]);
  return (
    <figure className="ds-chart" aria-labelledby={`${id}-title`}>
      <figcaption id={`${id}-title`} className="ds-type-h2">Performance classification by programme</figcaption>
      <p>Counts use the active configured rules. Select a programme to filter the scorecard.</p>
      {programmes.length ? (
        <>
          <div ref={ref} className="ds-chart-plot" aria-hidden="true" />
          <details>
            <summary>Show data table</summary>
            <table className="ds-table"><thead><tr><th>Programme</th>{statuses.map((status) => <th key={status}>{statusColours[status].label}</th>)}</tr></thead><tbody>{programmes.map((programme) => <tr key={programme.programme}><th>{programme.programme}</th>{statuses.map((status) => <td key={status}>{programme.distribution[status] ?? 0}</td>)}</tr>)}</tbody></table>
          </details>
        </>
      ) : <p role="status">No programme records are available.</p>}
    </figure>
  );
}

type TrendSeries = { indicator_id: string; indicator: string | null; values: Array<{ period: string; achievement: string }> };

export function PerformanceTrendChart({
  data,
  note,
  theme,
  onSelect,
}: {
  data: TrendSeries[];
  note: string;
  theme: Theme;
  onSelect?: (indicatorId: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const id = useId();
  useEffect(() => {
    if (!ref.current || !data.length) return;
    const el = ref.current;
    const chart = init(el, getChartTheme(theme));
    const periods = [...new Set(data.flatMap((series) => series.values.map((value) => value.period)))];
    chart.setOption({
      aria: { enabled: true, decal: { show: true } },
      tooltip: { trigger: 'axis' },
      legend: { type: 'scroll' },
      grid: { left: 40, right: 20, bottom: 65, top: 40, containLabel: true },
      xAxis: { type: 'category', data: periods },
      yAxis: { type: 'value', name: 'Achievement %' },
      series: data.map((series) => ({
        name: `${series.indicator_id} · ${series.indicator ?? ''}`,
        type: 'line',
        connectNulls: false,
        data: periods.map((period) => {
          const point = series.values.find((value) => value.period === period);
          return point ? Number(point.achievement) : null;
        }),
      })),
    });
    chart.on('click', (params) => {
      const seriesIndex = params.seriesIndex;
      const series = typeof seriesIndex === 'number' ? data[seriesIndex] : undefined;
      if (series) onSelect?.(series.indicator_id);
    });
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(el);
    return () => {
      resize.disconnect();
      chart.dispose();
    };
  }, [data, onSelect, theme]);
  return (
    <figure className="ds-chart" aria-labelledby={`${id}-title`}>
      <figcaption id={`${id}-title`} className="ds-type-h2">Comparable indicator trends</figcaption>
      <p>{note} Select a line to open the indicator scorecard.</p>
      {data.length ? (
        <>
          <div ref={ref} className="ds-chart-plot" aria-hidden="true" />
          <details>
            <summary>Show trend data</summary>
            <ul>{data.map((series) => <li key={series.indicator_id}>{series.indicator_id}: {series.values.map((value) => `${value.period} ${value.achievement}%`).join(', ')}</li>)}</ul>
          </details>
        </>
      ) : <p role="status">No comparable multi-period history is available.</p>}
    </figure>
  );
}
