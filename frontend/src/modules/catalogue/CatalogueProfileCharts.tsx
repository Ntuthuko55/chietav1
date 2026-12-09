import { useMemo } from 'react';
import { BarChart } from '../../components/charts/BarChart';
import type { Theme } from '../../design/theme';

interface ProfileColumnSummary {
  original_name: string;
  worksheet_id: string;
  missing_percent: number;
  distinct_count: number;
}

interface WorksheetSummary {
  id: string;
  sheet_name: string;
}

export function CatalogueProfileCharts({
  columns,
  worksheets,
  theme,
}: {
  columns: ProfileColumnSummary[];
  worksheets: WorksheetSummary[];
  theme: Theme;
}) {
  const charts = useMemo(() => {
    const sheetNames = new Map(worksheets.map((sheet) => [sheet.id, sheet.sheet_name]));
    const labelFor = (column: ProfileColumnSummary) =>
      `${sheetNames.get(column.worksheet_id) ?? 'Worksheet'} · ${column.original_name}`;
    const topMissing = columns
      .map((column) => ({ label: labelFor(column), value: column.missing_percent }))
      .sort((left, right) => right.value - left.value)
      .slice(0, 12);
    const mostDistinct = columns
      .map((column) => ({ label: labelFor(column), value: column.distinct_count }))
      .sort((left, right) => right.value - left.value)
      .slice(0, 12);
    return { topMissing, mostDistinct };
  }, [columns, worksheets]);
  const chartTheme =
    theme === 'system'
      ? document.documentElement.dataset.theme === 'dark'
        ? 'dark'
        : 'light'
      : theme;

  return (
    <div className="catalogue-profile-charts">
      <BarChart
        title="Missing values by column"
        description="Columns with the highest missing-value percentage in the saved profile. No cell values are shown."
        unit="Missing (%)"
        data={charts.topMissing}
        theme={chartTheme}
      />
      <BarChart
        title="Distinct values by column"
        description="Columns with the most distinct values in the saved profile. No cell values are shown."
        unit="Distinct values"
        data={charts.mostDistinct}
        theme={chartTheme}
      />
    </div>
  );
}
