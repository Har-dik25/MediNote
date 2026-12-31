import assert from 'node:assert/strict';
import { test, beforeEach } from 'node:test';
import { api, parseSoap } from '../src/api/index.js';

function storage() {
  const map = new Map();
  return {
    getItem: key => map.get(key) ?? null,
    setItem: (key, value) => map.set(key, value),
    removeItem: key => map.delete(key)
  };
}

beforeEach(() => {
  for (const key of ['localStorage', 'sessionStorage']) {
    Object.defineProperty(globalThis, key, { configurable: true, value: storage() });
  }
});

const profile = { name: 'Test User', email: 'user@example.test', password: 'test-password' };
const soap = { subjective: 'Example entry', objective: 'Not documented', assessment: 'None', plan: 'Review' };

test('parses multiline markdown and omits material following the SOAP sections', () => {
  assert.deepEqual(parseSoap('**Subjective:** Example entry\nObjective:\nNot documented\nAssessment: None\nPlan: Review\n---\nDisclaimer'), soap);
  assert.throws(() => parseSoap('The model did not return a note.'));
});

test('the demo can be edited without changing an existing browser profile', async () => {
  await api.signup(profile);
  assert.equal(localStorage.getItem('mockAccounts').includes(profile.password), false);
  const patient = api.createPatient({ name: 'Local patient', mrn: '001' });
  const note = api.addNote(patient.id, { soap, origin: 'manual' });
  api.approveNote(note.id);
  await api.logout();
  api.startDemo();
  assert.ok(!api.listPatients().some(p => p.id === patient.id));
  api.createPatient({ name: 'Demo patient', mrn: '001' });
  await api.logout();
  await api.login(profile.email, profile.password, true);
  assert.equal(api.listPatients().length, 1);
  assert.equal(api.listNotes()[0].status, 'approved');
  assert.equal(api.saveNote(note.id, soap).status, 'draft');
  api.deleteNotes(patient.id, note.id);
  assert.equal(api.listNotes().length, 0);
  assert.equal(api.listPatients()[0].lastVisit, null);
});

test('single-user legacy records stay available after login', async () => {
  localStorage.setItem('mockAccounts', JSON.stringify([{ ...profile, id: 'old' }]));
  localStorage.setItem('mockPatients', JSON.stringify([{ id: 'patient', name: 'Original', mrn: 'ID' }]));
  await api.login(profile.email, profile.password, false);
  assert.equal(api.listPatients()[0].name, 'Original');
  assert.equal(localStorage.getItem('mockAccounts').includes(profile.password), false);
  assert.throws(() => api.createPatient({ name: 'Duplicate', mrn: 'id' }));
  await api.logout();
  await api.signup({ ...profile, email: 'other@example.test' });
  assert.deepEqual(api.listPatients(), []);
});

test('failed generation never substitutes a sample note', async t => {
  t.mock.method(globalThis, 'fetch', async () => new Response('Unavailable', { status: 503 }));
  api.startDemo();
  const count = api.listNotes().length;
  await assert.rejects(api.generateNote('Fictional encounter', 'UK (NICE)'), { status: 503 });
  assert.equal(api.listNotes().length, count);
});
