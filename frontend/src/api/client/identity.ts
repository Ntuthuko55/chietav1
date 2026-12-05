import { environment } from '../../config/environment';

export type SessionStatus =
  | 'anonymous'
  | 'mfa_required'
  | 'mfa_setup_required'
  | 'onboarding_required'
  | 'authenticated';

export interface AuthSession {
  status: SessionStatus;
  display_name?: string | null;
  roles: string[];
  csrf_token?: string | null;
  idle_expires_at?: string | null;
  absolute_expires_at?: string | null;
}

export interface LoginResult {
  status: Exclude<SessionStatus, 'anonymous'>;
  display_name: string;
  roles: string[];
  next_route: string;
  remember_device_available: boolean;
}

export class IdentityError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = 'IdentityError';
  }
}

export async function identityRequest<Data>(
  path: `/${string}`,
  options: { method?: string; body?: unknown; csrfToken?: string | null } = {},
): Promise<Data> {
  const response = await fetch(`${environment.apiBase}${path}`, {
    method: options.method ?? 'GET',
    credentials: 'include',
    cache: 'no-store',
    headers: {
      Accept: 'application/json, application/problem+json',
      ...(options.body === undefined ? {} : { 'Content-Type': 'application/json' }),
      ...(options.csrfToken ? { 'X-CSRF-Token': options.csrfToken } : {}),
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  const payload: unknown = await response.json().catch(() => undefined);
  if (!response.ok) {
    const record = typeof payload === 'object' && payload !== null ? payload : {};
    const detail = 'detail' in record ? record.detail : undefined;
    const nested = typeof detail === 'object' && detail !== null ? detail : {};
    const code =
      ('code' in record && typeof record.code === 'string' && record.code) ||
      ('code' in nested && typeof nested.code === 'string' && nested.code) ||
      'REQUEST_FAILED';
    const message =
      ('message' in nested && typeof nested.message === 'string' && nested.message) ||
      ('detail' in record && typeof record.detail === 'string' && record.detail) ||
      `The request could not be completed (${response.status}).`;
    throw new IdentityError(response.status, code, message);
  }
  return payload as Data;
}
