<div align="center">
  <img src="medimate-frontend/public/mark.svg" alt="MediMate" width="72">
  <h1>MediMate</h1>
  <p>A clinical documentation prototype for fictional encounters</p>
  <a href="https://medi-note-rho.vercel.app/">Open MediMate</a> ·
  <a href="https://medi-note-rho.vercel.app/api/health">Check API health</a>
</div>

## Try the workspace

Choose **Explore demo** and then **Try sample**. Review the transcript, generate a SOAP note, edit the four sections and approve the draft. The demo opens with fictional records and resets when you refresh or leave it. The app also supports typed notes, microphone recordings and audio uploads.

**Use fictional information only.** The prototype stores profiles and saved patient records in the browser. It does not provide clinical-grade access controls, backups or synchronization. On the hosted site, audio submitted for transcription goes to the API server. Text submitted for generation goes to the API and Groq. Drug report queries use OpenFDA. All AI drafts require clinician review.

## How the deployment fits together

| Component | Hosted service | Purpose |
| --- | --- | --- |
| React and Vite | Vercel | Serves the workspace and forwards /api requests to the backend |
| FastAPI | Render | Runs the Python API and Whisper transcription on the server |
| Reference search | SQLite FTS5 on Render | Searches the bundled regional guideline excerpts, drug documents and ICD-10 entries |
| Draft generation | Groq | Uses the model selected by GROQ_MODEL on the backend |

Both deployments use this repository. The Vercel project root is `medimate-frontend`. The Render service root is `backend`. The Docker image builds the search index and packages a small Whisper model before accepting requests. The local Python workflow below can use ChromaDB and sentence-transformers for vector search. See the [frontend guide](medimate-frontend/README.md) for storage, testing and routing details.

## 🚀 Quickstart Guide

### Prerequisites
- Python 3.10+
- Node.js 22+
- At least 2GB of free disk space
- An API key from [Groq](https://console.groq.com)

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Har-dik25/MediNote.git
   cd MediNote
   ```

2. **Backend Setup:**
   ```bash
   cd backend
   # Windows
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   # macOS/Linux
   # python -m venv venv && source venv/bin/activate
   
   pip install -r requirements.txt
   ```
   Create a `.env` file in the `backend` directory and add your Groq API key:
   ```ini
   GROQ_API_KEY=your_groq_api_key_here
   ```

3. **Frontend Setup:**
   ```bash
   cd ../medimate-frontend
   npm ci
   cp .env.example .env.local
   ```

### Running the Application

1. **Initialize the Knowledge Base (One-time setup):**
   ```bash
   cd backend
   python setup_data.py
   ```
   *This script fetches regional guidelines (NICE, CDC, EMA, WHO), OpenFDA data, and builds the local ChromaDB vector index.*

2. **Start the Backend:**
   ```bash
   cd backend
   uvicorn main:app --reload
   ```

3. **Start the Frontend:**
   In a new terminal window:
   ```bash
   cd medimate-frontend
   npm run dev
   ```
   *Navigate to `http://localhost:5173` in your web browser.*

### Running Tests
Ensure system stability by running the backend test suite:
```bash
cd backend
python -m pytest tests/ -v
```

---

## 📂 Project Structure

```
MediNote/
├── backend/                # FastAPI backend, LLM integrations, RAG engines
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
2. **Local LLM Execution (Ollama):** Removing the Groq API dependency entirely by running a 4-bit quantized Llama 3 model directly on-device using Ollama.
3. **Multi-Speaker Diarization:** Accurately attributing transcribed text to "Doctor" or "Patient".

---

## ⚠️ Important Disclaimers

- **Not for Clinical Use:** MediMate is a prototype and proof-of-concept. All AI-generated outputs MUST be reviewed by a qualified healthcare professional.
- **General Embeddings:** The embedding model (`all-MiniLM-L6-v2`) is a general-purpose model, not specifically trained on clinical corpora.

## 🤝 Contributing

Contributions are welcome! If you'd like to improve MediMate, please fork the repository, make your changes, and submit a Pull Request.

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.

---
<div align="center">
  <i>Built to give doctors their time back.</i>
</div>
