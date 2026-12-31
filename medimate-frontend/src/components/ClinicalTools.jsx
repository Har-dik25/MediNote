import { useState } from 'react';
import { BookOpen, ChevronRight, ListFilter, Pill, ScanSearch } from 'lucide-react';
import { api } from '../api/index.js';
import { useAuth } from '../context/AuthContext.jsx';
import { Field, Message, Dialog } from './UI.jsx';

const tools = {
  interaction: ['Drug co-reports', Pill, 'Check reports'],
  guideline: ['Clinical guidelines', BookOpen, 'Search guidelines'],
  lookup: ['Drug lookup', ScanSearch, 'Look up drug'],
  codes: ['ICD-10-CM catalog', ListFilter, 'Search codes']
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
  const codes = mode === 'codes';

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
      {codes && <p className="hint">Search the <a className="link" href="https://www.cms.gov/medicare/coding-billing/icd-10-codes" target="_blank" rel="noreferrer">FY 2027 US catalog</a>. Matches are for reference only. Confirm the diagnosis and coding rules separately.</p>}
      {pair && <p>Search FDA reports mentioning both drug names. These reports cannot verify interactions or safety.</p>}
      {mode === 'lookup' && <p className="hint">Enter a generic or brand name without a dose. Verify the formulation on the original label.</p>}
      <Field name="first" label={codes ? 'Code or description' : guideline ? 'Condition · ' + user.region : pair ? 'First drug' : 'Drug name'}
        required maxLength={160} disabled={busy} placeholder={codes ? 'e.g. E11.9 or headache' : undefined} defaultValue={guideline ? entities?.condition : undefined} />
      {pair && <Field name="second" label="Second drug" required maxLength={160} disabled={busy} />}
      <button className="primary" disabled={busy}>{busy ? 'Checking…' : action}</button>
      <Message danger>{error}</Message>
      {result && <div className="tool-output" role="status">{result.replace(/\*\*/g, '').split('\n').map((line, index) => {
        const link = /^https:\/\/(?:www\.nice\.org\.uk|www\.who\.int|www\.cdc\.gov|www\.ema\.europa\.eu|www\.uspreventiveservicestaskforce\.org|www\.nhlbi\.nih\.gov|open\.fda\.gov|dailymed\.nlm\.nih\.gov)\/\S+$/.test(line);
        return <div key={index}>{link ? <a className="link" href={line} target="_blank" rel="noreferrer">
          Open source · {new URL(line).hostname.replace(/^www\./, '')}
        </a> : line || <br />}</div>;
      })}</div>}
    </form>
  </Dialog>;
}
