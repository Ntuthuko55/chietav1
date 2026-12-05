import { BarChart as EChartsBar } from 'echarts/charts';
import { AriaComponent, GridComponent, TooltipComponent } from 'echarts/components';
import { init, use as registerECharts } from 'echarts/core';
import { CanvasRenderer } from 'echarts/renderers';
import { useEffect, useId, useRef } from 'react';
import { getChartTheme } from '../../design/charts/theme';
import type { Theme } from '../../design/theme';

registerECharts([EChartsBar, AriaComponent, GridComponent, TooltipComponent, CanvasRenderer]);
const number = new Intl.NumberFormat('en-ZA');

interface BarChartProps {
  title: string;
  description: string;
  unit: string;
  data: readonly { label: string; value: number }[];
  theme?: Theme;
}

/** Categorical bar chart with an editable description and a native data table. */
export function BarChart({ title, description, unit, data, theme = 'light' }: BarChartProps) {
  const id = useId();
  const plot = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!plot.current || data.length === 0) return;
    const container = plot.current;
    const chartTheme = getChartTheme(theme);
    const instance = init(container, chartTheme);
    instance.setOption({
      animation: chartTheme.animation,
      animationDuration: chartTheme.animationDuration,
      aria: chartTheme.aria,
      grid: { left: 16, right: 16, bottom: 16, top: 34, containLabel: true },
      tooltip: { trigger: 'axis' },
      xAxis: { type: 'category', data: data.map((item) => item.label) },
      yAxis: { type: 'value', name: unit, scale: false },
      series: [{ type: 'bar', name: unit, data: data.map((item) => item.value), barMaxWidth: 52 }],
    });
    const resize = new ResizeObserver(() => instance.resize());
    resize.observe(container);
    return () => {
      resize.disconnect();
      instance.dispose();
    };
  }, [data, theme, unit]);

  return (
    <figure className="ds-chart" aria-labelledby={id} aria-describedby={`${id}-description`}>
      <figcaption id={id} className="ds-type-h2">
        {title}
      </figcaption>
      <p id={`${id}-description`}>{description}</p>
      {data.length === 0 ? (
        <p role="status">No values to display.</p>
      ) : (
        <>
          <div ref={plot} className="ds-chart-plot" aria-hidden="true" />
          <details>
            <summary>Show data table</summary>
            <table className="ds-table">
              <caption>Values for {title}</caption>
              <thead>
                <tr>
                  <th scope="col">Category</th>
                  <th scope="col" data-numeric="true">
                    {unit}
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.map(({ label, value }, index) => (
                  <tr key={`${index}-${label}`}>
                    <th scope="row">{label}</th>
                    <td data-numeric="true">{number.format(value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      )}
    </figure>
  );
}
