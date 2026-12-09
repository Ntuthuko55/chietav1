import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { PropsWithChildren } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  identityRequest,
  type AuthSession,
  type LoginResult,
  type SessionStatus,
} from '../../api/client/identity';

interface IdentityContextValue {
  session: AuthSession | null;
  status: SessionStatus | 'loading' | 'unavailable';
  error: string | null;
  reload: () => Promise<AuthSession | null>;
  login: (email: string, password: string, rememberDevice: boolean) => Promise<LoginResult>;
  verifyMfa: (code: string, recovery?: boolean) => Promise<LoginResult>;
  enrolMfa: (code?: string) => Promise<MfaEnrollment>;
  deferMfaSetup: () => Promise<LoginResult>;
  acknowledge: (policyId: string) => Promise<{ onboarding_required: boolean }>;
  changePassword: (currentPassword: string | undefined, newPassword: string) => Promise<void>;
  logout: () => Promise<void>;
}

interface MfaEnrollment {
  status: 'setup_required' | 'verified';
  otpauth_uri?: string | null;
  qr_svg?: string | null;
  recovery_codes?: string[] | null;
}

const IdentityContext = createContext<IdentityContextValue | null>(null);

export function IdentityProvider({ children }: PropsWithChildren) {
  const queryClient = useQueryClient();
  const [session, setSession] = useState<AuthSession | null>(null);
  const [status, setStatus] = useState<IdentityContextValue['status']>('loading');
  const [error, setError] = useState<string | null>(null);
  const sessionRequest = useRef<Promise<AuthSession | null> | null>(null);

  const reload = useCallback(async () => {
    if (!sessionRequest.current) {
      sessionRequest.current = (async () => {
        try {
          const result = await identityRequest<AuthSession>('/auth/session');
          setSession(result);
          setStatus(result.status);
          setError(null);
          return result;
        } catch {
          setSession(null);
          setStatus('unavailable');
          setError('The identity service is unavailable. Check the API and database, then retry.');
          return null;
        }
      })();
    }
    const request = sessionRequest.current;
    try {
      return await request;
    } finally {
      if (sessionRequest.current === request) sessionRequest.current = null;
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const login = useCallback(
    async (email: string, password: string, rememberDevice: boolean) => {
      const result = await identityRequest<LoginResult>('/auth/login', {
        method: 'POST',
        body: { email, password, remember_device: rememberDevice },
      });
      // Preserve the public capabilities response fetched on the sign-in page.
      // Clear private cached data so a previous account's results cannot leak
      // into the newly authenticated session.
      queryClient.removeQueries({
        predicate: (query) => query.queryKey[0] !== 'public-status',
      });
      await reload();
      return result;
    },
    [queryClient, reload],
  );

  const verifyMfa = useCallback(
    async (code: string, recovery = false) => {
      const result = await identityRequest<LoginResult>(
        recovery ? '/auth/mfa/recovery' : '/auth/mfa/verify',
        { method: 'POST', body: { code }, csrfToken: session?.csrf_token },
      );
      await reload();
      return result;
    },
    [reload, session?.csrf_token],
  );

  const enrolMfa = useCallback(
    async (code?: string) => {
      const result = await identityRequest<MfaEnrollment>('/auth/mfa/enrol', {
        method: 'POST',
        body: code ? { code } : {},
        csrfToken: session?.csrf_token,
      });
      if (!code || result.status === 'setup_required') await reload();
      return result;
    },
    [reload, session?.csrf_token],
  );

  const deferMfaSetup = useCallback(async () => {
    const result = await identityRequest<LoginResult>('/auth/mfa/defer', {
      method: 'POST',
      csrfToken: session?.csrf_token,
    });
    await reload();
    return result;
  }, [reload, session?.csrf_token]);

  const acknowledge = useCallback(
    async (policyId: string) => {
      const result = await identityRequest<{ onboarding_required: boolean }>(
        '/me/acknowledgements',
        {
          method: 'POST',
          body: { policy_id: policyId, acknowledged: true },
          csrfToken: session?.csrf_token,
        },
      );
      await reload();
      return result;
    },
    [reload, session?.csrf_token],
  );

  const changePassword = useCallback(
    async (currentPassword: string | undefined, newPassword: string) => {
      await identityRequest('/me/password', {
        method: 'POST',
        body: {
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: newPassword,
        },
        csrfToken: session?.csrf_token,
      });
      await reload();
    },
    [reload, session?.csrf_token],
  );

  const logout = useCallback(async () => {
    await identityRequest('/auth/logout', {
      method: 'POST',
      csrfToken: session?.csrf_token,
    }).catch(() => undefined);
    setSession(null);
    setStatus('anonymous');
    queryClient.clear();
    window.location.assign('/login');
  }, [queryClient, session?.csrf_token]);

  const value = useMemo(
    () => ({
      session,
      status,
      error,
      reload,
      login,
      verifyMfa,
      enrolMfa,
      deferMfaSetup,
      acknowledge,
      changePassword,
      logout,
    }),
    [session, status, error, reload, login, verifyMfa, enrolMfa, deferMfaSetup, acknowledge, changePassword, logout],
  );
  return <IdentityContext.Provider value={value}>{children}</IdentityContext.Provider>;
}

export function useIdentity() {
  const context = useContext(IdentityContext);
  if (!context) throw new Error('useIdentity requires an IdentityProvider.');
  return context;
}
