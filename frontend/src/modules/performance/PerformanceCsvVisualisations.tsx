import { useEffect, useMemo, useState } from 'react';
import { chartColours } from '../../design/charts/theme';
import { useTheme } from '../../design/theme';
import {
  DistributionChart,
  PerformanceTrendChart,
  ProgrammeStatusChart,
  TargetActualChart,
} from './PerformanceVisuals';
import {
  parsePerformanceCsv,
  performanceCsvLimits,
  readPerformanceCsvFile,
  type PerformanceCsvRow,
  type PerformanceCsvParseOptions,
} from './performanceCsv';
import './performance-intelligence.css';

type PreviewStatus = 'actual-at-least-target' | 'actual-below-target' | 'not-comparable';
const STATUS = [
  { key: 'actual-at-least-target' as const, label: 'Actual ≥ target', colour: chartColours[2] },
  { key: 'actual-below-target' as const, label: 'Actual < target', colour: chartColours[1] },
  { key: 'not-comparable' as const, label: 'Not comparable', colour: chartColours[3] },
];

const periodKey = (row: PerformanceCsvRow) => `${row.financialYear} · ${row.reportingPeriod}`;
const achievement = (row: PerformanceCsvRow) =>
  row.target !== null && row.actual !== null && row.target > 0
    ? (row.actual / row.target) * 100
    : null;
const statusFor = (row: PerformanceCsvRow): PreviewStatus => {
  const ratio = achievement(row);
  if (ratio === null) return 'not-comparable';
  return ratio >= 100 ? 'actual-at-least-target' : 'actual-below-target';
};
const emptyDistribution = (): Record<PreviewStatus, number> => ({
  'actual-at-least-target': 0,
  'actual-below-target': 0,
  'not-comparable': 0,
});
const statusColours = Object.fromEntries(
  STATUS.map((status) => [status.key, { label: status.label, colour: status.colour }]),
) as Record<PreviewStatus, { label: string; colour: string }>;

export function PerformanceCsvVisualisations({
  rows,
  showSourceRows = true,
}: {
  rows: PerformanceCsvRow[];
  showSourceRows?: boolean;
}) {
  const { theme } = useTheme();
  const [selectedPeriod, setSelectedPeriod] = useState('');
  const [selectedUnit, setSelectedUnit] = useState('');
  const periods = useMemo(() => [...new Set(rows.map(periodKey))], [rows]);
  const activePeriod = periods.includes(selectedPeriod) ? selectedPeriod : (periods.at(-1) ?? '');
  const snapshot = useMemo(
    () => rows.filter((row) => periodKey(row) === activePeriod),
    [activePeriod, rows],
  );
  const units = useMemo(() => [...new Set(snapshot.map((row) => row.unit))], [snapshot]);
  const unit = units.includes(selectedUnit) ? selectedUnit : (units[0] ?? '');
  const summary = useMemo(() => {
    const totals = emptyDistribution();
    const byProgramme = new Map<string, Record<PreviewStatus, number>>();
    for (const row of snapshot) {
      const status = statusFor(row);
      totals[status] += 1;
      const counts = byProgramme.get(row.programme) ?? emptyDistribution();
      counts[status] += 1;
      byProgramme.set(row.programme, counts);
    }
    return {
      statusCounts: STATUS.map((status) => ({
        status: status.key,
        label: status.label,
        colour: status.colour,
        count: totals[status.key],
      })),
      programmes: [...byProgramme].map(([programme, distribution]) => ({
        programme,
        distribution,
      })),
    };
  }, [snapshot]);
  const { statusCounts, programmes } = summary;
  const visibleStatusCounts = useMemo(
    () => statusCounts.filter((item) => item.count > 0),
    [statusCounts],
  );
  const selectedUnitRows = useMemo(
    () => snapshot.filter((row) => row.unit === unit),
    [snapshot, unit],
  );
  const unitRows = useMemo(() => {
    const categoryCounts = new Map<string, number>();
    for (const row of selectedUnitRows) {
      const label = `${row.indicatorId} · ${row.indicator}`;
      categoryCounts.set(label, (categoryCounts.get(label) ?? 0) + 1);
    }
    return selectedUnitRows.map((row, index) => {
      const label = `${row.indicatorId} · ${row.indicator}`;
      return {
        programme:
          (categoryCounts.get(label) ?? 0) > 1 ? `${label} · ${row.recordId || index + 1}` : label,
        additive_target: row.target === null ? null : String(row.target),
        additive_actual: row.actual === null ? null : String(row.actual),
      };
    });
  }, [selectedUnitRows]);
  const trends = useMemo(() => {
    const byIndicator = new Map<
      string,
      {
        indicator_id: string;
        indicator: string;
        values: Array<{ period: string; achievement: string }>;
        seenPeriods: Set<string>;
        hasDuplicatePeriod: boolean;
      }
    >();
    rows.forEach((row) => {
      const value = achievement(row);
      if (value === null) return;
      const key = `${row.programme}::${row.indicatorId}`;
      const series = byIndicator.get(key) ?? {
        indicator_id: row.indicatorId,
        indicator: `${row.programme} · ${row.indicator}`,
        values: [],
        seenPeriods: new Set<string>(),
        hasDuplicatePeriod: false,
      };
      const period = periodKey(row);
      if (series.seenPeriods.has(period)) {
        series.hasDuplicatePeriod = true;
      } else {
        series.seenPeriods.add(period);
        series.values.push({ period, achievement: value.toFixed(1) });
      }
      byIndicator.set(key, series);
    });
    return [...byIndicator.values()]
      .filter((series) => series.values.length > 1 && !series.hasDuplicatePeriod)
      .map((series) => ({
        indicator_id: series.indicator_id,
        indicator: series.indicator,
        values: series.values,
      }));
  }, [rows]);

  const atTarget =
    statusCounts.find((item) => item.status === 'actual-at-least-target')?.count ?? 0;
  const belowTarget = statusCounts.find((item) => item.status === 'actual-below-target')?.count ?? 0;
  const indicatorCount = useMemo(
    () => new Set(snapshot.map((row) => `${row.programme}::${row.indicatorId}`)).size,
    [snapshot],
  );

  return (
    <>
      <div className="pi-context">
        <span>
          Rows in selected period: <strong>{snapshot.length}</strong>
        </span>
        <span>
          Programmes: <strong>{programmes.length}</strong>
        </span>
        <span>
          Indicators:{' '}
          <strong>
            {indicatorCount}
          </strong>
        </span>
        <span>
          Period: <strong>{activePeriod}</strong>
        </span>
      </div>
      <section className="pi-source-controls" aria-label="Performance preview filters">
        <label className="pi-period-select">
          Reporting period
          <select value={activePeriod} onChange={(event) => setSelectedPeriod(event.target.value)}>
            {periods.map((period) => (
              <option key={period} value={period}>
                {period}
              </option>
            ))}
          </select>
        </label>
      </section>
      <section className="pi-kpis" aria-label="Performance preview indicators">
        <article className="pi-kpi">
          <span>Rows in selected period</span>
          <strong>{snapshot.length}</strong>
          <small>Source rows shown in this preview</small>
        </article>
        <article className="pi-kpi">
          <span>Actual ≥ target</span>
          <strong>{atTarget}</strong>
          <small>Arithmetic comparison only</small>
        </article>
        <article className="pi-kpi">
          <span>Actual &lt; target</span>
          <strong>{belowTarget}</strong>
          <small>Arithmetic comparison only</small>
        </article>
        <article className="pi-kpi">
          <span>Units represented</span>
          <strong>{units.length}</strong>
          <small>Different units are shown separately</small>
        </article>
      </section>

      <div className="pi-chart-grid">
        <DistributionChart
          data={visibleStatusCounts}
          theme={theme}
          title="Selected-period target comparison"
          description="Rows are compared individually using actual divided by target. These labels are arithmetic examples only."
        />
        <ProgrammeStatusChart
          programmes={programmes}
          statusColours={statusColours}
          theme={theme}
          title="Numeric comparison by programme"
          description="Counts use actual versus target for the selected period. No performance status or target direction is inferred."
        />
        <section className="pi-panel pi-unit-chart">
          <label>
            Measurement unit
            <select value={unit} onChange={(event) => setSelectedUnit(event.target.value)}>
              {units.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
          <TargetActualChart
            data={unitRows}
            theme={theme}
            unit={unit}
            title={`Target versus actual · ${unit}`}
            description="Each indicator is shown separately. Values with different units are not combined."
            targetLabel="Target"
            actualLabel="Actual"
          />
        </section>
      </div>
      <PerformanceTrendChart
        data={trends}
        note="Points show actual divided by target as a percentage when target is above zero. Only indicators with multiple periods and one row per period are shown; this is not an official achievement score."
        theme={theme}
        title="Actual-to-target ratio trend"
        interactionHint="This local preview does not link to an indicator scorecard."
      />

      {showSourceRows && (
        <section className="pi-panel">
          <h2>Selected-period source rows</h2>
          <div className="pi-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Indicator</th>
                  <th>Programme</th>
                  <th>Unit</th>
                  <th>Period</th>
                  <th>Target</th>
                  <th>Actual</th>
                  <th>Numeric comparison</th>
                </tr>
              </thead>
              <tbody>
                {snapshot.map((row, index) => (
                  <tr key={`${row.recordId}-${index}`}>
                    <th>
                      {row.indicatorId} · {row.indicator}
                    </th>
                    <td>{row.programme}</td>
                    <td>{row.unit}</td>
                    <td>{row.reportingPeriod}</td>
                    <td>{row.target ?? 'Unavailable'}</td>
                    <td>{row.actual ?? 'Unavailable'}</td>
                    <td>{STATUS.find((status) => status.key === statusFor(row))?.label}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}

export function CatalogueCsvPerformancePreview({
  file,
  headerRow = 1,
  mappedColumns,
}: {
  file: File;
  headerRow?: number;
  mappedColumns?: Record<number, string>;
}) {
  const [rows, setRows] = useState<PerformanceCsvRow[] | null>(null);
  const [error, setError] = useState('');
  const mappingKey = JSON.stringify(mappedColumns ?? {});
  const parseOptions = useMemo<PerformanceCsvParseOptions>(
    () => ({ headerRow, mappedColumns: JSON.parse(mappingKey) as Record<number, string> }),
    [headerRow, mappingKey],
  );

  useEffect(() => {
    let active = true;
    setRows(null);
    setError('');
    if (file.size > performanceCsvLimits.maxBytes) {
      setError(
        'For this local chart preview, choose a CSV up to 5 MiB. The catalogue upload limit is unchanged.',
      );
      return () => {
        active = false;
      };
    }
    void readPerformanceCsvFile(file)
      .then((source) => parsePerformanceCsv(source, parseOptions))
      .then((parsed) => {
        if (active) setRows(parsed);
      })
      .catch((cause: unknown) => {
        if (active)
          setError(
            cause instanceof Error ? cause.message : 'The selected CSV could not be previewed.',
          );
      });
    return () => {
      active = false;
    };
  }, [file, parseOptions]);

  return (
    <section
      className="pi-panel pi-catalogue-csv-preview"
      aria-label="CSV performance visual preview"
    >
      <h3>Performance charts for this CSV</h3>
      <div className="pi-banner" role="status">
        LOCAL PREVIEW · {file.name} · NOT AUTHORISED APP RECORDS
      </div>
      <p>
        Charts read the selected file in this browser. If its target or actual headers are not
        recognised, use the Catalogue column-mapping step when it becomes available. This preview
        does not save rows or change the authorised Performance dashboard; catalogue scanning, owner
        review and approval still apply.
      </p>
      {error && (
        <p className="pi-error" role="alert">
          {error}
        </p>
      )}
      {!error && !rows && <p role="status">Preparing local CSV charts…</p>}
      {rows && (
        <PerformanceCsvVisualisations
          key={`${file.name}-${file.lastModified}`}
          rows={rows}
          showSourceRows={false}
        />
      )}
    </section>
  );
}
