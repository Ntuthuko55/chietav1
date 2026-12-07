import { useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { FormEvent, ReactNode } from 'react';
import { identityRequest } from '../../api/client/identity';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { Button } from '../../components/buttons';
import { BarChart } from '../../components/charts/BarChart';
import './strategic-management.css';

type UserOption = { id: string; display_name: string };
type Options = {
  programmes: string[];
  priorities: string[];
  intervention_types: string[];
  intervention_type_options: Array<{ value: string; label: string }>;
  decision_category_options: Array<{ value: string; label: string }>;
  effectiveness_outcome_options: Array<{ value: string; label: string }>;
  users: UserOption[];
  statuses: {
    interventions: string[];
    actions: string[];
    plans: string[];
    decisions: string[];
    escalations: string[];
    effectiveness: string[];
  };
};
type PageResult = {
  items: Array<Record<string, unknown>>;
  total: number;
  page: number;
  page_size: number;
  summary?: Record<string, number>;
};
type Dashboard = {
  kpis: Record<string, number>;
  programmes: Array<Record<string, unknown>>;
  attention: Array<Record<string, unknown>>;
  predictive_risks: Array<Record<string, unknown>>;
};

const base = '/strategic-management';
const views: Record<string, { title: string; endpoint?: string; label: string }> = {
  performance: {
    title: 'Strategic performance management',
    endpoint: `${base}/dashboard`,
    label: 'Management dashboard',
  },
  interventions: {
    title: 'Management interventions',
    endpoint: `${base}/interventions`,
    label: 'Interventions',
  },
  'corrective-actions': {
    title: 'Corrective action management',
    endpoint: `${base}/actions`,
    label: 'Corrective actions',
  },
  'improvement-plans': {
    title: 'Performance improvement plans',
    endpoint: `${base}/improvement-plans`,
    label: 'Improvement plans',
  },
  accountability: {
    title: 'Responsibility and accountability',
    endpoint: `${base}/accountability`,
    label: 'Accountability',
  },
  decisions: {
    title: 'Management decisions register',
    endpoint: `${base}/decisions`,
    label: 'Decisions',
  },
  escalations: {
    title: 'Escalation and risk management',
    endpoint: `${base}/escalations`,
    label: 'Escalations',
  },
  'intervention-effectiveness': {
    title: 'Intervention effectiveness',
    endpoint: `${base}/effectiveness/interventions`,
    label: 'Effectiveness',
  },
};

const nav = [
  ['performance', 'Management overview'],
  ['interventions', 'Interventions'],
  ['corrective-actions', 'Corrective actions'],
  ['improvement-plans', 'Improvement plans'],
  ['accountability', 'Accountability'],
  ['decisions', 'Decisions'],
  ['escalations', 'Escalations'],
  ['intervention-effectiveness', 'Effectiveness'],
] as const;

function str(value: unknown, fallback = '—') {
  return value === null || value === undefined || value === '' ? fallback : String(value);
}
function SelectField({
  label,
  name,
  options,
  required = false,
  defaultValue,
}: {
  label: string;
  name: string;
  options: Array<{ value: string; label: string }>;
  required?: boolean;
  defaultValue?: string;
}) {
  return (
    <label>
      {label}
      <select name={name} required={required} defaultValue={defaultValue ?? ''}>
        <option value="">Select {label.toLowerCase()}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}
function TextField({
  label,
  name,
  required = false,
  type = 'text',
  defaultValue,
  help,
}: {
  label: string;
  name: string;
  required?: boolean;
  type?: string;
  defaultValue?: string;
  help?: string;
}) {
  return (
    <label>
      {label}
      <input name={name} type={type} required={required} defaultValue={defaultValue} />
      {help ? <small>{help}</small> : null}
    </label>
  );
}
function TextArea({
  label,
  name,
  required = false,
  rows = 3,
  defaultValue,
}: {
  label: string;
  name: string;
  required?: boolean;
  rows?: number;
  defaultValue?: string;
}) {
  return (
    <label>
      {label}
      <textarea name={name} required={required} rows={rows} defaultValue={defaultValue} />
    </label>
  );
}

function useStrategicOptions() {
  return useQuery({
    queryKey: ['strategic-management-options'],
    queryFn: () => identityRequest<Options>(`${base}/options`),
  });
}

type ApiPath = `/${string}`;
function useCreate(
  endpoint: ApiPath,
  successKey: string,
  transform?: (values: Record<string, FormDataEntryValue>) => Record<string, unknown>,
) {
  const cache = useQueryClient();
  const { session } = useIdentity();
  const mutation = useMutation({
    mutationFn: (form: HTMLFormElement) => {
      const values = Object.fromEntries(new FormData(form).entries());
      return identityRequest(endpoint, {
        method: 'POST',
        csrfToken: session?.csrf_token,
        body: transform ? transform(values) : values,
      });
    },
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ['strategic-management'] });
      await cache.invalidateQueries({ queryKey: [successKey] });
    },
  });
  return mutation;
}

function CreatePanel({
  title,
  children,
  onSubmit,
  mutation,
}: {
  title: string;
  children: ReactNode;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  mutation: { isPending: boolean; isError: boolean; isSuccess: boolean };
}) {
  return (
    <details className="management-create">
      <summary>{title}</summary>
      <form onSubmit={onSubmit}>
        <div className="management-form-grid">{children}</div>
        <Button
          variant="gold"
          type="submit"
          loading={mutation.isPending}
          disabled={mutation.isPending}
        >
          Save
        </Button>
        {mutation.isError ? (
          <p role="alert">
            Could not save this record. Check required fields and your permissions.
          </p>
        ) : null}
        {mutation.isSuccess ? <p role="status">Saved successfully.</p> : null}
      </form>
    </details>
  );
}

function RecordTable({ items, type }: { items: Array<Record<string, unknown>>; type: string }) {
  if (!items.length) return <p role="status">No {type.toLowerCase()} found for these filters.</p>;
  const canOpen = type === 'interventions' || type === 'improvement-plans';
  const fields: Record<string, string[]> = {
    interventions: [
      'reference',
      'title',
      'programme',
      'indicator_id',
      'intervention_type',
      'priority',
      'status',
      'target_completion_date',
    ],
    'corrective-actions': [
      'reference',
      'title',
      'intervention_id',
      'programme',
      'indicator_id',
      'assigned_user_name',
      'priority',
      'due_date',
      'status',
      'progress',
      'updated_at',
    ],
    'improvement-plans': [
      'reference',
      'title',
      'programme',
      'responsible_manager_name',
      'status',
      'start_date',
      'end_date',
    ],
    accountability: [
      'target_type',
      'target_reference',
      'target_title',
      'programme',
      'assigned_user_name',
      'due_date',
      'status',
    ],
    decisions: [
      'reference',
      'title',
      'programme',
      'intervention_id',
      'indicator_id',
      'decision_owner_name',
      'decision_date',
      'status',
    ],
    escalations: [
      'reference',
      'title',
      'programme',
      'risk_level',
      'responsible_manager_name',
      'resolution_date',
      'status',
    ],
    'intervention-effectiveness': [
      'reference',
      'title',
      'programme',
      'status',
      'observed_improvement',
    ],
  };
  const columns = fields[type] ?? Object.keys(items[0]).slice(0, 7);
  return (
    <div className="management-table-wrap">
      <table className="ds-table">
        <thead>
          <tr>
            {columns.map((field) => (
              <th key={field}>{field.replaceAll('_', ' ')}</th>
            ))}
            {canOpen ? <th>Open</th> : null}
          </tr>
        </thead>
        <tbody>
          {items.map((item, index) => (
            <tr key={str(item.id, String(index))}>
              {columns.map((field) => (
                <td key={field}>
                  {field === 'intervention_id' && item[field] ? (
                    <Link to={`/management/interventions/${item[field]}`}>{str(item[field])}</Link>
                  ) : field === 'indicator_id' && item[field] ? (
                    <Link to={`/performance/indicators/${encodeURIComponent(str(item[field]))}`}>
                      {str(item[field])}
                    </Link>
                  ) : (
                    str(item[field])
                  )}
                </td>
              ))}
              {canOpen ? (
                <td>
                  {item.id ? (
                    <Link
                      to={`${type === 'interventions' ? '/management/interventions' : '/management/improvement-plans'}/${item.id}`}
                    >
                      View
                    </Link>
                  ) : (
                    '—'
                  )}
                </td>
              ) : null}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DashboardView({ data }: { data?: Dashboard }) {
  const kpis = data?.kpis ?? {};
  return (
    <>
      <section className="management-kpis" aria-label="Management performance indicators">
        {Object.entries(kpis).map(([name, value]) => (
          <article className="management-card" key={name}>
            <span>{name.replaceAll('_', ' ')}</span>
            <strong>{value}</strong>
          </article>
        ))}
      </section>
      <section className="management-section">
        <h2>Programme overview</h2>
        <div className="management-table-wrap">
          <table className="ds-table">
            <thead>
              <tr>
                <th>Programme</th>
                <th>Active interventions</th>
                <th>Open actions</th>
                <th>Overdue actions</th>
                <th>High-priority issues</th>
                <th>Completed</th>
                <th>Effective</th>
              </tr>
            </thead>
            <tbody>
              {(data?.programmes ?? []).map((item) => (
                <tr key={str(item.programme)}>
                  <th>
                    <Link
                      to={`/management/interventions?programme=${encodeURIComponent(str(item.programme, ''))}`}
                    >
                      {str(item.programme)}
                    </Link>
                  </th>
                  {[
                    'active_interventions',
                    'open_actions',
                    'overdue_actions',
                    'high_priority_issues',
                    'completed_interventions',
                    'effective_interventions',
                  ].map((field) => (
                    <td key={field}>{str(item[field], '0')}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="management-columns">
        <article className="management-card">
          <h2>Management attention</h2>
          {data?.attention?.length ? (
            <ul>
              {data.attention.map((item, index) => (
                <li key={`${str(item.id)}-${index}`}>
                  <Link to={str(item.route, '/management/performance')}>
                    {str(item.reference)} · {str(item.title)} ·{' '}
                    {str(item.type).replaceAll('_', ' ')}
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p>No outstanding issues need attention.</p>
          )}
        </article>
        <article className="management-card">
          <h2>Phase 8 predictive risks</h2>
          {data?.predictive_risks?.length ? (
            <ul>
              {data.predictive_risks.map((item) => (
                <li key={str(item.id)}>
                  <Link to={str(item.route, '/predictive-analytics/risks')}>
                    {str(item.risk_level)} · {str(item.indicator_id)} · {str(item.title)}
                  </Link>{' '}
                  <Link
                    to={`/management/interventions?risk_id=${encodeURIComponent(str(item.id, ''))}&forecast_result_id=${encodeURIComponent(str(item.forecast_result_id, ''))}&indicator_id=${encodeURIComponent(str(item.indicator_id, ''))}&programme=${encodeURIComponent(str(item.programme, ''))}`}
                  >
                    Create intervention
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p>No predictive risk alerts are available.</p>
          )}
        </article>
      </section>
    </>
  );
}

function EffectivenessSummary({ data }: { data?: Record<string, unknown> }) {
  const labels: Record<string, string> = {
    total_interventions: 'Total interventions',
    completed_interventions: 'Completed interventions',
    verified_interventions: 'Verified interventions',
    with_measurable_improvement: 'With measurable improvement',
    without_measurable_improvement: 'Without measurable improvement',
    requiring_assessment: 'Requiring assessment',
    insufficient_evidence: 'Insufficient evidence',
  };
  const outcomes = (data?.by_outcome ?? {}) as Record<string, number>;
  const measurable = (data?.with_measurable_improvement as number | undefined) ?? 0;
  const toChartData = (key: string) =>
    Object.entries((data?.[key] ?? {}) as Record<string, Record<string, number>>).map(
      ([label, counts]) => ({
        label,
        value: (counts.EFFECTIVE ?? 0) + (counts.PARTIALLY_EFFECTIVE ?? 0),
      }),
    );
  return (
    <>
      <section className="management-kpis" aria-label="Intervention effectiveness summary">
        {Object.entries(labels).map(([key, label]) => (
          <article className="management-card" key={key}>
            <span>{label}</span>
            <strong>{String(data?.[key] ?? 0)}</strong>
          </article>
        ))}
      </section>
      <section className="management-section" aria-label="Effectiveness analysis">
        <div className="management-kpis">
          {Object.entries(outcomes).map(([outcome, count]) => (
            <article className="management-card" key={outcome}>
              <span>{outcome.replaceAll('_', ' ')}</span>
              <strong>{count}</strong>
            </article>
          ))}
        </div>
        <div className="management-columns">
          <BarChart
            title="Measurable improvement by programme"
            description="Counts interventions assessed effective or partially effective. This is observed outcome reporting, not a causal estimate."
            unit="Interventions"
            data={toChartData('by_programme')}
          />
          <BarChart
            title="Measurable improvement by intervention type"
            description="Counts interventions assessed effective or partially effective for each configured intervention category."
            unit="Interventions"
            data={toChartData('by_intervention_type')}
          />
        </div>
        <p>
          {measurable} intervention assessments report measurable improvement. This does not
          establish that the intervention caused the observed change.
        </p>
      </section>
    </>
  );
}

export function StrategicManagementPage({ view = 'performance' }: { view?: string }) {
  const definition = views[view] ?? views.performance;
  const params = useParams();
  const [searchParams] = useSearchParams();
  const options = useStrategicOptions();
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState('');
  const [priority, setPriority] = useState('');
  const [assignee, setAssignee] = useState('');
  const [dueBefore, setDueBefore] = useState('');
  const [outcome, setOutcome] = useState('');
  const [riskLevel, setRiskLevel] = useState('');
  const [programme, setProgramme] = useState(searchParams.get('programme') ?? '');
  const [search, setSearch] = useState('');
  const cache = useQueryClient();
  const { session } = useIdentity();
  const list = useQuery({
    queryKey: [
      'strategic-management',
      view,
      page,
      status,
      programme,
      search,
      priority,
      assignee,
      dueBefore,
      outcome,
      riskLevel,
      searchParams.get('record'),
    ],
    queryFn: () =>
      identityRequest<Dashboard | PageResult>(
        `${definition.endpoint ?? `${base}/dashboard`}?${new URLSearchParams({ page: String(page), page_size: '25', ...(status && view !== 'intervention-effectiveness' ? { status } : {}), ...(programme ? { programme } : {}), ...(search ? { search } : {}), ...(priority ? { priority } : {}), ...(assignee ? { assignee } : {}), ...(dueBefore ? { due_before: dueBefore } : {}), ...(outcome || (view === 'intervention-effectiveness' && status) ? { outcome: outcome || status } : {}), ...(riskLevel ? { risk_level: riskLevel } : {}) })}` as ApiPath,
      ),
    enabled:
      view !== 'intervention-detail' &&
      view !== 'improvement-plan-detail' &&
      (view === 'performance' ||
        view === 'intervention-effectiveness' ||
        Boolean(definition.endpoint)),
  });
  const detail = useQuery({
    queryKey: ['strategic-intervention-detail', params.itemId],
    queryFn: () =>
      identityRequest<Record<string, unknown>>(`${base}/interventions/${params.itemId}`),
    enabled: view === 'intervention-detail' && Boolean(params.itemId),
  });
  const planDetail = useQuery({
    queryKey: ['strategic-improvement-plan-detail', params.itemId],
    queryFn: () =>
      identityRequest<Record<string, unknown>>(`${base}/improvement-plans/${params.itemId}`),
    enabled: view === 'improvement-plan-detail' && Boolean(params.itemId),
  });
  const parentInterventions = useQuery({
    queryKey: ['strategic-intervention-options'],
    queryFn: () => identityRequest<PageResult>(`${base}/interventions?page=1&page_size=100`),
    enabled: view === 'corrective-actions',
  });
  const effectivenessOverview = useQuery({
    queryKey: ['strategic-effectiveness-overview'],
    queryFn: () => identityRequest<Record<string, unknown>>(`${base}/effectiveness/overview`),
    enabled: view === 'intervention-effectiveness',
  });
  const endpointByView: Record<string, ApiPath> = {
    interventions: `${base}/interventions`,
    'corrective-actions': `${base}/actions`,
    'improvement-plans': `${base}/improvement-plans`,
    decisions: `${base}/decisions`,
    escalations: `${base}/escalations`,
  };
  const nullableIds = (values: Record<string, FormDataEntryValue>, idFields: string[]) =>
    Object.fromEntries(
      Object.entries(values).map(([key, value]) => [
        key,
        idFields.includes(key) && value === '' ? null : value,
      ]),
    );
  const create = useCreate(
    endpointByView[view] ?? `${base}/interventions`,
    `strategic-management`,
    (values) => {
      const { evidence_reference, ...rest } = values;
      return {
        ...nullableIds(rest, ['indicator_id', 'forecast_result_id', 'risk_alert_id']),
        evidence: evidence_reference ? [{ reference: evidence_reference }] : [],
        proposed_activities: String(values.proposed_activities ?? '')
          .split('\n')
          .filter(Boolean),
        assigned_team: String(values.assigned_team ?? '')
          .split(',')
          .map((value) => value.trim())
          .filter(Boolean),
      };
    },
  );
  const createAction = useCreate(`${base}/actions`, 'strategic-management', (values) => ({
    ...nullableIds(values, ['intervention_id', 'indicator_id']),
    evidence_requirements: String(values.evidence_requirements ?? '')
      .split(',')
      .map((value) => value.trim())
      .filter(Boolean),
  }));
  const createPlan = useCreate(`${base}/improvement-plans`, 'strategic-management', (values) => ({
    ...values,
    indicator_ids: String(values.indicator_ids ?? '')
      .split(',')
      .map((value) => value.trim())
      .filter(Boolean),
    activities: String(values.activities ?? '')
      .split('\n')
      .filter(Boolean)
      .map((description) => ({ description })),
    supporting_team: String(values.supporting_team ?? '')
      .split(',')
      .map((value) => value.trim())
      .filter(Boolean),
    expected_outcomes: String(values.expected_outcomes ?? '')
      .split('\n')
      .filter(Boolean),
  }));
  const createDecision = useCreate(`${base}/decisions`, 'strategic-management', (values) => ({
    ...nullableIds(values, [
      'programme',
      'indicator_id',
      'intervention_id',
      'meeting_reference',
      'approving_authority_id',
      'review_date',
    ]),
    follow_up_actions: String(values.follow_up_actions ?? '')
      .split('\n')
      .filter(Boolean),
    evidence: [],
  }));
  const createEscalation = useCreate(`${base}/escalations`, 'strategic-management', (values) => ({
    ...nullableIds(values, ['programme', 'indicator_id', 'intervention_id', 'risk_alert_id']),
    evidence: [],
  }));
  const createAssessment = useCreate(
    `${base}/effectiveness/assessments`,
    'strategic-management',
    (values) => ({
      ...values,
      baseline_value: values.baseline_value || null,
      before_value: values.before_value || null,
      during_value: values.during_value || null,
      after_value: values.after_value || null,
      target_value: values.target_value || null,
      unit: values.unit || null,
      remaining_gap: values.remaining_gap || null,
      evidence_reviewed: values.evidence_reviewed
        ? [{ description: values.evidence_reviewed }]
        : [],
    }),
  );
  const createMilestone = useCreate(
    `${base}/interventions/${params.itemId ?? '00000000-0000-0000-0000-000000000000'}/milestones`,
    'strategic-intervention-detail',
  );
  const createPlanMilestone = useCreate(
    `${base}/improvement-plans/${params.itemId ?? '00000000-0000-0000-0000-000000000000'}/milestones`,
    'strategic-improvement-plan-detail',
  );
  const workflow = useMutation({
    mutationFn: ({
      method = 'POST',
      path,
      body,
    }: {
      method?: 'POST' | 'PATCH';
      path: ApiPath;
      body: Record<string, unknown>;
    }) => identityRequest(path, { method, csrfToken: session?.csrf_token, body }),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ['strategic-management'] });
      await cache.invalidateQueries({ queryKey: ['strategic-intervention-detail'] });
      await cache.invalidateQueries({ queryKey: ['strategic-improvement-plan-detail'] });
    },
  });
  const action = useMutation({
    mutationFn: ({ path, body }: { path: ApiPath; body: Record<string, unknown> }) =>
      identityRequest(path, { method: 'POST', csrfToken: session?.csrf_token, body }),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ['strategic-management'] });
      await cache.invalidateQueries({ queryKey: ['strategic-intervention-detail'] });
      await cache.invalidateQueries({ queryKey: ['strategic-improvement-plan-detail'] });
    },
  });
  const optionsData = options.data;
  const users = (optionsData?.users ?? []).map((user) => ({
    value: user.id,
    label: user.display_name,
  }));
  const programmeOptions = (optionsData?.programmes ?? []).map((name) => ({
    value: name,
    label: name,
  }));
  const priorities = (optionsData?.priorities ?? []).map((name) => ({ value: name, label: name }));
  const statusChoices =
    view === 'corrective-actions'
      ? optionsData?.statuses.actions
      : view === 'improvement-plans'
        ? optionsData?.statuses.plans
        : view === 'decisions'
          ? optionsData?.statuses.decisions
          : view === 'escalations'
            ? optionsData?.statuses.escalations
            : optionsData?.statuses.interventions;
  const rows = (list.data as PageResult | undefined)?.items ?? [];
  const isPlanDetail = view === 'improvement-plan-detail';
  const isDetail = view === 'intervention-detail' || isPlanDetail;
  const detailRecord = detail.data?.intervention as Record<string, unknown> | undefined;
  const planRecord = planDetail.data?.plan as Record<string, unknown> | undefined;
  const planMilestones =
    (planDetail.data?.milestones as Array<Record<string, unknown>> | undefined) ?? [];
  const completedPlanMilestones = planMilestones.filter(
    (item) => item.status === 'COMPLETED',
  ).length;
  const overduePlanMilestones = planMilestones.filter(
    (item) =>
      item.status !== 'COMPLETED' &&
      str(item.due_date, '9999-12-31') < new Date().toISOString().slice(0, 10),
  ).length;
  const tabs = useMemo(() => nav, []);

  function submit(
    mutation: { mutate: (form: HTMLFormElement) => void },
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();
    mutation.mutate(event.currentTarget);
  }
  function submitAction(
    path: ApiPath,
    form: HTMLFormElement,
    transform?: (values: Record<string, FormDataEntryValue>) => Record<string, unknown>,
  ) {
    const values = Object.fromEntries(new FormData(form).entries());
    action.mutate({ path, body: transform ? transform(values) : values });
  }

  return (
    <main className="strategic-management-page">
      <p className="ds-eyebrow">PHASE 9 · STRATEGIC PERFORMANCE MANAGEMENT</p>
      <h1>
        {isPlanDetail
          ? str(planRecord?.title, 'Improvement plan detail')
          : isDetail
            ? str(detailRecord?.title, 'Intervention detail')
            : definition.title}
      </h1>
      <p>
        Track management responses to performance issues. Interventions and decisions do not alter
        official APP actuals or approved targets.
      </p>
      <nav className="management-tabs" aria-label="Strategic management screens">
        {tabs.map(([key, label]) => (
          <Link
            aria-current={view === key ? 'page' : undefined}
            key={key}
            to={`/management/${key}`}
          >
            {label}
          </Link>
        ))}
      </nav>
      {options.isError || list.isError || detail.isError || planDetail.isError ? (
        <p role="alert">
          Management records could not be loaded. Check your access and API connection.
        </p>
      ) : null}
      {create.isError ||
      createAction.isError ||
      createPlan.isError ||
      createDecision.isError ||
      createEscalation.isError ||
      createAssessment.isError ||
      action.isError ||
      workflow.isError ? (
        <p role="alert">
          The requested change could not be saved. Check your permission and required fields.
        </p>
      ) : null}
      {list.isLoading || options.isLoading || planDetail.isLoading ? (
        <p role="status">Loading management records…</p>
      ) : null}
      {view === 'performance' ? <DashboardView data={list.data as Dashboard | undefined} /> : null}
      {view === 'intervention-effectiveness' ? (
        <EffectivenessSummary data={effectivenessOverview.data} />
      ) : null}
      {view !== 'performance' && !isDetail ? (
        <section className="management-filters" aria-label="Management filters">
          <label>
            Search
            <input
              value={search}
              onChange={(event) => {
                setPage(1);
                setSearch(event.target.value);
              }}
            />
          </label>
          <label>
            Programme
            <select
              value={programme}
              onChange={(event) => {
                setPage(1);
                setProgramme(event.target.value);
              }}
            >
              <option value="">All programmes</option>
              {(optionsData?.programmes ?? []).map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>
          </label>
          <label>
            Status
            <select
              value={status}
              onChange={(event) => {
                setPage(1);
                setStatus(event.target.value);
              }}
            >
              <option value="">All statuses</option>
              {(statusChoices ?? []).map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>
          </label>
          {view === 'corrective-actions' ? (
            <>
              <label>
                Priority
                <select
                  value={priority}
                  onChange={(event) => {
                    setPage(1);
                    setPriority(event.target.value);
                  }}
                >
                  <option value="">All priorities</option>
                  {priorities.map((value) => (
                    <option key={value.value} value={value.value}>
                      {value.label}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Assigned user
                <select
                  value={assignee}
                  onChange={(event) => {
                    setPage(1);
                    setAssignee(event.target.value);
                  }}
                >
                  <option value="">All users</option>
                  {users.map((user) => (
                    <option key={user.value} value={user.value}>
                      {user.label}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Due by
                <input
                  type="date"
                  value={dueBefore}
                  onChange={(event) => {
                    setPage(1);
                    setDueBefore(event.target.value);
                  }}
                />
              </label>
            </>
          ) : null}
          {view === 'escalations' ? (
            <label>
              Risk level
              <select
                value={riskLevel}
                onChange={(event) => {
                  setPage(1);
                  setRiskLevel(event.target.value);
                }}
              >
                <option value="">All risk levels</option>
                {['LOW', 'MODERATE', 'HIGH', 'CRITICAL', 'INSUFFICIENT_INFORMATION'].map(
                  (value) => (
                    <option key={value}>{value}</option>
                  ),
                )}
              </select>
            </label>
          ) : null}
          {view === 'intervention-effectiveness' ? (
            <label>
              Effectiveness outcome
              <select
                value={outcome}
                onChange={(event) => {
                  setPage(1);
                  setOutcome(event.target.value);
                }}
              >
                <option value="">All outcomes</option>
                {(optionsData?.effectiveness_outcome_options ?? []).map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
        </section>
      ) : null}

      {view === 'interventions' ? (
        <>
          <CreatePanel
            title="Create intervention"
            mutation={create}
            onSubmit={(event) => submit(create, event)}
          >
            <TextField label="Title" name="title" required />
            <TextField label="Description" name="description" required />
            <SelectField
              label="Intervention type"
              name="intervention_type"
              required
              options={optionsData?.intervention_type_options ?? []}
            />
            <SelectField
              label="Programme"
              name="programme"
              required
              options={programmeOptions}
              defaultValue={searchParams.get('programme') ?? ''}
            />
            <TextField
              label="Indicator code"
              name="indicator_id"
              defaultValue={searchParams.get('indicator_id') ?? ''}
            />
            <TextArea label="Performance issue" name="performance_issue" required />
            <TextArea label="Rationale" name="rationale" required />
            <TextArea label="Supporting evidence reference" name="evidence_reference" />
            <TextArea label="Objective" name="objective" required />
            <TextArea label="Proposed activities (one per line)" name="proposed_activities" />
            <SelectField
              label="Responsible manager"
              name="responsible_manager_id"
              required
              options={users}
            />
            <TextField label="Assigned team (comma separated)" name="assigned_team" />
            <TextField label="Start date" name="start_date" type="date" required />
            <TextField
              label="Target completion date"
              name="target_completion_date"
              type="date"
              required
            />
            <SelectField label="Priority" name="priority" required options={priorities} />
            <TextArea label="Expected outcome" name="expected_outcome" required />
            <TextArea label="Success measurement" name="success_measurement" required />
            <TextField
              label="Forecast result ID"
              name="forecast_result_id"
              defaultValue={searchParams.get('forecast_result_id') ?? ''}
            />
            <TextField
              label="Risk alert ID"
              name="risk_alert_id"
              defaultValue={searchParams.get('risk_id') ?? ''}
            />
            <TextField label="Related decision reference" name="related_decision_reference" />
          </CreatePanel>
          <RecordTable items={rows} type={view} />
          {rows.map((item) => (
            <div className="management-workflow-row" key={str(item.id)}>
              <strong>
                {str(item.reference)} · {str(item.status)}
              </strong>
              {item.status === 'DRAFT' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      path: `${base}/interventions/${item.id}/submit`,
                      body: { reason: 'Submitted for management review.' },
                    })
                  }
                >
                  Submit
                </Button>
              ) : null}
              {item.status === 'SUBMITTED' || item.status === 'UNDER_REVIEW' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      path: `${base}/interventions/${item.id}/approve`,
                      body: { reason: 'Approved by authorised management.' },
                    })
                  }
                >
                  Approve
                </Button>
              ) : null}
            </div>
          ))}
        </>
      ) : null}

      {view === 'corrective-actions' ? (
        <>
          <CreatePanel
            title="Create corrective action"
            mutation={createAction}
            onSubmit={(event) => submit(createAction, event)}
          >
            <TextField label="Title" name="title" required />
            <TextArea label="Description" name="description" required />
            <SelectField
              label="Intervention"
              name="intervention_id"
              options={(parentInterventions.data?.items ?? []).map((item) => ({
                value: str(item.id),
                label: `${str(item.reference)} · ${str(item.title)}`,
              }))}
            />
            <TextField label="Indicator code" name="indicator_id" />
            <SelectField label="Programme" name="programme" required options={programmeOptions} />
            <SelectField label="Assigned user" name="assigned_user_id" required options={users} />
            <SelectField
              label="Responsible manager"
              name="responsible_manager_id"
              required
              options={users}
            />
            <SelectField label="Priority" name="priority" required options={priorities} />
            <TextField label="Start date" name="start_date" type="date" required />
            <TextField label="Due date" name="due_date" type="date" required />
            <TextArea label="Expected deliverable" name="expected_deliverable" required />
            <TextArea label="Completion criteria" name="completion_criteria" required />
            <TextField
              label="Evidence requirements (comma separated)"
              name="evidence_requirements"
            />
          </CreatePanel>
          <RecordTable items={rows} type={view} />
          {rows.map((item) => (
            <div className="management-workflow-row" key={str(item.id)}>
              <strong>
                {str(item.reference)} · {str(item.status)}
              </strong>
              {['NOT_STARTED', 'IN_PROGRESS', 'BLOCKED'].includes(str(item.status)) ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      path: `${base}/actions/${item.id}/submit-for-review`,
                      body: { reason: 'Submitted with completion evidence for review.' },
                    })
                  }
                >
                  Submit for review
                </Button>
              ) : null}
              {item.status === 'PENDING_REVIEW' ? (
                <form
                  onSubmit={(event) => {
                    event.preventDefault();
                    const form = event.currentTarget;
                    const ref = new FormData(form).get('evidence_reference');
                    workflow.mutate({
                      path: `${base}/actions/${item.id}/verify`,
                      body: {
                        decision: 'VERIFIED',
                        comment: 'Completion evidence reviewed.',
                        evidence: ref ? [{ reference: String(ref) }] : [],
                      },
                    });
                  }}
                >
                  <label>
                    Evidence reference
                    <input name="evidence_reference" required />
                  </label>
                  <Button variant="secondary" type="submit">
                    Verify action
                  </Button>
                </form>
              ) : null}
            </div>
          ))}
        </>
      ) : null}

      {view === 'improvement-plans' ? (
        <>
          <CreatePanel
            title="Create improvement plan"
            mutation={createPlan}
            onSubmit={(event) => submit(createPlan, event)}
          >
            <TextField label="Title" name="title" required />
            <SelectField label="Programme" name="programme" required options={programmeOptions} />
            <TextField label="Indicator codes (comma separated)" name="indicator_ids" required />
            <TextField label="Baseline performance" name="baseline_performance" />
            <TextField label="Current performance" name="current_performance" />
            <TextField label="Approved target" name="approved_target" />
            <TextField label="Performance gap" name="performance_gap" />
            <TextArea
              label="Root cause assessment (user provided)"
              name="root_cause_assessment"
              required
            />
            <SelectField
              label="Root cause source"
              name="root_cause_source"
              defaultValue="USER_PROVIDED"
              options={[
                { value: 'USER_PROVIDED', label: 'User provided' },
                { value: 'REVIEWED', label: 'Formally reviewed' },
              ]}
            />
            <TextArea label="Improvement objective" name="improvement_objective" required />
            <TextArea label="Activities (one per line)" name="activities" />
            <SelectField
              label="Responsible manager"
              name="responsible_manager_id"
              required
              options={users}
            />
            <TextField label="Supporting team (comma separated)" name="supporting_team" />
            <TextField label="Start date" name="start_date" type="date" required />
            <TextField label="End date" name="end_date" type="date" required />
            <TextArea label="Expected outcomes (one per line)" name="expected_outcomes" />
            <TextArea label="Success criteria" name="success_criteria" required />
            <TextField label="Monitoring schedule" name="monitoring_schedule" />
            <TextArea label="Evaluation criteria" name="evaluation_criteria" />
          </CreatePanel>
          <RecordTable items={rows} type={view} />
          {rows.map((item) => (
            <div className="management-workflow-row" key={str(item.id)}>
              <strong>
                {str(item.reference)} · {str(item.status)}
              </strong>
              {item.status === 'DRAFT' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      method: 'PATCH',
                      path: `${base}/improvement-plans/${item.id}`,
                      body: { status: 'SUBMITTED' },
                    })
                  }
                >
                  Submit plan
                </Button>
              ) : null}
              {item.status === 'SUBMITTED' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      method: 'PATCH',
                      path: `${base}/improvement-plans/${item.id}`,
                      body: { status: 'UNDER_REVIEW' },
                    })
                  }
                >
                  Start review
                </Button>
              ) : null}
            </div>
          ))}
        </>
      ) : null}

      {view === 'accountability' ? (
        <>
          <CreatePanel
            title="Assign responsibility"
            mutation={action}
            onSubmit={(event) => {
              event.preventDefault();
              submitAction(`${base}/assignments`, event.currentTarget, (values) => ({
                ...nullableIds(values, ['responsible_manager_id', 'due_date']),
                supporting_team: String(values.supporting_team ?? '')
                  .split(',')
                  .map((value) => value.trim())
                  .filter(Boolean),
              }));
            }}
          >
            <SelectField
              label="Responsibility type"
              name="target_type"
              required
              options={[
                { value: 'INTERVENTION', label: 'Intervention' },
                { value: 'ACTION', label: 'Corrective action' },
                { value: 'IMPROVEMENT_PLAN', label: 'Improvement plan' },
                { value: 'ESCALATION', label: 'Escalation' },
              ]}
            />
            <TextField label="Target record ID" name="target_id" required />
            <SelectField label="Assigned user" name="assigned_user_id" required options={users} />
            <SelectField
              label="Responsible manager"
              name="responsible_manager_id"
              options={users}
            />
            <TextField label="Due date" name="due_date" type="date" />
            <TextField label="Supporting team (comma separated)" name="supporting_team" />
            <TextArea label="Assignment reason" name="reason" required />
          </CreatePanel>
          <RecordTable items={rows} type={view} />
        </>
      ) : null}

      {view === 'decisions' ? (
        <>
          <CreatePanel
            title="Record management decision"
            mutation={createDecision}
            onSubmit={(event) => submit(createDecision, event)}
          >
            <TextField label="Title" name="title" required />
            <TextArea label="Description" name="description" required />
            <SelectField
              label="Decision category"
              name="category"
              required
              options={optionsData?.decision_category_options ?? []}
            />
            <SelectField label="Programme" name="programme" options={programmeOptions} />
            <TextField label="Indicator code" name="indicator_id" />
            <TextField label="Intervention ID" name="intervention_id" />
            <TextField label="Meeting or review reference" name="meeting_reference" />
            <TextField label="Decision date" name="decision_date" type="date" required />
            <SelectField label="Decision owner" name="decision_owner_id" required options={users} />
            <SelectField
              label="Approving authority"
              name="approving_authority_id"
              options={users}
            />
            <TextArea label="Follow-up actions (one per line)" name="follow_up_actions" />
            <TextField label="Review date" name="review_date" type="date" />
          </CreatePanel>
          <RecordTable items={rows} type={view} />
          {rows.map((item) => (
            <div className="management-workflow-row" key={str(item.id)}>
              <strong>
                {str(item.reference)} · {str(item.status)}
              </strong>
              {item.status === 'DRAFT' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      path: `${base}/decisions/${item.id}/submit`,
                      body: { reason: 'Submitted for approval.' },
                    })
                  }
                >
                  Submit decision
                </Button>
              ) : null}
              {item.status === 'SUBMITTED' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      path: `${base}/decisions/${item.id}/transition`,
                      body: { target_status: 'UNDER_REVIEW', reason: 'Review started.' },
                    })
                  }
                >
                  Start review
                </Button>
              ) : null}
              {item.status === 'SUBMITTED' || item.status === 'UNDER_REVIEW' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      path: `${base}/decisions/${item.id}/approve`,
                      body: { reason: 'Approved by management.' },
                    })
                  }
                >
                  Approve
                </Button>
              ) : null}
              {item.status === 'APPROVED' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      path: `${base}/decisions/${item.id}/transition`,
                      body: { target_status: 'IMPLEMENTED', reason: 'Implementation started.' },
                    })
                  }
                >
                  Mark implemented
                </Button>
              ) : null}
              {item.status === 'IMPLEMENTED' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      path: `${base}/decisions/${item.id}/transition`,
                      body: { target_status: 'CLOSED', reason: 'Follow-up completed.' },
                    })
                  }
                >
                  Close decision
                </Button>
              ) : null}
            </div>
          ))}
        </>
      ) : null}

      {view === 'escalations' ? (
        <>
          <CreatePanel
            title="Create escalation"
            mutation={createEscalation}
            onSubmit={(event) => submit(createEscalation, event)}
          >
            <TextField label="Title" name="title" required />
            <TextArea label="Description" name="description" required />
            <SelectField
              label="Source"
              name="source"
              required
              options={[
                'PREDICTIVE_RISK',
                'PERFORMANCE_VARIANCE',
                'OVERDUE_ACTION',
                'FAILED_MILESTONE',
                'SUSTAINED_UNDERPERFORMANCE',
                'MANAGEMENT_DECISION',
                'MANUAL',
              ].map((value) => ({ value, label: value.replaceAll('_', ' ') }))}
            />
            <SelectField label="Programme" name="programme" options={programmeOptions} />
            <TextField label="Indicator code" name="indicator_id" />
            <TextField label="Intervention ID" name="intervention_id" />
            <TextField label="Phase 8 risk alert ID" name="risk_alert_id" />
            <SelectField
              label="Risk level"
              name="risk_level"
              required
              options={['LOW', 'MODERATE', 'HIGH', 'CRITICAL', 'INSUFFICIENT_INFORMATION'].map(
                (value) => ({ value, label: value.replaceAll('_', ' ') }),
              )}
            />
            <TextArea label="Escalation reason" name="reason" required />
            <TextField label="Management level" name="management_level" required />
            <SelectField
              label="Responsible manager"
              name="responsible_manager_id"
              required
              options={users}
            />
            <TextField label="Escalation date" name="escalation_date" type="date" required />
            <TextField
              label="Required resolution date"
              name="resolution_date"
              type="date"
              required
            />
          </CreatePanel>
          <RecordTable items={rows} type={view} />
          {rows.map((item) => (
            <div className="management-workflow-row" key={str(item.id)}>
              <strong>
                {str(item.reference)} · {str(item.status)}
              </strong>
              {!['RESOLVED', 'CLOSED'].includes(str(item.status)) ? (
                <select aria-label={`Next state for ${str(item.reference)}`} defaultValue="">
                  <option value="">Select next state</option>
                  {(optionsData?.statuses.escalations ?? [])
                    .filter((value) => value !== item.status)
                    .map((value) => (
                      <option key={value}>{value}</option>
                    ))}
                </select>
              ) : null}
              <Button
                variant="secondary"
                onClick={(event) => {
                  const select = event.currentTarget.parentElement?.querySelector(
                    'select',
                  ) as HTMLSelectElement | null;
                  if (select?.value)
                    workflow.mutate({
                      path: `${base}/escalations/${item.id}/resolve`,
                      body: {
                        status: select.value,
                        reason: 'Status updated by management.',
                        comment: 'Progress recorded in the management workspace.',
                      },
                    });
                }}
              >
                Update escalation
              </Button>
            </div>
          ))}
        </>
      ) : null}

      {view === 'intervention-effectiveness' ? (
        <>
          <CreatePanel
            title="Record effectiveness assessment"
            mutation={createAssessment}
            onSubmit={(event) => submit(createAssessment, event)}
          >
            <TextField label="Completed intervention ID" name="intervention_id" required />
            <TextField label="Baseline value" name="baseline_value" />
            <TextField label="Before value" name="before_value" />
            <TextField label="During value" name="during_value" />
            <TextField label="After value" name="after_value" />
            <TextField label="Approved target" name="target_value" />
            <TextField label="Measurement unit" name="unit" />
            <TextField label="Measurement method" name="measurement_method" required />
            <TextField label="Comparable reporting periods" name="period_comparison" required />
            <TextArea label="Assessment findings" name="findings" required />
            <TextArea label="Evidence reviewed (describe or reference)" name="evidence_reviewed" />
            <TextField label="Remaining gap" name="remaining_gap" />
            <SelectField
              label="Outcome"
              name="outcome"
              required
              options={optionsData?.effectiveness_outcome_options ?? []}
            />
          </CreatePanel>
          <RecordTable items={rows} type={view} />
        </>
      ) : null}

      {isPlanDetail ? (
        <section className="management-card">
          <p>
            {str(planRecord?.reference)} · {str(planRecord?.programme)} · {str(planRecord?.status)}
          </p>
          <p>Indicators: {str((planRecord?.indicator_ids as string[] | undefined)?.join(', '))}</p>
          <p>Root cause source: {str(planRecord?.root_cause_source)}</p>
          <p>Assessment: {str(planRecord?.root_cause_assessment)}</p>
          <p>Performance gap: {str(planRecord?.performance_gap)}</p>
          <p>Success criteria: {str(planRecord?.success_criteria)}</p>
          <p>
            Milestones: {completedPlanMilestones} of {planMilestones.length} complete ·{' '}
            {overduePlanMilestones} overdue
          </p>
          <h2>Plan review history</h2>
          {((planRecord?.history as Array<Record<string, unknown>> | undefined) ?? []).map(
            (entry, index) => (
              <article className="management-history" key={`${str(entry.at)}-${index}`}>
                <strong>
                  {str(entry.from, 'Created')} → {str(entry.to)}
                </strong>
                <p>{str(entry.reason)}</p>
                <small>
                  {str(entry.at)} · {str(entry.by)}
                </small>
              </article>
            ),
          )}
          <div className="management-workflow-row">
            {planRecord?.status === 'DRAFT' ? (
              <Button
                variant="secondary"
                onClick={() =>
                  workflow.mutate({
                    method: 'PATCH',
                    path: `${base}/improvement-plans/${params.itemId}`,
                    body: { status: 'SUBMITTED', review_comment: 'Submitted for review.' },
                  })
                }
              >
                Submit plan
              </Button>
            ) : null}
            {planRecord?.status === 'SUBMITTED' ? (
              <Button
                variant="secondary"
                onClick={() =>
                  workflow.mutate({
                    method: 'PATCH',
                    path: `${base}/improvement-plans/${params.itemId}`,
                    body: { status: 'UNDER_REVIEW', review_comment: 'Review started.' },
                  })
                }
              >
                Start review
              </Button>
            ) : null}
            {planRecord?.status === 'SUBMITTED' || planRecord?.status === 'UNDER_REVIEW' ? (
              <>
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      method: 'PATCH',
                      path: `${base}/improvement-plans/${params.itemId}`,
                      body: { status: 'APPROVED', review_comment: 'Plan approved.' },
                    })
                  }
                >
                  Approve plan
                </Button>
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      method: 'PATCH',
                      path: `${base}/improvement-plans/${params.itemId}`,
                      body: { status: 'REJECTED', review_comment: 'Plan needs amendment.' },
                    })
                  }
                >
                  Request amendments
                </Button>
              </>
            ) : null}
            {planRecord?.status === 'APPROVED' ? (
              <Button
                variant="secondary"
                onClick={() =>
                  workflow.mutate({
                    method: 'PATCH',
                    path: `${base}/improvement-plans/${params.itemId}`,
                    body: { status: 'IN_PROGRESS' },
                  })
                }
              >
                Start implementation
              </Button>
            ) : null}
            {planRecord?.status === 'IN_PROGRESS' ? (
              <Button
                variant="secondary"
                onClick={() =>
                  workflow.mutate({
                    method: 'PATCH',
                    path: `${base}/improvement-plans/${params.itemId}`,
                    body: { status: 'COMPLETED' },
                  })
                }
              >
                Complete plan
              </Button>
            ) : null}
          </div>
          <CreatePanel
            title="Add improvement plan milestone"
            mutation={createPlanMilestone}
            onSubmit={(event) => submit(createPlanMilestone, event)}
          >
            <TextField label="Milestone title" name="title" required />
            <TextArea label="Description" name="description" />
            <TextField label="Due date" name="due_date" type="date" required />
          </CreatePanel>
          <h2>Milestones</h2>
          {planMilestones.length === 0 ? <p>No milestones have been added to this plan.</p> : null}
          {planMilestones.map((milestone) => (
            <article className="management-history" key={str(milestone.id)}>
              <strong>
                {str(milestone.title)} · {str(milestone.status)}
              </strong>
              <p>Due {str(milestone.due_date)}</p>
              {milestone.status === 'NOT_STARTED' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      method: 'PATCH',
                      path: `${base}/improvement-plan-milestones/${milestone.id}`,
                      body: { status: 'IN_PROGRESS', reason: 'Work started.' },
                    })
                  }
                >
                  Start milestone
                </Button>
              ) : null}
              {milestone.status === 'IN_PROGRESS' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      method: 'PATCH',
                      path: `${base}/improvement-plan-milestones/${milestone.id}`,
                      body: { status: 'COMPLETED', reason: 'Milestone completed.' },
                    })
                  }
                >
                  Complete milestone
                </Button>
              ) : null}
            </article>
          ))}
        </section>
      ) : null}

      {view === 'intervention-detail' ? (
        <section className="management-card">
          <p>
            Reference: {str(detailRecord?.reference)} · {str(detailRecord?.programme)} ·{' '}
            {str(detailRecord?.status)}
          </p>
          <p>{str(detailRecord?.description)}</p>
          <p>Issue: {str(detailRecord?.performance_issue)}</p>
          <p>Performance evidence: {JSON.stringify(detailRecord?.performance_snapshot ?? {})}</p>
          <h2>Lifecycle history</h2>
          {((detailRecord?.status_history as Array<Record<string, unknown>>) ?? []).map(
            (entry, index) => (
              <article className="management-history" key={`${str(entry.at)}-${index}`}>
                <strong>
                  {str(entry.from, 'Created')} → {str(entry.to)}
                </strong>
                <p>{str(entry.reason)}</p>
                <small>
                  {str(entry.at)} · {str(entry.user_id)}
                </small>
              </article>
            ),
          )}
          <div className="management-workflow-row">
            {detailRecord?.status === 'DRAFT' ? (
              <Button
                variant="secondary"
                onClick={() =>
                  workflow.mutate({
                    path: `${base}/interventions/${params.itemId}/submit`,
                    body: { reason: 'Submitted for management review.' },
                  })
                }
              >
                Submit for review
              </Button>
            ) : null}
            {detailRecord?.status === 'SUBMITTED' || detailRecord?.status === 'UNDER_REVIEW' ? (
              <Button
                variant="secondary"
                onClick={() =>
                  workflow.mutate({
                    path: `${base}/interventions/${params.itemId}/approve`,
                    body: { reason: 'Approved by authorised management.' },
                  })
                }
              >
                Approve
              </Button>
            ) : null}
            {detailRecord?.status === 'APPROVED' ? (
              <Button
                variant="secondary"
                onClick={() =>
                  workflow.mutate({
                    path: `${base}/interventions/${params.itemId}/transition`,
                    body: { target_status: 'IN_PROGRESS', reason: 'Implementation started.' },
                  })
                }
              >
                Start implementation
              </Button>
            ) : null}
            {detailRecord?.status === 'IN_PROGRESS' ? (
              <>
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      path: `${base}/interventions/${params.itemId}/transition`,
                      body: { target_status: 'ON_HOLD', reason: 'Work paused for review.' },
                    })
                  }
                >
                  Place on hold
                </Button>
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      path: `${base}/interventions/${params.itemId}/transition`,
                      body: {
                        target_status: 'COMPLETED',
                        reason: 'Completion evidence submitted.',
                      },
                    })
                  }
                >
                  Mark completed
                </Button>
              </>
            ) : null}
            {detailRecord?.status === 'ON_HOLD' ? (
              <Button
                variant="secondary"
                onClick={() =>
                  workflow.mutate({
                    path: `${base}/interventions/${params.itemId}/transition`,
                    body: { target_status: 'IN_PROGRESS', reason: 'Work resumed.' },
                  })
                }
              >
                Resume
              </Button>
            ) : null}
            {detailRecord?.status === 'COMPLETED' ? (
              <Button
                variant="secondary"
                onClick={() =>
                  workflow.mutate({
                    path: `${base}/interventions/${params.itemId}/transition`,
                    body: { target_status: 'VERIFIED', reason: 'Completion verified.' },
                  })
                }
              >
                Verify completion
              </Button>
            ) : null}
            {detailRecord?.status === 'VERIFIED' ? (
              <Button
                variant="secondary"
                onClick={() =>
                  workflow.mutate({
                    path: `${base}/interventions/${params.itemId}/transition`,
                    body: { target_status: 'CLOSED', reason: 'Intervention closed.' },
                  })
                }
              >
                Close intervention
              </Button>
            ) : null}
          </div>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              submitAction(
                `${base}/interventions/${params.itemId}/update-progress`,
                event.currentTarget,
                (values) => ({ ...values, progress: Number(values.progress), evidence: [] }),
              );
            }}
          >
            <h2>Add progress update</h2>
            <div className="management-form-grid">
              <TextField label="Progress percentage" name="progress" type="number" required />
              <TextArea label="Progress note" name="comment" required />
              <TextArea label="Challenge" name="challenge" />
              <TextArea label="Support request" name="support_request" />
            </div>
            <Button variant="gold" type="submit">
              Add update
            </Button>
          </form>
          <CreatePanel
            title="Add milestone"
            mutation={createMilestone}
            onSubmit={(event) => submit(createMilestone, event)}
          >
            <TextField label="Milestone title" name="title" required />
            <TextArea label="Description" name="description" />
            <TextField label="Due date" name="due_date" type="date" required />
          </CreatePanel>
          <h2>Milestones</h2>
          {((detail.data?.milestones as Array<Record<string, unknown>>) ?? []).map((milestone) => (
            <article className="management-history" key={str(milestone.id)}>
              <strong>
                {str(milestone.title)} · {str(milestone.status)}
              </strong>
              <p>Due {str(milestone.due_date)}</p>
              {milestone.status === 'NOT_STARTED' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      method: 'PATCH',
                      path: `${base}/milestones/${milestone.id}`,
                      body: { status: 'IN_PROGRESS', reason: 'Work started.' },
                    })
                  }
                >
                  Start milestone
                </Button>
              ) : null}
              {milestone.status === 'IN_PROGRESS' ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    workflow.mutate({
                      method: 'PATCH',
                      path: `${base}/milestones/${milestone.id}`,
                      body: { status: 'COMPLETED', reason: 'Milestone deliverable completed.' },
                    })
                  }
                >
                  Complete milestone
                </Button>
              ) : null}
            </article>
          ))}
          <h2>Progress history</h2>
          {((detail.data?.progress_updates as Array<Record<string, unknown>>) ?? []).map(
            (update) => (
              <article className="management-history" key={str(update.id)}>
                <strong>{str(update.progress)}%</strong>
                <p>{str(update.comment)}</p>
                <small>{str(update.created_at)}</small>
              </article>
            ),
          )}
          <h2>Corrective actions</h2>
          <RecordTable
            items={(detail.data?.actions as Array<Record<string, unknown>>) ?? []}
            type="corrective-actions"
          />
          <h2>Decisions</h2>
          <RecordTable
            items={(detail.data?.decisions as Array<Record<string, unknown>>) ?? []}
            type="decisions"
          />
        </section>
      ) : null}

      {!isDetail && view !== 'performance' ? (
        <footer className="management-pagination">
          <span>{str((list.data as PageResult | undefined)?.total, '0')} records</span>
          <Button
            variant="secondary"
            disabled={page <= 1}
            onClick={() => setPage((value) => value - 1)}
          >
            Previous
          </Button>
          <span>Page {page}</span>
          <Button
            variant="secondary"
            disabled={rows.length < 25}
            onClick={() => setPage((value) => value + 1)}
          >
            Next
          </Button>
        </footer>
      ) : null}
      {action.isError ? (
        <p role="alert">
          Workflow update failed. The record may be in a different state or you may not have
          permission.
        </p>
      ) : null}
    </main>
  );
}
