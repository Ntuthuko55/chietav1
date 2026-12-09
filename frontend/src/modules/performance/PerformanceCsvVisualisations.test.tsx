import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ThemeProvider } from '../../design/theme';
import { CatalogueCsvPerformancePreview } from './PerformanceCsvVisualisations';

vi.mock('./PerformanceVisuals', () => ({
  DistributionChart: ({ title }: { title: string }) => <div>{title}</div>,
  ProgrammeStatusChart: ({
    title,
    programmes,
  }: {
    title: string;
    programmes: Array<{ programme: string; distribution: Record<string, number> }>;
  }) => (
    <div>
      {title}{' '}
      {programmes
        .map(
          ({ programme, distribution }) => {
            const total = Object.values(distribution).reduce((sum, count) => sum + count, 0);
            return `${programme}: ${total} ${total === 1 ? 'row' : 'rows'}`;
          },
        )
        .join('; ')}
    </div>
  ),
  TargetActualChart: ({ title, data }: { title: string; data: Array<{ programme: string }> }) => (
    <div>
      {title} {data.map((row) => row.programme).join(', ')}
    </div>
  ),
  PerformanceTrendChart: ({ title }: { title: string }) => <div>{title}</div>,
}));

function renderPreview(file: File) {
  return render(
    <ThemeProvider theme="light" persist={false}>
      <CatalogueCsvPerformancePreview file={file} />
    </ThemeProvider>,
  );
}

describe('CatalogueCsvPerformancePreview', () => {
  it('turns a selected APP CSV into local charts without exposing a source table', async () => {
    const file = new File(
      [
        'financial_year,reporting_period,indicator_id,indicator_name,annual_target,period_target,period_actual\n2026/27,Q1,APP-1,Placements,100,25,27',
      ],
      'synthetic-app.csv',
      { type: 'text/csv' },
    );
    renderPreview(file);

    expect(
      await screen.findByRole('heading', { name: 'Performance charts for this CSV' }),
    ).toBeVisible();
    expect(
      screen.getByText(/LOCAL PREVIEW.*synthetic-app.csv.*NOT AUTHORISED APP RECORDS/),
    ).toBeVisible();
    expect(
      await screen.findByText(/Target versus actual.*Unit not supplied APP-1.*Placements/),
    ).toBeVisible();
    expect(
      screen.getByText(/does not save rows or change the authorised Performance dashboard/),
    ).toBeVisible();
    expect(
      screen.queryByRole('heading', { name: 'Selected-period source rows' }),
    ).not.toBeInTheDocument();
  });

  it('shows a readable preview error when the mapped APP values are unavailable', async () => {
    const file = new File(['programme,period_target\nProgramme A,10'], 'invalid.csv', {
      type: 'text/csv',
    });
    renderPreview(file);

    expect(await screen.findByRole('alert')).toHaveTextContent(/missing required column: actual/);
  });

  it('groups selected-period counts by programme without rescanning each programme', async () => {
    const file = new File(
      [
        'financial_year,reporting_period,indicator_id,indicator_name,programme,target,actual\n2026/27,Q1,APP-1,Placements,Programme A,25,25\n2026/27,Q1,APP-2,Training,Programme A,50,20\n2026/27,Q1,APP-3,Certification,Programme B,10,12',
      ],
      'synthetic-app.csv',
      { type: 'text/csv' },
    );
    renderPreview(file);

    expect(await screen.findByText(/Programme A: 2 rows/)).toBeVisible();
    expect(screen.getByText(/Programme B: 1 rows/)).toBeVisible();
  });
});
