import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ArrowRight, CalendarDays, ChevronDown, CirclePlus, FileAudio2, FilePenLine, FileText, Mic, Sparkles, Upload, UserRound, X } from 'lucide-react';
import { api, sections } from '../api/index.js';
import { useAuth } from '../context/AuthContext.jsx';
import { Avatar, Message } from '../components/UI.jsx';
import { PatientPicker } from '../components/Patients.jsx';
import { NoteList, NoteDialog } from '../components/Notes.jsx';
import AudioRecorder from '../components/AudioRecorder.jsx';
import ClinicalTools from '../components/ClinicalTools.jsx';

const modes = [['record', 'Record', Mic], ['upload', 'Upload', Upload], ['text', 'Text', FileText]];
const example = 'Routine follow-up. The patient brought a sleep diary and reports a more consistent bedtime. No measurements taken. We agreed to review the diary again next month.';
const blank = Object.fromEntries(sections.map(k => [k, '']));

export default function EncounterPage() {
  const { state } = useLocation();
  const { user } = useAuth();
  const notes = api.listNotes();
  const now = new Date();
  const today = new Set(notes.filter(n => new Date(n.createdAt).toDateString() === now.toDateString()).map(n => n.patientId));
  const [patient, setPatient] = useState(() => api.listPatients().find(p => p.id === state?.patientId));
  const [picker, setPicker] = useState('');
  const [mode, setMode] = useState('record');
  const [recording, setRecording] = useState(false);
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');
  const [selected, setSelected] = useState(null);
  const controller = useRef(null);
  const upload = useRef(null);

  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function attach(next) {
    if (!next) return;
    if (!/\.(mp3|wav|webm|m4a|mp4|ogg)$/i.test(next.name) || !next.size || next.size > 25 * 1024 * 1024) {
      return setError('Choose a nonempty audio file up to 25 MB in a supported format.');
    }
    setFile(next); setError('');
  }

  function sample() {
    if (!patient) setPatient(api.listPatients()[0]);
    setText(example); setMode('text'); setError('');
  }

  function reset() {
    setText(''); setFile(null); setPatient(null); setError(''); setMode('record');
  }

  async function submit(action, target = patient) {
    setError('');
    if (action === 'generate' && !text.trim()) return setError('Enter the encounter transcript first.');
    if (action === 'transcribe' && !file) return setError('Record or upload audio first.');
    if (action !== 'transcribe' && !target) return setPicker(action);
    if (action === 'manual') {
      setSelected({ patientId: target.id, patientName: target.name, origin: 'manual', status: 'draft',
        soap: { ...blank, subjective: mode === 'text' ? text : '' } });
      return;
    }
    const request = new AbortController();
    controller.current = request;
    setBusy(action === 'transcribe' ? 'Transcribing…' : 'Generating draft…');
    try {
      if (action === 'transcribe') {
        if (text.trim() && !window.confirm('Replace the current transcript with this recording?')) return;
        const transcript = await api.transcribeAudio(file, request.signal);
        if (!request.signal.aborted) { setText(transcript); setMode('text'); }
        return;
      }
      const result = await api.generateNote(text.trim(), user.region, request.signal);
      if (!request.signal.aborted) {
        setSelected(api.addNote(target.id, result));
        reset();
      }
    } catch (err) {
      if (!request.signal.aborted) setError(err.message);
    } finally { if (!request.signal.aborted) setBusy(''); }
  }

  const greeting = now.getHours() < 12 ? 'Good morning' : now.getHours() < 18 ? 'Good afternoon' : 'Good evening';
  const locked = recording || !!busy;
  return <>
    <div className="page-title row">
      <div><h1>{greeting}, {user.name.split(' ').length > 1 && /^Dr\.? /i.test(user.name) ? 'Dr. ' + user.name.split(' ').at(-1) : user.name.split(' ')[0]}</h1>
      <p className="subtitle">{user.demo ? 'Demo workspace · Changes reset on refresh' : 'Local workspace · Use fictional data only'}</p></div>
      <div className="date"><CalendarDays size={17} />{now.toLocaleDateString(undefined, { weekday:'long', month:'long', day:'numeric' })}</div>
    </div>

    <div className="columns">
      <section className="card padded encounter stack">
        <div className="row"><h2>New encounter</h2>
          {user.demo && !text && (!file || mode === 'text') && <button className="link" disabled={locked} onClick={sample}><CirclePlus size={16} />Try sample</button>}
        </div>
        <button className="patient-select actions" disabled={locked} onClick={() => setPicker('select')}>
          {patient ? <Avatar name={patient.name} /> : <UserRound size={19} />}
          <span className="grow">{patient ? <><strong>{patient.name}</strong><small>{patient.mrn}</small></> : 'Select or add a patient'}</span>
          <ChevronDown size={17} />
        </button>
        <div className="segments" role="group" aria-label="Encounter input">
          {modes.map(([id, title, Icon]) => <button key={id} aria-pressed={mode === id} disabled={locked}
            onClick={() => { setMode(id); setError(''); }}><Icon size={17} />{title}</button>)}
        </div>
        {mode === 'text' ? <div className="transcript">
          <textarea aria-label="Encounter transcript" value={text} maxLength={24000} disabled={locked}
            onChange={e => setText(e.target.value)} placeholder="Type or paste a fictional encounter transcript…" />
          <div className="row hint"><span>{text.length.toLocaleString()} / 24,000 characters</span>
            {text && <button className="link" disabled={locked} onClick={() => setText('')}>Clear</button>}</div>
        </div> : file ? <div className="recorder audio-review">
          <FileAudio2 /><strong>{file.name}</strong>
          <audio controls src={preview} />
          <button className="link destructive" disabled={locked} onClick={() => { setFile(null); setError(''); }}><X size={15} />Remove audio</button>
        </div> : mode === 'record' ? <AudioRecorder recording={recording} setRecording={setRecording} onComplete={attach} /> :
          <button className="dropzone recorder" onClick={() => upload.current.click()} onDragOver={e => e.preventDefault()}
            onDrop={e => { e.preventDefault(); attach(e.dataTransfer.files[0]); }}>
            <Upload size={26} /><strong>Choose a file or drop it here</strong><span>MP3, WAV, M4A, WebM or OGG · Up to 25 MB</span>
          </button>}
        <input hidden aria-label="Audio file" ref={upload} type="file" accept=".mp3,.wav,.webm,.mp4,.m4a,.ogg"
          onChange={e => { attach(e.target.files[0]); e.target.value = ''; }} />
        <p className="hint">{mode === 'text' ? 'Review your transcript before sending it to the AI service. Use fictional data only.' :
          'Use fictional audio only. Recordings up to 15 minutes are sent to the server when you transcribe.'}</p>
        <Message danger>{error}</Message>
        <div className="row submission">
          <button className="link" disabled={locked} onClick={() => submit('manual')}><FilePenLine size={17} />Write manually</button>
          <button className="primary" disabled={locked || (mode !== 'text' && !file) || text.length > 24000 && mode === 'text'}
            onClick={() => submit(mode === 'text' ? 'generate' : 'transcribe')}>
            {busy ? <span className="spinner" /> : <Sparkles size={17} />}
            {busy || (mode === 'text' ? 'Generate SOAP note' : 'Transcribe audio')}
          </button>
        </div>
      </section>
      <aside className="stack">
        <div className="summary">
          <div><strong>{today.size}</strong><span>Patients today</span></div>
          <div><strong>{notes.filter(n => n.status === 'draft').length}</strong><span>Open drafts</span></div>
          <div><strong>{notes.length}</strong><span>Total notes</span></div>
        </div>
        <section className="card padded recent">
          <div className="row panel-title"><h2>Recent notes</h2>
            <Link className="link" to="/notes">View all <ArrowRight size={15} /></Link></div>
          <NoteList notes={notes.slice(0, 3)} onOpen={setSelected} empty="Your notes will appear here" />
        </section>
        <ClinicalTools />
      </aside>
    </div>
    {picker && <PatientPicker onClose={() => setPicker('')} onSelect={p => {
      setPicker(''); setPatient(p); if (picker !== 'select') submit(picker, p);
    }} />}
    {selected && <NoteDialog note={selected} onChange={note => {
      if (!selected.id) reset();
      setSelected(note);
    }} onClose={() => setSelected(null)} />}
  </>;
}
