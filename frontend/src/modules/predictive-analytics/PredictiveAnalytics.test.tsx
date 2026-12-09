import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { identityRequest } from '../../api/client/identity';
import { PredictiveAnalyticsPage } from './PredictiveAnalytics';

vi.mock('../../app/providers/IdentityProvider', () => ({
  useIdentity: () => ({ session: { csrf_token: 'synthetic-csrf' } }),
}));
vi.mock('../../api/client/identity', () => ({ identityRequest: vi.fn() }));
vi.mock('echarts/core', () => ({
  init: () => ({ setOption: vi.fn(), on: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
  use: () => undefined,
}));

const forecast = {
  indicator_id: 'SYN-IND-01',
  indicator: 'Synthetic completion indicator',
  programme: 'Programme 1 - Administration',
  annual_target: '100',
  current_actual: '42',
  forecast_value: '91',
  achievement_percentage: '91',
  forecast_status: 'unlikely_to_achieve',
  method: 'linear_trend',
  method_reason: 'Synthetic test fixture.',
  sufficiency: 'medium',
  data_completeness: '3/4 configured periods persisted; 3 valid observations',
  periods_remaining: 1,
  historical_points: [{ period: '2025/26 Q1', value: '10', kind: 'actual' as const }],
  forecast_points: [{ period: 'Q2', value: '91', kind: 'forecast' as const }],
  evaluation: { observations: 2, mae: 1, rmse: 1, mape: 2 },
};

function renderDashboard() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/predictive-analytics']}>
        <PredictiveAnalyticsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function renderIndicator() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/predictive-analytics/indicators/SYN-IND-01']}>
        <Routes>
          <Route
            path="/predictive-analytics/indicators/:indicatorId"
            element={<PredictiveAnalyticsPage view="indicator" />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(identityRequest).mockImplementation(async (path) => {
    if (path === '/reporting/financial-years')
      return [{ id: 'synthetic-year-id', label: '2025/26' }] as never;
    if (path.startsWith('/reporting/periods?'))
      return [{ id: 'synthetic-q1', code: 'Q1', label: 'Quarter 1' }] as never;
    if (path === '/predictive-analytics/options')
      return {
        financial_years: [{ label: '2025/26' }],
        origins: ['SYNTHETIC'],
        programmes: ['Programme 1 - Administration'],
        indicators: ['SYN-IND-01'],
        categories: ['Training'],
      } as never;
    if (path.startsWith('/predictive-analytics/forecasts/run?'))
      return { result_count: 1 } as never;
    if (path.startsWith('/predictive-analytics/dashboard?'))
      return {
        available: true,
        run: {
          id: 'synthetic-run',
          generated_at: '2026-12-01T10:00:00Z',
          reporting_period: 'Q1',
          method_version: 'chieta-forecast-v1',
        },
        summary: {
          total: 1,
          likely_to_achieve: 0,
          at_risk: 0,
          unlikely_to_achieve: 1,
          insufficient_data: 0,
        },
        items: [forecast],
      } as never;
    return { items: [] } as never;
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('predictive analytics dashboard', () => {
  it('renders API-provided forecast data and labels it as an estimate', async () => {
    renderDashboard();
    expect(await screen.findByText('Synthetic completion indicator')).toBeInTheDocument();
    expect(screen.getByText('91')).toBeInTheDocument();
    expect(screen.getByText(/Forecasts are analytical estimates/)).toBeInTheDocument();
    expect(screen.getByText('linear trend')).toBeInTheDocument();
  });

  it('exposes actuals, estimates, and the approved target in a chart data table', async () => {
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe() {}
        disconnect() {}
      },
    );
    vi.mocked(identityRequest).mockImplementation(async (path) => {
      if (path.startsWith('/predictive-analytics/indicators/SYN-IND-01/forecast'))
        return forecast as never;
      return [] as never;
    });

    renderIndicator();

    const disclosure = await screen.findByText('Show data table');
    const details = disclosure.closest('details');
    expect(details).toBeInTheDocument();
    details!.open = true;
    expect(screen.getByRole('columnheader', { name: 'Recorded actual' })).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: 'Forecast estimate' })).toBeInTheDocument();
    expect(
      screen.getByRole('columnheader', { name: 'Approved annual target' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /2025\/26 Q1 10 Unavailable 100/ })).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Q2 Unavailable 91 100/ })).toBeInTheDocument();
  });

  it('sends configured year, period, origin, and CSRF token to generate a forecast', async () => {
    renderDashboard();
    await screen.findByRole('option', { name: '2025/26' });
    fireEvent.change(await screen.findByLabelText('Financial year'), {
      target: { value: '2025/26' },
    });
    await waitFor(() =>
      expect(screen.getByLabelText('Current reporting period')).not.toBeDisabled(),
    );
    await screen.findByRole('option', { name: 'Quarter 1' });
    fireEvent.change(screen.getByLabelText('Current reporting period'), {
      target: { value: 'Q1' },
    });
    await screen.findByRole('option', { name: 'SYNTHETIC' });
    fireEvent.change(screen.getByLabelText('Data origin'), { target: { value: 'SYNTHETIC' } });
    fireEvent.click(screen.getByRole('button', { name: 'Generate forecast' }));
    await waitFor(() =>
      expect(identityRequest).toHaveBeenCalledWith(
        expect.stringContaining('financial_year=2025%2F26'),
        expect.objectContaining({ method: 'POST', csrfToken: 'synthetic-csrf' }),
      ),
    );
  });
});
