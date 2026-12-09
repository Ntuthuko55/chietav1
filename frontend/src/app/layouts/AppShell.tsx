import { House, PanelTop } from 'lucide-react';
import { useEffect, useRef } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, NavLink, Outlet, useNavigation } from 'react-router-dom';
import { ThemeSwitcher } from '../../components/navigation';
import { ChietaLogo } from '../../components/branding/ChietaLogo';
import { environment } from '../../config/environment';

interface ShellSlots {
  sidebar?: ReactNode;
  breadcrumbs?: ReactNode;
  globalSearch?: ReactNode;
  periodSelector?: ReactNode;
  notifications?: ReactNode;
  userMenu?: ReactNode;
  mobileNavigation?: ReactNode;
  themeControl?: ReactNode;
  createMenu?: ReactNode;
}

export function AppShell({ slots = {} }: { slots?: ShellSlots }) {
  const { t } = useTranslation();
  const main = useRef<HTMLElement>(null);
  const navigation = useNavigation();

  useEffect(() => {
    function handleShortcut(event: KeyboardEvent) {
      if (
        event.altKey &&
        !event.ctrlKey &&
        !event.metaKey &&
        !event.shiftKey &&
        event.code === 'Digit1'
      ) {
        event.preventDefault();
        main.current?.focus();
      }
    }
    window.addEventListener('keydown', handleShortcut);
    return () => window.removeEventListener('keydown', handleShortcut);
  }, []);

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content" onClick={() => main.current?.focus()}>
        {t('skip')}
      </a>
      <aside className="shell-sidebar">
        <Link className="shell-brand" to="/" aria-label={t('product')}>
          <ChietaLogo sidebar decorative />
          <span className="shell-wordmark" aria-hidden="true">
            <small>DATA LAB</small>
          </span>
        </Link>
        <nav className="shell-nav" aria-label="Workspace">
          {slots.sidebar ?? (
            <NavLink end to="/" className="shell-nav-link" aria-label={t('developmentHome')}>
              <House size={16} aria-hidden="true" />
              <span>{t('developmentHome')}</span>
            </NavLink>
          )}
        </nav>
        <div className="shell-sidebar-footer" aria-hidden="true">
          <PanelTop size={14} />
          <span>{t('phase')}</span>
        </div>
      </aside>
      <div className="shell-frame">
        <header className="shell-topbar">
          <div className="shell-topbar-start">
            {slots.breadcrumbs ?? <span>{t('developmentHome')}</span>}
            {slots.globalSearch}
            {slots.createMenu}
          </div>
          <div className="shell-topbar-actions">
            {slots.periodSelector}
            {slots.notifications}
            {slots.userMenu}
            <span className="shell-environment">{environment.name}</span>
            {slots.themeControl ?? <ThemeSwitcher />}
          </div>
        </header>
        <main className="shell-main" id="main-content" tabIndex={-1} ref={main}>
          {navigation.state === 'loading' && (
            <p className="shell-route-loading" role="status" aria-live="polite">
              Loading page...
            </p>
          )}
          <Outlet />
        </main>
        {slots.mobileNavigation}
      </div>
    </div>
  );
}
