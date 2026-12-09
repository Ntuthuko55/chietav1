import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { identityRequest } from '../../api/client/identity';
import { performanceRequest } from '../../api/client/performance';
import { ReportingContextProvider } from '../../app/providers/ReportingContextProvider';
import { DocumentsPanel, WorkspacePage } from './WorkspaceDashboard';
import { DocumentList, PerformanceCards } from './WorkspacePanels';
import { syntheticDocuments, syntheticPerformance, syntheticWorkspace } from './workspace.fixtures';

vi.mock('../../api/client/identity', () => ({ identityRequest: vi.fn() }));
vi.mock('../../api/client/performance', () => ({ performanceRequest: vi.fn() }));
vi.mock('../../app/providers/IdentityProvider', () => ({
  useIdentity: () => ({ session: { csrf_token: 'synthetic-csrf' } }),
}));
function renderPage(element: React.ReactNode, path = '/') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <ReportingContextProvider
          value={{
            status: 'selected',
            financial_year: { id: 'synthetic-year', label: 'FY 2026/27' },
            reporting_period: { id: 'synthetic-period', code: 'Q1', label: 'Quarter 1' },
          }}
        >
          {element}
        </ReportingContextProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(identityRequest).mockImplementation(async (path) => {
    if (path === '/workspace/summary') return syntheticWorkspace;
    const status = new URL(`http://example.test${path}`).searchParams.get('status');
    return status === 'rejected'
      ? {
          ...syntheticDocuments,
          items: syntheticDocuments.items.filter((item) => item.status === 'rejected'),
          total: 1,
        }
      : syntheticDocuments;
  });
  vi.mocked(performanceRequest).mockImplementation(async (path) =>
    path === '/overview/options'
      ? { financial_years: ['FY 2026/27'], periods: ['Q1'], origins: ['SYNTHETIC'] }
      : syntheticPerformance,
  );
});
describe('Workspace dashboard', () => {
  it('uses database API summaries and labels synthetic records', async () => {
    renderPage(<WorkspacePage />);
    expect(await screen.findByText('70%')).toBeInTheDocument();
    expect(screen.getByText('7 of 10 comparable indicators')).toBeInTheDocument();
    expect(await screen.findByText('Synthetic Q1 performance workbook')).toBeInTheDocument();
    expect(screen.getByText(/Synthetic records · development data/)).toBeInTheDocument();
    expect(performanceRequest).toHaveBeenCalledWith(
      '/overview?financial_year=FY+2026%2F27&reporting_period=Q1&data_origin=SYNTHETIC',
    );
    expect(
      screen.getByRole('link', { name: 'Review: Synthetic Q1 performance workbook' }),
    ).toHaveAttribute('href', '/catalogue/authorisations?status=all#request-synthetic-0');
  });
  it('filters statuses and searches filenames using the API', async () => {
    const user = userEvent.setup();
    renderPage(<DocumentsPanel />);
    await screen.findByText('Synthetic narrative report');
    await user.click(screen.getByRole('button', { name: /^Rejected/ }));
    await waitFor(() =>
      expect(screen.queryByText('Synthetic Q1 performance workbook')).not.toBeInTheDocument(),
    );
    expect(screen.getByRole('button', { name: /^Rejected/ })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    await user.type(screen.getByRole('searchbox', { name: 'Search documents' }), 'narrative');
    await user.click(screen.getByRole('button', { name: 'Search' }));
    await waitFor(() =>
      expect(identityRequest).toHaveBeenCalledWith(
        '/workspace/tasks?status=rejected&search=narrative&offset=0&limit=5',
      ),
    );
  });
  it('refreshes statuses and does not turn a failure into an empty list', async () => {
    const user = userEvent.setup();
    renderPage(<DocumentsPanel />);
    await screen.findByText('Synthetic Q1 performance workbook');
    vi.mocked(identityRequest).mockRejectedValue(new Error('Database unavailable'));
    await user.click(screen.getByRole('button', { name: 'Refresh document statuses' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Documents could not be loaded');
    expect(screen.queryByText('No matching documents')).not.toBeInTheDocument();
  });
  it('keeps documents usable when performance fails', async () => {
    vi.mocked(performanceRequest).mockRejectedValue(new Error('Performance unavailable'));
    renderPage(<WorkspacePage />);
    expect(await screen.findByText('Synthetic Q1 performance workbook')).toBeInTheDocument();
    expect(await screen.findByRole('alert')).toHaveTextContent('Performance summary unavailable');
  });
  it('explains that the backend must be restarted when it returns the old task response', async () => {
    vi.mocked(identityRequest).mockImplementation(async (path) =>
      path === '/workspace/tasks'
        ? { items: [], status: 'no_task_workflow', message: 'Task workflow is planned.' }
        : syntheticWorkspace,
    );
    renderPage(<DocumentsPanel />);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'The workspace API is out of date. Restart the CHIETA backend, then retry.',
    );
    expect(screen.queryByText('No matching documents')).not.toBeInTheDocument();
  });
  it('does not request performance data for roles without permission', async () => {
    vi.mocked(identityRequest).mockImplementation(async (path) =>
      path === '/workspace/summary'
        ? { ...syntheticWorkspace, permissions: ['workspace:read'] }
        : syntheticDocuments,
    );
    renderPage(<WorkspacePage />);
    await screen.findByText('Synthetic Q1 performance workbook');
    expect(performanceRequest).not.toHaveBeenCalled();
    expect(screen.queryByRole('link', { name: 'Upload document' })).not.toBeInTheDocument();
  });
  it('keeps scan status distinct from approval and does not invent a percentage', () => {
    renderPage(
      <>
        <DocumentList data={syntheticDocuments} />
        <PerformanceCards
          data={{ ...syntheticPerformance, valid_reported: 0, meeting_target: 0 }}
        />
      </>,
    );
    expect(screen.getByText('Awaiting scan')).toBeInTheDocument();
    expect(screen.getByText('Pending approval')).toBeInTheDocument();
    const card = screen.getByText('Meeting target').closest('article')!;
    expect(within(card).getByText('—')).toBeInTheDocument();
  });
});
