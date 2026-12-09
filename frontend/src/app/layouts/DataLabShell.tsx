import { useEffect, useMemo, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  Bell,
  BookOpen,
  Boxes,
  CalendarDays,
  ChartNoAxesCombined,
  Check,
  ChevronDown,
  CircleHelp,
  Database,
  FileText,
  FlaskConical,
  House,
  LayoutDashboard,
  ListTodo,
  FolderOpen,
  Library,
  LogOut,
  Menu,
  Plus,
  Search,
  Shield,
  ShieldCheck,
  Star,
  Upload,
  UserRound,
} from 'lucide-react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { identityRequest } from '../../api/client/identity';
import { Button } from '../../components/buttons';
import { Dialog, DropdownMenu } from '../../components/overlays';
import { Input } from '../../components/forms';
import { ThemeSwitcher } from '../../components/navigation';
import { useTheme, type Theme } from '../../design/theme';
import { useIdentity } from '../providers/IdentityProvider';
import { ReportingContextProvider } from '../providers/ReportingContextProvider';
import { AppShell } from './AppShell';

interface NavigationItem {
  id: string;
  screen_id: string;
  label: string;
  route: string;
  icon: string;
  status: string;
  children: NavigationItem[];
}
interface WorkspaceSummary {
  display_name: string;
  roles: string[];
  active_role: string | null;
  quick_actions: NavigationItem[];
  tasks: unknown[];
  pending_approvals: unknown[];
  recent_items: NavigationItem[];
  favourites: NavigationItem[];
  unread_notifications: number;
  empty_state: Record<string, string>;
}
interface NotificationItem {
  id: string;
  category: string;
  title: string;
  body: string;
  route: string | null;
  read_at: string | null;
  created_at: string;
}
interface NotificationResponse {
  items: NotificationItem[];
  unread_count: number;
}
interface Year {
  id: string;
  label: string;
}
interface Period {
  id: string;
  code: string;
  label: string;
}
interface ReportingContext {
  financial_year: Year | null;
  reporting_period: Period | null;
  status: 'selected' | 'not_selected';
}
interface RoleContext {
  id: string;
  name: string;
  active: boolean;
}
interface PermissionSet {
  permissions: string[];
}

const iconMap: Record<string, typeof House> = {
  House,
  Database,
  Search,
  Star,
  ListTodo,
  FlaskConical,
  LayoutDashboard,
  ChartNoAxesCombined,
  Activity,
  Shield,
  UserRound,
  FileText,
  BookOpen,
  Upload,
  ShieldCheck,
  FolderOpen,
  Library,
};
const quickMobile = [
  { id: 'home', label: 'Home', route: '/', icon: House },
  { id: 'data-catalogue', label: 'Data', route: '/catalogue', icon: Database },
  { id: 'performance', label: 'APP', route: '/performance', icon: Activity },
  { id: 'dashboards', label: 'Boards', route: '/dashboards', icon: LayoutDashboard },
];

function NavigationTree({ items, level = 0 }: { items: NavigationItem[]; level?: number }) {
  return (
    <ul className={level ? 'shell-subnav' : 'shell-nav-list'}>
      {items.map((item) => {
        const Icon = iconMap[item.icon] ?? Boxes;
        const hasChildren = item.children.length > 0;
        if (hasChildren)
          return (
            <li key={item.id}>
              <details
                className="shell-nav-group"
                open={level === 0 && item.id === 'home' ? true : undefined}
              >
                <summary>
                  <Icon size={17} aria-hidden="true" />
                  <span>{item.label}</span>
                  <ChevronDown size={14} aria-hidden="true" />
                </summary>
                <NavigationTree items={item.children} level={level + 1} />
              </details>
            </li>
          );
        return (
          <li key={item.id}>
            <NavLink
              to={item.route}
              end={item.route === '/'}
              className="shell-nav-link"
              title={
                item.status === 'planned' ? `${item.label} · planned for a later phase` : undefined
              }
            >
              <Icon size={17} aria-hidden="true" />
              <span>{item.label}</span>
            </NavLink>
          </li>
        );
      })}
    </ul>
  );
}

function flattenNavigation(items: NavigationItem[]): NavigationItem[] {
  return items.flatMap((item) => [item, ...flattenNavigation(item.children)]);
}

function SearchPalette({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const [term, setTerm] = useState('');
  const results = useQuery({
    queryKey: ['search', term],
    queryFn: () =>
      identityRequest<{ items: NavigationItem[]; has_source: boolean }>(
        `/search?query=${encodeURIComponent(term)}`,
      ),
    enabled: open && term.trim().length > 1,
  });
  const navigate = useNavigate();
  return (
    <Dialog
      title="Search CHIETA Data Lab"
      description="Search the navigation available to your account. Business data search is not connected yet."
      open={open}
      onOpenChange={onOpenChange}
    >
      <div className="search-palette">
        <Input
          label="Search"
          autoFocus
          placeholder="Search workspaces, modules and commands"
          value={term}
          onChange={(event) => setTerm(event.currentTarget.value)}
        />
        <ul aria-live="polite" className="search-results">
          {term.length < 2 ? (
            <li className="search-empty">Enter at least two characters.</li>
          ) : results.isFetching ? (
            <li className="search-empty">Searching…</li>
          ) : results.data?.items.length ? (
            results.data.items.map((item) => (
              <li key={item.id}>
                <button
                  onClick={() => {
                    onOpenChange(false);
                    navigate(item.route);
                  }}
                >
                  <span>{item.label}</span>
                  <small>
                    {item.screen_id} · {item.status === 'planned' ? 'Planned' : 'Available'}
                  </small>
                </button>
              </li>
            ))
          ) : (
            <li className="search-empty">No permitted navigation items match your search.</li>
          )}
        </ul>
        <p className="search-footnote">
          <kbd>Ctrl K</kbd> or <kbd>⌘ K</kbd> to open <span>Esc to close</span>
        </p>
      </div>
    </Dialog>
  );
}

function SessionTimeoutNotice() {
  const { session, status, reload, logout } = useIdentity();
  const [open, setOpen] = useState(false);
  const [remaining, setRemaining] = useState(120);

  useEffect(() => {
    if (status !== 'authenticated') return;
    let timer: number | undefined;
    const scheduleWarning = () => {
      if (!session || session.status !== 'authenticated') return;
      const deadline = Math.min(
        session.idle_expires_at ? Date.parse(session.idle_expires_at) : Number.POSITIVE_INFINITY,
        session.absolute_expires_at
          ? Date.parse(session.absolute_expires_at)
          : Number.POSITIVE_INFINITY,
      );
      if (Number.isFinite(deadline)) {
        timer = window.setTimeout(
          () => setOpen(true),
          Math.max(0, deadline - Date.now() - 120_000),
        );
      }
    };
    scheduleWarning();
    return () => {
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [status, session, session?.idle_expires_at, session?.absolute_expires_at]);

  useEffect(() => {
    if (!open) return;
    const interval = window.setInterval(
      () => setRemaining((value) => Math.max(0, value - 1)),
      1000,
    );
    return () => window.clearInterval(interval);
  }, [open]);

  async function staySignedIn() {
    try {
      await identityRequest('/auth/refresh', { method: 'POST', csrfToken: session?.csrf_token });
      const latest = await reload();
      setOpen(false);
      setRemaining(120);
      if (latest?.status !== 'authenticated') window.location.assign('/login');
    } catch {
      window.location.assign('/login');
    }
  }

  const countdown = `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, '0')}`;
  return (
    <Dialog
      title="Your session is about to expire"
      description={`For your security, you will be signed out in ${countdown} if you do not continue.`}
      open={open}
      onOpenChange={(next) => {
        if (next) setOpen(true);
      }}
      footer={
        <>
          <Button variant="secondary" onClick={() => void logout()}>
            Sign out now
          </Button>
          <Button onClick={() => void staySignedIn()}>Stay signed in</Button>
        </>
      }
    />
  );
}

function NotificationsMenu() {
  const { session } = useIdentity();
  const queryClient = useQueryClient();
  const notifications = useQuery({
    queryKey: ['notifications'],
    queryFn: () => identityRequest<NotificationResponse>('/notifications?limit=8'),
  });
  const unread = notifications.data?.unread_count ?? 0;
  async function markAll() {
    await identityRequest('/notifications/read-all', {
      method: 'POST',
      csrfToken: session?.csrf_token,
    });
    await queryClient.invalidateQueries({ queryKey: ['notifications'] });
  }
  async function markRead(item: NotificationItem) {
    if (!item.read_at)
      await identityRequest(`/notifications/${item.id}`, {
        method: 'PATCH',
        body: { read: true },
        csrfToken: session?.csrf_token,
      });
    await queryClient.invalidateQueries({ queryKey: ['notifications'] });
  }
  return (
    <details className="shell-popover">
      <summary aria-label={`Notifications${unread ? `, ${unread} unread` : ''}`}>
        <Bell size={19} aria-hidden="true" />
        {unread > 0 && <span className="notification-count">{unread > 99 ? '99+' : unread}</span>}
      </summary>
      <section className="popover-panel notification-panel">
        <header>
          <div>
            <h2>Notifications</h2>
            <span>{unread ? `${unread} unread` : 'Up to date'}</span>
          </div>
          {unread > 0 && <button onClick={() => void markAll()}>Mark all read</button>}
        </header>
        {notifications.isPending ? (
          <p className="popover-empty">Loading notifications…</p>
        ) : notifications.error ? (
          <p className="popover-empty" role="alert">
            Notifications are temporarily unavailable.
          </p>
        ) : notifications.data?.items.length ? (
          <ul>
            {notifications.data.items.map((item) => (
              <li key={item.id} data-unread={!item.read_at || undefined}>
                <button onClick={() => void markRead(item)}>
                  <span className="notification-dot" aria-hidden="true" />
                  <strong>{item.title}</strong>
                  <span>{item.body}</span>
                  <small>
                    {item.category} · {new Date(item.created_at).toLocaleString('en-ZA')}
                  </small>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="popover-empty">You have no notifications.</p>
        )}
        <Link to="/notifications">Open notification centre</Link>
      </section>
    </details>
  );
}

function ReportingSelector({ context }: { context: ReportingContext | undefined }) {
  const { session } = useIdentity();
  const client = useQueryClient();
  const years = useQuery({
    queryKey: ['financial-years'],
    queryFn: () => identityRequest<Year[]>('/reporting/financial-years'),
  });
  const selectedYear = context?.financial_year?.id ?? '';
  const [yearId, setYearId] = useState('');
  const [periodId, setPeriodId] = useState('');
  const effectiveYear = yearId || selectedYear;
  const periods = useQuery({
    queryKey: ['periods', effectiveYear],
    queryFn: () =>
      identityRequest<Period[]>(
        `/reporting/periods?financial_year_id=${encodeURIComponent(effectiveYear)}`,
      ),
    enabled: Boolean(effectiveYear),
  });
  useEffect(() => {
    setYearId(selectedYear);
    setPeriodId(context?.reporting_period?.id ?? '');
  }, [selectedYear, context?.reporting_period?.id]);
  async function updateContext(nextYear: string, nextPeriod: string) {
    setYearId(nextYear);
    setPeriodId(nextPeriod);
    if (!nextYear || !nextPeriod) return;
    await identityRequest('/reporting/context', {
      method: 'PUT',
      body: { financial_year_id: nextYear, reporting_period_id: nextPeriod },
      csrfToken: session?.csrf_token,
    });
    await client.invalidateQueries({ queryKey: ['reporting-context'] });
  }
  return (
    <div className="reporting-context" aria-label="Reporting context">
      <CalendarDays size={16} aria-hidden="true" />
      <select
        aria-label="Financial year"
        value={yearId}
        disabled={!years.data?.length}
        onChange={(event) => {
          setYearId(event.currentTarget.value);
          setPeriodId('');
        }}
      >
        <option value="">{years.isPending ? 'Loading years…' : 'Financial year'}</option>
        {years.data?.map((year) => (
          <option key={year.id} value={year.id}>
            {year.label}
          </option>
        ))}
      </select>
      <select
        aria-label="Reporting period"
        value={periodId}
        disabled={!yearId || !periods.data?.length}
        onChange={(event) => void updateContext(yearId, event.currentTarget.value)}
      >
        <option value="">Period</option>
        {periods.data?.map((period) => (
          <option key={period.id} value={period.id}>
            {period.label}
          </option>
        ))}
      </select>
      <span className="dataset-version" aria-label="Dataset version unavailable">
        Version unavailable
      </span>
    </div>
  );
}

export function DataLabShell() {
  const { session, logout } = useIdentity();
  const { setTheme } = useTheme();
  const queryClient = useQueryClient();
  const location = useLocation();
  const lastRecentRoute = useRef('');
  const [searchOpen, setSearchOpen] = useState(false);
  const navigation = useQuery({
    queryKey: ['navigation'],
    queryFn: () => identityRequest<{ items: NavigationItem[] }>('/navigation'),
  });
  const profile = useQuery({
    queryKey: ['profile'],
    queryFn: () =>
      identityRequest<{
        display_name: string;
        email: string;
        roles: string[];
        active_role: string | null;
      }>('/me/profile'),
  });
  const reporting = useQuery({
    queryKey: ['reporting-context'],
    queryFn: () => identityRequest<ReportingContext>('/reporting/context'),
  });
  const preferences = useQuery({
    queryKey: ['preferences'],
    queryFn: () =>
      identityRequest<{
        theme: Theme;
        text_size: number;
        reduced_motion: boolean;
        colour_blind_safe: boolean;
      }>('/me/preferences'),
  });
  const roleContexts = useQuery({
    queryKey: ['role-contexts'],
    queryFn: () => identityRequest<RoleContext[]>('/me/role-contexts'),
  });
  const permissionSet = useQuery({
    queryKey: ['permissions'],
    queryFn: () => identityRequest<PermissionSet>('/me/permissions'),
  });
  const navItems = useMemo(() => navigation.data?.items ?? [], [navigation.data?.items]);
  const displayName = profile.data?.display_name ?? session?.display_name ?? 'Account';
  const initials = displayName
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase();

  useEffect(() => {
    if (!preferences.data) return;
    setTheme(preferences.data.theme);
    document.documentElement.style.fontSize = `${preferences.data.text_size}%`;
    document.documentElement.dataset.reducedMotion = String(preferences.data.reduced_motion);
    document.documentElement.dataset.colourBlindSafe = String(preferences.data.colour_blind_safe);
  }, [preferences.data, setTheme]);
  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setSearchOpen(true);
      }
      if (event.key === 'Escape') setSearchOpen(false);
    }
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, []);
  useEffect(() => {
    const current = flattenNavigation(navItems).find((item) => item.route === location.pathname);
    if (!current) return;
    const recentRoute = `${location.pathname}:${current.id}`;
    if (lastRecentRoute.current === recentRoute) return;
    lastRecentRoute.current = recentRoute;
    void identityRequest(`/me/recent-items/${current.id}`, {
      method: 'POST',
      csrfToken: session?.csrf_token,
    })
      .then(() => queryClient.invalidateQueries({ queryKey: ['workspace'] }))
      .catch(() => undefined);
  }, [location.pathname, navItems, session?.csrf_token, queryClient]);

  const permissions = permissionSet.data?.permissions ?? [];
  const createItems = [
    ...(permissions.includes('datasets:upload')
      ? [
          {
            id: 'upload',
            label: 'Upload dataset',
            onSelect: () => {
              window.location.assign('/catalogue/upload?step=1');
            },
            icon: Upload,
            disabled: false,
          },
        ]
      : []),
    ...(permissions.includes('analysis:create')
      ? [
          {
            id: 'analysis',
            label: 'New analysis · later phase',
            onSelect: () => {
              window.location.assign('/analytics');
            },
            icon: ChartNoAxesCombined,
            disabled: true,
            disabledReason: 'The analytics workbench is planned for a later phase',
          },
        ]
      : []),
    ...(permissions.includes('dashboards:create')
      ? [
          {
            id: 'dashboard',
            label: 'New dashboard · later phase',
            onSelect: () => {
              window.location.assign('/dashboards/build');
            },
            icon: LayoutDashboard,
            disabled: true,
            disabledReason: 'Dashboard authoring is planned for a later phase',
          },
        ]
      : []),
    ...(permissions.includes('experiments:create')
      ? [
          {
            id: 'experiment',
            label: 'New experiment · later phase',
            onSelect: () => {
              window.location.assign('/experiments');
            },
            icon: FlaskConical,
            disabled: true,
            disabledReason: 'The Experiment Lab is planned for a later phase',
          },
        ]
      : []),
    ...(permissions.includes('performance:edit')
      ? [
          {
            id: 'report',
            label: 'New narrative report · later phase',
            onSelect: () => {
              window.location.assign('/performance/reports');
            },
            icon: FileText,
            disabled: true,
            disabledReason: 'Narrative reporting is planned for a later phase',
          },
        ]
      : []),
    ...(permissions.includes('incidents:report')
      ? [
          {
            id: 'incident',
            label: 'Report a data incident · later phase',
            onSelect: () => {
              window.location.assign('/administration/incidents');
            },
            icon: Shield,
            disabled: true,
            disabledReason: 'Incident intake will be available in a later phase',
          },
        ]
      : []),
  ];

  const sidebar = <NavigationTree items={navItems} />;
  const breadcrumbs = (
    <nav className="shell-breadcrumbs" aria-label="Breadcrumb">
      <Link to="/">Data Lab</Link>
      <span aria-hidden="true">/</span>
      <span>
        {location.pathname === '/'
          ? 'My workspace'
          : location.pathname.split('/').filter(Boolean).at(-1)?.replaceAll('-', ' ')}
      </span>
    </nav>
  );
  const globalSearch = (
    <Button
      className="shell-search-trigger"
      variant="secondary"
      onClick={() => setSearchOpen(true)}
      startIcon={<Search size={16} />}
      endIcon={<kbd>Ctrl K</kbd>}
    >
      Search
    </Button>
  );
  async function changeRole(roleId: string | null) {
    await identityRequest('/me/role-context', {
      method: 'PATCH',
      body: { role_id: roleId },
      csrfToken: session?.csrf_token,
    });
    await queryClient.clear();
    window.location.assign('/');
  }
  const userMenu = (
    <details className="shell-popover user-popover">
      <summary aria-label="User menu">
        <span className="user-avatar">{initials || <UserRound size={16} />}</span>
        <span className="user-name">{displayName}</span>
        <ChevronDown size={14} />
      </summary>
      <section className="popover-panel user-panel">
        <header>
          <strong>{displayName}</strong>
          <span>{profile.data?.email}</span>
          <small>{profile.data?.active_role ?? profile.data?.roles.join(' · ')}</small>
        </header>
        {roleContexts.data && roleContexts.data.length > 1 && (
          <div className="role-context-menu">
            <span>Role context</span>
            <button
              aria-pressed={!roleContexts.data.some((role) => role.active)}
              onClick={() => void changeRole(null)}
            >
              All assigned roles
            </button>
            {roleContexts.data.map((role) => (
              <button
                key={role.id}
                aria-pressed={role.active}
                onClick={() => void changeRole(role.id)}
              >
                {role.name}
                {role.active ? ' · active' : ''}
              </button>
            ))}
          </div>
        )}
        <Link to="/settings/profile">
          <UserRound size={16} /> Profile and preferences
        </Link>
        <Link to="/settings/security">
          <Shield size={16} /> Security and access
        </Link>
        <Link to="/help">
          <CircleHelp size={16} /> Help and keyboard shortcuts
        </Link>
        <button
          onClick={() => {
            void logout();
            void queryClient.clear();
          }}
        >
          <LogOut size={16} /> Sign out
        </button>
      </section>
    </details>
  );
  const mobileItems = quickMobile.filter((item) => navItems.some((entry) => entry.id === item.id));
  const moreItems = navItems.filter((item) => !quickMobile.some((quick) => quick.id === item.id));
  const mobileNavigation = (
    <nav className="mobile-bottom-nav" aria-label="Primary mobile navigation">
      {mobileItems.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink key={item.id} to={item.route} end={item.route === '/'}>
            <Icon size={18} />
            <span>{item.label}</span>
          </NavLink>
        );
      })}
      {moreItems.length > 0 && (
        <details className="mobile-more">
          <summary>
            <Menu size={18} />
            <span>More</span>
          </summary>
          <div className="mobile-more-panel">
            {moreItems.map((item) => (
              <Link key={item.id} to={item.route}>
                {item.label}
              </Link>
            ))}
          </div>
        </details>
      )}
    </nav>
  );

  return (
    <>
      <ReportingContextProvider
        value={
          reporting.data ?? { financial_year: null, reporting_period: null, status: 'loading' }
        }
      >
        <AppShell
          slots={{
            sidebar,
            breadcrumbs,
            globalSearch,
            createMenu:
              createItems.length > 0 ? (
                <DropdownMenu
                  label="Create"
                  align="start"
                  trigger={
                    <Button variant="gold" startIcon={<Plus size={15} />}>
                      Create
                    </Button>
                  }
                  items={createItems}
                />
              ) : undefined,
            periodSelector: <ReportingSelector context={reporting.data} />,
            notifications: <NotificationsMenu />,
            userMenu,
            mobileNavigation,
            themeControl: (
              <ThemeSwitcher
                label="Theme"
                onChange={(theme) => {
                  void identityRequest('/me/preferences', {
                    method: 'PATCH',
                    body: { theme },
                    csrfToken: session?.csrf_token,
                  })
                    .then(() => queryClient.invalidateQueries({ queryKey: ['preferences'] }))
                    .catch(() => undefined);
                }}
              />
            ),
          }}
        />
      </ReportingContextProvider>
      <SearchPalette open={searchOpen} onOpenChange={setSearchOpen} />
      <SessionTimeoutNotice />
    </>
  );
}

export function WorkspacePage() {
  const workspace = useQuery({
    queryKey: ['workspace'],
    queryFn: () => identityRequest<WorkspaceSummary>('/workspace/summary'),
  });
  const { session } = useIdentity();
  const queryClient = useQueryClient();
  const [error, setError] = useState('');
  async function toggleFavourite(item: NavigationItem, saved: boolean) {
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
      <main className="workspace-page">
        <p role="status">Loading your workspace…</p>
      </main>
    );
  if (workspace.error || !workspace.data)
    return (
      <main className="workspace-page">
        <h1>Workspace unavailable</h1>
        <p>Your role-specific workspace could not be loaded.</p>
        <Button variant="secondary" onClick={() => void workspace.refetch()}>
          Retry
        </Button>
      </main>
    );
  const data = workspace.data;
  return (
    <main className="workspace-page">
      <header className="workspace-heading">
        <div>
          <p className="workspace-eyebrow">S-03 · PERSONAL WORKSPACE</p>
          <h1>Welcome, {data.display_name.split(' ')[0]}</h1>
          <p>Your CHIETA Data Lab workspace is ready.</p>
        </div>
        <span className="workspace-role">
          <UserRound size={15} />
          {data.active_role ?? data.roles.join(' · ')}
        </span>
      </header>
      <section className="workspace-section">
        <div className="workspace-section-heading">
          <div>
            <p className="workspace-eyebrow">YOUR ACCESS</p>
            <h2>Quick access</h2>
          </div>
          <span>{data.quick_actions.length} permitted resources</span>
        </div>
        {data.quick_actions.length ? (
          <div className="workspace-action-grid">
            {data.quick_actions.slice(0, 8).map((item) => {
              const Icon = iconMap[item.icon] ?? Boxes;
              const saved = data.favourites.some((entry) => entry.id === item.id);
              return (
                <article className="workspace-action-card" key={item.id}>
                  <Link to={item.route}>
                    <span className="workspace-action-icon">
                      <Icon size={19} />
                    </span>
                    <span>
                      <strong>{item.label}</strong>
                      <small>
                        {item.status === 'planned' ? 'Planned for a later phase' : item.screen_id}
                      </small>
                    </span>
                  </Link>
                  <button
                    className="favourite-button"
                    aria-label={`${saved ? 'Remove' : 'Add'} ${item.label} ${saved ? 'from' : 'to'} favourites`}
                    aria-pressed={saved}
                    onClick={() => void toggleFavourite(item, saved)}
                  >
                    <Star size={17} fill={saved ? 'currentColor' : 'none'} />
                  </button>
                </article>
              );
            })}
          </div>
        ) : (
          <div className="workspace-empty">
            <Boxes size={22} />
            <p>No quick actions are assigned to your role yet.</p>
          </div>
        )}
      </section>
      <div className="workspace-columns">
        <section className="workspace-panel">
          <div className="workspace-section-heading">
            <div>
              <p className="workspace-eyebrow">YOUR WORK</p>
              <h2>Tasks and approvals</h2>
            </div>
          </div>
          <div className="workspace-empty">
            <Check size={21} />
            <p>No assigned tasks or approvals are available.</p>
            <small>Task workflows will appear here when configured.</small>
          </div>
        </section>
        <section className="workspace-panel">
          <div className="workspace-section-heading">
            <div>
              <p className="workspace-eyebrow">PICK UP WHERE YOU LEFT OFF</p>
              <h2>Recent items</h2>
            </div>
          </div>
          {data.recent_items.length ? (
            <ul className="workspace-link-list">
              {data.recent_items.map((item) => (
                <li key={item.id}>
                  <Link to={item.route}>
                    {item.label}
                    <small>{item.screen_id}</small>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <div className="workspace-empty">
              <FileText size={21} />
              <p>Resources you open will appear here.</p>
            </div>
          )}
        </section>
      </div>
      {error && (
        <p className="identity-alert" role="alert">
          {error}
        </p>
      )}
      <p className="workspace-footnote">
        No operational counts or performance values are shown until verified CHIETA data sources are
        connected.
      </p>
    </main>
  );
}

export function PlannedModulePage() {
  const location = useLocation();
  const access = useQuery({
    queryKey: ['navigation-access', location.pathname],
    queryFn: () =>
      identityRequest<{ permitted: boolean; item: NavigationItem }>(
        `/navigation/access?path=${encodeURIComponent(location.pathname)}`,
      ),
  });
  const title =
    location.pathname.split('/').filter(Boolean).at(-1)?.replaceAll('-', ' ') || 'Workspace';
  if (access.isPending)
    return (
      <main className="workspace-page">
        <p role="status">Checking your access…</p>
      </main>
    );
  if (access.error)
    return (
      <main className="workspace-page">
        <header className="workspace-heading">
          <div>
            <p className="workspace-eyebrow">ACCESS CONTROL</p>
            <h1>Page unavailable</h1>
            <p>This page is not included in your active role context.</p>
          </div>
        </header>
        <section className="workspace-panel planned-panel">
          <Shield size={26} />
          <h2>Access is restricted</h2>
          <p>Switch to an assigned role with access or return to your workspace.</p>
          <Link to="/">Return to My workspace</Link>
        </section>
      </main>
    );
  return (
    <main className="workspace-page">
      <header className="workspace-heading">
        <div>
          <p className="workspace-eyebrow">{access.data.item.screen_id} · APPLICATION FOUNDATION</p>
          <h1>{access.data.item.label || title}</h1>
          <p>This module is reserved for a later delivery phase.</p>
        </div>
      </header>
      <section className="workspace-panel planned-panel">
        <Boxes size={26} />
        <h2>Module not yet available</h2>
        <p>
          Navigation is visible according to your role. This module has no business data or workflow
          in Phase 2.
        </p>
        <Link to="/">Return to My workspace</Link>
      </section>
    </main>
  );
}
