import { useMemo } from 'react';
import { BarChart } from '../../components/charts/BarChart';
import { LineChart } from '../../components/charts/LineChart';
import type { Theme } from '../../design/theme';

type Row = Record<string, unknown>;
type ChartDatum = { label: string; value: number };

function asRecord(value: unknown): Row {
  return value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as Row) : {};
}

function rows(value: unknown): Row[] {
  return Array.isArray(value)
    ? value.filter((item): item is Row => item !== null && typeof item === 'object')
    : [];
}

function countBy(items: Row[], getLabel: (item: Row) => string | null): ChartDatum[] {
  const counts = new Map<string, number>();
  for (const item of items) {
    const label = getLabel(item);
    if (label) counts.set(label, (counts.get(label) ?? 0) + 1);
  }
  return [...counts]
    .map(([label, value]) => ({ label, value }))
    .sort((left, right) => right.value - left.value || left.label.localeCompare(right.label))
    .slice(0, 12);
}

function dayFor(value: unknown): string | null {
  if (typeof value !== 'string') return null;
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? null : date.toISOString().slice(0, 10);
}

function numberValue(value: unknown): number | null {
  if (typeof value !== 'number' && typeof value !== 'string') return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

export function EnterpriseGovernanceCharts({
  path,
  value,
  theme,
}: {
  path: string;
  value: unknown;
  theme: Theme;
}) {
  const chartTheme =
    theme === 'system'
      ? document.documentElement.dataset.theme === 'dark'
        ? 'dark'
        : 'light'
      : theme;
  const charts = useMemo(() => {
    const payload = asRecord(value);
    if (path === '/governance/data-quality') {
      const monitoring = asRecord(payload.monitoring);
      const issues = rows(asRecord(payload.issues).items);
      const runs = rows(monitoring.runs)
        .filter((run) => numberValue(run.issues_found) !== null && dayFor(run.started_at))
        .slice(0, 12)
        .reverse()
        .map((run) => ({
          label: dayFor(run.started_at) as string,
          value: numberValue(run.issues_found) as number,
        }));
      return {
        heading: 'Quality monitoring visualizations',
        entries: [
          {
            title: 'Quality findings by run',
            description:
              'Findings recorded in the latest 12 persisted quality runs. These are saved run results, not estimates.',
            unit: 'Findings',
            data: runs,
            type: 'line',
          },
          {
            title: 'Recent quality issue mix',
            description:
              'Issue codes among the latest permission-filtered findings returned by the API.',
            unit: 'Issues',
            data: countBy(issues, (issue) => (typeof issue.code === 'string' ? issue.code : null)),
            type: 'bar',
          },
        ],
      };
    }
    if (path === '/governance/audit') {
      const eventRows = rows(asRecord(payload.events).items);
      const byDay = new Map<string, number>();
      for (const event of eventRows) {
        const day = dayFor(event.created_at);
        if (day) byDay.set(day, (byDay.get(day) ?? 0) + 1);
      }
      return {
        heading: 'Audit event visualizations',
        entries: [
          {
            title: 'Recent audit events by day',
            description:
              'Event counts by day among the latest permission-filtered audit records returned by the API.',
            unit: 'Events',
            data: [...byDay]
              .sort(([left], [right]) => left.localeCompare(right))
              .slice(-14)
              .map(([label, value]) => ({ label, value })),
            type: 'line',
          },
          {
            title: 'Recent audit events by action',
            description:
              'Counts by event code among the latest permission-filtered audit records returned by the API.',
            unit: 'Events',
            data: countBy(eventRows, (event) =>
              typeof event.event_code === 'string' ? event.event_code : null,
            ),
            type: 'bar',
          },
        ],
      };
    }
    return null;
  }, [path, value]);

  if (!charts) return null;
  return (
    <section className="eg-chart-section" aria-label={charts.heading}>
      {charts.entries.map((chart) =>
        chart.type === 'line' ? (
          <LineChart
            key={chart.title}
            title={chart.title}
            description={chart.description}
            unit={chart.unit}
            data={chart.data}
            theme={chartTheme}
          />
        ) : (
          <BarChart
            key={chart.title}
            title={chart.title}
            description={chart.description}
            unit={chart.unit}
            data={chart.data}
            theme={chartTheme}
          />
        ),
      )}
    </section>
  );
}
