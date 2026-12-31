import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Plus } from 'lucide-react';
import { api } from '../api/index.js';
import { NoteDialog, NoteList } from '../components/Notes.jsx';
import { Avatar, formatDate } from '../components/UI.jsx';
import { useToast } from '../context/ToastContext.jsx';

export default function PatientProfilePage() {
  const { id } = useParams();
  const [selected, setSelected] = useState(null);
  const [, refresh] = useState(0);
  const { showToast } = useToast();
  const patient = api.listPatients().find(p => p.id === id);
  const notes = api.listNotes().filter(n => n.patientId === id);
  const back = <Link className="back" to="/patients"><ArrowLeft size={16} /> All patients</Link>;
  if (!patient) return <>{back}<h1>Patient not found</h1></>;

  function remove(noteId) {
    if (!window.confirm('Permanently delete ' + (noteId ? 'this note' : 'all notes for this patient') + '?')) return;
    try {
      api.deleteNotes(id, noteId);
      setSelected(null); refresh(v => v + 1); showToast('History updated.');
    } catch (err) { showToast(err.message, 'error'); }
  }

  return <>
    {back}
    <div className="page-title row">
      <h1>{patient.name}</h1><Link className="primary" to="/" state={{ patientId: id }}><Plus size={18} /> New encounter</Link>
    </div>
    <div className="columns">
      <section className="card padded">
        <div className="row panel-title"><h2>Visit history</h2>
          {notes.length > 0 && <button className="link destructive" onClick={() => remove()}>Clear history</button>}
        </div>
        <NoteList notes={notes} onOpen={setSelected} />
      </section>
      <section className="card padded stack">
        <h2><Avatar name={patient.name} /> Patient details</h2>
        <dl>{[['Record number', patient.mrn], ['Date of birth', formatDate(patient.dob)], ['Phone', patient.phone || '—'], ['Last visit', formatDate(patient.lastVisit)]]
          .map(([key, value]) => <div key={key} className="row"><dt>{key}</dt><dd>{value}</dd></div>)}</dl>
      </section>
    </div>
    {selected && <NoteDialog note={selected} onChange={setSelected} onClose={() => setSelected(null)} onDelete={remove} />}
  </>;
}
