import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { identityRequest } from '../../api/client/identity';
import { performanceRequest } from '../../api/client/performance';
import { ReconciliationWorkspacePage } from './ReconciliationWorkspacePage';

vi.mock('../../app/providers/IdentityProvider', () => ({
  useIdentity: () => ({ session: { csrf_token: 'synthetic-csrf' } }),
}));
vi.mock('../../api/client/identity', () => ({ identityRequest: vi.fn() }));
vi.mock('../../api/client/performance', () => ({ performanceRequest: vi.fn() }));
vi.mock('../../components/charts/BarChart', () => ({
  BarChart: ({ title }: { title: string }) => <div>{title}</div>,
}));
vi.mock('../../design/theme', () => ({ useTheme: () => ({ theme: 'light', setTheme: vi.fn() }) }));

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ReconciliationWorkspacePage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(identityRequest).mockResolvedValue({
    permissions: ['reconciliation.read', 'reconciliation.decide', 'reconciliation.prepare'],
  });
  vi.mocked(performanceRequest).mockImplementation(async (requestPath) => {
    if (requestPath === '/datasets')
      return [{ id: 'synthetic-dataset', name: 'Synthetic APP', sensitivity: 'internal' }];
    if (requestPath.endsWith('/validation-runs'))
      return [
        {
          id: 'synthetic-run',
          dataset_version_number: 2,
          rule_set_version: 1,
          summary: { financial_year: '2026/27', reporting_period: 'Q2' },
          created_at: '2026-12-01T00:00:00Z',
        },
      ];
    if (requestPath.includes('/reconciliation-measures?'))
      return {
        items: [
          {
            id: 'measure-1',
            validation_run_id: 'synthetic-run',
            dataset_version_id: 'version-2',
            run_created_at: '2026-12-01T00:00:00Z',
            measure: 'cumulative_actual_total',
            programme: 'Synthetic programme',
            source_a: '140',
            source_b: '135',
            source_c: null,
            difference: '5',
            unit: null,
            status: 'unreconciled',
            source_evidence: { worksheet_name: 'Summary', cell_address: 'C2' },
            data_origin: 'SYNTHETIC',
            owner: 'Synthetic owner',
            comments: [],
            decisions: [],
          },
        ],
        total: 1,
        limit: 50,
        offset: 0,
        summary: {
          measure_count: 1,
          matched_count: 0,
          unreconciled_count: 1,
          definition_confirmation_count: 0,
        },
        charts: {
          source_comparison: [],
          status_distribution: [],
          discrepancies_by_programme: [],
          discrepancies_by_dimension: [],
        },
        comparison_type: 'summary_rows',
        previous_version_available: false,
        available_programmes: ['Synthetic programme'],
      };
    return { id: 'decision-1', readiness: 'REVIEW_REQUIRED' };
  });
});

describe('APP reconciliation workspace', () => {
  it('shows source comparisons and lets an assigned Data Owner record a reasoned decision', async () => {
    renderPage();
    expect(
      await screen.findByRole('heading', { name: 'Reconciliation workspace' }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole('option', { name: 'Synthetic APP · internal' }),
    ).toBeInTheDocument();
    await userEvent.selectOptions(
      screen.getByLabelText('Authorised APP dataset'),
      'synthetic-dataset',
    );
    await waitFor(() =>
      expect(screen.getByLabelText('Authorised APP dataset')).toHaveValue('synthetic-dataset'),
    );
    expect(await screen.findByText('cumulative_actual_total')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Rationale (at least 10 characters)'), {
      target: { value: 'The approved workbook is authoritative.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Record decision' }));

    await waitFor(() =>
      expect(vi.mocked(performanceRequest)).toHaveBeenCalledWith(
        '/reconciliation-measures/measure-1/decision',
        expect.objectContaining({
          body: {
            decision: 'accept_source_a',
            rationale: 'The approved workbook is authoritative.',
          },
        }),
      ),
    );
    expect(
      await screen.findByText('Data Owner decision recorded and readiness recalculated.'),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByText('Measure details and discussion'));
    fireEvent.change(screen.getByLabelText('Add a comment'), {
      target: { value: 'Reviewed against the synthetic source.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add comment' }));
    await waitFor(() =>
      expect(vi.mocked(performanceRequest)).toHaveBeenCalledWith(
        '/reconciliation-measures/measure-1/comments',
        expect.objectContaining({ body: { comment: 'Reviewed against the synthetic source.' } }),
      ),
    );
  });
});
