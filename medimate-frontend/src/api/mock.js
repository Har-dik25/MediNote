// Local prototype profiles. Existing installations use the mock* storage keys.
// This is browser-local storage, not a production authentication service.
import { ApiError } from './client.js';

function read(key, fallback) {
  const data = localStorage.getItem(key);
  return data ? JSON.parse(data) : fallback;
}

function write(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    throw new ApiError(0, 'Browser storage is unavailable or full. Your changes were not saved.');
  }
}

const accounts = () => read('mockAccounts', []);
const uid = () => crypto.randomUUID();
let current;
let demo;

async function verifier(password, salt) {
  const encode = text => new TextEncoder().encode(text);
  const key = await crypto.subtle.importKey('raw', encode(password), 'PBKDF2', false, ['deriveBits']);
  const bytes = await crypto.subtle.deriveBits({
    name: 'PBKDF2', hash: 'SHA-256', salt: encode(salt), iterations: 600000
  }, key, 256);
  return btoa(String.fromCharCode(...new Uint8Array(bytes)));
}

function profile(account) {
  const user = { ...account };
  delete user.password;
  delete user.salt;
  delete user.verifier;
  return user;
}

function open(account, remember) {
  const user = profile(account);
  localStorage.removeItem('mockSession');
  sessionStorage.removeItem('mediSession');
  if (remember) write('mockSession', { user });
  else sessionStorage.setItem('mediSession', user.id);
  current = user;
  return { user };
}

function session() {
  if (!current) throw new ApiError(401, 'Sign in again to continue.');
  return current;
}

function records() {
  const user = session();
  if (user.demo) return demo;
  return read('mediRecords:' + user.id, { patients: [], notes: [] });
}

function save(data) {
  const user = session();
  if (user.demo) demo = data;
  else write('mediRecords:' + user.id, data);
}

// Prior versions had a single shared list. Only import when ownership is unambiguous.
function importLegacy(user) {
  if (localStorage.getItem('mediRecords:' + user.id) || accounts().length !== 1) return;
  const patients = read('mockPatients', []);
  const notes = read('mockNotes', []).map(note => ({ ...note, origin: 'legacy' }));
  write('mediRecords:' + user.id, { patients, notes });
}

function changeNote(id, change) {
  const data = records();
  const index = data.notes.findIndex(n => n.id === id);
  if (index < 0) throw new ApiError(404, 'Note not found.');
  const note = { ...data.notes[index], ...change };
  data.notes[index] = note;
  save(data);
  return note;
}

export const localApi = {
  async me() {
    const id = sessionStorage.getItem('mediSession') || read('mockSession', null)?.user?.id;
    const account = id && accounts().find(a => a.id === id);
    if (!account) throw new ApiError(401, 'Sign in to continue.');
    current = profile(account);
    importLegacy(current);
    return { user: current };
  },

  async signup({ password, ...fields }) {
    const salt = uid();
    const account = { ...fields, salt, verifier: await verifier(password, salt), id: uid(), role: 'clinician' };
    const list = accounts();
    if (list.some(a => a.email.toLowerCase() === account.email.toLowerCase())) {
      throw new ApiError(409, 'An account with this email already exists. Try signing in.');
    }
    write('mockAccounts', [...list, account]);
    write('mediRecords:' + account.id, { patients: [], notes: [] });
    return open(account, false);
  },

  async login(email, password, remember) {
    const list = accounts();
    const account = list.find(a => a.email.toLowerCase() === email.toLowerCase());
    const valid = account && (account.salt
      ? await verifier(password, account.salt) === account.verifier
      : account.password === password);
    if (!valid) throw new ApiError(401, 'Email or password is incorrect for this browser.');
    if (!account.salt) {
      account.salt = uid();
      account.verifier = await verifier(password, account.salt);
      delete account.password;
      write('mockAccounts', list);
    }
    importLegacy(account);
    return open(account, remember);
  },

  startDemo() {
    current = { id: 'demo', name: 'Dr. Maya Chen', email: 'maya@example.test', demo: true,
      specialty: 'General practice', clinicName: 'Valley Practice', region: 'UK (NICE)' };
    const patients = ['Avery Parker', 'Alex Morgan', 'Jamie Ellis', 'Sam Rivera'].map((name, i) => ({
      id: 'demo-' + i, name, mrn: 'MRN-104' + i, dob: ['1990-03-18', '1987-07-04', '1995-10-06', '1976-08-12'][i]
    }));
    const cases = [
      ['Annual check-in', 'Reports no changes since the last appointment.', 'Return for the scheduled annual visit.'],
      ['Sleep diary review', 'Brought a two-week sleep diary to the visit.', 'Continue the diary until the next visit.'],
      ['Follow-up visit', 'Reports returning to the usual daily routine.', 'Arrange the requested follow-up appointment.'],
      ['Routine visit', 'Would like a copy of the previous visit summary.', 'Provide a copy of the visit summary.']
    ];
    const notes = patients.map((p, i) => {
      const [assessment, subjective, plan] = cases[i];
      const createdAt = new Date(Date.now() - [0, 1, 27, 52][i] * 3600000).toISOString();
      p.lastVisit = createdAt;
      return { id: uid(), patientId: p.id, patientName: p.name, createdAt, origin: 'example',
        status: i % 2 ? 'approved' : 'draft', soap: { subjective, objective: 'No measurements recorded.', assessment, plan } };
    });
    demo = { patients, notes };
    return current;
  },

  async logout() {
    const wasDemo = current?.demo;
    demo = null;
    current = null;
    if (!wasDemo) {
      localStorage.removeItem('mockSession');
      sessionStorage.removeItem('mediSession');
    }
  },

  async updateProfile(fields) {
    const user = { ...session(), ...fields };
    if (!user.demo) {
      const list = accounts().map(a => a.id === user.id ? { ...a, ...fields } : a);
      write('mockAccounts', list);
    }
    current = user;
    return { user };
  },

  listPatients() { return records().patients; },
  createPatient(fields) {
    const data = records();
    const mrn = fields.mrn.trim() || 'MRN-' + uid().slice(0, 8).toUpperCase();
    if (data.patients.some(p => p.mrn.toLowerCase() === mrn.toLowerCase())) {
      throw new ApiError(409, 'This record number is in use. Choose another or select the existing patient.');
    }
    const patient = { ...fields, id: uid(), mrn, name: fields.name.trim(), lastVisit: null };
    data.patients.unshift(patient);
    save(data);
    return patient;
  },

  listNotes() { return records().notes; },
  addNote(patientId, result) {
    const data = records();
    const patient = data.patients.find(p => p.id === patientId);
    if (!patient) throw new ApiError(404, 'Select a patient first.');
    const createdAt = new Date().toISOString();
    const note = { ...result, id: uid(), patientId, patientName: patient.name, createdAt, status: 'draft' };
    data.notes.unshift(note);
    patient.lastVisit = createdAt;
    save(data);
    return note;
  },
  saveNote(id, soap) { return changeNote(id, { soap, status: 'draft', tests: [], icd10: [], entities: undefined }); },
  approveNote(id) { return changeNote(id, { status: 'approved' }); },
  deleteNotes(patientId, id) {
    const data = records();
    data.notes = data.notes.filter(n => n.patientId !== patientId || (id && n.id !== id));
    const patient = data.patients.find(p => p.id === patientId);
    if (patient) patient.lastVisit = data.notes.find(n => n.patientId === patientId)?.createdAt || null;
    save(data);
  }
};
