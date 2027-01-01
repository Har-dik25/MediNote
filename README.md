<div align="center">
  <img src="medimate-frontend/public/mark.svg" alt="MediMate" width="72">
  <h1>MediMate</h1>
  <p>A clinical documentation prototype for fictional encounters</p>
  <a href="https://medi-note-rho.vercel.app/">Open MediMate</a> ·
  <a href="https://medi-note-rho.vercel.app/api/health">Check API health</a>
</div>

## Try the workspace

Choose **Explore demo** and then **Try sample**. Review the transcript, generate a SOAP note, edit the four sections and approve the draft. The demo opens with fictional records and resets when you refresh or leave it. The app also supports typed notes, microphone recordings and audio uploads.

**Use fictional information only.** The prototype stores profiles and saved patient records in the browser. It does not provide clinical-grade access controls, backups or synchronization. On the hosted site, audio submitted for transcription goes to the API server. The server organizes the text locally using MiniLM and explicit section rules. Only co-report searches send drug names to openFDA. All AI drafts require clinician review.

## How the deployment fits together

| Component | Hosted service | Purpose |
| --- | --- | --- |
| React and Vite | Vercel | Serves the workspace and forwards /api requests to the backend |
| FastAPI | Render | Runs the Python API and Whisper transcription on the server |
| Reference search | SQLite FTS5 on Render | Searches the bundled regional guideline excerpts, drug documents and ICD-10 entries |
| Draft generation | Local MiniLM and rules | Organizes the transcript into sections without adding reference text |

Both deployments use this repository. The Vercel project root is `medimate-frontend`. The Render service root is `backend`. The Docker image builds the search index and packages a small Whisper model before accepting requests. The local Python workflow below can use ChromaDB and sentence-transformers for vector search. See the [frontend guide](medimate-frontend/README.md) for storage, testing and routing details.

## Review a draft

Open **Compare with original transcript** in the first draft review. Check names, medication details, numbers, denials, uncertainty and who said what. The comparison is available until you close that review. Drafts condense some phrases and short replies. Check corrections against the original while it is available. They can include unrelated speech. The app has no automatic speaker identification.

Use **ICD-10-CM catalog** for a separate US code search. The API no longer turns every mention into a diagnosis code or a test suggestion. See [sources, tests and limitations](docs/accuracy.md).

## Run the hosted configuration locally

Use Docker and Node.js 22 or later. Neither a paid inference endpoint nor an API key is required. The image downloads public model weights during the build.

```sh
docker build -t medimate-api backend
docker run --rm -p 8000:7860 medimate-api
```

In a second terminal, run the following commands from the repository root.

```sh
cd medimate-frontend
npm ci
cp .env.example .env.local
npm run dev
```

The frontend uses Vite's development proxy. Open the URL Vite prints.

## Tests

For the backend use Python 3.12. To exercise the full deployment index and the MiniLM checks, set the two environment variables in the following example. On Windows use PowerShell's `$env:NAME = "value"` syntax.

```sh
cd backend
python -m pip install -r requirements-render.txt pytest httpx
export MEDIMATE_INDEX="$PWD/references.sqlite"
export MEDIMATE_MINILM="$PWD/.models/minilm"
python prepare_resources.py --model "$MEDIMATE_MINILM"
python lite_index.py
python -m pytest tests -q
```

For local transcription outside Docker, download the tiny model with `faster_whisper.utils.download_model` and point `MEDIMATE_WHISPER` to the model directory. Run `npm run lint`, `npm test` and `npm run build` in the frontend folder.

## 📂 Project Structure

```
MediNote/
├── backend/                # FastAPI backend, local inference and reference search
│   ├── data/               # Downloaded guidelines and vector db (generated)
│   ├── tests/              # Automated pytest suite
│   ├── setup_data.py       # Knowledge base initialization and scrapers
│   └── main.py             # API entrypoint
├── medimate-frontend/      # React + Vite frontend application
│   ├── src/                # UI components and pages
│   └── package.json        # Frontend dependencies
├── docs/                   # Architectural decisions and data docs
└── README.md               # You are here
```

## 🗺️ Roadmap

1. **FHIR / HL7 Integration:** Exporting generated SOAP notes directly into standard EHR systems (Epic, Cerner).
2. **Multi-Speaker Diarization:** Accurately attributing transcribed text to "Doctor" or "Patient".

---

## ⚠️ Important Disclaimers

- **Not for Clinical Use:** MediMate is a prototype and proof-of-concept. All AI-generated outputs MUST be reviewed by a qualified healthcare professional.
- **General Embeddings:** The embedding model (`all-MiniLM-L12-v2`) is a general-purpose model, not specifically trained on clinical corpora.

## 🤝 Contributing

Contributions are welcome! If you'd like to improve MediMate, please fork the repository, make your changes, and submit a Pull Request.

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.

---
<div align="center">
  <i>Built to give doctors their time back.</i>
</div>
