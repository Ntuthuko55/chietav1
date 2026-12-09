import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { FormEvent, ReactNode } from 'react';
import { identityRequest } from '../../api/client/identity';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { useTheme } from '../../design/theme';
import { EnterpriseGovernanceCharts } from './EnterpriseGovernanceCharts';
import './enterprise-governance.css';

type PageConfig = { title: string; eyebrow: string; endpoint: string };
const pages: Record<string, PageConfig> = {
  '/governance': {
    title: 'Enterprise governance',
    eyebrow: 'E-32 · GOVERNANCE OVERVIEW',
    endpoint: '/governance/dashboard',
  },
  '/governance/data-quality': {
    title: 'Data quality',
    eyebrow: 'E-33 · QUALITY MONITORING',
    endpoint: '/governance/data-quality',
  },
  '/governance/data-lineage': {
    title: 'Data lineage and traceability',
    eyebrow: 'E-34 · LINEAGE',
    endpoint: '',
  },
  '/governance/data-dictionary': {
    title: 'Data dictionary',
    eyebrow: 'E-35 · METADATA',
    endpoint: '/governance/data-dictionary',
  },
  '/governance/integrations': {
    title: 'Data sources and integrations',
    eyebrow: 'E-36 · SOURCE REGISTER',
    endpoint: '/governance/integrations',
  },
  '/governance/scheduling': {
    title: 'Processing and scheduling',
    eyebrow: 'E-37 · JOB REGISTER',
    endpoint: '/governance/jobs',
  },
  '/governance/audit': {
    title: 'Audit and compliance evidence',
    eyebrow: 'E-38 · AUDIT',
    endpoint: '/governance/audit',
  },
  '/administration/system-monitoring': {
    title: 'System monitoring',
    eyebrow: 'E-39 · ADMINISTRATION',
    endpoint: '/administration/health',
  },
  '/administration/backup-recovery': {
    title: 'Backup and recovery',
    eyebrow: 'E-40 · RECOVERY',
    endpoint: '/administration/backups',
  },
  '/administration/operational-readiness': {
    title: 'Operational readiness',
    eyebrow: 'E-41 · READINESS',
    endpoint: '/administration/operational-readiness',
  },
};

const nav = Object.entries(pages).map(([to, page]) => ({
  to,
  label: page.title.replace('Enterprise ', ''),
  permission:
    to === '/governance/data-quality'
      ? 'quality'
      : to === '/governance/integrations'
        ? 'integrations'
        : to === '/governance/scheduling' ||
            (to.startsWith('/administration/') && to !== '/administration/operational-readiness')
          ? 'operations'
          : to === '/governance/audit'
            ? 'audit'
            : 'read',
}));

function DataView({ value }: { value: unknown }) {
  if (value == null) return <p className="eg-muted">No records are available.</p>;
  if (Array.isArray(value)) {
    if (!value.length) return <p className="eg-muted">No records are available yet.</p>;
    if (typeof value[0] !== 'object' || value[0] === null)
      return (
        <ul>
          {value.map((item, index) => (
            <li key={index}>{String(item)}</li>
          ))}
        </ul>
      );
    const rows = value as Array<Record<string, unknown>>;
    const columns = [...new Set(rows.flatMap((row) => Object.keys(row)))].filter(
      (key) => !['details', 'ip_address', 'user_agent'].includes(key),
    );
    return (
      <div className="eg-table-wrap">
        <table>
          <thead>
            <tr>
              {columns.map((key) => (
                <th key={key}>{key.replaceAll('_', ' ')}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={String(row.id ?? index)}>
                {columns.map((key) => (
                  <td key={key}>{formatValue(row[key])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  if (typeof value === 'object')
    return (
      <dl className="eg-facts">
        {Object.entries(value as Record<string, unknown>).map(([key, item]) => (
          <div key={key}>
            <dt>{key.replaceAll('_', ' ')}</dt>
            <dd>{formatValue(item)}</dd>
          </div>
        ))}
      </dl>
    );
  return <p>{String(value)}</p>;
}

function formatValue(value: unknown): ReactNode {
  if (value == null || value === '') return '—';
  if (typeof value === 'object') return <code>{JSON.stringify(value)}</code>;
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  return String(value);
}

function qualityRulePayload(form: FormData): Record<string, unknown> {
  const ruleType = String(form.get('rule_type'));
  const configuration: Record<string, unknown> = {};
  const dimensions: Record<string, string> = {
    not_null: 'completeness',
    max_missing_percent: 'completeness',
    unique: 'uniqueness',
    minimum_distinct_count: 'uniqueness',
    numeric_range: 'validity',
    no_excel_errors: 'validity',
  };
  if (ruleType === 'numeric_range') {
    const minimum = String(form.get('minimum') ?? '').trim();
    const maximum = String(form.get('maximum') ?? '').trim();
    if (minimum) configuration.minimum = Number(minimum);
    if (maximum) configuration.maximum = Number(maximum);
  }
  if (ruleType === 'max_missing_percent') {
    configuration.maximum_percent = Number(form.get('maximum_percent'));
  }
  if (ruleType === 'minimum_distinct_count') {
    configuration.minimum = Number(form.get('minimum_distinct_count'));
  }
  return {
    name: String(form.get('name')),
    dimension: dimensions[ruleType],
    field_name: String(form.get('field_name') || '') || null,
    rule_type: ruleType,
    configuration,
  };
}

export function EnterpriseGovernancePage() {
  const { theme } = useTheme();
  const location = useLocation();
  const page = pages[location.pathname] ?? pages['/governance'];
  const [datasetId, setDatasetId] = useState('');
  const [lineageId, setLineageId] = useState('');
  const [auditCode, setAuditCode] = useState('');
  const [auditFilter, setAuditFilter] = useState('');
  const [notice, setNotice] = useState('');
  const identity = useIdentity();
  const roles = (identity.session?.roles ?? []).map((role) =>
    role.toLowerCase().replaceAll(' ', '_'),
  );
  const visibleNav = nav.filter((item) => {
    if (item.permission === 'quality')
      return roles.some((role) => ['data_steward', 'administrator'].includes(role));
    if (item.permission === 'integrations' || item.permission === 'operations')
      return roles.includes('administrator');
    if (item.permission === 'audit')
      return roles.some((role) => ['auditor', 'administrator'].includes(role));
    return roles.some((role) => ['data_steward', 'auditor', 'administrator'].includes(role));
  });
  const csrfToken = identity.session?.csrf_token;
  const queryClient = useQueryClient();
  const endpoint =
    location.pathname === '/administration/backup-recovery'
      ? '/administration/backups'
      : page.endpoint;
  const query = useQuery({
    queryKey: ['enterprise-governance', endpoint, lineageId, auditFilter],
    queryFn: async () => {
      if (location.pathname === '/administration/backup-recovery') {
        const [backupsResult, history, recovery] = await Promise.all([
          identityRequest<unknown>('/administration/backups'),
          identityRequest<unknown>('/administration/backups/history'),
          identityRequest<unknown>('/administration/recovery/readiness'),
        ]);
        return { backups: backupsResult, history, recovery };
      }
      if (location.pathname === '/administration/system-monitoring') {
        const [health, metrics] = await Promise.all([
          identityRequest<unknown>('/administration/health'),
          identityRequest<unknown>('/administration/metrics'),
        ]);
        return { health, metrics };
      }
      if (location.pathname === '/governance/audit') {
        const summary = await identityRequest<unknown>('/governance/audit/summary');
        const query = auditFilter ? `?event_code=${encodeURIComponent(auditFilter)}` : '';
        const events = await identityRequest<unknown>(`/governance/audit${query}`);
        return { summary, events };
      }
      if (location.pathname === '/governance/data-quality') {
        const [monitoring, issues] = await Promise.all([
          identityRequest<unknown>('/governance/data-quality'),
          identityRequest<unknown>('/governance/data-quality/issues'),
        ]);
        return { monitoring, issues };
      }
      const path =
        location.pathname === '/governance/data-lineage' && lineageId
          ? `/governance/data-lineage/dataset/${encodeURIComponent(lineageId)}`
          : endpoint;
      return identityRequest<unknown>(path as `/${string}`);
    },
    enabled:
      Boolean(endpoint) && (location.pathname !== '/governance/data-lineage' || Boolean(lineageId)),
  });
  const action = useMutation({
    mutationFn: (input: { path: `/${string}`; body?: unknown; method?: string }) =>
      identityRequest<unknown>(input.path, {
        method: input.method ?? 'POST',
        body: input.body,
        csrfToken,
      }),
    onSuccess: async () => {
      setNotice('The request was recorded.');
      await queryClient.invalidateQueries({ queryKey: ['enterprise-governance'] });
    },
    onError: (error) =>
      setNotice(error instanceof Error ? error.message : 'The request could not be completed.'),
  });
  const submitLineage = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLineageId(datasetId.trim());
  };
  const submitAuditFilter = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setAuditFilter(auditCode.trim());
  };
  const submitCreate = (
    event: FormEvent<HTMLFormElement>,
    path: `/${string}` | ((form: FormData) => `/${string}`),
    build: (form: FormData) => Record<string, unknown>,
    method = 'POST',
  ) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    action.mutate({
      path: typeof path === 'function' ? path(form) : path,
      body: build(form),
      method,
    });
  };
  const assess = () => action.mutate({ path: '/administration/operational-readiness/assess' });
  const isGovernanceHome = location.pathname === '/governance';

  return (
    <main className="eg-page">
      <header className="eg-header">
        <p className="eg-eyebrow">{page.eyebrow}</p>
        <h1>{page.title}</h1>
        <p>Governance status from persisted CHIETA Data Lab records and configured services.</p>
      </header>
      <nav className="eg-nav" aria-label="Governance and administration">
        {visibleNav.map((item) => (
          <Link
            key={item.to}
            to={item.to}
            aria-current={location.pathname === item.to ? 'page' : undefined}
          >
            {item.label}
          </Link>
        ))}
      </nav>
      {isGovernanceHome &&
        !query.isPending &&
        query.data !== undefined &&
        query.data !== null &&
        typeof query.data === 'object' &&
        'data' in query.data && (
          <section className="eg-stat-grid" aria-label="Governance summary">
            {Object.entries((query.data as { data: Record<string, unknown> }).data).map(
              ([key, value]) => (
                <article className="eg-stat" key={key}>
                  <span>{key.replaceAll('_', ' ')}</span>
                  <strong>{formatValue(value)}</strong>
                </article>
              ),
            )}
          </section>
        )}
      {location.pathname === '/governance/data-lineage' && (
        <form className="eg-filter" onSubmit={submitLineage}>
          <label htmlFor="eg-dataset-id">Dataset ID</label>
          <input
            id="eg-dataset-id"
            value={datasetId}
            onChange={(event) => setDatasetId(event.target.value)}
            required
            placeholder="Paste an authorised dataset ID"
          />
          <button type="submit">View lineage</button>
        </form>
      )}
      {location.pathname === '/governance/data-quality' && (
        <form
          className="eg-filter"
          onSubmit={(event) => {
            event.preventDefault();
            const form = new FormData(event.currentTarget);
            const id = String(form.get('dataset_id'));
            action.mutate({
              path: `/governance/data-quality/validate?dataset_id=${encodeURIComponent(id)}`,
            });
          }}
        >
          <label>
            Dataset ID for validation
            <input name="dataset_id" required placeholder="Paste an authorised dataset ID" />
          </label>
          <button type="submit" disabled={action.isPending}>
            Queue quality validation
          </button>
        </form>
      )}
      {location.pathname === '/governance/audit' && (
        <form className="eg-filter" onSubmit={submitAuditFilter}>
          <label htmlFor="eg-audit-code">
            Filter by event code
            <input
              id="eg-audit-code"
              value={auditCode}
              onChange={(event) => setAuditCode(event.target.value)}
              maxLength={80}
              placeholder="Optional event code"
            />
          </label>
          <button type="submit">Apply filter</button>
        </form>
      )}
      {location.pathname === '/governance/data-quality' && (
        <form
          className="eg-create-form"
          onSubmit={(event) =>
            submitCreate(event, '/governance/data-quality/rules', qualityRulePayload)
          }
        >
          <h2>Add a quality rule</h2>
          <p>
            These rules evaluate stored profile summaries and never change source data. Values that
            require raw-cell access are not offered.
          </p>
          <label>
            Rule name
            <input name="name" required maxLength={160} />
          </label>
          <label>
            Field name
            <input name="field_name" maxLength={160} />
          </label>
          <label>
            Rule type
            <select name="rule_type">
              <option value="not_null">Required value</option>
              <option value="max_missing_percent">Maximum missing percentage</option>
              <option value="unique">Unique value</option>
              <option value="minimum_distinct_count">Minimum distinct values</option>
              <option value="numeric_range">Numeric range</option>
              <option value="no_excel_errors">No spreadsheet errors</option>
            </select>
          </label>
          <label>
            Minimum numeric value
            <input name="minimum" type="number" step="any" />
          </label>
          <label>
            Maximum numeric value
            <input name="maximum" type="number" step="any" />
          </label>
          <label>
            Maximum missing percentage
            <input name="maximum_percent" type="number" min="0" max="100" step="any" />
          </label>
          <label>
            Minimum distinct values
            <input name="minimum_distinct_count" type="number" min="0" step="1" />
          </label>
          <button type="submit" disabled={action.isPending}>
            Save rule
          </button>
        </form>
      )}
      {location.pathname === '/governance/data-dictionary' && (
        <form
          className="eg-create-form"
          onSubmit={(event) =>
            submitCreate(event, '/governance/data-dictionary', (form) => ({
              field_name: String(form.get('field_name')),
              display_name: String(form.get('display_name')),
              data_type: String(form.get('data_type')),
              description: String(form.get('description') || ''),
              business_definition: String(form.get('business_definition') || ''),
              mandatory: form.has('mandatory'),
              sensitivity: String(form.get('sensitivity')),
              owner: String(form.get('owner') || ''),
            }))
          }
        >
          <h2>Add dictionary metadata</h2>
          <label>
            Field name
            <input name="field_name" required maxLength={160} />
          </label>
          <label>
            Display name
            <input name="display_name" required maxLength={160} />
          </label>
          <label>
            Data type
            <input name="data_type" required maxLength={64} />
          </label>
          <label>
            Business definition
            <textarea name="business_definition" maxLength={4000} />
          </label>
          <label>
            Owner
            <input name="owner" maxLength={160} />
          </label>
          <label>
            Sensitivity
            <select name="sensitivity">
              <option>UNCLASSIFIED</option>
              <option>PUBLIC</option>
              <option>INTERNAL</option>
              <option>CONFIDENTIAL</option>
              <option>RESTRICTED</option>
            </select>
          </label>
          <label className="eg-checkbox">
            <input type="checkbox" name="mandatory" /> Required field
          </label>
          <button type="submit" disabled={action.isPending}>
            Save metadata
          </button>
        </form>
      )}
      {location.pathname === '/governance/data-dictionary' && (
        <form
          className="eg-create-form"
          onSubmit={(event) =>
            submitCreate(
              event,
              (form) =>
                `/governance/data-dictionary/${encodeURIComponent(String(form.get('entry_id')))}` as `/${string}`,
              (form) => ({
                display_name: String(form.get('display_name')),
                description: String(form.get('description') || ''),
                business_definition: String(form.get('business_definition') || ''),
                sensitivity: String(form.get('sensitivity')),
                owner: String(form.get('owner') || ''),
              }),
              'PATCH',
            )
          }
        >
          <h2>Update dictionary metadata</h2>
          <label>
            Entry ID
            <input name="entry_id" required />
          </label>
          <label>
            Display name
            <input name="display_name" required maxLength={160} />
          </label>
          <label>
            Description
            <textarea name="description" maxLength={4000} />
          </label>
          <label>
            Business definition
            <textarea name="business_definition" maxLength={4000} />
          </label>
          <label>
            Owner
            <input name="owner" maxLength={160} />
          </label>
          <label>
            Sensitivity
            <select name="sensitivity">
              <option>UNCLASSIFIED</option>
              <option>PUBLIC</option>
              <option>INTERNAL</option>
              <option>CONFIDENTIAL</option>
              <option>RESTRICTED</option>
            </select>
          </label>
          <button type="submit" disabled={action.isPending}>
            Update metadata
          </button>
        </form>
      )}
      {location.pathname === '/governance/integrations' && (
        <form
          className="eg-create-form"
          onSubmit={(event) =>
            submitCreate(event, '/governance/integrations', (form) => ({
              name: String(form.get('name')),
              source_type: String(form.get('source_type')),
              owner: String(form.get('owner') || ''),
              description: String(form.get('description') || ''),
              integration_method: String(form.get('integration_method')),
              is_synthetic: form.has('is_synthetic'),
            }))
          }
        >
          <h2>Register a data source</h2>
          <p>
            Registration does not activate a connection. Connector setup is a separate deployment
            task.
          </p>
          <label>
            Source name
            <input name="name" required maxLength={160} />
          </label>
          <label>
            Source type
            <select name="source_type">
              <option value="file_upload">File upload</option>
              <option value="internal_api">Internal API</option>
              <option value="external_api">External API</option>
              <option value="database">Database</option>
              <option value="document_store">Document storage</option>
              <option value="other">Other</option>
            </select>
          </label>
          <label>
            Integration method
            <select name="integration_method">
              <option value="manual_upload">Manual upload</option>
              <option value="api">API</option>
              <option value="database">Database</option>
              <option value="document_storage">Document storage</option>
              <option value="other">Other</option>
            </select>
          </label>
          <label>
            Owner
            <input name="owner" maxLength={160} />
          </label>
          <label>
            Description
            <textarea name="description" maxLength={4000} />
          </label>
          <label className="eg-checkbox">
            <input type="checkbox" name="is_synthetic" /> Synthetic development source
          </label>
          <button type="submit" disabled={action.isPending}>
            Register source
          </button>
        </form>
      )}
      {location.pathname === '/governance/integrations' && (
        <form
          className="eg-filter"
          onSubmit={(event) =>
            submitCreate(
              event,
              (form) =>
                `/governance/integrations/${encodeURIComponent(String(form.get('source_id')))}` as `/${string}`,
              (form) => ({ enabled: String(form.get('enabled')) === 'true' }),
              'PATCH',
            )
          }
        >
          <label>
            Source ID
            <input name="source_id" required placeholder="Registered source ID" />
          </label>
          <label>
            Registry state
            <select name="enabled">
              <option value="false">Disabled</option>
              <option value="true">Enabled</option>
            </select>
          </label>
          <button type="submit" disabled={action.isPending}>
            Update registry state
          </button>
        </form>
      )}
      {location.pathname === '/governance/integrations' && (
        <form
          className="eg-filter"
          onSubmit={(event) => {
            event.preventDefault();
            const id = String(new FormData(event.currentTarget).get('source_id'));
            action.mutate({ path: `/governance/integrations/${encodeURIComponent(id)}/test` });
          }}
        >
          <label>
            Test registered source
            <input name="source_id" required placeholder="Source ID" />
          </label>
          <button type="submit" disabled={action.isPending}>
            Test connection
          </button>
        </form>
      )}
      {location.pathname === '/governance/integrations' && (
        <form
          className="eg-filter"
          onSubmit={(event) => {
            event.preventDefault();
            const id = String(new FormData(event.currentTarget).get('source_id'));
            action.mutate({ path: `/governance/integrations/${encodeURIComponent(id)}/sync` });
          }}
        >
          <label>
            Request source sync
            <input name="source_id" required placeholder="Source ID" />
          </label>
          <button type="submit" disabled={action.isPending}>
            Request sync
          </button>
        </form>
      )}
      {location.pathname === '/governance/data-quality' && (
        <form
          className="eg-create-form"
          onSubmit={(event) =>
            submitCreate(
              event,
              (form) =>
                `/governance/data-quality/issues/${encodeURIComponent(String(form.get('issue_id')))}` as `/${string}`,
              (form) => ({
                kind: String(form.get('kind')),
                assigned_to: String(form.get('assigned_to') || '') || null,
                resolution_comment: String(form.get('resolution_comment')),
                status: String(form.get('status')),
              }),
              'PATCH',
            )
          }
        >
          <h2>Assign or resolve an issue</h2>
          <p>
            Choose the issue type shown in the list. This changes issue workflow metadata only;
            source records are unchanged.
          </p>
          <label>
            Issue ID
            <input name="issue_id" required />
          </label>
          <label>
            Issue type
            <select name="kind">
              <option value="quality_rule">Quality rule</option>
              <option value="ingestion">Catalogue ingestion finding</option>
            </select>
          </label>
          <label>
            Assignee user ID (optional)
            <input name="assigned_to" />
          </label>
          <label>
            Resolution or assignment note
            <textarea name="resolution_comment" required minLength={2} maxLength={4000} />
          </label>
          <label>
            Status
            <select name="status">
              <option value="open">Open</option>
              <option value="resolved">Resolved</option>
            </select>
          </label>
          <button type="submit" disabled={action.isPending}>
            Save issue update
          </button>
        </form>
      )}
      {location.pathname === '/governance/scheduling' && (
        <form
          className="eg-create-form"
          onSubmit={(event) =>
            submitCreate(event, '/governance/jobs', (form) => ({
              code: String(form.get('code')),
              name: String(form.get('name')),
              description: String(form.get('description') || ''),
              dataset_id: String(form.get('dataset_id')),
              interval_seconds: String(form.get('interval_seconds') || '')
                ? Number(form.get('interval_seconds'))
                : null,
              max_attempts: Number(form.get('max_attempts')),
              is_synthetic: form.has('is_synthetic'),
            }))
          }
        >
          <h2>Register quality processing job</h2>
          <p>
            The worker supports stored-profile quality validation. Schedules use an interval of at
            least 60 seconds.
          </p>
          <label>
            Job code
            <input name="code" required pattern="[a-z0-9][a-z0-9_-]+" maxLength={64} />
          </label>
          <label>
            Job name
            <input name="name" required maxLength={160} />
          </label>
          <label>
            Dataset ID
            <input name="dataset_id" required />
          </label>
          <label>
            Interval seconds
            <input name="interval_seconds" type="number" min={60} />
          </label>
          <label>
            Maximum attempts
            <input name="max_attempts" type="number" min={1} max={5} defaultValue={3} required />
          </label>
          <label className="eg-checkbox">
            <input name="is_synthetic" type="checkbox" /> Synthetic development job
          </label>
          <button type="submit" disabled={action.isPending}>
            Save job
          </button>
        </form>
      )}
      {location.pathname === '/governance/scheduling' && (
        <form
          className="eg-filter"
          onSubmit={(event) => {
            event.preventDefault();
            const id = String(new FormData(event.currentTarget).get('job_id'));
            action.mutate({ path: `/governance/jobs/${encodeURIComponent(id)}/run` });
          }}
        >
          <label>
            Run a job now
            <input name="job_id" required placeholder="Job ID" />
          </label>
          <button type="submit" disabled={action.isPending}>
            Queue job
          </button>
        </form>
      )}
      {location.pathname === '/governance/scheduling' && (
        <form
          className="eg-filter"
          onSubmit={(event) => {
            event.preventDefault();
            const id = String(new FormData(event.currentTarget).get('job_id'));
            action.mutate({ path: `/governance/jobs/${encodeURIComponent(id)}/retry` });
          }}
        >
          <label>
            Retry a failed job
            <input name="job_id" required placeholder="Job ID" />
          </label>
          <button type="submit" disabled={action.isPending}>
            Queue retry
          </button>
        </form>
      )}
      {notice && location.pathname !== '/administration/operational-readiness' && (
        <p className="eg-notice" role="status">
          {notice}
        </p>
      )}
      {location.pathname === '/administration/operational-readiness' && (
        <div className="eg-actions">
          <button type="button" onClick={assess} disabled={action.isPending}>
            Assess current readiness evidence
          </button>
          {notice && <p role="status">{notice}</p>}
        </div>
      )}
      {query.isPending &&
        (location.pathname !== '/governance/data-lineage' || Boolean(lineageId)) && (
          <p role="status">Loading governance records…</p>
        )}
      {location.pathname === '/governance/data-lineage' && !lineageId && (
        <p className="eg-muted">Enter a dataset ID to inspect its authorised lineage records.</p>
      )}
      {query.isError && (
        <section className="eg-message" role="alert">
          <h2>Could not load this information</h2>
          <p>{query.error instanceof Error ? query.error.message : 'The server request failed.'}</p>
        </section>
      )}
      {query.isSuccess && (
        <section className="eg-data" aria-label={`${page.title} records`}>
          <EnterpriseGovernanceCharts path={location.pathname} value={query.data} theme={theme} />
          {query.data !== undefined &&
          query.data !== null &&
          typeof query.data === 'object' &&
          !Array.isArray(query.data) ? (
            Object.entries(query.data as Record<string, unknown>).map(([key, value]) => (
              <article className="eg-data-section" key={key}>
                <h2>{key.replaceAll('_', ' ')}</h2>
                <DataView value={value} />
              </article>
            ))
          ) : (
            <DataView value={query.data} />
          )}
        </section>
      )}
      {isGovernanceHome && (
        <aside className="eg-note">
          <strong>Operational limits</strong>
          <p>
            Unconfigured integrations, background processing, infrastructure metrics and backup
            services are shown as unavailable. Readiness is evidence-based and does not represent
            formal production or legal approval.
          </p>
        </aside>
      )}
    </main>
  );
}
