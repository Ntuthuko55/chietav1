import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ThemeProvider } from '../../design/theme';
import { PerformanceDemoDashboard } from './PerformanceDemoDashboard';

vi.mock('./PerformanceIntelligence', () => ({
  AuthorizedPerformanceOverview: () => <h1>Authorised APP records</h1>,
}));

vi.mock('./PerformanceVisuals', () => ({
  DistributionChart: ({ title }: { title: string }) => <div>{title}</div>,
  ProgrammeStatusChart: () => <div>Programme comparison chart</div>,
  TargetActualChart: ({ title }: { title: string }) => <div>{title}</div>,
  PerformanceTrendChart: ({ title }: { title: string }) => <div>{title}</div>,
}));

function renderDashboard(initialMode?: 'demo' | 'authorised') {
  return render(
    <ThemeProvider theme="light" persist={false}>
      <PerformanceDemoDashboard initialMode={initialMode} />
    </ThemeProvider>,
  );
}

describe('PerformanceDemoDashboard', () => {
  it('opens authorised records by default and makes demonstration data an explicit choice', () => {
    renderDashboard();
    expect(screen.getByRole('heading', { name: 'Authorised APP records' })).toBeVisible();
    expect(screen.queryByText(/SYNTHETIC EXAMPLE ONLY/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Explore demonstration data' }));
    expect(screen.getByText(/SYNTHETIC EXAMPLE ONLY/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'View authorised APP data' }));
    expect(screen.getByRole('heading', { name: 'Authorised APP records' })).toBeVisible();
  });

  it('opens with synthetic visualizations without calling the API', () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    renderDashboard('demo');
    expect(
      screen.getByRole('heading', { name: 'Organisational Performance Overview' }),
    ).toBeInTheDocument();
    expect(screen.getByText(/DEMONSTRATION DATA · SYNTHETIC EXAMPLE ONLY/)).toBeInTheDocument();
    expect(screen.getByText('Selected-period target comparison')).toBeInTheDocument();
    expect(screen.getByText('Actual-to-target ratio trend')).toBeInTheDocument();
    expect(screen.getByText('DEMO-ENR · Participants enrolled')).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });

  it('previews an uploaded CSV in the browser and keeps it separate from authorised data', async () => {
    renderDashboard('demo');
    const file = new File(
      [
        'programme,indicator_id,indicator,unit,financial_year,reporting_period,target,actual\n"Sample Programme",S-1,"Sample, indicator",people,2026/27,Q2,10,12',
      ],
      'sample.csv',
      { type: 'text/csv' },
    );
    fireEvent.change(screen.getByLabelText('Preview your own CSV'), { target: { files: [file] } });
    await waitFor(() =>
      expect(screen.getByText(/LOCAL CSV PREVIEW · NOT VALIDATED/)).toBeInTheDocument(),
    );
    expect(screen.getByText('S-1 · Sample, indicator')).toBeInTheDocument();
    expect(screen.getByText('Sample Programme')).toBeInTheDocument();
    expect(screen.getByText('12')).toBeInTheDocument();
    expect(screen.getByText(/Files are not sent to the server/)).toBeInTheDocument();
  });

  it('shows a useful error for an invalid file and keeps the demo available', async () => {
    renderDashboard('demo');
    const file = new File(['programme,target\nTraining,10'], 'invalid.csv', { type: 'text/csv' });
    fireEvent.change(screen.getByLabelText('Preview your own CSV'), { target: { files: [file] } });
    expect(await screen.findByRole('alert')).toHaveTextContent(/missing required column: actual/);
    expect(screen.getByText(/DEMONSTRATION DATA · SYNTHETIC EXAMPLE ONLY/)).toBeInTheDocument();
  });
});
