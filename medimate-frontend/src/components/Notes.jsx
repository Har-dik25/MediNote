import { useState } from 'react';
import { Check, ChevronRight, Copy, FileText, Pencil, Printer, Trash2 } from 'lucide-react';
import { api, sections } from '../api/index.js';
import { Avatar, Dialog, Empty, Message, formatDate } from './UI.jsx';
import { useToast } from '../context/ToastContext.jsx';
import ClinicalTools from './ClinicalTools.jsx';

export function NoteList({ notes, onOpen, empty = 'No notes yet' }) {
  if (!notes.length) return <Empty title={empty} icon={FileText} />;
  return <div>{notes.map(note =>
    <button key={note.id} className="list-row" onClick={() => onOpen(note)}>
      <Avatar name={note.patientName} />
      <span className="grow"><strong>{note.patientName}</strong><small>{formatDate(note.createdAt, true)}</small></span>
      {note.warning && <span className="flag">Flagged</span>}
      <span className={'badge ' + note.status}>{note.status}</span><ChevronRight size={17} />
    </button>)}</div>;
}

// Older versions saved Quill HTML. Render only its text, never the original markup.
function noteText(note, section) {
  const value = note.soap[section] || '';
  if (note.origin !== 'legacy' || !/<(p|ul|ol|div|h[1-6]|br)\b/i.test(value)) return value;
  return new DOMParser().parseFromString(value.replace(/<\/p>|<br\s*\/?>/gi, '\n'), 'text/html').body.textContent.trim();
}

export function NoteDialog({ note, onClose, onChange, onDelete }) {
  const [editing, setEditing] = useState(!note.id);
  const [error, setError] = useState('');
  const { showToast } = useToast();
  const [fields, setFields] = useState(() => Object.fromEntries(sections.map(k => [k, noteText(note, k)])));
  const approved = note.status === 'approved';

  function save() {
    if (editing && !Object.values(fields).some(v => v.trim())) return setError('Enter at least one section.');
    try {
      const saved = !note.id ? api.addNote(note.patientId, { origin: 'manual', soap: fields })
        : editing ? api.saveNote(note.id, fields) : api.approveNote(note.id);
      setError(''); setEditing(false); onChange(saved);
      showToast(editing ? 'Draft saved.' : 'Note approved.', 'success');
    } catch (err) { setError(err.message); }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(sections.map(k => k.toUpperCase() + '\n' + fields[k]).join('\n\n'));
      showToast('Copied to clipboard.', 'success');
    } catch { setError('Clipboard access is unavailable. Select the text to copy it.'); }
  }

  function close() {
    if (editing && sections.some(k => fields[k] !== noteText(note, k)) && !window.confirm('Discard unsaved changes?')) return;
    onClose();
  }

  return <Dialog title={note.patientName + ' · SOAP note'} onClose={close} large>
    <div className="stack">
      <div className="row"><p className="hint">{note.createdAt ? formatDate(note.createdAt, true) : 'New manual note'}</p>
        <span className={'badge ' + note.status}>{note.status}</span></div>
      <Message danger>{note.warning?.replace(/\*\*/g, '')}</Message>
      {note.origin !== 'manual' && <Message>{note.origin === 'example' ? 'Fictional example' : note.origin === 'legacy' ? 'Imported prototype note' : note.extractive ? 'Draft organized from the transcript' : 'AI-generated note'} · Requires clinician review. For evaluation only.</Message>}
      {note.review?.map(message => <Message key={message}>{message}</Message>)}
      {note.original && <details className="source-review">
        <summary>Compare with original transcript</summary>
        {!!note.duplicates && <p className="hint">{note.duplicates} repeated {note.duplicates === 1 ? 'statement' : 'statements'} removed from this draft.</p>}
        <p className="hint">Available until you close this review. Check speaker attribution, numbers and missing details.</p>
        <p>{note.original}</p>
      </details>}
      <div className="soap">
        {sections.map(k => <section key={k}>
          <h3>{k}</h3>
          {editing ? <textarea aria-label={k} value={fields[k]} rows={4} onChange={e => setFields({ ...fields, [k]: e.target.value })} />
            : <p>{fields[k] || 'Not recorded'}</p>}
        </section>)}
      </div>
      <Message danger>{error}</Message>
      <div className="actions note-actions">
        {onDelete && !editing && <button className="icon-btn destructive" aria-label="Delete note" onClick={() => onDelete(note.id)}><Trash2 size={18} /></button>}
        {editing ? <>
          <button className="secondary" onClick={() => {
            if (!note.id) return close();
            setFields(Object.fromEntries(sections.map(k => [k, noteText(note,k)])));
            setError(''); setEditing(false);
          }}>Cancel</button>
          <button className="primary" onClick={save}>Save draft</button>
        </> : <>
          <button className="secondary" onClick={() => setEditing(true)}><Pencil size={16} /> Edit note</button>
          {approved ? <>
            <button className="secondary" onClick={copy}><Copy size={16} /> Copy</button>
            <button className="primary" onClick={() => window.print()}><Printer size={16} /> Print</button>
          </> : <button className="primary" onClick={save}><Check size={17} /> Approve and save</button>}
        </>}
      </div>
      {!editing && <div className="references stack">
        {note.extractive && !!note.tests?.length && <section><h3>Tests mentioned in the plan</h3>{note.tests.map((v,i) =>
          <p key={i}><strong>{v.test}</strong> · {v.rationale}</p>)}</section>}
        <ClinicalTools entities={note.extractive ? note.entities : undefined} />
      </div>}
    </div>
  </Dialog>;
}
