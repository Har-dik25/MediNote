import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus } from 'lucide-react';
import { SearchBox } from '../components/UI.jsx';
import { NoteDialog, NoteList } from '../components/Notes.jsx';
import { api } from '../api/index.js';

export default function NoteHistoryPage() {
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('');
  const [selected, setSelected] = useState(null);
  const notes = api.listNotes().filter(n => n.patientName.toLowerCase().includes(query.trim().toLowerCase())
    && (!status || n.status === status || (status === 'flagged' && n.warning)));
  return <>
    <div className="row page-title"><h1>Note history</h1><Link className="primary" to="/"><Plus size={18} /> New encounter</Link></div>
    <section className="card directory">
      <div className="toolbar row"><SearchBox label="Search by patient name" value={query} onChange={setQuery} />
        <select value={status} onChange={e => setStatus(e.target.value)} aria-label="Filter by status">
          <option value="">All statuses</option><option value="draft">Draft</option>
          <option value="approved">Approved</option><option value="flagged">Flagged</option>
        </select>
      </div>
      <NoteList notes={notes} onOpen={setSelected} empty={status || query ? 'No notes match your filters' : 'No notes yet'} />
    </section>
    {selected && <NoteDialog note={selected} onChange={setSelected} onClose={() => setSelected(null)} />}
  </>;
}
