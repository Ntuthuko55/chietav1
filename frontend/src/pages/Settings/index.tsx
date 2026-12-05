import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, Check, CircleAlert, Shield, SlidersHorizontal, UserRound } from 'lucide-react';
import { identityRequest, IdentityError } from '../../api/client/identity';
import { Button } from '../../components/buttons';
import { Input, Select, Switch } from '../../components/forms';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { useTheme, themes, themeLabels, type Theme } from '../../design/theme';

interface Profile {
  email: string;
  display_name: string;
  department: string | null;
  roles: string[];
  active_role: string | null;
  must_change_password: boolean;
  onboarding_required: boolean;
  mfa_enabled: boolean;
  account_status: string;
}
interface Preferences {
  theme: Theme; text_size: 100 | 125 | 150; number_format: string; date_format: string; language: string;
  reduced_motion: boolean; colour_blind_safe: boolean; default_landing_page: string;
  reporting_year_id: string | null; reporting_period_id: string | null;
}
interface TrustedDevice { id: string; created_at: string; expires_at: string; current_device: boolean }

export function ProfileSettingsPage({ security = false }: { security?: boolean }) {
  const { session } = useIdentity();
  const { setTheme } = useTheme();
  const client = useQueryClient();
  const profile = useQuery({ queryKey: ['profile'], queryFn: () => identityRequest<Profile>('/me/profile') });
  const preferences = useQuery({ queryKey: ['preferences'], queryFn: () => identityRequest<Preferences>('/me/preferences') });
  const devices = useQuery({ queryKey: ['trusted-devices'], queryFn: () => identityRequest<TrustedDevice[]>('/me/trusted-devices'), enabled: security });
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');

  async function updatePreference(value: Partial<Preferences>) {
    setNotice(''); setError(''); setBusy(true);
    try {
      const updated = await identityRequest<Preferences>('/me/preferences', {
        method: 'PATCH', body: value, csrfToken: session?.csrf_token,
      });
      setTheme(updated.theme);
      await client.invalidateQueries({ queryKey: ['preferences'] });
      setNotice('Your preferences have been saved.');
    } catch (cause) {
      setError(cause instanceof IdentityError ? cause.message : 'Your preference could not be saved.');
    } finally { setBusy(false); }
  }

  async function savePassword(event: React.FormEvent) {
    event.preventDefault(); setNotice(''); setError(''); setBusy(true);
    try {
      await identityRequest('/me/password', {
        method: 'POST', body: { current_password: currentPassword, new_password: newPassword, confirm_password: newPassword }, csrfToken: session?.csrf_token,
      });
      setCurrentPassword(''); setNewPassword(''); setNotice('Your password has been updated.');
      await client.invalidateQueries({ queryKey: ['profile'] });
    } catch (cause) {
      setError(cause instanceof IdentityError ? cause.message : 'Your password could not be updated.');
    } finally { setBusy(false); }
  }

  async function revokeDevice(device: TrustedDevice) {
    setError('');
    try {
      await identityRequest(`/me/trusted-devices/${device.id}`, { method: 'DELETE', csrfToken: session?.csrf_token });
      await client.invalidateQueries({ queryKey: ['trusted-devices'] });
      setNotice(device.current_device ? 'This device is no longer trusted.' : 'The trusted device was revoked.');
    } catch (cause) {
      setError(cause instanceof IdentityError ? cause.message : 'The trusted device could not be revoked.');
    }
  }

  if (profile.isPending || preferences.isPending) return <main className="workspace-page"><p role="status">Loading account settings…</p></main>;
  if (!profile.data || !preferences.data) return <main className="workspace-page"><h1>Settings unavailable</h1><p>Account preferences could not be loaded.</p><Button variant="secondary" onClick={() => { void profile.refetch(); void preferences.refetch(); }}>Retry</Button></main>;
  const user = profile.data;
  const saved = preferences.data;
  return <main className="workspace-page settings-page">
    <header className="workspace-heading"><div><p className="workspace-eyebrow">A-05 · USER ACCOUNT</p><h1>{security ? 'Security and access' : 'Profile and preferences'}</h1><p>Manage your account details and personal Data Lab experience.</p></div></header>
    <nav className="settings-tabs" aria-label="Account settings"><Link aria-current={!security ? 'page' : undefined} to="/settings/profile"><UserRound size={16} /> Profile and preferences</Link><Link aria-current={security ? 'page' : undefined} to="/settings/security"><Shield size={16} /> Security and access</Link></nav>
    {notice && <p className="settings-notice" role="status"><Check size={17} />{notice}</p>}
    {error && <p className="identity-alert" role="alert">{error}</p>}
    {!security ? <div className="settings-grid">
      <section className="workspace-panel settings-card"><header><span className="settings-icon"><UserRound size={18} /></span><div><h2>Profile</h2><p>Your provisioned account information.</p></div></header>
        <dl className="profile-definition"><div><dt>Name</dt><dd>{user.display_name}</dd></div><div><dt>Work email</dt><dd>{user.email}</dd></div><div><dt>Department</dt><dd>{user.department ?? 'Not provided'}</dd></div><div><dt>Assigned roles</dt><dd>{user.roles.length ? user.roles.join(', ') : 'No roles assigned'}</dd></div><div><dt>Active role context</dt><dd>{user.active_role ?? 'Combined assigned permissions'}</dd></div><div><dt>Account status</dt><dd><span className="status-pill">{user.account_status}</span></dd></div></dl>
      </section>
      <section className="workspace-panel settings-card"><header><span className="settings-icon"><SlidersHorizontal size={18} /></span><div><h2>Appearance and accessibility</h2><p>These preferences are saved to your account.</p></div></header>
        <Select label="Colour theme" value={saved.theme} onValueChange={(value) => void updatePreference({ theme: value as Theme })} options={themes.map((theme) => ({ value: theme, label: themeLabels[theme] }))} />
        <Select label="Text size" value={String(saved.text_size)} onValueChange={(value) => void updatePreference({ text_size: Number(value) as Preferences['text_size'] })} options={[100, 125, 150].map((size) => ({ value: String(size), label: `${size}%` }))} />
        <Switch label="Reduce motion" checked={saved.reduced_motion} disabled={busy} onCheckedChange={(checked) => void updatePreference({ reduced_motion: checked })} />
        <Switch label="Colour-blind safe charts" checked={saved.colour_blind_safe} disabled={busy} onCheckedChange={(checked) => void updatePreference({ colour_blind_safe: checked })} />
        <Select label="Language" value={saved.language} onValueChange={(value) => void updatePreference({ language: value })} options={[{ value: 'en-ZA', label: 'English (South Africa)' }, { value: 'af-ZA', label: 'Afrikaans' }, { value: 'zu-ZA', label: 'isiZulu' }, { value: 'st-ZA', label: 'Sesotho' }]} />
        <Select label="Date format" value={saved.date_format} onValueChange={(value) => void updatePreference({ date_format: value })} options={[{ value: 'yyyy-MM-dd', label: '2026-12-01' }, { value: 'dd MMM yyyy', label: '01 Dec 2026' }, { value: 'dd/MM/yyyy', label: '01/12/2026' }]} />
      </section>
      <section className="workspace-panel settings-card"><header><span className="settings-icon"><Bell size={18} /></span><div><h2>Notifications</h2><p>Choose how in-app notifications appear.</p></div></header><p>Security alerts are always delivered in the application. Email and SMS delivery are not configured.</p><Link className="settings-action-link" to="/notifications">Open notifications and delivery preferences</Link></section>
      <section className="workspace-panel settings-card"><header><span className="settings-icon"><SlidersHorizontal size={18} /></span><div><h2>Workspace defaults</h2><p>Choose where to start and how values appear.</p></div></header>
        <Select label="Default landing page" value={saved.default_landing_page} onValueChange={(value) => void updatePreference({ default_landing_page: value })} options={[{ value: '/', label: 'My workspace' }, { value: '/data-catalogue', label: 'Data Catalogue' }, { value: '/performance', label: 'Performance Intelligence' }, { value: '/dashboards', label: 'Dashboards' }]} />
        <Select label="Number format" value={saved.number_format} onValueChange={(value) => void updatePreference({ number_format: value })} options={[{ value: 'en-ZA', label: 'South Africa (1 234,56)' }, { value: 'en-US', label: 'United States (1,234.56)' }]} />
      </section>
    </div> : <div className="settings-grid">
      <section className="workspace-panel settings-card"><header><span className="settings-icon"><Shield size={18} /></span><div><h2>Authentication</h2><p>Signed in as {user.email}</p></div></header>
        <dl className="profile-definition"><div><dt>Multi-factor authentication</dt><dd>{user.mfa_enabled ? 'Authenticator enabled' : 'Not enabled'}</dd></div><div><dt>Session controls</dt><dd>30-minute inactivity · 12-hour maximum</dd></div><div><dt>Sign-in method</dt><dd>Session-managed CHIETA Data Lab account</dd></div></dl>
        {!user.mfa_enabled && <Link className="settings-action-link" to="/settings/security/mfa-setup">Set up an authenticator</Link>}
        <p className="identity-hint">SMS verification and trusted-device options are unavailable. Administrators must verify with an authenticator at each sign-in.</p>
      </section>
      <section className="workspace-panel settings-card"><header><span className="settings-icon"><Shield size={18} /></span><div><h2>Change password</h2><p>Choose a password you have not used recently.</p></div></header>
        <form className="settings-password-form" onSubmit={(event) => void savePassword(event)}><Input label="Current password" type="password" autoComplete="current-password" value={currentPassword} onChange={(event) => setCurrentPassword(event.currentTarget.value)} required /><Input label="New password" type="password" autoComplete="new-password" value={newPassword} onChange={(event) => setNewPassword(event.currentTarget.value)} minLength={12} required hint="At least 12 characters with upper and lower case, a number and a symbol." /><Button type="submit" loading={busy} disabled={newPassword.length < 12}>Update password</Button></form>
      </section>
      <section className="workspace-panel settings-card"><header><span className="settings-icon"><Shield size={18} /></span><div><h2>Remembered devices</h2><p>Review devices that can skip MFA where your role permits it.</p></div></header>
        {devices.isPending ? <p role="status">Loading trusted devices…</p> : devices.data?.length ? <ul className="trusted-device-list">{devices.data.map((device) => <li key={device.id}><div><strong>{device.current_device ? 'This device' : 'Other device'}</strong><span>Added {new Date(device.created_at).toLocaleDateString('en-ZA')} · expires {new Date(device.expires_at).toLocaleDateString('en-ZA')}</span></div><Button variant="secondary" size="small" onClick={() => void revokeDevice(device)}>Revoke</Button></li>)}</ul> : <p>No devices are currently remembered.</p>}
      </section>
      <section className="workspace-panel settings-card"><header><span className="settings-icon"><CircleAlert size={18} /></span><div><h2>My data purposes</h2><p>Dataset-specific authorisations associated with your access.</p></div></header><p>No dataset-specific purposes have been assigned yet. Access remains limited by your permissions.</p><Link className="settings-action-link" to="/help">Read access guidance</Link></section>
    </div>}
  </main>;
}

interface NotificationItem { id: string; category: string; title: string; body: string; route: string | null; read_at: string | null; created_at: string }
interface NotificationResponse { items: NotificationItem[]; unread_count: number; limit: number; offset: number }
interface NotificationPreference { category: string; in_app_enabled: boolean; email_enabled: boolean; digest_frequency: string; email_delivery_available: boolean; mandatory: boolean }

export function NotificationCentrePage() {
  const { session } = useIdentity();
  const client = useQueryClient();
  const [category, setCategory] = useState('all');
  const notifications = useQuery({ queryKey: ['notification-centre', category], queryFn: () => identityRequest<NotificationResponse>(`/notifications?limit=50${category === 'all' ? '' : `&category=${encodeURIComponent(category)}`}`) });
  const preferences = useQuery({ queryKey: ['notification-preferences'], queryFn: () => identityRequest<NotificationPreference[]>('/me/notification-preferences') });
  const [error, setError] = useState('');

  async function mark(id: string, read: boolean) {
    try {
      await identityRequest(`/notifications/${id}`, { method: 'PATCH', body: { read }, csrfToken: session?.csrf_token });
      await client.invalidateQueries({ queryKey: ['notification-centre'] });
      await client.invalidateQueries({ queryKey: ['notifications'] });
    } catch { setError('Notification state could not be updated.'); }
  }
  async function markAll() {
    try {
      await identityRequest('/notifications/read-all', { method: 'POST', csrfToken: session?.csrf_token });
      await client.invalidateQueries({ queryKey: ['notification-centre'] });
      await client.invalidateQueries({ queryKey: ['notifications'] });
    } catch { setError('Notifications could not be marked as read.'); }
  }
  async function savePreference(value: NotificationPreference) {
    setError('');
    try {
      await identityRequest('/me/notification-preferences', { method: 'PUT', body: { ...value, email_enabled: false }, csrfToken: session?.csrf_token });
      await client.invalidateQueries({ queryKey: ['notification-preferences'] });
    } catch (cause) { setError(cause instanceof IdentityError ? cause.message : 'The preference could not be saved.'); }
  }

  return <main className="workspace-page settings-page">
    <header className="workspace-heading"><div><p className="workspace-eyebrow">S-08 · NOTIFICATION CENTRE</p><h1>Notifications</h1><p>Review security and application messages.</p></div><Button variant="secondary" onClick={() => void markAll()} disabled={!notifications.data?.unread_count}>Mark all as read</Button></header>
    {error && <p className="identity-alert" role="alert">{error}</p>}
    <div className="notification-workspace-grid">
      <section className="workspace-panel"><div className="notification-filter-row"><label htmlFor="notification-category">Category</label><select id="notification-category" className="ds-input" value={category} onChange={(event) => setCategory(event.currentTarget.value)}><option value="all">All notifications</option><option value="security">Security</option><option value="validation">Validation</option><option value="authorisation">Authorisation</option><option value="review">Review and approval</option><option value="sharing">Sharing</option><option value="system">System</option></select><span>{notifications.data?.unread_count ?? 0} unread</span></div>
        {notifications.isPending ? <p role="status" className="workspace-empty">Loading notifications…</p> : notifications.error ? <p role="alert" className="identity-alert">Notifications could not be loaded.</p> : notifications.data?.items.length ? <ul className="notification-list">{notifications.data.items.map((item) => <li key={item.id} data-unread={!item.read_at || undefined}><div className="notification-list-icon"><Bell size={17} /></div><div className="notification-list-content"><span className="notification-category">{item.category}</span><h2>{item.title}</h2><p>{item.body}</p><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString('en-ZA')}</time></div><button onClick={() => void mark(item.id, !item.read_at)}>{item.read_at ? 'Mark unread' : 'Mark read'}</button></li>)}</ul> : <div className="workspace-empty"><Bell size={23} /><p>You have no notifications in this category.</p></div>}
      </section>
      <section className="workspace-panel notification-preferences"><header><span className="settings-icon"><Bell size={18} /></span><div><h2>Delivery preferences</h2><p>Manage in-app categories.</p></div></header>
        {preferences.isPending ? <p role="status">Loading preferences…</p> : preferences.data?.map((preference) => <div className="notification-preference" key={preference.category}><Switch label={preference.category.charAt(0).toUpperCase() + preference.category.slice(1)} checked={preference.in_app_enabled} disabled={preference.mandatory} onCheckedChange={(checked) => void savePreference({ ...preference, in_app_enabled: checked })} />{preference.mandatory && <small>Required</small>}</div>)}
        <p className="identity-hint">Email and push delivery are not configured. Security notifications remain enabled in the app.</p>
      </section>
    </div>
  </main>;
}
