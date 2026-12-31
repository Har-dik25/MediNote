import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, CirclePlay, LockKeyhole, Mail } from 'lucide-react';
import AuthScreen from '../components/AuthScreen.jsx';
import { Field, Message } from '../components/UI.jsx';
import { useAuth } from '../context/AuthContext.jsx';

export default function LoginPage() {
  const { login, startDemo } = useAuth();
  const [errors, setErrors] = useState({});
  const [pending, setPending] = useState(false);

  async function signIn(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const email = data.get('email').trim();
    const password = data.get('password');
    const next = {};
    if (!/^\S+@\S+\.\S+$/.test(email)) next.email = 'Enter a valid email address.';
    if (!password) next.password = 'Enter your password.';
    setErrors(next);
    if (Object.keys(next).length) return;
    setPending(true);
    try {
      await login(email, password, data.has('remember'));
    } catch (error) {
      setErrors({ form: error.message });
    } finally {
      setPending(false);
    }
  }

  return <AuthScreen title="Welcome back" subtitle="Sign in to your clinical workspace.">
    {openHelp => <>
      <form onSubmit={signIn} noValidate className="stack auth-form">
        <Message danger>{errors.form}</Message>
        <Field label="Work email" type="email" name="email" icon={Mail} autoComplete="username"
          placeholder="you@clinic.com" error={errors.email} />
        <Field label="Password" type="password" name="password" icon={LockKeyhole} autoComplete="current-password"
          placeholder="Enter your password" error={errors.password} />
        <div className="row login-options">
          <label className="check"><input type="checkbox" name="remember" />Remember me</label>
          <button className="link" type="button" onClick={openHelp}>Need help?</button>
        </div>
        <button className="primary" disabled={pending}>{pending ? 'Signing in…' : 'Sign in'} <ArrowRight size={19} /></button>
      </form>
      <div className="divider">or</div>
      <button className="secondary demo-btn" type="button" disabled={pending} onClick={startDemo}>
        <CirclePlay size={19} /> Explore demo
      </button>
      <p className="switch-auth">New to MediMate? <Link to="/signup">Create an account</Link></p>
    </>}
  </AuthScreen>;
}
