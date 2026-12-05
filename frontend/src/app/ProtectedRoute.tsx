import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useIdentity } from './providers/IdentityProvider';

export function ProtectedRoute() {
  const { status, error, reload } = useIdentity();
  const location = useLocation();
  if (status === 'loading') return <div className="auth-loading" role="status">Checking your session…</div>;
  if (status === 'unavailable') {
    return (
      <main className="auth-loading">
        <section className="auth-card">
          <h1>Sign-in service unavailable</h1>
          <p>{error}</p>
          <button className="auth-primary" onClick={() => void reload()}>Retry connection</button>
        </section>
      </main>
    );
  }
  if (status === 'anonymous') return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (status === 'mfa_required') return <Navigate to="/login/mfa" replace />;
  if (status === 'mfa_setup_required') return <Navigate to="/settings/security/mfa-setup" replace />;
  if (status === 'onboarding_required') return <Navigate to="/onboarding" replace />;
  return <Outlet />;
}

export function PendingMfaRoute({ children, allowAuthenticated = false }: { children: React.ReactNode; allowAuthenticated?: boolean }) {
  const { status } = useIdentity();
  if (status === 'loading') return <div className="auth-loading" role="status">Checking your session…</div>;
  if (status === 'anonymous' || status === 'unavailable') return <Navigate to="/login" replace />;
  if (status === 'authenticated' && !allowAuthenticated) return <Navigate to="/" replace />;
  if (status === 'onboarding_required') return <Navigate to="/onboarding" replace />;
  return children;
}
