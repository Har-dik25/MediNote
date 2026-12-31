import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, Plus, UsersRound } from 'lucide-react';
import { SearchBox, Avatar, Empty, formatDate } from '../components/UI.jsx';
import { PatientPicker, searchPatients } from '../components/Patients.jsx';
import { useToast } from '../context/ToastContext.jsx';

export default function PatientListPage() {
  const [query, setQuery] = useState('');
  const [adding, setAdding] = useState(false);
  const { showToast } = useToast();
  const patients = searchPatients(query);
  return <>
    <div className="page-title row">
      <h1>Patients</h1>
      <button className="primary" onClick={() => setAdding(true)}><Plus size={18} />Add patient</button>
    </div>
    <section className="card directory">
      <div className="toolbar"><SearchBox label="Search by name or MRN" value={query} onChange={setQuery} /></div>
      {patients.length > 0 ? <>
        <div className="headings patient-row"><span>Patient</span><span>Record number</span><span>Date of birth</span><span>Last visit</span></div>
        {patients.map(p => <Link className="list-row patient-row" to={'/patients/' + p.id} key={p.id}>
          <span className="actions"><Avatar name={p.name} /><strong>{p.name}</strong></span>
          <span>{p.mrn}</span><span>{formatDate(p.dob)}</span><span>{p.lastVisit ? formatDate(p.lastVisit) : 'No visits yet'}</span>
          <ChevronRight size={18} />
        </Link>)}
      </> : <Empty title={query ? 'No matching patients' : 'Your patient list is empty'} icon={UsersRound}>
        <p>{query ? 'Try a different name or record number.' : 'Add a patient to start documenting visits.'}</p>
      </Empty>}
    </section>
    {adding && <PatientPicker add onClose={() => setAdding(false)} onSelect={() => {
      setAdding(false); setQuery(''); showToast('Patient added.', 'success');
    }} />}
  </>;
}
