import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, LockKeyhole, Mail, UserRound } from 'lucide-react';
import AuthScreen from '../components/AuthScreen.jsx';
import { Field, Message, regions, specialties } from '../components/UI.jsx';
import { useAuth } from '../context/AuthContext.jsx';

export default function SignupPage() {
  const { signup } = useAuth();
  const [errors, setErrors] = useState({});
  const [pending, setPending] = useState(false);
  const [step, setStep] = useState(1);

  async function submit(event) {
    event.preventDefault();
    const { confirmation, ...data } = Object.fromEntries(new FormData(event.currentTarget));
    const next = {};
    data.name = data.name.trim();
    data.email = data.email.trim();
    if (!data.name) next.name = 'Enter your name.';
    if (!/^\S+@\S+\.\S+$/.test(data.email)) next.email = 'Enter a valid email address.';
    if (data.password.length < 8) next.password = 'Use at least 8 characters.';
    if (data.password !== confirmation) next.confirm = 'Passwords do not match.';
    setErrors(next);
    if (Object.keys(next).length) return setStep(1);
    if (step === 1) return setStep(2);
    setPending(true);
    try {
      await signup(data);
    } catch (error) {
      setErrors({ form: error.message });
      setStep(1);
    } finally {
      setPending(false);
    }
  }

  return <AuthScreen title={step === 1 ? 'Create your account' : 'Your practice'} signup
    subtitle={step === 1 ? 'Create a profile on this browser. Use a test password.' : 'You can change these details in Settings.'}>
    {() => <>
      <form onSubmit={submit} className="stack auth-form" noValidate>
        <Message danger>{errors.form}</Message>
        <div className="stack" hidden={step !== 1}>
          <Field label="Full name" name="name" autoComplete="name" placeholder="Dr. Taylor Lee" icon={UserRound} error={errors.name} />
          <Field label="Work email" type="email" name="email" icon={Mail} autoComplete="username" placeholder="you@clinic.com" error={errors.email} />
          <Field label="Password" type="password" name="password" autoComplete="new-password" icon={LockKeyhole} placeholder="At least 8 characters" error={errors.password} />
          <Field label="Confirm password" type="password" name="confirmation" autoComplete="new-password" icon={LockKeyhole} placeholder="Repeat your password" error={errors.confirm} />
        </div>
        <div className="stack" hidden={step !== 2}>
          <Field label="Clinic name (optional)" name="clinicName" placeholder="Practice name" />
          <Field label="Specialty" name="specialty">{specialties.map(s => <option key={s}>{s}</option>)}</Field>
          <Field label="Guideline region" name="region">{regions.map(s => <option key={s}>{s}</option>)}</Field>
          <Field label="Phone (optional)" type="tel" name="phone" placeholder="Practice phone" />
        </div>
        <div className="actions">
          {step === 2 && <button type="button" className="secondary" onClick={() => setStep(1)} disabled={pending}>Back</button>}
          <button className="primary grow" disabled={pending}>{pending ? 'Creating…' : step === 1 ? 'Continue' : 'Create account'} <ArrowRight size={18} /></button>
        </div>
      </form>
      <p className="switch-auth">Already have an account? <Link to="/login">Sign in</Link></p>
    </>}
  </AuthScreen>;
}
