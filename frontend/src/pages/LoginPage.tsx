import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  confirmSignUp,
  resendSignUpCode,
  resetPassword,
  confirmResetPassword,
  signIn,
  signUp,
} from 'aws-amplify/auth';
import { useAuth } from '../auth/AuthProvider';

type LoginMode = 'signin' | 'signup' | 'confirm' | 'forgot' | 'reset';

export function LoginPage() {
  const auth = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mode, setMode] = useState<LoginMode>('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const returnTo = (location.state as { returnTo?: string } | null)?.returnTo || '/';

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    setMessage('');
    try {
      if (!auth.isConfigured) throw new Error('Cognito is not configured. Add the Vite Cognito environment variables.');
      if (mode === 'signin') {
        await signIn({ username: email, password });
        await auth.refreshSession();
        navigate(returnTo, { replace: true });
      } else if (mode === 'signup') {
        await signUp({ username: email, password, options: { userAttributes: { email } } });
        setMode('confirm');
        setMessage('Check your email for a verification code.');
      } else if (mode === 'confirm') {
        await confirmSignUp({ username: email, confirmationCode: code });
        setMode('signin');
        setPassword('');
        setMessage('Email verified. Sign in to continue.');
      } else if (mode === 'forgot') {
        await resetPassword({ username: email });
        setMode('reset');
        setMessage('Enter the verification code sent to your email.');
      } else if (mode === 'reset') {
        await confirmResetPassword({ username: email, confirmationCode: code, newPassword: password });
        setMode('signin');
        setPassword('');
        setMessage('Password updated. Sign in to continue.');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The request could not be completed.');
    } finally {
      setBusy(false);
    }
  };

  const resend = async () => {
    setError('');
    try {
      await resendSignUpCode({ username: email });
      setMessage('A new verification code was sent.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not resend the code.');
    }
  };

  const heading = {
    signin: 'Welcome back',
    signup: 'Create your family account',
    confirm: 'Verify your email',
    forgot: 'Reset your password',
    reset: 'Choose a new password',
  }[mode];

  return (
    <section className="auth-page">
      <div className="auth-card">
        <Link className="brand auth-brand" to="/">
          <span className="brand-mark">KW</span>
          <span>Kahaani Wala Winter</span>
        </Link>
        <p className="eyebrow">Family keepsakes</p>
        <h1>{heading}</h1>
        <p className="auth-lead">
          {mode === 'signup'
            ? 'Save Dadi’s stories and return to them whenever your family gathers.'
            : 'Sign in to create and manage your illustrated storybooks.'}
        </p>
        <form onSubmit={submit}>
          {mode !== 'confirm' && mode !== 'reset' && (
            <label>
              Email address
              <input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
            </label>
          )}
          {(mode === 'signin' || mode === 'signup' || mode === 'reset') && (
            <label>
              {mode === 'reset' ? 'New password' : 'Password'}
              <input type="password" autoComplete={mode === 'signin' ? 'current-password' : 'new-password'} value={password} onChange={(event) => setPassword(event.target.value)} required minLength={mode === 'reset' || mode === 'signup' ? 8 : undefined} />
            </label>
          )}
          {(mode === 'confirm' || mode === 'reset') && (
            <>
              {mode === 'confirm' && <p className="auth-email">{email}</p>}
              <label>
                Verification code
                <input inputMode="numeric" value={code} onChange={(event) => setCode(event.target.value)} required />
              </label>
            </>
          )}
          {mode === 'forgot' && <p className="auth-email">We’ll send a reset code to <strong>{email}</strong>.</p>}
          {error && <p className="form-error" role="alert">{error}</p>}
          {message && <p className="auth-message" role="status">{message}</p>}
          <button className="button primary auth-submit" type="submit" disabled={busy}>
            {busy ? 'Please wait...' : ({
              signin: 'Sign in',
              signup: 'Create account',
              confirm: 'Verify email',
              forgot: 'Send reset code',
              reset: 'Update password',
            }[mode])}
          </button>
        </form>
        {mode === 'signin' && (
          <div className="auth-links">
            <button type="button" onClick={() => { setMode('forgot'); setMessage(''); setError(''); }}>Forgot password?</button>
            <button type="button" onClick={() => { setMode('signup'); setMessage(''); setError(''); }}>Create account</button>
          </div>
        )}
        {mode === 'confirm' && (
          <div className="auth-links">
            <button type="button" onClick={resend}>Resend code</button>
            <button type="button" onClick={() => setMode('signin')}>Back to sign in</button>
          </div>
        )}
        {(mode === 'signup' || mode === 'forgot' || mode === 'reset') && (
          <button className="auth-back" type="button" onClick={() => setMode('signin')}>← Back to sign in</button>
        )}
      </div>
    </section>
  );
}
