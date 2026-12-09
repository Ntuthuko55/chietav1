import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowRight, RefreshCw, Star, Upload, UserRound } from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import { identityRequest } from '../../api/client/identity';
import { performanceRequest } from '../../api/client/performance';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { useReportingContext } from '../../app/providers/ReportingContextProvider';
import { Button } from '../../components/buttons';
import {
  DocumentList,
  documentFilters,
  PerformanceCards,
  ProgrammeTable,
  RecentItems,
} from './WorkspacePanels';
import type {
  DocumentFilter,
  DocumentPage,
  WorkspaceLink,
  WorkspacePerformance,
  WorkspaceSummary,
} from './types';
import './workspace.css';

export function DocumentsPanel({ expanded = false }: { expanded?: boolean }) {
  const [params, setParams] = useSearchParams();
  const candidate = params.get('document_status') ?? 'all';
  const status: DocumentFilter =
    documentFilters.find((filter) => filter.value === candidate)?.value ?? 'all';
  const search = params.get('document_search') ?? '';
  const offset = Math.max(0, Number(params.get('document_offset')) || 0);
  const [input, setInput] = useState(search);
  useEffect(() => setInput(search), [search]);
  const limit = expanded ? 12 : 5;
  const query = useQuery({
    queryKey: ['workspace-documents', status, search, offset, limit],
    queryFn: async () => {
      const response = await identityRequest<unknown>(
        `/workspace/tasks?${new URLSearchParams({ status, search, offset: String(offset), limit: String(limit) })}`,
      );
      if (!isDocumentPage(response)) {
        throw new Error(
          'The workspace API is out of date. Restart the CHIETA backend, then retry.',
        );
      }
      return response;
    },
    refetchInterval: 30_000,
  });
  function filter(key: string, value: string) {
    const next = new URLSearchParams(params);
    next.set(key, value);
    if (key !== 'document_offset') next.delete('document_offset');
    setParams(next, { replace: true });
  }
  return (
    <section className="home-panel home-document-panel" aria-label="Documents and approvals">
      <header className="home-panel-heading">
        <div>
          <h2>{expanded ? 'Uploaded documents' : 'Tasks and approvals'}</h2>
          <p>Document status across all reporting periods</p>
        </div>
        <Button
          variant="ghost"
          size="small"
          aria-label="Refresh document statuses"
          disabled={query.isFetching}
          onClick={() => void query.refetch()}
        >
          <RefreshCw size={15} />
        </Button>
      </header>
      <div className="home-document-filters" role="group" aria-label="Filter documents by status">
        {documentFilters.map((item) => (
          <button
            key={item.value}
            aria-pressed={status === item.value}
            onClick={() => filter('document_status', item.value)}
          >
            {item.label}
            <span>{query.data?.counts[item.value] ?? '—'}</span>
          </button>
        ))}
      </div>
      <form
        className="home-document-search"
        onSubmit={(event) => {
          event.preventDefault();
          filter('document_search', input.trim());
        }}
      >
        <label className="ds-visually-hidden" htmlFor="workspace-document-search">
          Search documents
        </label>
        <input
          id="workspace-document-search"
          placeholder="Search by document or file name"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          type="search"
        />
        <Button variant="secondary" size="small" type="submit">
          Search
        </Button>
      </form>
      {query.isPending ? (
        <p className="home-panel-note" role="status">
          Loading document statuses…
        </p>
      ) : query.error ? (
        <div className="home-panel-note" role="alert">
          <strong>Documents could not be loaded.</strong>
          <p>{query.error.message}</p>
          <Button variant="secondary" onClick={() => void query.refetch()}>
            Retry documents
          </Button>
        </div>
      ) : (
        <>
          <DocumentList data={query.data} />
          <footer className="home-document-footer">
            <span>
              {query.data.total
                ? `${offset + 1}–${Math.min(offset + limit, query.data.total)} of ${query.data.total}`
                : '0 documents'}
            </span>
            <div>
              <Button
                size="small"
                variant="ghost"
                disabled={offset === 0 || query.isFetching}
                onClick={() => filter('document_offset', String(Math.max(0, offset - limit)))}
              >
                Previous
              </Button>
              <Button
                size="small"
                variant="ghost"
                disabled={offset + limit >= query.data.total || query.isFetching}
                onClick={() => filter('document_offset', String(offset + limit))}
              >
                Next
              </Button>
            </div>
          </footer>
        </>
      )}
      {!expanded && (
        <Link className="home-panel-link" to={`/tasks?${params}`}>
          View all documents <ArrowRight size={15} aria-hidden="true" />
        </Link>
      )}
    </section>
  );
}

function isDocumentPage(value: unknown): value is DocumentPage {
  if (typeof value !== 'object' || value === null) return false;
  const candidate = value as Partial<DocumentPage>;
  return (
    Array.isArray(candidate.items) &&
    typeof candidate.counts === 'object' &&
    candidate.counts !== null &&
    typeof candidate.total === 'number' &&
    typeof candidate.limit === 'number' &&
    typeof candidate.offset === 'number'
  );
}

function PerformanceSection({ enabled }: { enabled: boolean }) {
  const context = useReportingContext();
  const [selection, setSelection] = useState({ year: '', period: '', origin: '' });
  const options = useQuery({
    queryKey: ['performance-filter-options'],
    enabled,
    queryFn: () =>
      performanceRequest<{ financial_years: string[]; periods: string[]; origins: string[] }>(
        '/overview/options',
      ),
  });
  const year =
    selection.year || context.financial_year?.label || options.data?.financial_years[0] || '';
  const period =
    selection.period || context.reporting_period?.code || options.data?.periods[0] || '';
  const origin =
    selection.origin || (options.data?.origins.length === 1 ? options.data.origins[0] : '');
  const params = new URLSearchParams();
  if (year) params.set('financial_year', year);
  if (period) params.set('reporting_period', period);
  if (origin) params.set('data_origin', origin);
  const query = useQuery({
    queryKey: ['workspace-performance', year, period, origin],
    enabled: enabled && options.isSuccess && context.status !== 'loading',
    queryFn: () => performanceRequest<WorkspacePerformance>(`/overview?${params}`),
    refetchInterval: 60_000,
  });
  if (!enabled)
    return (
      <div className="home-content-grid home-content-grid--documents">
        <DocumentsPanel />
      </div>
    );
  return (
    <>
      <div className="home-context">
        <div>
          <span className="home-eyebrow">PERFORMANCE SNAPSHOT</span>
          <p>
            {query.data?.data_origin === 'SYNTHETIC'
              ? 'Synthetic records · development data'
              : 'Authorised APP records'}
            {query.data?.rule_set?.provisional ? ' · Provisional classifications' : ''}
          </p>
        </div>
        <div className="home-selectors">
          <label>
            Financial year
            <select
              value={year}
              onChange={(event) => setSelection({ ...selection, year: event.target.value })}
            >
              {[...new Set([year, ...(options.data?.financial_years ?? [])])]
                .filter(Boolean)
                .map((value) => (
                  <option key={value}>{value}</option>
                ))}
            </select>
          </label>
          <label>
            Reporting period
            <select
              value={period}
              onChange={(event) => setSelection({ ...selection, period: event.target.value })}
            >
              {[...new Set([period, ...(options.data?.periods ?? [])])]
                .filter(Boolean)
                .map((value) => (
                  <option key={value}>{value}</option>
                ))}
            </select>
          </label>
          {(options.data?.origins.length ?? 0) > 1 && (
            <label>
              Data origin
              <select
                value={origin}
                onChange={(event) => setSelection({ ...selection, origin: event.target.value })}
              >
                <option value="">Choose origin</option>
                {options.data?.origins.map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
          )}
        </div>
      </div>
      {query.data && !query.error && <PerformanceCards data={query.data} />}
      <div className="home-content-grid">
        <section className="home-panel" aria-label="Programme status">
          <header className="home-panel-heading">
            <div>
              <h2>Programme status</h2>
              <p>Achievement across strategic programmes</p>
            </div>
            <Link to={`/performance/overview?${params}`}>
              Overview <ArrowRight size={14} aria-hidden="true" />
            </Link>
          </header>
          {options.error || query.error ? (
            <div className="home-panel-note" role="alert">
              <strong>Performance summary unavailable.</strong>
              <p>{(options.error ?? query.error)?.message}</p>
              <Button
                variant="secondary"
                onClick={() => void (options.error ? options.refetch() : query.refetch())}
              >
                Retry performance
              </Button>
            </div>
          ) : !query.data ? (
            <p className="home-panel-note" role="status">
              Loading performance records…
            </p>
          ) : (
            <>
              <ProgrammeTable data={query.data} query={params.toString()} />
              <p className="home-panel-note">
                Meeting target is shown against indicators with comparable results. Different units
                are not added together.
              </p>
            </>
          )}
        </section>
        <DocumentsPanel />
      </div>
    </>
  );
}

export function WorkspacePage() {
  const workspace = useQuery({
    queryKey: ['workspace'],
    queryFn: () => identityRequest<WorkspaceSummary>('/workspace/summary'),
  });
  const queryClient = useQueryClient();
  const { session } = useIdentity();
  const [error, setError] = useState('');
  async function toggleFavourite(item: WorkspaceLink, saved: boolean) {
    setError('');
    try {
      await identityRequest(`/me/favourites/${item.id}`, {
        method: saved ? 'DELETE' : 'PUT',
        csrfToken: session?.csrf_token,
      });
      await queryClient.invalidateQueries({ queryKey: ['workspace'] });
    } catch {
      setError('This item could not be saved to your favourites.');
    }
  }
  if (workspace.isPending)
    return (
      <main className="home-dashboard">
        <h1>My workspace</h1>
        <p role="status">Loading your workspace…</p>
      </main>
    );
  if (workspace.error || !workspace.data)
    return (
      <main className="home-dashboard">
        <h1>Workspace unavailable</h1>
        <p role="alert">Your workspace could not be loaded.</p>
        <Button onClick={() => void workspace.refetch()}>Retry</Button>
      </main>
    );
  const data = workspace.data;
  const permissions = data.permissions ?? [];
  return (
    <main className="home-dashboard">
      <header className="home-heading">
        <div>
          <p className="home-eyebrow">MY WORKSPACE</p>
          <h1>Welcome, {data.display_name.split(' ')[0]}</h1>
          <p>Your performance, documents and approvals in one place.</p>
        </div>
        <div className="home-heading-actions">
          <span className="home-role">
            <UserRound size={15} aria-hidden="true" />
            {data.active_role ?? data.roles.join(' · ')}
          </span>
          {permissions.includes('datasets:upload') && (
            <Button asChild variant="gold" startIcon={<Upload size={15} />}>
              <Link to="/catalogue/upload?step=1">Upload document</Link>
            </Button>
          )}
        </div>
      </header>
      <PerformanceSection
        enabled={permissions.some((permission) =>
          ['performance:read', 'app.records.read'].includes(permission),
        )}
      />
      <section className="home-panel">
        <header className="home-panel-heading">
          <div>
            <h2>Recently viewed</h2>
            <p>Continue where you left off</p>
          </div>
        </header>
        <RecentItems items={data.recent_items} />
      </section>
      <section className="home-panel">
        <header className="home-panel-heading">
          <h2>Quick access</h2>
        </header>
        <div className="home-quick-links">
          {data.quick_actions.map((item) => {
            const saved = data.favourites.some((entry) => entry.id === item.id);
            return (
              <div key={item.id}>
                <Link to={item.route}>
                  {item.label}
                  {item.status === 'planned' && <small>Planned</small>}
                </Link>
                <button
                  aria-label={`${saved ? 'Remove' : 'Add'} ${item.label} ${saved ? 'from' : 'to'} favourites`}
                  aria-pressed={saved}
                  onClick={() => void toggleFavourite(item, saved)}
                >
                  <Star size={16} fill={saved ? 'currentColor' : 'none'} />
                </button>
              </div>
            );
          })}
        </div>
        {error && (
          <p role="alert" className="home-panel-note">
            {error}
          </p>
        )}
      </section>
    </main>
  );
}

export function WorkspaceDocumentsPage() {
  return (
    <main className="home-dashboard">
      <header className="home-heading">
        <div>
          <p className="home-eyebrow">MY WORKSPACE</p>
          <h1>Tasks and approvals</h1>
          <p>Track uploaded documents and their latest approval status.</p>
        </div>
        <Link to="/">Back to workspace</Link>
      </header>
      <DocumentsPanel expanded />
    </main>
  );
}
