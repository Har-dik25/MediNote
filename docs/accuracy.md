# Checking MediMate drafts

MediMate is a prototype for fictional information. The checks below assess source fidelity and search behavior. They do not measure clinical accuracy or establish suitability for patient care.

## How the draft works

- On the hosted API, [Whisper Tiny](https://huggingface.co/Systran/faster-whisper-tiny) transcribes uploads locally with speech detection enabled. Check transcription errors before generating a draft. The model can miss quiet speech and confuse names or numbers.
- Explicit section and speaker markers and common cues take priority. A quantized [MiniLM sentence encoder](https://huggingface.co/sentence-transformers/all-MiniLM-L12-v2) compares up to 64 ambiguous sentences with example phrases. It also reorders relevant regional reference excerpts. The Docker build pins the revision and verifies both files. No Hugging Face inference requests or Groq calls are made.
- Short answers stay paired with their questions. Common greetings and repetitions are removed. The system only merges nearby paraphrases when speaker, section and normalized wording agree and their MiniLM similarity reaches 0.85. Up to 96 distinct sentences are compared for paraphrases. Exact duplicates do not require inference.
- The draft can still retain questions, repetitions and quoted instructions. A narrow correction rule handles explicit changes to a single medication regimen. Check corrections against the original transcript, especially doses and timing. It cannot independently diagnose or reconcile conflicting accounts. Ambiguous or excess sentences default to Subjective. Review the wording and section placement. Keyword alerts can include historical or negated mentions. Absence of an alert cannot rule out an emergency.
- Codes are a separate manual lookup. The list of tests is derived only from plan text. It can miss abbreviations and conditional wording. Editing the note clears the extracted list. The original transcript comparison is kept in the initial review only. The saved draft still contains source wording.

## Model comparison on fictional English inputs

The [comparison script](../backend/tests/compare_models.py) checks whether a model ranks an equivalent sentence above one with a changed fact. It also checks the section classifier without the extra speaker and section rules. Run it with one or more model folders containing the quantized ONNX file named model.onnx and the corresponding tokenizer.json. Each folder uses the same pooling code. The sentence triplets and section checks are separate from the [nine dialogues](../backend/tests/dialogues.json).

| Model | Closer paraphrase out of 20 | Correct section out of 15 |
| --- | ---: | ---: |
| [Original MiniLM-L6](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | 12 | 9 |
| [Paraphrase MiniLM-L6](https://huggingface.co/sentence-transformers/paraphrase-MiniLM-L6-v2) | 12 | 9 |
| [Selected MiniLM-L12](https://huggingface.co/sentence-transformers/all-MiniLM-L12-v2) | 14 | 10 |

These are small development checks. The results do not establish a clinical accuracy rate. The [conversation tests](../backend/tests/test_dialogues.py) separately check changed doses, times, body sides, symptom denials, uncertain assessments and unanswered questions. Audio transcription errors are outside this text comparison.

## Reference data

- [CDC FY 2027 ICD-10-CM distribution](https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Publications/ICD10CM/2027/icd10cm-code-descriptions-2027.zip) provides 74,879 code descriptions. The hosted index streams the official text from a compressed copy. Rebuild it with `python prepare_resources.py --codes` in the backend directory. The script verifies the archive before writing. Check the [CMS effective dates](https://www.cms.gov/medicare/coding-billing/icd-10-codes) before using an edition. The optional older ChromaDB setup has a smaller catalog.
- The [openFDA label API](https://open.fda.gov/apis/drug/label/) supplied 31 additional product records on 2026-12-31. Each row in `backend/data/fda_products.json` identifies one example by generic name, route, label date and set ID. The import matched one listed substance and exact generic and route fields. The original label is linked through [DailyMed](https://dailymed.nlm.nih.gov/dailymed/). Formulations vary. An ingredient search cannot determine the patient's formulation.
- The FDA [adverse event API](https://open.fda.gov/apis/drug/event/) returns counts of co-reports only. These counts cannot establish causation, interaction or safety.
- Existing archived guidelines can be outdated or incomplete. Consult the linked publication. US lookups include direct [NHLBI asthma guidance](https://www.nhlbi.nih.gov/health-topics/asthma-management-guidelines-2020-updates) and CDC overviews for [type 2 diabetes](https://www.cdc.gov/diabetes/about/about-type-2-diabetes.html), [high blood pressure](https://www.cdc.gov/high-blood-pressure/about/index.html) and [COPD](https://www.cdc.gov/copd/about/index.html). Source coverage varies by region.

## Reproducible cases

See [test_accuracy.py](../backend/tests/test_accuracy.py). Four fictional transcripts were also tested on the original deployed API. These are small regression checks without a clinical gold standard.

| Input | Observed before | Expected after |
| --- | --- | --- |
| Cough with fever and chest pain denied | Five suggested codes including both denials, three tests | Preserve denials and omit automatic codes and tests |
| Family diabetes, stopped medicine, allergy | Diabetes selected as patient condition and both drugs prefilled | Preserve the original history, blood pressure and follow-up without prefilled drugs or diabetes |
| Possible migraine, no nausea | Nausea code and imaging suggestion | Retain uncertainty, no automatic codes or inferred imaging |
| Paperwork only | No extra codes or tests | Preserve the empty assessment and plan |
