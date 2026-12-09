import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ThemeProvider } from '../../design/theme';
import { identityRequest } from '../../api/client/identity';
import { EnterpriseGovernancePage } from './EnterpriseGovernance';

vi.mock('../../app/providers/IdentityProvider', () => ({
  useIdentity: () => ({ session: { csrf_token: 'synthetic-csrf', roles: ['administrator'] } }),
}));
vi.mock('../../api/client/identity', () => ({ identityRequest: vi.fn() }));

function renderGovernance(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <ThemeProvider theme="light" persist={false}>
          <Routes>
            <Route path="*" element={<EnterpriseGovernancePage />} />
          </Routes>
        </ThemeProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('enterprise governance', () => {
  beforeEach(() => vi.clearAllMocks());

  it('shows persisted dashboard metrics and provider limitations from the API', async () => {
    vi.mocked(identityRequest).mockResolvedValue({
      data: { datasets: 7, database_health: 'connected', backup_status: 'not_configured' },
      limitations: ['No backup provider is configured.'],
    });
    renderGovernance('/governance');

    expect((await screen.findAllByText('7')).length).toBeGreaterThanOrEqual(1);
    expect((await screen.findAllByText('not_configured')).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/No backup provider is configured/)).toBeInTheDocument();
  });

  it('provides all Phase 10 navigation destinations', () => {
    vi.mocked(identityRequest).mockResolvedValue({ data: {}, limitations: [] });
    renderGovernance('/governance');

    expect(screen.getByRole('link', { name: 'Data quality' })).toHaveAttribute(
      'href',
      '/governance/data-quality',
    );
    expect(screen.getByRole('link', { name: 'Operational readiness' })).toHaveAttribute(
      'href',
      '/administration/operational-readiness',
    );
  });

  it('queues quality validation for the entered authorised dataset', async () => {
    vi.mocked(identityRequest).mockResolvedValue({ datasets: [], rules: [], runs: [], items: [] });
    renderGovernance('/governance/data-quality');
    const input = screen.getByLabelText('Dataset ID for validation');
    fireEvent.change(input, { target: { value: 'synthetic-dataset-id' } });
    fireEvent.click(screen.getByRole('button', { name: 'Queue quality validation' }));

    await waitFor(() =>
      expect(identityRequest).toHaveBeenCalledWith(
        '/governance/data-quality/validate?dataset_id=synthetic-dataset-id',
        expect.objectContaining({ method: 'POST', csrfToken: 'synthetic-csrf' }),
      ),
    );
  });

  it('offers profile-backed rule types and both finding workflows', async () => {
    vi.mocked(identityRequest).mockResolvedValue({ datasets: [], rules: [], runs: [], items: [] });
    renderGovernance('/governance/data-quality');

    expect(await screen.findByRole('heading', { name: 'Add a quality rule' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Maximum missing percentage' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'No spreadsheet errors' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Catalogue ingestion finding' })).toBeInTheDocument();
  });
});
