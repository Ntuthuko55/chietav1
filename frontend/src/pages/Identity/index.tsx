import { useEffect, useRef, useState, type FormEvent } from 'react';
import { CircleAlert } from 'lucide-react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { identityRequest, IdentityError } from '../../api/client/identity';
import { environment } from '../../config/environment';
import { useQuery } from '@tanstack/react-query';
import { Button } from '../../components/buttons';
import { Checkbox, Input, PasswordInput } from '../../components/forms';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { Stepper } from '../../components/navigation';
import { ChietaLogo } from '../../components/branding/ChietaLogo';

function Brand() {
  return (
    <div className="identity-brand">
      <ChietaLogo />
      <span className="identity-brand-label">DATA LAB</span>
    </div>
  );
}

function IdentityFrame({ children, page }: { children: React.ReactNode; page: string }) {
  return (
    <main className="identity-page" data-page={page}>
      <section className="identity-panel" aria-label="CHIETA Data Lab sign-in">
        <div className="identity-panel-content">
          <Brand />
          {children}
          <footer className="identity-footer">
            <span>CHIETA Data Lab</span><span>Authorised access only</span>
          </footer>
        </div>
      </section>
      <aside className="identity-art" aria-label="CHIETA Data Lab">
        <ChietaLogo className="identity-art-logo" decorative />
        <div className="identity-art-content">
          <p className="identity-eyebrow">DATA • INSIGHT • IMPACT</p>
          <h2>Better insight.<br />Stronger skills.<br />Shared progress.</h2>
          <p>Secure access to CHIETA’s data and performance workspaces.</p>
        </div>
        <div className="identity-art-orbit" aria-hidden="true"><i /><i /><i /></div>
        <p className="identity-art-caption">Chemical Industries Education &amp; Training Authority</p>
      </aside>
    </main>
  );
}

export function LoginPage() {
  const { status, error: sessionError, login, reload } = useIdentity();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [remember, setRemember] = useState(false);
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [forgot, setForgot] = useState(false);
  const [recoveryUrl, setRecoveryUrl] = useState('');
  const publicStatus = useQuery({
    queryKey: ['public-status'],
    queryFn: () => identityRequest<{ capabilities: Array<{ name: string; status: string }> }>('/status'),
  });
  const authenticationMode = publicStatus.data?.capabilities?.find((item) => item.name === 'authentication')?.status;
  const localAuthAvailable = authenticationMode === 'development_only';
  const localPasswordResetAvailable = localAuthAvailable;
  const ssoAvailable = authenticationMode === 'oidc_configured';

  if (status === 'authenticated') return <Navigate to={(location.state as { from?: string } | null)?.from ?? '/'} replace />;
  if (status === 'mfa_required') return <Navigate to="/login/mfa" replace />;
  if (status === 'mfa_setup_required') return <Navigate to="/settings/security/mfa-setup" replace />;
  if (status === 'onboarding_required') return <Navigate to="/onboarding" replace />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (forgot)
      return localPasswordResetAvailable ? resetLocalPassword() : requestPasswordHelp();
    setError(''); setMessage(''); setBusy(true);
    try {
      const result = await login(email, password, remember);
      navigate(result.next_route, { replace: true });
    } catch (cause) {
      setError(cause instanceof IdentityError ? cause.message : 'Sign-in could not be completed. Try again.');
      await reload();
    } finally { setBusy(false); }
  }

  async function requestPasswordHelp() {
    setError(''); setMessage(''); setRecoveryUrl(''); setBusy(true);
    try {
      const response = await identityRequest<{ message: string; recovery_url?: string | null }>('/auth/password/forgot', {
        method: 'POST', body: { email },
      });
      setMessage(response.message);
      if (response.recovery_url && /^https:\/\//i.test(response.recovery_url)) setRecoveryUrl(response.recovery_url);
    } catch (cause) {
      setError(cause instanceof IdentityError ? cause.message : 'The request could not be completed.');
    } finally { setBusy(false); }
  }

  async function resetLocalPassword() {
    setError(''); setMessage(''); setBusy(true);
    try {
      await identityRequest<{ status: string }>('/auth/password/reset-local', {
        method: 'POST',
        body: { email, new_password: newPassword, confirm_password: confirmPassword },
      });
      setForgot(false);
      setPassword(''); setNewPassword(''); setConfirmPassword('');
      setMessage('Password updated. Sign in with your new password.');
    } catch (cause) {
      setError(cause instanceof IdentityError ? cause.message : 'The password could not be updated.');
    } finally { setBusy(false); }
  }

  return (
    <IdentityFrame page="login">
      <div className="identity-heading">
        <p className="identity-kicker">SECURE WORKSPACE</p>
        <h1>{forgot ? 'Password assistance' : 'Welcome back'}</h1>
        <p>{forgot ? localPasswordResetAvailable ? 'Enter your local account email and choose a new password. No email will be sent.' : 'Use your organisation’s recovery service for managed accounts.' : 'Sign in with your authorised CHIETA Data Lab account.'}</p>
      </div>
      {status === 'unavailable' && <div className="identity-service-warning" role="alert"><CircleAlert size={17} /><span>{sessionError ?? 'The identity service is unavailable.'}</span><button type="button" onClick={() => void reload()}>Retry</button></div>}
      {!localAuthAvailable && !forgot && <p className="identity-info">Local password sign-in is not enabled for this environment. Use the configured organisational identity provider.</p>}
      {(localAuthAvailable || forgot) && <form className="identity-form" onSubmit={(event) => void submit(event)}>
        <Input label="Work email" type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.currentTarget.value)} required autoFocus />
        {forgot && localPasswordResetAvailable && <>
          <PasswordInput label="New password" autoComplete="new-password" value={newPassword} onChange={(event) => setNewPassword(event.currentTarget.value)} minLength={12} required hint="At least 12 characters with upper and lower case, a number and a symbol." />
          <PasswordInput label="Confirm new password" autoComplete="new-password" value={confirmPassword} onChange={(event) => setConfirmPassword(event.currentTarget.value)} minLength={12} required />
        </>}
        {!forgot && (
          <PasswordInput label="Password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.currentTarget.value)} required />
        )}
        {!forgot && <div className="identity-form-row"><Checkbox label="Remember this device" checked={remember} onCheckedChange={(checked) => setRemember(checked === true)} /><button type="button" className="identity-link-button" onClick={() => setForgot(true)}>Forgot password?</button></div>}
        {!forgot && <p className="identity-hint identity-remember-hint">When allowed by your role, this device will be remembered for 30 days. Administrator and Data Owner accounts always verify with an authenticator.</p>}
        {error && <p className="identity-alert" role="alert">{error}</p>}
        {message && <p className="identity-info" role="status">{message}</p>}
        {recoveryUrl && <a href={recoveryUrl} className="identity-link-button">Continue to organisational password recovery</a>}
        <Button type="submit" loading={busy} className="identity-submit" disabled={forgot && localPasswordResetAvailable && (!newPassword || newPassword !== confirmPassword)}>{forgot ? localPasswordResetAvailable ? 'Set new password' : 'Request password help' : 'Sign in'}</Button>
        {forgot && <button className="identity-link-button identity-back-link" type="button" onClick={() => { setForgot(false); setMessage(''); setError(''); setRecoveryUrl(''); setNewPassword(''); setConfirmPassword(''); }}>Back to sign in</button>}
      </form>}
      {!forgot && <>
        <div className="identity-divider"><span>OR</span></div>
        <Button variant="secondary" className="identity-submit" disabled={!ssoAvailable} disabledReason="Organisational sign-in is not configured yet" onClick={() => { window.location.assign(`${environment.apiBase}/auth/sso/authorize`); }}>{ssoAvailable ? 'Continue with organisational sign-in' : 'Organisational sign-in not configured'}</Button>
        {!ssoAvailable && <p className="identity-hint">Your CHIETA identity provider has not been configured for this environment.</p>}
        <p className="identity-security-note">Use this service only if you are authorised. Access and security events may be recorded.</p>
      </>}
    </IdentityFrame>
  );
}

export function MfaPage() {
  const { verifyMfa, status } = useIdentity();
  const navigate = useNavigate();
  const [code, setCode] = useState('');
  const [digits, setDigits] = useState(['', '', '', '', '', '']);
  const [recovery, setRecovery] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const digitInputs = useRef<Array<HTMLInputElement | null>>([]);
  const [codeSeconds, setCodeSeconds] = useState(30 - (Math.floor(Date.now() / 1000) % 30));
  useEffect(() => {
    if (recovery) input.current?.focus();
    else digitInputs.current[0]?.focus();
  }, [recovery]);
  useEffect(() => {
    const interval = window.setInterval(() => setCodeSeconds(30 - (Math.floor(Date.now() / 1000) % 30)), 1000);
    return () => window.clearInterval(interval);
  }, []);

  function updateDigit(index: number, raw: string) {
    const numeric = raw.replace(/\D/g, '');
    const next = [...digits];
    if (numeric.length > 1) {
      numeric.slice(0, 6).split('').forEach((digit, offset) => { next[offset] = digit; });
      setDigits(next);
      digitInputs.current[Math.min(numeric.length, 6) - 1]?.focus();
      return;
    }
    next[index] = numeric.slice(-1);
    setDigits(next);
    if (numeric) digitInputs.current[Math.min(index + 1, 5)]?.focus();
  }

  function pasteCode(event: React.ClipboardEvent<HTMLInputElement>) {
    const digits = event.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!digits) return;
    event.preventDefault();
    setDigits(Array.from({ length: 6 }, (_, index) => digits[index] ?? ''));
    digitInputs.current[Math.min(digits.length, 6) - 1]?.focus();
  }
  if (status === 'anonymous' || status === 'unavailable') return <Navigate to="/login" replace />;
  if (status === 'authenticated') return <Navigate to="/" replace />;
  if (status === 'onboarding_required') return <Navigate to="/onboarding" replace />;

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError('');
    try { const result = await verifyMfa(recovery ? code : digits.join(''), recovery); navigate(result.next_route, { replace: true }); }
    catch (cause) { setError(cause instanceof IdentityError ? cause.message : 'Verification failed. Try again.'); setCode(''); setDigits(['', '', '', '', '', '']); if (recovery) input.current?.focus(); else digitInputs.current[0]?.focus(); }
    finally { setBusy(false); }
  }
  return (
    <IdentityFrame page="mfa">
      <div className="identity-heading">
        <p className="identity-kicker">A-02 · MULTI-FACTOR VERIFICATION</p>
        <h1>Verify it’s you</h1>
        <p>{recovery ? 'Enter one of your unused recovery codes.' : 'Enter the six-digit code from your authenticator app.'}</p>
      </div>
      <form className="identity-form" onSubmit={(event) => void submit(event)}>
        <label className="identity-code-label" htmlFor={recovery ? 'mfa-code' : 'mfa-digit-0'}>{recovery ? 'Recovery code' : 'Verification code'}</label>
        {recovery ? <input ref={input} id="mfa-code" className="identity-code-input" value={code} onChange={(event) => setCode(event.currentTarget.value.toUpperCase().replace(/[^A-F0-9]/g, '').slice(0, 16))} onPaste={(event) => { const pasted = event.clipboardData.getData('text'); setCode(pasted.toUpperCase().replace(/[^A-F0-9]/g, '').slice(0, 16)); }} inputMode="text" autoComplete="one-time-code" pattern="[A-Fa-f0-9]{16}" aria-describedby="mfa-code-hint" required /> : <div className="identity-digit-group" role="group" aria-label="Six-digit authenticator code">{Array.from({ length: 6 }, (_, index) => <input key={index} ref={(element) => { digitInputs.current[index] = element; }} id={`mfa-digit-${index}`} className="identity-code-digit" aria-label={`Digit ${index + 1} of 6`} value={digits[index]} onChange={(event) => updateDigit(index, event.currentTarget.value)} onPaste={pasteCode} onKeyDown={(event) => { if (event.key === 'Backspace' && !digits[index] && index > 0) digitInputs.current[index - 1]?.focus(); if (event.key === 'ArrowLeft' && index > 0) digitInputs.current[index - 1]?.focus(); if (event.key === 'ArrowRight' && index < 5) digitInputs.current[index + 1]?.focus(); }} inputMode="numeric" autoComplete={index === 0 ? 'one-time-code' : 'off'} pattern="[0-9]" maxLength={1} required />)}</div>}
        <p id="mfa-code-hint" className="identity-hint">{recovery ? 'Each recovery code can be used once.' : `Codes refresh in ${codeSeconds} seconds. You can paste all six digits.`}</p>
        {error && <p className="identity-alert" role="alert">{error}</p>}
        <Button type="submit" loading={busy} disabled={recovery ? code.length !== 16 : digits.join('').length !== 6} className="identity-submit">Verify and continue</Button>
      </form>
      <button className="identity-link-button identity-back-link" onClick={() => { setRecovery((value) => !value); setCode(''); setDigits(['', '', '', '', '', '']); setError(''); }}>{recovery ? 'Use an authenticator code' : 'Use a recovery code'}</button>
    </IdentityFrame>
  );
}

export function MfaSetupPage() {
  const { enrolMfa, deferMfaSetup, status, reload } = useIdentity();
  const navigate = useNavigate();
  const canDeferSetup = environment.developmentTools !== undefined;
  const [setup, setSetup] = useState<{ otpauth_uri?: string | null; qr_svg?: string | null } | null>(null);
  const [code, setCode] = useState('');
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [alreadyEnabled, setAlreadyEnabled] = useState(false);
  const [profileLoaded, setProfileLoaded] = useState(false);
  useEffect(() => {
    if (status === 'authenticated') {
      identityRequest<{ mfa_enabled: boolean }>('/me/profile')
        .then((profile) => { setAlreadyEnabled(profile.mfa_enabled); setProfileLoaded(true); })
        .catch(() => setProfileLoaded(true));
    }
  }, [status]);
  if (status === 'anonymous' || status === 'unavailable') return <Navigate to="/login" replace />;
  if (status === 'mfa_required') return <Navigate to="/login/mfa" replace />;
  if (status === 'onboarding_required') return <Navigate to="/onboarding" replace />;

  async function begin() {
    setBusy(true); setError('');
    try { setSetup(await enrolMfa()); }
    catch (cause) { setError(cause instanceof IdentityError ? cause.message : 'Authenticator setup failed.'); }
    finally { setBusy(false); }
  }
  async function confirm(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError('');
    try {
      const result = await enrolMfa(code);
      setRecoveryCodes(result.recovery_codes ?? []);
      if (!result.recovery_codes?.length) {
        const current = await reload();
        navigate(current?.status === 'onboarding_required' ? '/onboarding' : '/', { replace: true });
      }
    } catch (cause) { setError(cause instanceof IdentityError ? cause.message : 'The code could not be verified.'); }
    finally { setBusy(false); }
  }
  async function deferSetup() {
    setBusy(true); setError('');
    try {
      const result = await deferMfaSetup();
      navigate(result.next_route, { replace: true });
    } catch (cause) { setError(cause instanceof IdentityError ? cause.message : 'Authenticator setup could not be deferred.'); }
    finally { setBusy(false); }
  }
  return (
    <IdentityFrame page="mfa-setup">
      <div className="identity-heading"><p className="identity-kicker">A-02 · AUTHENTICATOR SETUP</p><h1>Protect your account</h1><p>Set up an authenticator app to continue. SMS verification is not available.</p></div>
      {status === 'authenticated' && !profileLoaded ? <p className="identity-info" role="status">Checking authenticator status…</p> : alreadyEnabled ? <div className="identity-form"><p className="identity-info">An authenticator is already enabled for this account.</p><Button className="identity-submit" onClick={() => navigate('/', { replace: true })}>Return to workspace</Button></div> : recoveryCodes ? <div className="identity-form"><p className="identity-info" role="status">Authenticator verified. Save these recovery codes somewhere safe. Each code works once.</p><ul className="recovery-code-list">{recoveryCodes.map((item) => <li key={item}><code>{item}</code></li>)}</ul><Button className="identity-submit" onClick={async () => { const current = await reload(); navigate(current?.status === 'onboarding_required' ? '/onboarding' : '/', { replace: true }); }}>I saved my codes</Button></div> : !setup ? <div className="identity-form"><Button className="identity-submit" loading={busy} onClick={() => void begin()}>Set up authenticator</Button>{canDeferSetup && <><button type="button" className="identity-link-button identity-back-link" disabled={busy} onClick={() => void deferSetup()}>Set up later</button><p className="identity-hint">You can do this later in Security settings. Required roles will be asked again at their next sign-in.</p></>}{error && <p className="identity-alert" role="alert">{error}</p>}</div> : <form className="identity-form" onSubmit={(event) => void confirm(event)}>
        {setup.qr_svg && <div className="identity-qr" role="img" aria-label="Scan this QR code with your authenticator app" dangerouslySetInnerHTML={{ __html: setup.qr_svg }} />}
        <p className="identity-hint">Or enter this setup key in your authenticator: <code className="identity-secret">{setup.otpauth_uri?.split('secret=')[1]?.split('&')[0]}</code></p>
        <Input label="Six-digit authenticator code" value={code} onChange={(event) => setCode(event.currentTarget.value.replace(/\D/g, '').slice(0, 6))} inputMode="numeric" autoComplete="one-time-code" required />
        {error && <p className="identity-alert" role="alert">{error}</p>}
        <Button type="submit" className="identity-submit" loading={busy} disabled={code.length !== 6}>Verify authenticator</Button>
        {canDeferSetup && <><button type="button" className="identity-link-button identity-back-link" disabled={busy} onClick={() => void deferSetup()}>Set up later</button><p className="identity-hint">You can do this later in Security settings. Required roles will be asked again at their next sign-in.</p></>}
      </form>}
    </IdentityFrame>
  );
}

interface Policy { id: string; code: string; version: string; title: string; body: string; status: string; acknowledged: boolean }
interface Profile { must_change_password: boolean; onboarding_required: boolean }

export function OnboardingPage() {
  const { status, session, changePassword, acknowledge, reload } = useIdentity();
  const navigate = useNavigate();
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [accepted, setAccepted] = useState<Record<string, boolean>>({});
  const [newPassword, setNewPassword] = useState('');
  const [currentPassword, setCurrentPassword] = useState('');
  const [step, setStep] = useState(0);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    Promise.all([
      identityRequest<Policy[]>('/me/onboarding/policies'),
      identityRequest<Profile>('/me/profile'),
    ]).then(([docs, current]) => {
      setPolicies(docs); setProfile(current);
      setAccepted(Object.fromEntries(docs.filter((doc) => doc.acknowledged).map((doc) => [doc.id, true])));
      if (!current.must_change_password) setStep(1);
    }).catch((cause: unknown) => setError(cause instanceof IdentityError ? cause.message : 'Onboarding information is unavailable.'));
  }, []);
  if (status === 'anonymous' || status === 'unavailable') return <Navigate to="/login" replace />;
  if (status === 'mfa_required') return <Navigate to="/login/mfa" replace />;
  if (status === 'mfa_setup_required') return <Navigate to="/settings/security/mfa-setup" replace />;
  if (status === 'authenticated') return <Navigate to="/" replace />;

  async function submitPassword(event: FormEvent) {
    event.preventDefault(); setError(''); setBusy(true);
    try { await changePassword(profile?.must_change_password ? undefined : currentPassword, newPassword); setStep(1); setProfile((value) => value ? { ...value, must_change_password: false } : value); }
    catch (cause) { setError(cause instanceof IdentityError ? cause.message : 'The password could not be updated.'); }
    finally { setBusy(false); }
  }
  async function submitPolicies() {
    setError(''); setBusy(true);
    try {
      for (const policy of policies.filter((item) => !item.acknowledged)) await acknowledge(policy.id);
      const next = await reload();
      if (next?.status === 'authenticated') navigate('/', { replace: true });
    } catch (cause) { setError(cause instanceof IdentityError ? cause.message : 'The acknowledgements could not be saved.'); }
    finally { setBusy(false); }
  }

  return (
    <IdentityFrame page="onboarding">
      <div className="identity-heading"><p className="identity-kicker">A-03 · FIRST SIGN-IN</p><h1>Set up your account</h1><p>Complete the required steps before entering your workspace.</p></div>
      <Stepper currentStep={step} steps={[{ id: 'password', label: 'Password' }, { id: 'policy', label: 'Acknowledgements' }]} />
      {step === 0 ? <form className="identity-form onboarding-form" onSubmit={(event) => void submitPassword(event)}>
        {profile?.must_change_password !== true && <Input label="Current password" type="password" autoComplete="current-password" value={currentPassword} onChange={(event) => setCurrentPassword(event.currentTarget.value)} required />}
        <Input label="New password" type="password" autoComplete="new-password" value={newPassword} onChange={(event) => setNewPassword(event.currentTarget.value)} minLength={12} required hint="At least 12 characters. Use a mix of letters, numbers and symbols." />
        <div className="password-checklist"><span data-ok={newPassword.length >= 12}>12 characters</span><span data-ok={/[A-Z]/.test(newPassword) && /[a-z]/.test(newPassword)}>Upper and lower case</span><span data-ok={/\d/.test(newPassword)}>A number</span><span data-ok={/[^A-Za-z0-9]/.test(newPassword)}>A symbol</span></div>
        {error && <p className="identity-alert" role="alert">{error}</p>}
        <Button type="submit" className="identity-submit" loading={busy} disabled={newPassword.length < 12}>Save password</Button>
      </form> : <div className="identity-form onboarding-form">
        {policies.length === 0 && <p className="identity-info">No current acknowledgement documents are configured. This development account can continue without accepting draft policy text.</p>}
        {policies.map((policy) => <article className="policy-card" key={policy.id}>
          <header><div><h2>{policy.title}</h2><span>{policy.code} · version {policy.version} · {policy.status === 'draft' ? 'Draft for review' : policy.status}</span></div></header>
          <div className="policy-body" tabIndex={0}>{policy.body}</div>
          <Checkbox label={`I acknowledge ${policy.title}`} checked={accepted[policy.id] ?? false} disabled={policy.acknowledged} onCheckedChange={(value) => setAccepted((current) => ({ ...current, [policy.id]: value === true }))} />
        </article>)}
        {policies.some((item) => item.status === 'draft') && <p className="identity-hint">Draft policy wording is for development demonstration and is not approved CHIETA legal text.</p>}
        {error && <p className="identity-alert" role="alert">{error}</p>}
        <Button className="identity-submit" loading={busy} disabled={policies.some((item) => !item.acknowledged && !accepted[item.id])} onClick={() => void submitPolicies()}>Continue to workspace</Button>
        <p className="identity-hint">Signed in as {session?.display_name ?? 'your account'}</p>
      </div>}
    </IdentityFrame>
  );
}

export function ForgotPasswordPage() { return <Navigate to="/login" replace />; }

export function IdentityLink() { return <Link to="/login">Sign in</Link>; }
