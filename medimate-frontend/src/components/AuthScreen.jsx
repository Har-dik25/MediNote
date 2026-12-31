import { useState } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { Info } from 'lucide-react';
import { Brand, Dialog, ThemeSwitch } from './UI.jsx';
import { useAuth } from '../context/AuthContext.jsx';

export default function AuthScreen({ title, subtitle, children, signup = false }) {
  const [help, setHelp] = useState(false);
  const { status } = useAuth();
  const { state } = useLocation();
  if (status === 'authenticated') return <Navigate to={state?.from || '/'} replace />;

  return <main className="auth">
    <aside className="scene">
      <img className="landscape" src="/sunset.webp" alt="" fetchpriority="high" />
      <Brand />
      <div className="scene-copy">
        <p>Less paperwork.<br /><em>More patient time.</em></p>
        <span>Turn conversations into structured clinical notes with your AI copilot.</span>
      </div>
    </aside>
    <ThemeSwitch />
    <section className={'auth-side' + (signup ? ' signup' : '')}>
      <div className="auth-content">
        <h1>{title}</h1>
        <p className="subtitle">{subtitle}</p>
        {children(() => setHelp(true))}
      </div>
      <button className="prototype" type="button" onClick={() => setHelp(true)}>
        <Info size={15} /> Prototype · Use fictional data only
      </button>
    </section>
    {help && <Dialog title="Using MediMate" onClose={() => setHelp(false)}>
      <div className="help prose">
        <h3>Signing in</h3>
        <p>Use the same browser and device where you created your profile. Check your email spelling and Caps Lock. This prototype has no password recovery or cross-device sync.</p>
        <h3>Exploring the app</h3>
        <p>Try the demo without an account. Demo changes last until you leave the demo or reload the page.</p>
        <h3>Where data goes</h3>
        <p>Profiles and saved notes stay in this browser. Generating a note sends the transcript or audio to the MediMate API. The API organizes and transcribes the recording on the server. Drug co-report searches send the entered drug names to the FDA. Clearing browser data removes local profiles and records.</p>
        <p>Use fictional information and a unique test password. This prototype is for evaluation only. Do not use it for patient care.</p>
        <button className="primary" onClick={() => setHelp(false)}>Got it</button>
      </div>
    </Dialog>}
  </main>;
}
