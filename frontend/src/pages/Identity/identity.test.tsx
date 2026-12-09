import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { AppProviders } from '../../app/providers/AppProviders';
import { LoginPage, MfaPage, MfaSetupPage } from './index';

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('A-01 sign-in', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('submits the remembered-device preference and follows the server route', async () => {
    const requests: Array<{ path: string; method: string; body?: string; credentials?: RequestCredentials }> = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input), window.location.origin).pathname;
      const method = init?.method ?? 'GET';
      requests.push({ path, method, body: init?.body as string | undefined, credentials: init?.credentials });
      if (path.endsWith('/status')) return jsonResponse({ capabilities: [{ name: 'authentication', status: 'development_only' }] });
      if (path.endsWith('/auth/session')) return jsonResponse({ status: 'anonymous', roles: [] });
      if (path.endsWith('/auth/login')) {
        return jsonResponse({
          status: 'mfa_setup_required',
          display_name: 'Test Analyst',
          roles: ['Analyst'],
          next_route: '/settings/security/mfa-setup',
          remember_device_available: true,
        });
      }
      return jsonResponse({ status: 'mfa_setup_required', roles: [] });
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    render(
      <AppProviders>
        <MemoryRouter initialEntries={['/login']}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="*" element={<p>Continue to authenticator setup</p>} />
          </Routes>
        </MemoryRouter>
      </AppProviders>,
    );

    await user.type(await screen.findByRole('textbox', { name: 'Work email' }), 'analyst@example.test');
    await user.type(screen.getByLabelText(/Password/), 'Unit-Test-Password-49!');
    const password = screen.getByLabelText(/^Password/, { selector: 'input' });
    expect(password).toHaveAttribute('type', 'password');
    await user.click(screen.getByRole('button', { name: 'Show password' }));
    expect(password).toHaveAttribute('type', 'text');
    expect(requests.some((request) => request.path.endsWith('/auth/login'))).toBe(false);
    await user.keyboard('{Enter}');
    expect(password).toHaveAttribute('type', 'password');
    expect(password).toHaveValue('Unit-Test-Password-49!');
    await user.click(screen.getByRole('checkbox', { name: 'Remember this device' }));
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByText('Continue to authenticator setup')).toBeInTheDocument();
    await waitFor(() => expect(requests.some((request) => request.path.endsWith('/auth/login'))).toBe(true));
    const loginRequest = requests.find((request) => request.path.endsWith('/auth/login'));
    expect(loginRequest?.method).toBe('POST');
    expect(loginRequest?.credentials).toBe('include');
    expect(JSON.parse(loginRequest?.body ?? '{}')).toMatchObject({
      email: 'analyst@example.test',
      password: 'Unit-Test-Password-49!',
      remember_device: true,
    });
  });

  it('accepts a pasted six-digit code and sends the CSRF token', async () => {
    const requests: Array<{ path: string; method: string; body?: string; headers?: HeadersInit }> = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input), window.location.origin).pathname;
      requests.push({ path, method: init?.method ?? 'GET', body: init?.body as string | undefined, headers: init?.headers });
      if (path.endsWith('/status')) return jsonResponse({ capabilities: [{ name: 'authentication', status: 'development_only' }] });
      if (path.endsWith('/auth/session')) {
        return jsonResponse({ status: 'mfa_required', roles: ['Analyst'], csrf_token: 'csrf-unit-test' });
      }
      if (path.endsWith('/auth/mfa/verify')) {
        return jsonResponse({ status: 'authenticated', display_name: 'Test Analyst', roles: ['Analyst'], next_route: '/' });
      }
      return jsonResponse({ status: 'authenticated', roles: [] });
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    render(
      <AppProviders>
        <MemoryRouter initialEntries={['/login/mfa']}>
          <Routes>
            <Route path="/login/mfa" element={<MfaPage />} />
            <Route path="*" element={<p>Workspace</p>} />
          </Routes>
        </MemoryRouter>
      </AppProviders>,
    );

    const firstDigit = await screen.findByRole('textbox', { name: 'Digit 1 of 6' });
    await user.click(firstDigit);
    await user.paste('123456');
    await user.click(screen.getByRole('button', { name: 'Verify and continue' }));

    expect(await screen.findByText('Workspace')).toBeInTheDocument();
    const verifyRequest = requests.find((request) => request.path.endsWith('/auth/mfa/verify'));
    expect(verifyRequest?.method).toBe('POST');
    expect(JSON.parse(verifyRequest?.body ?? '{}')).toEqual({ code: '123456' });
    expect(new Headers(verifyRequest?.headers).get('X-CSRF-Token')).toBe('csrf-unit-test');
  });

  it('lets a local user defer authenticator setup with a CSRF-protected request', async () => {
    const requests: Array<{ path: string; method: string; headers?: HeadersInit }> = [];
    let sessionRead = 0;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input), window.location.origin).pathname;
      requests.push({ path, method: init?.method ?? 'GET', headers: init?.headers });
      if (path.endsWith('/status')) return jsonResponse({ capabilities: [{ name: 'authentication', status: 'development_only' }] });
      if (path.endsWith('/auth/session')) {
        sessionRead += 1;
        return jsonResponse({
          status: sessionRead === 1 ? 'mfa_setup_required' : 'onboarding_required',
          roles: ['Data Owner'],
          csrf_token: 'csrf-unit-test',
        });
      }
      if (path.endsWith('/auth/mfa/defer')) {
        return jsonResponse({
          status: 'onboarding_required',
          display_name: 'Test Owner',
          roles: ['Data Owner'],
          next_route: '/onboarding',
          remember_device_available: false,
        });
      }
      return jsonResponse({ status: 'onboarding_required', roles: [] });
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    render(
      <AppProviders>
        <MemoryRouter initialEntries={['/settings/security/mfa-setup']}>
          <Routes>
            <Route path="/settings/security/mfa-setup" element={<MfaSetupPage />} />
            <Route path="/onboarding" element={<p>Continue onboarding</p>} />
          </Routes>
        </MemoryRouter>
      </AppProviders>,
    );

    await user.click(await screen.findByRole('button', { name: 'Set up later' }));
    expect(await screen.findByText('Continue onboarding')).toBeInTheDocument();
    const deferRequest = requests.find((request) => request.path.endsWith('/auth/mfa/defer'));
    expect(deferRequest?.method).toBe('POST');
    expect(new Headers(deferRequest?.headers).get('X-CSRF-Token')).toBe('csrf-unit-test');
  });

  it('lets a local user set a new password without requesting email delivery', async () => {
    const requests: Array<{ path: string; method: string; body?: string }> = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input), window.location.origin).pathname;
      requests.push({ path, method: init?.method ?? 'GET', body: init?.body as string | undefined });
      if (path.endsWith('/status')) return jsonResponse({ capabilities: [{ name: 'authentication', status: 'development_only' }] });
      if (path.endsWith('/auth/session')) return jsonResponse({ status: 'anonymous', roles: [] });
      if (path.endsWith('/auth/password/reset-local')) return jsonResponse({ status: 'password_reset' });
      return jsonResponse({});
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    render(
      <AppProviders>
        <MemoryRouter initialEntries={['/login']}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
          </Routes>
        </MemoryRouter>
      </AppProviders>,
    );

    await user.click(await screen.findByRole('button', { name: 'Forgot password?' }));
    await user.type(screen.getByRole('textbox', { name: 'Work email' }), 'owner@example.test');
    await user.type(screen.getByLabelText(/New password/), 'Fresh-DataOwner-2027!');
    await user.type(screen.getByLabelText(/Confirm new password/), 'Fresh-DataOwner-2027!');
    await user.click(screen.getByRole('button', { name: 'Set new password' }));

    expect(await screen.findByText('Password updated. Sign in with your new password.')).toBeVisible();
    const resetRequest = requests.find((request) => request.path.endsWith('/auth/password/reset-local'));
    expect(resetRequest?.method).toBe('POST');
    expect(JSON.parse(resetRequest?.body ?? '{}')).toEqual({
      email: 'owner@example.test',
      new_password: 'Fresh-DataOwner-2027!',
      confirm_password: 'Fresh-DataOwner-2027!',
    });
    expect(requests.some((request) => request.path.endsWith('/auth/password/forgot'))).toBe(false);
  });
});
