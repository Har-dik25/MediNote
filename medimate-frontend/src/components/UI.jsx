import { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Eye, EyeOff, Moon, Search, Sun, X } from 'lucide-react';
export { default as Message } from './Banner.jsx';

export function Brand() {
  return <span className="brand"><img src="/mark.svg" alt="" />MediMate</span>;
}

export function ThemeSwitch() {
  const [dark, setDark] = useState(() => document.documentElement.dataset.theme === 'dark');

  function toggleTheme() {
    const theme = dark ? 'light' : 'dark';
    document.documentElement.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]').content = dark ? '#ffffff' : '#0c1224';
    setDark(!dark);
    try { localStorage.setItem('mediTheme', theme); } catch { /* Session-only preference. */ }
  }

  return <button type="button" className="theme-switch" role="switch" aria-checked={dark}
    aria-label="Dark mode" title={dark ? 'Switch to light mode' : 'Switch to dark mode'} onClick={toggleTheme}>
    <Sun size={17} /><Moon size={16} />
  </button>;
}

export function initials(name) {
  const parts = name.trim().replace(/^Dr\.?\s+/i, '').split(/\s+/);
  return (parts[0][0] + (parts.length > 1 ? parts.at(-1)[0] : '')).toUpperCase();
}

export function Avatar({ name }) {
  return <span aria-hidden="true" className="avatar">{initials(name)}</span>;
}

export function Field({ label, icon: Icon, error, type, children, ...props }) {
  const id = useId();
  const [visible, setVisible] = useState(false);
  const field = { ...props, id, 'aria-invalid': !!error, 'aria-describedby': error ? id + '-error' : undefined };
  return <div className="field">
    <label htmlFor={id}>{label}</label>
    <div className={'control' + (Icon ? ' with-icon' : '')}>
      {Icon && <Icon size={19} />}
      {children ? <select {...field}>{children}</select> :
        <input {...field} type={visible ? 'text' : type} />}
      {type === 'password' && <button type="button" className="icon-btn reveal"
        aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible(!visible)}>
        {visible ? <EyeOff size={19} /> : <Eye size={19} />}
      </button>}
    </div>
    {error && <p className="error" id={id + '-error'}>{error}</p>}
  </div>;
}

export function SearchBox({ label, value, onChange }) {
  return <div className="control with-icon search">
    <Search size={18} />
    <input type="search" placeholder={label} aria-label={label} value={value} onChange={e => onChange(e.target.value)} />
  </div>;
}

export function Dialog({ title, children, onClose, large = false }) {
  const ref = useRef(null);
  const id = useId();
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return createPortal(<dialog ref={ref} aria-labelledby={id} className={large ? 'large' : ''}
    onCancel={event => { event.preventDefault(); onClose(); }}
    onClick={event => { if (event.target === ref.current) onClose(); }}>
    <div className="dialog-body">
      <div className="row dialog-title"><h2 id={id}>{title}</h2>
        <button type="button" className="icon-btn" aria-label="Close" onClick={onClose}><X size={20} /></button>
      </div>
      {children}
    </div>
  </dialog>, document.body);
}

export function Empty({ icon: Icon, title, children }) {
  return <div className="empty"><span className="icon-box"><Icon size={22} /></span>
    <h3>{title}</h3>{children}</div>;
}

export function formatDate(value, withTime = false) {
  if (!value) return '—';
  const date = new Date(value.length === 10 ? value + 'T12:00' : value);
  return date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric',
    ...(withTime && { hour: 'numeric', minute: '2-digit' }) });
}

export const regions = ['UK (NICE)', 'US (USPSTF)', 'EU (EMA)', 'WHO (Global)'];
export const specialties = [
  'General practice', 'Internal medicine', 'Family medicine', 'Pediatrics',
  'Cardiology', 'Dermatology', 'Endocrinology', 'Gastroenterology',
  'Neurology', 'Oncology', 'Psychiatry', 'Rheumatology',
  'Obstetrics and Gynecology', 'Orthopedics', 'Ophthalmology',
  'Otolaryngology (ENT)', 'Urology', 'Emergency medicine',
  'Anesthesiology', 'Radiology', 'Pathology', 'Surgery (General)',
  'Pulmonology', 'Nephrology', 'Infectious Disease', 'Other'
];
