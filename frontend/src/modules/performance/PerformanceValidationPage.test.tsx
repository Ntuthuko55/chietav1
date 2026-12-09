import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { catalogueRequest } from '../../api/client/catalogue';
import { identityRequest } from '../../api/client/identity';
import { performanceRequest } from '../../api/client/performance';
import { PerformanceValidationPage } from './PerformanceValidationPage';
import { ValidationSummaryCards } from './ValidationSummaryCards';

vi.mock('../../app/providers/IdentityProvider', () => ({
  useIdentity: () => ({ session: { csrf_token: 'synthetic-csrf' } }),
}));
vi.mock('../../design/theme', () => ({ useTheme: () => ({ theme: 'light', setTheme: vi.fn() }) }));
vi.mock('../../components/charts/BarChart', () => ({
  BarChart: ({ title }: { title: string }) => <div data-testid="performance-chart">{title}</div>,
}));
vi.mock('../../api/client/identity', () => ({ identityRequest: vi.fn() }));
vi.mock('../../api/client/catalogue', () => ({ catalogueRequest: vi.fn() }));
vi.mock('../../api/client/performance', () => ({ performanceRequest: vi.fn() }));

const syntheticRun = {
  id: 'synthetic-run-id',
  dataset_id: 'synthetic-app-dataset',
  dataset_version_id: 'synthetic-app-version',
  rule_set_name: 'APP-QPR',
  rule_set_version: 1,
  status: 'completed',
  summary: {
    indicator_count: 58,
    programme_count: 4,
    finding_count: 0,
    findings_by_severity: { CRITICAL: 0, WARNING: 0, INFO: 0 },
    rules_passed: 8,
    rules_total: 8,
    readiness: 'READY',
    data_origin: 'SYNTHETIC',
  },
  rule_results: [],
  findings: [],
  records: [],
  measures: [],
};

function renderPage(path = '/performance/validation') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/performance/validation" element={<PerformanceValidationPage />} />
          <Route
            path="/performance/validation-runs/:validationRunId"
            element={<PerformanceValidationPage />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(identityRequest).mockResolvedValue({
    permissions: [
      'app.validation.read',
      'app.validation.run',
      'app.ingest',
      'app.records.read',
      'app.evidence.read',
    ],
  });
  vi.mocked(catalogueRequest).mockResolvedValue([
    {
      id: 'synthetic-app-dataset',
      name: 'Synthetic APP source',
      description: 'Generated development workbook',
      sensitivity: 'internal',
      authorisation_status: 'approved',
      lifecycle_status: 'active',
    },
  ]);
  vi.mocked(performanceRequest).mockImplementation(async (path) => {
    if (path === '/datasets')
      return [
        {
          id: 'synthetic-app-dataset',
          name: 'Synthetic APP source',
          description: 'Generated development workbook',
          sensitivity: 'internal',
          authorisation_status: 'approved',
          lifecycle_status: 'active',
        },
      ];
    if (path.endsWith('/validation-runs')) return [];
    if (path.endsWith('/validate')) return syntheticRun;
    return syntheticRun;
  });
});

describe('APP validation workspace', () => {
  it('opens the saved validation run from a notification link', async () => {
    renderPage('/performance/validation-runs/synthetic-run-id');
    await waitFor(() =>
      expect(performanceRequest).toHaveBeenCalledWith('/validation-runs/synthetic-run-id'),
    );
    await waitFor(() =>
      expect(screen.getByLabelText('Dataset')).toHaveValue('synthetic-app-dataset'),
    );
  });

  it('does not show loading messages for unselected datasets or runs', async () => {
    vi.mocked(performanceRequest).mockResolvedValueOnce([]);
    renderPage();

    expect(
      await screen.findByText('No approved datasets are available for your account.'),
    ).toBeInTheDocument();
    expect(screen.queryByText('Loading workbook versions…')).not.toBeInTheDocument();
    expect(screen.queryByText('Loading saved validation results…')).not.toBeInTheDocument();
  });

  it('uses values returned by the saved validation run', async () => {
    render(
      <ValidationSummaryCards
        summary={{
          indicator_count: 7,
          programme_count: 2,
          finding_count: 3,
          readiness: 'REVIEW_REQUIRED',
          rules_passed: 5,
          rules_total: 8,
        }}
        findings={[
          {
            rule_id: 'R-01',
            discrepancy_id: 'D-01',
            severity: 'CRITICAL',
            status: 'OPEN',
            evidence: [
              { worksheet_name: 'Programme 1', cell_address: 'G2' },
              { worksheet_name: 'Programme 1', cell_address: 'G2' },
            ],
          },
          {
            rule_id: 'R-02',
            discrepancy_id: 'D-04',
            severity: 'WARNING',
            status: 'OPEN',
            evidence: [],
          },
        ]}
      />,
    );

    expect(screen.getByText('Excel error cells')).toBeInTheDocument();
    expect(screen.getAllByText('1')).toHaveLength(3);
    expect(screen.getByText('5 / 8')).toBeInTheDocument();
    expect(screen.getByText('REVIEW REQUIRED')).toBeInTheDocument();
  });

  it('runs a selected approved source and displays the persisted readiness result', async () => {
    vi.mocked(catalogueRequest).mockResolvedValue([
      {
        id: 'synthetic-app-version',
        version_number: 1,
        original_filename: 'synthetic_app_q2.xlsx',
        file_format: 'xlsx',
        validation_status: 'passed',
        uploaded_at: '2026-12-05T10:00:00Z',
      },
    ]);
    renderPage();

    await screen.findAllByRole('option', { name: /Synthetic APP source/ });
    fireEvent.change(await screen.findByLabelText('Dataset'), {
      target: { value: 'synthetic-app-dataset' },
    });
    await screen.findByRole('option', { name: /synthetic_app_q2.xlsx/ });
    const versionSelect = await screen.findByLabelText('Workbook version');
    await waitFor(() => expect(versionSelect).toBeEnabled());
    fireEvent.change(versionSelect, {
      target: { value: 'synthetic-app-version' },
    });
    const runButton = screen.getByRole('button', { name: 'Run validation' });
    await waitFor(() => expect(runButton).toBeEnabled());
    fireEvent.click(runButton);

    await waitFor(() =>
      expect(performanceRequest).toHaveBeenCalledWith(
        '/dataset-versions/synthetic-app-version/validate',
        expect.objectContaining({ method: 'POST', csrfToken: 'synthetic-csrf' }),
      ),
    );
    expect(await screen.findByText('8 / 8')).toBeInTheDocument();
    expect(screen.getByText('READY')).toBeInTheDocument();
    expect(screen.getByText(/SYNTHETIC DATA — DEVELOPMENT/)).toBeInTheDocument();
    expect(screen.getByText('Findings by quality dimension')).toBeInTheDocument();
  });
});
