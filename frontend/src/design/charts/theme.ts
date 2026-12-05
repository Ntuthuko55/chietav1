import { colours } from '../tokens';
import type { Theme } from '../theme';

export const chartColours = [
  colours.purple[700],
  colours.gold[500],
  colours.teal[600],
  colours.purple[500],
  colours.gold[700],
];
export const robotChartColours = Object.fromEntries(
  Object.entries(colours.robot).map(([status, values]) => [status, values.icon]),
);

/** Use with ECharts' registerTheme or as the theme object passed to init. */
export function getChartTheme(theme: Theme) {
  const dark = theme === 'dark';
  const highContrast = theme === 'high-contrast';
  const text = dark ? colours.dark.text : colours.ink[1];
  const line = dark ? '#62536f' : colours.line;
  const axis = {
    axisLabel: { color: text },
    axisLine: { lineStyle: { color: line } },
    splitLine: { lineStyle: { color: line } },
  };

  return {
    color: dark
      ? [colours.purple[200], colours.gold[300], colours.teal[600], '#b194c7', '#fff']
      : chartColours,
    textStyle: { color: text, fontFamily: 'Inter Variable, Inter, sans-serif' },
    categoryAxis: axis,
    valueAxis: axis,
    legend: { textStyle: { color: text } },
    aria: { enabled: true, decal: { show: highContrast } },
    animation:
      typeof matchMedia === 'undefined' || !matchMedia('(prefers-reduced-motion: reduce)').matches,
    animationDuration: 350,
  };
}
