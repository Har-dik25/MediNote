import { useState } from 'react';
import { BookOpen, ChevronRight, Pill, ScanSearch } from 'lucide-react';
import { api } from '../api/index.js';
import { useAuth } from '../context/AuthContext.jsx';
import { Field, Message, Dialog } from './UI.jsx';

const tools = {
  interaction: ['Drug interactions', Pill, 'Check reports'],
  guideline: ['Clinical guidelines', BookOpen, 'Search guidelines'],
  lookup: ['Drug lookup', ScanSearch, 'Look up drug']
};

export default function ClinicalTools({ entities }) {
  const [active, setActive] = useState(null);
  return <section className="card padded tools">
    <h2>Clinical tools</h2>
    {Object.entries(tools).map(([key, [title, Icon]]) =>
      <button className="list-row" key={key} onClick={() => setActive(key)}>
        <span className="icon-box"><Icon size={18} /></span><strong className="grow">{title}</strong>
        <ChevronRight size={17} />
      </button>)}
    {active && <ToolDialog mode={active} onClose={() => setActive(null)} entities={entities} />}
  </section>;
}

function ToolDialog({ mode, onClose, entities }) {
  const [title, , action] = tools[mode];
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  const guideline = mode === 'guideline';
  const pair = mode === 'interaction';

  async function run(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const a = data.get('first').trim();
    const b = data.get('second')?.trim();
    if (!a || (pair && !b)) return setError('Fill in all fields to search.');
    setBusy(true); setResult(''); setError('');
    try { setResult(await api.tool(mode, a, b, user.region)); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <Dialog title={title} onClose={onClose}>
    <form onSubmit={run} className="stack" onChange={() => { setResult(''); setError(''); }}>
      {pair && <p>Search for reports involving both drugs. A co-report does not establish an interaction.</p>}
      <Field name="first" label={guideline ? 'Condition · ' + user.region : pair ? 'First drug' : 'Drug name'}
        required maxLength={160} disabled={busy} defaultValue={guideline ? entities?.condition : entities?.drugs?.[0]} />
      {pair && <Field name="second" label="Second drug" required maxLength={160} disabled={busy} defaultValue={entities?.drugs?.[1]} />}
      <button className="primary" disabled={busy}>{busy ? 'Checking…' : action}</button>
      <Message danger>{error}</Message>
      {result && <div className="tool-output" role="status">{result.replace(/\*\*/g, '')}</div>}
    </form>
  </Dialog>;
}
