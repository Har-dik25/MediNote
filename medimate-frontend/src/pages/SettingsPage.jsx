import { useState } from 'react';
import { Check, Monitor, UserRound } from 'lucide-react';
import { Field, Message, regions, specialties } from '../components/UI.jsx';
import { useAuth } from '../context/AuthContext.jsx';
import { useToast } from '../context/ToastContext.jsx';

export default function SettingsPage() {
  const { user, updateUser } = useAuth();
  const { showToast } = useToast();
  const [error, setError] = useState('');
  async function save(event) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    fields.name = fields.name.trim();
    if (!fields.name) return setError('Enter your full name.');
    try {
      await updateUser(fields);
      setError('');
      showToast('Settings saved.', 'success');
    } catch (err) { setError(err.message); }
  }

  return <form onSubmit={save}>
    <div className="row page-title"><h1>Settings</h1><button className="primary"><Check size={17} /> Save changes</button></div>
    <Message danger>{error}</Message>
    <div className="columns settings">
      <section className="card padded stack">
        <h2><UserRound /> Profile</h2>
        <div className="two-fields">
          <Field label="Full name" name="name" required defaultValue={user.name} />
          <Field label="Work email" type="email" disabled defaultValue={user.email} />
          <Field label="Clinic name" name="clinicName" defaultValue={user.clinicName} />
          <Field label="Phone" name="phone" type="tel" defaultValue={user.phone} />
        </div>
        <Field label="Specialty" name="specialty" defaultValue={user.specialty}>{specialties.map(s => <option key={s}>{s}</option>)}</Field>
      </section>
      <section className="card padded stack">
        <h2><Monitor /> Workspace</h2>
        <Field label="Guideline region" name="region" defaultValue={user.region}>{regions.map(s => <option key={s}>{s}</option>)}</Field>
        <Field label="Sign out after inactivity" name="autoLogoutMinutes" defaultValue={user.autoLogoutMinutes || 15}>
          {[5, 15, 30, 60].map(n => <option key={n} value={n}>{n} minutes</option>)}
        </Field>
        <p className="hint">{user.demo ? 'This is a temporary demo.' : 'Profiles and notes are stored in this browser.'} Use fictional data only. The API server processes transcripts and audio. Drug co-report searches send the two names to the FDA.</p>
      </section>
    </div>
  </form>;
}
