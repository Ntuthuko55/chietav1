import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { identityRequest } from '../../api/client/identity';
import { StrategicManagementPage } from './StrategicManagement';

vi.mock('../../app/providers/IdentityProvider', () => ({
  useIdentity: () => ({ session: { csrf_token: 'synthetic-csrf' } }),
}));
vi.mock('../../api/client/identity', () => ({ identityRequest: vi.fn() }));

const options = {
  programmes: ['Programme 1 - Administration'],
  priorities: ['LOW', 'HIGH'],
  intervention_types: ['LOCAL_OPTION'],
  intervention_type_options: [{ value: 'LOCAL_OPTION', label: 'Locally configured option' }],
  decision_category_options: [{ value: 'LOCAL_DECISION', label: 'Local decision' }],
  effectiveness_outcome_options: [{ value: 'LOCAL_OUTCOME', label: 'Local outcome' }],
  users: [{ id: 'synthetic-user', display_name: 'Synthetic Manager' }],
  statuses: {
    interventions: ['DRAFT', 'SUBMITTED'],
    actions: ['NOT_STARTED', 'PENDING_REVIEW'],
    plans: ['DRAFT'],
    decisions: ['DRAFT'],
    escalations: ['OPEN'],
    effectiveness: ['LOCAL_OUTCOME'],
  },
};

function renderPage(view = 'performance') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const initialPath =
    view === 'improvement-plan-detail'
      ? '/management/improvement-plans/synthetic-plan'
      : '/management/performance';
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[initialPath]}>
        <Routes>
          <Route
            path={
              view === 'improvement-plan-detail'
                ? '/management/improvement-plans/:itemId'
                : '/management/*'
            }
            element={<StrategicManagementPage view={view} />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(identityRequest).mockImplementation(async (path) => {
    if (path === '/strategic-management/options') return options as never;
    if (path === '/strategic-management/improvement-plans/synthetic-plan') {
      return {
        plan: {
          id: 'synthetic-plan',
          reference: 'PIP-SYN-01',
          programme: 'Programme 1 - Administration',
          status: 'IN_PROGRESS',
          indicator_ids: ['SYN-IND-01'],
          root_cause_source: 'USER_PROVIDED',
          root_cause_assessment: 'Synthetic explanation.',
          performance_gap: '10',
          success_criteria: 'Target met.',
          history: [],
        },
        milestones: [
          {
            id: 'synthetic-milestone',
            title: 'Quarterly data check',
            status: 'NOT_STARTED',
            due_date: '2025-01-01',
          },
        ],
      } as never;
    }
    if (path.startsWith('/strategic-management/dashboard')) {
      return {
        kpis: { active_interventions: 3, overdue_actions: 1 },
        programmes: [],
        attention: [],
        predictive_risks: [],
      } as never;
    }
    return { items: [], total: 0, page: 1, page_size: 25 } as never;
  });
});

describe('strategic management screens', () => {
  it('renders management KPIs from persisted dashboard data', async () => {
    renderPage();
    expect(await screen.findByText('active interventions')).toBeInTheDocument();
    expect(screen.getByText('3')).toBeInTheDocument();
    expect(screen.getByText('1')).toBeInTheDocument();
  });

  it('uses configured intervention categories in the create form', async () => {
    renderPage('interventions');
    fireEvent.click(await screen.findByText('Create intervention'));
    expect(
      await screen.findByRole('option', { name: 'Locally configured option' }),
    ).toBeInTheDocument();
  });

  it('renders improvement plan milestones and overdue progress', async () => {
    renderPage('improvement-plan-detail');
    expect(await screen.findByText(/Quarterly data check/)).toBeInTheDocument();
    expect(screen.getByText(/0 of 1 complete · 1 overdue/)).toBeInTheDocument();
  });
});
