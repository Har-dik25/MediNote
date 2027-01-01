import { localApi } from './mock.js';
import { apiFetch, ApiError } from './client.js';

export const sections = ['subjective', 'objective', 'assessment', 'plan'];

export function parseSoap(text) {
  const soap = Object.fromEntries(sections.map(k => [k, '']));
  let part;
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.replace(/\*\*|^#+\s*/g, '').trim();
    if (/^(ICD-?10|Guidelines|---$|⚠)/i.test(line)) break;
    const match = line.match(/^(Subjective|Objective|Assessment|Plan)\s*(?::\s*(.*)|$)/i);
    if (match) {
      part = match[1].toLowerCase();
      soap[part] = match[2] || '';
    } else if (part) soap[part] += '\n' + line;
  }
  if (!part) throw new ApiError(502, 'The returned note had no SOAP headings. Retry or write a note manually.');
  return Object.fromEntries(sections.map(k => [k, soap[k].trim()]));
}

export const api = {
  ...localApi,
  async generateNote(transcript, region, signal) {
    const data = await apiFetch('/generate-soap/text', { transcript, region }, signal);
    const raw = data.soap?.soap_note;
    if (!raw || /mocked response|^Error generating/i.test(raw)) throw new ApiError(503, 'AI generation is unavailable.');
    const structured = data.soap.sections;
    if (structured && !sections.every(k => typeof structured[k] === 'string' && structured[k].trim())) {
      throw new ApiError(502, 'Incomplete draft. Please review the transcript and try again.');
    }
    return { origin: 'ai', soap: structured || parseSoap(raw), extractive: data.soap.mode === 'extractive',
      duplicates: data.soap.duplicates_removed || 0,
      review: Array.isArray(data.soap.review) ? data.soap.review : [],
      tests: data.soap.mode === 'extractive' ? data.tests || [] : [],
      entities: data.extracted_entities, warning: data.soap.safety?.is_emergency
        ? data.soap.safety.warning || 'Review the safety flag on this encounter.' : '' };
  },
  async transcribeAudio(file, signal) {
    const form = new FormData();
    form.append('file', file);
    const { transcript } = await apiFetch('/transcribe', form, signal);
    if (!transcript?.trim()) throw new ApiError(422, 'No speech detected.');
    return transcript;
  },
  async tool(mode, first, second, region) {
    if (mode === 'codes') {
      const data = await apiFetch('/tools/icd10', { query: first, top_k: 8 });
      return data.suggestions?.map(item => item.code + '  ' + item.description).join('\n\n')
        || 'No matching codes. Try the code or a shorter description.';
    }
    if (mode === 'interaction') {
      const data = await apiFetch('/tools/drug-interaction', { drug1: first, drug2: second });
      return data.interaction || 'No reports returned. This does not establish safety.';
    }
    const path = mode === 'guideline'
      ? '/tools/guidelines?' + new URLSearchParams({ query: first, region })
      : '/tools/drug-info?' + new URLSearchParams({ drug_name: first });
    const data = await apiFetch(path);
    return data.result || 'No matches found.';
  }
};

export { ApiError };
