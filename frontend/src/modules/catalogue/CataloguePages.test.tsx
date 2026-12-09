import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ReactNode } from 'react';
import { ThemeProvider } from '../../design/theme';
import { catalogueRequest, uploadCatalogueEvidence } from '../../api/client/catalogue';
import { identityRequest } from '../../api/client/identity';
import {
  AuthorisationQueuePage,
  CataloguePage,
  CatalogueUploadDraftsPage,
  CatalogueUploadPage,
  DatasetDetailPage,
} from './CataloguePages';

vi.mock('../../app/providers/IdentityProvider', () => ({
  useIdentity: () => ({ session: { csrf_token: 'synthetic-csrf' } }),
}));
vi.mock('../../api/client/identity', () => ({ identityRequest: vi.fn() }));
vi.mock('../../api/client/catalogue', async (original) => ({
  ...(await original<typeof import('../../api/client/catalogue')>()),
  catalogueRequest: vi.fn(),
  uploadCatalogueEvidence: vi.fn(),
}));
vi.mock('../performance/PerformanceVisuals', () => ({
  DistributionChart: ({ title }: { title: string }) => <div>{title}</div>,
  ProgrammeStatusChart: ({ title }: { title: string }) => <div>{title}</div>,
  TargetActualChart: ({ title }: { title: string }) => <div>{title}</div>,
  PerformanceTrendChart: ({ title }: { title: string }) => <div>{title}</div>,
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

const authorisationRequest = {
  id: 'synthetic-authorisation',
  dataset_id: 'synthetic-dataset',
  dataset_name: 'Synthetic APP review dataset',
  requester: 'Synthetic Analyst',
  owner: 'Synthetic Data Owner',
  purpose_id: 'synthetic-purpose',
  lawful_basis: 'public_function',
  reference: 'SYNTHETIC-ONLY',
  student_access: 'no_access',
  conditions: 'Synthetic test records only',
  valid_from: '2026-01-01',
  valid_until: '2026-12-31',
  status: 'pending',
  comments: '',
  submitted_at: '2026-01-15T12:00:00Z',
  dataset_sensitivity: 'internal',
  record_count: 58,
  waiting_days: 1,
  evidence: null,
  can_decide: true,
};


function LocationText() {
  return <output aria-label="Current route">{useLocation().search}</output>;
}

function renderPage(page: ReactNode, route = '/catalogue') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ThemeProvider theme="light" persist={false}>
        <MemoryRouter initialEntries={[route]}>
          {page}
          <LocationText />
        </MemoryRouter>
      </ThemeProvider>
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
  it('accepts decision comments and submits them without crashing the route', async () => {
    let decisionBody: unknown;
    let decided = false;
    vi.mocked(catalogueRequest).mockImplementation(async (path, options) => {
      if (path.startsWith('/authorisations?')) return decided ? [] : [authorisationRequest];
      if (path.endsWith('/decision')) {
        decisionBody = options?.body;
        decided = true;
        return { id: authorisationRequest.id, status: 'changes_requested' };
      }
      return [];
    });
    const user = userEvent.setup();
    renderPage(<AuthorisationQueuePage />);

    await user.click(await screen.findByRole('button', { name: 'Review and decide' }));
    const comments = screen.getByRole('textbox', { name: 'Decision comments' });
    await user.type(comments, 'Please update the source reference.');
    expect(comments).toHaveValue('Please update the source reference.');
    await user.click(screen.getByRole('button', { name: 'Request changes' }));

    await waitFor(() => expect(decisionBody).toEqual({
      decision: 'changes_requested',
      comments: 'Please update the source reference.',
      conditions: '',
    }));
    expect(await screen.findByText('No requests are waiting')).toBeInTheDocument();
  });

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
    expect(
      await screen.findByRole('tab', { name: 'Quality profile', selected: true }),
    ).toHaveFocus();
    expect(screen.getByRole('tabpanel', { name: 'Quality profile' })).toHaveTextContent(
      'Business validation not yet assessed.',
    );
    expect(screen.getByLabelText('Current route')).toHaveTextContent('?tab=quality');
    await user.keyboard('{Home}');
    expect(await screen.findByRole('tab', { name: 'Overview', selected: true })).toHaveFocus();
    await user.click(screen.getByRole('tab', { name: 'Access conditions' }));
    expect(screen.getByRole('tabpanel', { name: 'Access conditions' })).toHaveTextContent(
      'Synthetic aggregates only',
    );
    expect(screen.getByText('SYNTHETIC-ONLY')).toBeVisible();
    expect(screen.getByText('aggregated only')).toBeVisible();
  });
});

describe('Upload draft editing', () => {
  it('previews a selected CSV before it is sent through the catalogue upload', async () => {
    const user = userEvent.setup();
    renderPage(<CatalogueUploadPage />, '/catalogue/upload?step=1');
    const picker = document.querySelector<HTMLInputElement>(
      '.catalogue-file-picker input[type="file"]',
    );
    expect(picker).not.toBeNull();
    await user.upload(
      picker!,
      new File(['period_target,period_actual\n10,12'], 'synthetic-app.csv', {
        type: 'text/csv',
      }),
    );

    expect(await screen.findByText('Performance charts for this CSV')).toBeVisible();
    expect(
      screen.getByText(/LOCAL PREVIEW.*synthetic-app.csv.*NOT AUTHORISED APP RECORDS/),
    ).toBeVisible();
    expect(await screen.findByText('Selected-period target comparison')).toBeVisible();
  });

  it('previews an uploaded CSV locally in the profile and mapping step', async () => {
    const upload = {
      id: 'synthetic-upload',
      filename: 'synthetic-app.csv',
      file_size: 100,
      chunk_size: 100,
      total_chunks: 1,
      received_chunks: [0],
      missing_chunks: [],
      status: 'profiled',
      current_step: 3,
      expires_at: '2026-12-31T00:00:00Z',
      worksheets: [],
      draft_data: {
        profile: {
          sheets: [
            {
              worksheet_name: 'APP data',
              worksheet_index: 0,
              header_row: 1,
              record_count: 1,
              blank_rows: 0,
              column_count: 2,
              excel_error_count: 0,
              columns: [],
            },
          ],
          record_count: 1,
          worksheet_count: 1,
          column_count: 2,
          excel_error_count: 0,
          structural_status: 'passed',
        },
      },
    };
    vi.mocked(catalogueRequest).mockImplementation(async (path) =>
      path === '/uploads/synthetic-upload' ? upload : [],
    );
    const user = userEvent.setup();
    renderPage(<CatalogueUploadPage />, '/catalogue/upload?upload_id=synthetic-upload&step=3');

    const file = new File(
      ['financial_year,reporting_period,period_target,period_actual\n2026/27,Q1,10,12'],
      'synthetic-app.csv',
      { type: 'text/csv' },
    );
    await user.upload(await screen.findByLabelText(/Original CSV file/), file);

    expect(await screen.findByText('Performance charts for this CSV')).toBeVisible();
    expect(
      screen.getByText(/LOCAL PREVIEW.*synthetic-app.csv.*NOT AUTHORISED APP RECORDS/),
    ).toBeVisible();
    expect(await screen.findByText('Actual-to-target ratio trend')).toBeVisible();
  });

  it('updates sensitivity and treatment selections without a deferred event error', async () => {
    const upload = {
      id: 'synthetic-upload',
      filename: 'synthetic.xlsx',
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
          sheets: [
            {
              worksheet_name: 'Synthetic APP',
              worksheet_index: 0,
              columns: [
                {
                  position: 0,
                  original_name: 'Learner ID',
                  sensitivity_suggestions: ['learner_identifier'],
                },
              ],
            },
          ],
          record_count: 1,
          worksheet_count: 1,
          column_count: 1,
          excel_error_count: 0,
          structural_status: 'passed',
        },
      },
    };
    vi.mocked(catalogueRequest).mockImplementation(async (path) => {
      if (path === '/uploads/synthetic-upload') return upload;
      return [];
    });
    const user = userEvent.setup();
    renderPage(<CatalogueUploadPage />, '/catalogue/upload?upload_id=synthetic-upload&step=4');

    const sensitivity = await screen.findByLabelText('Sensitivity');
    const treatment = screen.getByLabelText('Treatment');
    await user.selectOptions(sensitivity, 'restricted');
    await user.selectOptions(treatment, 'mask');

    expect(sensitivity).toHaveValue('restricted');
    expect(treatment).toHaveValue('mask');
    expect(screen.queryByText('Something went wrong')).not.toBeInTheDocument();
  });

  it('opens the review step while the background upload refresh is still pending', async () => {
    const upload = {
      id: 'synthetic-upload',
      filename: 'synthetic.xlsx',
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
          record_count: 1,
          worksheet_count: 1,
          column_count: 1,
          excel_error_count: 0,
          structural_status: 'passed',
        },
      },
    };
    let uploadReads = 0;
    let finishRefresh: (() => void) | undefined;
    const pendingRefresh = new Promise<typeof upload>((resolve) => {
      finishRefresh = () => resolve(upload);
    });
    vi.mocked(catalogueRequest).mockImplementation(async (path) => {
      if (path === '/uploads/synthetic-upload') {
        uploadReads += 1;
        return uploadReads === 1 ? upload : pendingRefresh;
      }
      if (path === '/uploads/synthetic-upload/draft') return { saved: true };
      return [];
    });
    const user = userEvent.setup();
    renderPage(<CatalogueUploadPage />, '/catalogue/upload?upload_id=synthetic-upload&step=4');

    await user.click(await screen.findByRole('button', { name: 'Review submission' }));

    expect(await screen.findByRole('heading', { name: 'Review before submission' })).toBeVisible();
    expect(catalogueRequest).toHaveBeenCalledWith(
      '/uploads/synthetic-upload/draft',
      expect.objectContaining({
        method: 'PUT',
        body: expect.objectContaining({ current_step: 5 }),
      }),
    );
    finishRefresh?.();
  });

  it('applies an explicitly chosen sensitivity and treatment to every profile column', async () => {
    const upload = {
      id: 'synthetic-upload',
      filename: 'synthetic.xlsx',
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
          sheets: [
            {
              worksheet_index: 0,
              worksheet_name: 'Synthetic indicators',
              columns: [
                { position: 0, original_name: 'Indicator ID', sensitivity_suggestions: [] },
              ],
            },
          ],
          record_count: 1,
          worksheet_count: 1,
          column_count: 1,
          excel_error_count: 0,
        },
      },
    };
    vi.mocked(catalogueRequest).mockImplementation(async (path) =>
      path === '/uploads/synthetic-upload' ? upload : [],
    );
    const user = userEvent.setup();
    renderPage(<CatalogueUploadPage />, '/catalogue/upload?upload_id=synthetic-upload&step=4');

    await user.selectOptions(await screen.findByLabelText('Sensitivity for all columns'), 'internal');
    await user.selectOptions(screen.getByLabelText('Treatment for all columns'), 'review');
    await user.click(screen.getByRole('button', { name: 'Apply to all columns' }));

    expect(screen.getByLabelText('Sensitivity')).toHaveValue('internal');
    expect(screen.getByLabelText('Treatment')).toHaveValue('review');
    expect(screen.getByText(/Applied internal and review to 1 column/)).toBeVisible();
  });

  it('explains why review submission is disabled instead of silently blocking it', async () => {
    const upload = {
      id: 'synthetic-upload',
      filename: 'synthetic.xlsx',
      file_size: 10,
      chunk_size: 100,
      total_chunks: 1,
      received_chunks: [0],
      missing_chunks: [],
      status: 'profiled',
      current_step: 5,
      expires_at: '2026-12-31T00:00:00Z',
      worksheets: [],
      draft_data: {
        profile: {
          sheets: [
            {
              worksheet_index: 0,
              columns: [{ position: 0, original_name: 'Indicator ID' }],
            },
          ],
          record_count: 1,
          worksheet_count: 1,
          column_count: 1,
          excel_error_count: 0,
        },
      },
    };
    vi.mocked(catalogueRequest).mockImplementation(async (path) =>
      path === '/uploads/synthetic-upload' ? upload : [],
    );

    renderPage(<CatalogueUploadPage />, '/catalogue/upload?upload_id=synthetic-upload&step=5');

    expect(await screen.findByText('Choose a dataset category.')).toBeVisible();
    expect(screen.getByText(/1 remain unclassified/)).toBeVisible();
    expect(screen.getByRole('button', { name: /Submit for Data Owner review/ })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Return to access and sensitivity' })).toBeVisible();
  });

  it('lists the signed-in uploader’s saved upload and links to its saved step', async () => {
    vi.mocked(catalogueRequest).mockImplementation(async (path) =>
      path === '/uploads'
        ? [
            {
              id: 'synthetic-upload',
              filename: 'synthetic.xlsx',
              file_size: 10,
              chunk_size: 100,
              total_chunks: 1,
              received_chunks: [0],
              missing_chunks: [],
              status: 'profiled',
              current_step: 4,
              expires_at: '2026-12-31T00:00:00Z',
              worksheets: [],
              draft_data: {},
            },
            {
              id: 'submitted-upload',
              filename: 'submitted.xlsx',
              file_size: 10,
              chunk_size: 100,
              total_chunks: 1,
              received_chunks: [0],
              missing_chunks: [],
              status: 'submitted',
              current_step: 5,
              expires_at: '2026-12-31T00:00:00Z',
              worksheets: [],
              draft_data: {},
            },
          ]
        : [],
    );

    renderPage(<CatalogueUploadDraftsPage />, '/catalogue/drafts');

    expect(await screen.findByText('synthetic.xlsx')).toBeVisible();
    expect(screen.getByRole('link', { name: /Resume draft/ })).toHaveAttribute(
      'href',
      '/catalogue/upload?upload_id=synthetic-upload&step=4',
    );
    expect(screen.queryByText('submitted.xlsx')).not.toBeInTheDocument();
    expect(catalogueRequest).toHaveBeenCalledWith('/uploads');
  });

  it('saves access-step fields as a server-side draft without submitting', async () => {
    const upload = {
      id: 'synthetic-upload',
      filename: 'synthetic.xlsx',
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
          record_count: 1,
          worksheet_count: 1,
          column_count: 1,
          excel_error_count: 0,
          structural_status: 'passed',
        },
      },
    };
    vi.mocked(catalogueRequest).mockImplementation(async (path) => {
      if (path === '/uploads/synthetic-upload') return upload;
      if (path === '/uploads/synthetic-upload/draft') return { saved: true };
      return [];
    });
    const user = userEvent.setup();
    renderPage(<CatalogueUploadPage />, '/catalogue/upload?upload_id=synthetic-upload&step=4');

    await user.type(
      await screen.findByRole('textbox', { name: 'Dataset name *' }),
      'Synthetic APP test',
    );
    await user.click(screen.getByRole('button', { name: 'Save draft' }));

    expect(
      await screen.findByText('Draft saved. You can return to this upload and continue later.'),
    ).toBeVisible();
    expect(catalogueRequest).toHaveBeenCalledWith(
      '/uploads/synthetic-upload/draft',
      expect.objectContaining({
        method: 'PUT',
        body: expect.objectContaining({
          current_step: 4,
          draft_data: expect.objectContaining({
            overview: expect.objectContaining({ name: 'Synthetic APP test' }),
          }),
        }),
      }),
    );
  });

  it('autosaves changed upload details so a session timeout does not discard them', async () => {
    const upload = {
      id: 'synthetic-upload',
      filename: 'synthetic.xlsx',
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
          record_count: 1,
          worksheet_count: 1,
          column_count: 1,
          excel_error_count: 0,
          structural_status: 'passed',
        },
      },
    };
    vi.mocked(catalogueRequest).mockImplementation(async (path) => {
      if (path === '/uploads/synthetic-upload') return upload;
      if (path === '/uploads/synthetic-upload/draft') return { saved: true };
      return [];
    });
    const user = userEvent.setup();
    renderPage(<CatalogueUploadPage />, '/catalogue/upload?upload_id=synthetic-upload&step=4');

    await user.type(
      await screen.findByRole('textbox', { name: 'Dataset name *' }),
      'Saved without clicking',
    );

    await waitFor(
      () =>
        expect(catalogueRequest).toHaveBeenCalledWith(
          '/uploads/synthetic-upload/draft',
          expect.objectContaining({
            method: 'PUT',
            body: expect.objectContaining({
              current_step: 4,
              draft_data: expect.objectContaining({
                overview: expect.objectContaining({ name: 'Saved without clicking' }),
              }),
            }),
          }),
        ),
      { timeout: 3000 },
    );
    expect(await screen.findByText('Upload progress saved.')).toBeVisible();
  });

  it('keeps a selected canonical field when mapping a profiled upload column', async () => {
    const template = {
      id: 'synthetic-app-template',
      code: 'synthetic_app',
      name: 'Synthetic APP mapping',
      version: 2,
      fields: [
        {
          canonical_field: 'period_target',
          aliases: [],
          expected_type: 'number',
          required: true,
          position: 1,
        },
      ],
    };
    const upload = {
      id: 'synthetic-upload',
      filename: 'synthetic.xlsx',
      file_size: 10,
      chunk_size: 100,
      total_chunks: 1,
      received_chunks: [0],
      missing_chunks: [],
      status: 'profiled',
      current_step: 3,
      expires_at: '2026-12-31T00:00:00Z',
      worksheets: [],
      draft_data: {
        profile: {
          sheets: [
            {
              worksheet_name: 'Programme 1',
              worksheet_index: 0,
              header_row: 1,
              record_count: 1,
              blank_rows: 0,
              column_count: 1,
              excel_error_count: 0,
              columns: [
                {
                  position: 0,
                  original_name: 'Q1 Target',
                  canonical_field_name: null,
                  inferred_type: 'integer',
                  total_records: 1,
                  missing_values: 0,
                  missing_percent: 0,
                  distinct_count: 1,
                  duplicate_values: 0,
                  minimum_value: null,
                  maximum_value: null,
                  numeric_mean: null,
                  numeric_median: null,
                  sensitivity: 'internal',
                  treatment: 'none',
                  sensitivity_suggestions: [],
                  profiling_flags: [],
                  formula_count: 0,
                },
              ],
            },
          ],
          record_count: 1,
          worksheet_count: 1,
          column_count: 1,
          excel_error_count: 0,
          structural_status: 'passed',
        },
      },
    };
    vi.mocked(catalogueRequest).mockImplementation(async (path) => {
      if (path === '/uploads/synthetic-upload') return upload;
      if (path === '/mapping-templates') return [template];
      if (path.startsWith('/uploads/synthetic-upload/mapping-suggestions'))
        return { sheets: [{ worksheet_index: 0, mappings: [] }] };
      return [];
    });
    const user = userEvent.setup();
    renderPage(<CatalogueUploadPage />, '/catalogue/upload?upload_id=synthetic-upload&step=3');

    await user.selectOptions(await screen.findByLabelText('Mapping template'), template.id);
    const mapping = await screen.findByRole('combobox', { name: 'Map Q1 Target' });
    await user.selectOptions(mapping, 'period_target');

    expect(mapping).toHaveValue('period_target');
  });

  it('updates worksheet selection without reading the event after the handler returns', async () => {
    const upload = {
      id: 'synthetic-upload',
      filename: 'synthetic.xlsx',
      file_size: 10,
      chunk_size: 100,
      total_chunks: 1,
      received_chunks: [0],
      missing_chunks: [],
      status: 'scanned',
      current_step: 2,
      expires_at: '2026-12-31T00:00:00Z',
      worksheets: [
        {
          id: 'synthetic-worksheet',
          sheet_name: 'Synthetic data',
          sheet_index: 0,
          selected: false,
          hidden: false,
          row_count: 2,
          column_count: 2,
          header_row: 1,
          merged_cell_count: 0,
          formula_count: 0,
          processing_status: 'ready',
        },
      ],
      draft_data: {},
    };
    vi.mocked(catalogueRequest).mockImplementation(async (path) =>
      path === '/uploads/synthetic-upload' ? upload : [],
    );
    const user = userEvent.setup();
    renderPage(<CatalogueUploadPage />, '/catalogue/upload?upload_id=synthetic-upload&step=2');

    const worksheet = await screen.findByRole('checkbox');
    await user.click(worksheet);
    expect(worksheet).toBeChecked();
    await user.click(worksheet);
    expect(worksheet).not.toBeChecked();
  });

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
