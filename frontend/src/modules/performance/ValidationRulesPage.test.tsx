import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { identityRequest } from '../../api/client/identity';
import { catalogueRequest } from '../../api/client/catalogue';
import { performanceRequest } from '../../api/client/performance';
import { ValidationRulesPage } from './ValidationRulesPage';

vi.mock('../../app/providers/IdentityProvider', () => ({
  useIdentity: () => ({ session: { csrf_token: 'synthetic-csrf' } }),
}));
vi.mock('../../api/client/identity', () => ({ identityRequest: vi.fn() }));
vi.mock('../../api/client/catalogue', () => ({ catalogueRequest: vi.fn() }));
vi.mock('../../api/client/performance', () => ({ performanceRequest: vi.fn() }));

const baseline = {
  id: 'app-qpr-v1',
  code: 'APP-QPR',
  name: 'APP quarterly performance rules',
  description: 'Baseline synthetic rule set.',
  applicable_dataset_type: 'APP_QPR',
  version: 1,
  status: 'active',
  last_run_results: [],
  last_executed_at: null,
  rules: Array.from({ length: 8 }, (_, index) => ({
    rule_id: `R-${String(index + 1).padStart(2, '0')}`,
    name: `Rule ${index + 1}`,
    description: `Synthetic explanation for rule ${index + 1}.`,
    dimension: 'consistency',
    severity: 'WARNING',
    scope: 'ROW',
    applicable_fields: ['indicator_id'],
    evaluator_type: `R-${String(index + 1).padStart(2, '0')}`,
    parameters: {},
    tolerance: '0',
    enabled: true,
    publication_blocking: false,
  })),
};
let savedDraft: typeof baseline | undefined;

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ValidationRulesPage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  savedDraft = undefined;
  vi.mocked(identityRequest).mockResolvedValue({
    permissions: [
      'rulesets.read',
      'rulesets.create',
      'rulesets.update',
      'rulesets.test',
      'app.validation.read',
    ],
  });
  vi.mocked(catalogueRequest).mockResolvedValue([
    {
      id: 'version-1',
      version_number: 1,
      original_filename: 'synthetic.xlsx',
      file_format: 'xlsx',
      validation_status: 'passed',
      uploaded_at: '2026-12-01T00:00:00Z',
    },
  ]);
  vi.mocked(performanceRequest).mockImplementation(async (requestPath) => {
    if (requestPath === '/rule-sets') return savedDraft ? [savedDraft, baseline] : [baseline];
    if (requestPath === '/datasets')
      return [{ id: 'synthetic-dataset', name: 'Synthetic APP', sensitivity: 'internal' }];
    if (requestPath.endsWith('/versions')) {
      savedDraft = { ...baseline, id: 'app-qpr-v2', version: 2, status: 'draft' };
      return savedDraft;
    }
    if (requestPath.endsWith('/validate'))
      return {
        preview: true,
        rule_set_name: 'APP-QPR',
        rule_set_version: 2,
        summary: {
          indicator_count: 58,
          finding_count: 0,
          readiness: 'READY',
          rules_passed: 7,
          rules_total: 7,
          rules_disabled: 1,
          rules_not_applicable: 0,
        },
        rule_results: [],
        findings: [],
      };
    return [];
  });
});

describe('APP validation rules editor', () => {
  it('saves a new draft and tests it against an authorised workbook without persisting a run', async () => {
    renderPage();
    expect(await screen.findByRole('heading', { name: 'Validation rules' })).toBeInTheDocument();
    expect(screen.getByText('Eight supported APP checks')).toBeInTheDocument();

    const numericTolerances = await screen.findAllByLabelText('Numeric tolerance');
    fireEvent.change(numericTolerances[2], {
      target: { value: '0.25' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save as new draft version' }));
    await screen.findByText('Draft version 2 saved. Test it before activation.');

    fireEvent.change(screen.getByLabelText('APP dataset'), {
      target: { value: 'synthetic-dataset' },
    });
    await waitFor(() => expect(screen.getByLabelText('Workbook version')).toBeEnabled());
    fireEvent.change(screen.getByLabelText('Workbook version'), { target: { value: 'version-1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Test selected version' }));

    expect(await screen.findByText(/Preview · APP-QPR v2/)).toBeInTheDocument();
    expect(vi.mocked(performanceRequest)).toHaveBeenCalledWith(
      '/dataset-versions/version-1/validate',
      expect.objectContaining({ body: { dry_run: true, rule_set_id: 'app-qpr-v2' } }),
    );
  });
});
