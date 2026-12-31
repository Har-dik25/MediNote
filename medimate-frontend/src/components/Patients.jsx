import { useState } from 'react';
import { Check, ChevronRight, Plus, UsersRound } from 'lucide-react';
import { Dialog, Avatar, SearchBox, Empty, Field, Message, formatDate } from './UI.jsx';
import { api } from '../api/index.js';

export function searchPatients(query) {
  const q = query.trim().toLowerCase();
  return api.listPatients().filter(p => (p.name + ' ' + p.mrn).toLowerCase().includes(q));
}

export function PatientPicker({ onSelect, onClose, add = false }) {
  const [creating, setCreating] = useState(add);
  const [query, setQuery] = useState('');
  const [error, setError] = useState('');
  const patients = searchPatients(query);

  function create(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    if (!data.name.trim()) return setError('Enter a patient name.');
    try {
      onSelect(api.createPatient(data));
    } catch (err) { setError(err.message); }
  }

  return <Dialog title={creating ? 'Add patient' : 'Select patient'} onClose={onClose}>
    {creating ? <form className="stack" onSubmit={create}>
      <p>Use fictional information only.</p>
      <Message danger>{error}</Message>
      <Field label="Full name" name="name" autoComplete="off" required maxLength={100} />
      <Field label="Medical record number" name="mrn" placeholder="Auto-generated if blank" maxLength={60} />
      <Field label="Date of birth (optional)" type="date" name="dob" max={new Date().toISOString().slice(0,10)} />
      <Field label="Phone (optional)" type="tel" name="phone" maxLength={32} />
      <div className="actions end">
        <button type="button" className="secondary" onClick={() => add ? onClose() : setCreating(false)}>{add ? 'Cancel' : 'Back'}</button>
        <button className="primary"><Check size={17} /> Add patient</button>
      </div>
    </form> : <div className="stack">
      <SearchBox label="Search by name or MRN" value={query} onChange={setQuery} />
      <div className="patient-options">{patients.map(p =>
        <button className="list-row" key={p.id} onClick={() => onSelect(p)}>
          <Avatar name={p.name} /><span className="grow"><strong>{p.name}</strong><small>{p.mrn} · {formatDate(p.dob)}</small></span><ChevronRight size={17} />
        </button>)}
        {!patients.length && <Empty title={query ? 'No matching patients' : 'No patients yet'} icon={UsersRound} />}
      </div>
      <button className="primary" onClick={() => setCreating(true)}><Plus size={17} /> Add patient</button>
    </div>}
  </Dialog>;
}
