import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ReactNode } from 'react';
import { catalogueRequest, uploadCatalogueEvidence } from '../../api/client/catalogue';
import { identityRequest } from '../../api/client/identity';
import { CataloguePage, CatalogueUploadPage, DatasetDetailPage } from './CataloguePages';

vi.mock('../../app/providers/IdentityProvider', () => ({
  useIdentity: () => ({ session: { csrf_token: 'synthetic-csrf' } }),
}));
vi.mock('../../api/client/identity', () => ({ identityRequest: vi.fn() }));
vi.mock('../../api/client/catalogue', async (original) => ({
  ...(await original<typeof import('../../api/client/catalogue')>()),
  catalogueRequest: vi.fn(),
  uploadCatalogueEvidence: vi.fn(),
}));

const dataset = {
  id: 'synthetic-dataset',
  name: 'Synthetic dataset',
  description: 'Synthetic review records',
  owner: 'Synthetic Data Owner',
  sensitivity: 'internal',
  quality_status: 'not_assessed',
  authorisation_status: 'approved_with_conditions',
  lifecycle_status: 'draft',
  record_count: 2,
  source_organisation: 'Synthetic source',
  source_description: 'Fictitious aggregate records',
  authorisation: {
    reference: 'SYNTHETIC-ONLY',
    valid_from: '2026-01-01',
    valid_until: '2026-12-31',
    student_access: 'aggregated_only',
    conditions: 'Synthetic aggregates only',
  },
};

function LocationText() {
  return <output aria-label="Current route">{useLocation().search}</output>;
}

function renderPage(page: ReactNode, route = '/catalogue') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[route]}>
        {page}
        <LocationText />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(identityRequest).mockImplementation(async (path) =>
    path === '/me/permissions' ? { permissions: ['datasets:upload'] } : [],
  );
});

describe('Catalogue navigation', () => {
  it.each([
    ['Sensitivity', 'internal'],
    ['Quality', 'passed'],
    ['Lifecycle status', 'draft'],
    ['Sort by', 'record_count'],
    ['Order', 'desc'],
  ])('returns to page one after changing %s', async (label, value) => {
    vi.mocked(catalogueRequest).mockImplementation(async (path) => {
      if (!path.startsWith('/datasets?')) return [];
      const query = new URLSearchParams(path.split('?')[1]);
      return { items: [dataset], total: 50, page: Number(query.get('page')), page_size: 25 };
    });
    const user = userEvent.setup();
    renderPage(<CataloguePage />);
    await user.click(await screen.findByRole('button', { name: 'Next' }));
    await screen.findByText('Page 2 of 2');
    await user.selectOptions(screen.getByRole('combobox', { name: label }), value);
    await screen.findByText('Page 1 of 2');
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled();
  });

  it('opens a schema deep link and updates the URL and labelled panel with the keyboard', async () => {
    vi.mocked(catalogueRequest).mockResolvedValue({
      dataset,
      worksheets: [],
      columns: [],
      profile: null,
    });
    const user = userEvent.setup();
    renderPage(<DatasetDetailPage />, '/catalogue/synthetic-dataset?tab=schema');
    const schema = await screen.findByRole('tab', { name: 'Schema', selected: true });
    expect(screen.getByRole('tabpanel', { name: 'Schema' })).toContainElement(
      screen.getByText('Column schema'),
    );
    await user.click(schema);
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'Quality profile', selected: true })).toHaveFocus();
    expect(screen.getByRole('tabpanel', { name: 'Quality profile' })).toHaveTextContent(
      'Business validation not yet assessed.',
    );
    expect(screen.getByLabelText('Current route')).toHaveTextContent('?tab=quality');
    await user.keyboard('{Home}');
    expect(screen.getByRole('tab', { name: 'Overview', selected: true })).toHaveFocus();
    await user.click(screen.getByRole('tab', { name: 'Access conditions' }));
    expect(screen.getByRole('tabpanel', { name: 'Access conditions' })).toHaveTextContent(
      'Synthetic aggregates only',
    );
    expect(screen.getByText('SYNTHETIC-ONLY')).toBeVisible();
    expect(screen.getByText('aggregated only')).toBeVisible();
  });
});

describe('Upload draft editing', () => {
  it('preserves unsaved access fields when scanned evidence refreshes the upload', async () => {
    const upload = {
      id: 'synthetic-upload',
      filename: 'synthetic.csv',
      file_size: 10,
      chunk_size: 100,
      total_chunks: 1,
      received_chunks: [0],
      missing_chunks: [],
      status: 'profiled',
      current_step: 4,
      expires_at: '2026-12-31T00:00:00Z',
      worksheets: [],
      draft_data: {
        profile: {
          sheets: [],
          record_count: 2,
          worksheet_count: 1,
          column_count: 2,
          excel_error_count: 0,
          structural_status: 'passed',
        },
      },
    };
    let evidenceSaved = false;
    vi.mocked(catalogueRequest).mockImplementation(async (path) => {
      if (path === '/uploads/synthetic-upload')
        return evidenceSaved
          ? {
              ...upload,
              draft_data: {
                ...upload.draft_data,
                evidence: {
                  filename: 'synthetic.pdf',
                  file_size: 5,
                  scan_status: 'passed',
                  sha256: 'synthetic',
                },
              },
            }
          : upload;
      return [];
    });
    vi.mocked(uploadCatalogueEvidence).mockImplementation(async () => {
      evidenceSaved = true;
      return { filename: 'synthetic.pdf', file_size: 5, scan_status: 'passed', uploaded: true };
    });
    const user = userEvent.setup();
    const client = renderPage(
      <CatalogueUploadPage />,
      '/catalogue/upload?upload_id=synthetic-upload&step=4',
    );
    const name = await screen.findByRole('textbox', { name: 'Dataset name *' });
    await user.type(name, 'Unsaved synthetic dataset');
    await user.upload(
      screen.getByLabelText('PDF evidence (maximum 10 MiB)'),
      new File(['%PDF-'], 'synthetic.pdf', { type: 'application/pdf' }),
    );
    await user.click(screen.getByRole('button', { name: 'Upload and scan evidence' }));
    await screen.findByText('Scanned evidence attached: synthetic.pdf');
    expect(name).toHaveValue('Unsaved synthetic dataset');
    await act(() =>
      client.invalidateQueries({ queryKey: ['catalogue-upload', 'synthetic-upload'] }),
    );
    await waitFor(() => expect(name).toHaveValue('Unsaved synthetic dataset'));
  });
});
