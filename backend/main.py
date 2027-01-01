from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import tempfile
import os
from typing import Optional

from database import get_user_by_email, create_user, verify_password

from audio_processor import process_audio
from semantic import MODEL_DIR, MODEL_ID
from llm_core import generate_soap_note, extract_clinical_entities
from tools import check_drug_interaction, lookup_guideline, suggest_icd10, lookup_drug_info, suggest_tests
from rag_engine import get_collection_stats, RAG_AVAILABLE

app = FastAPI(
    title="MediMate API",
    description="Backend API for the MediMate Medical Copilot",
    version="1.0.0"
)

# Enable CORS for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://medi-note-rho.vercel.app", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models for request bodies
class TranscriptRequest(BaseModel):
    transcript: str = Field(max_length=24000)
    region: Optional[str] = None

class DrugInteractionRequest(BaseModel):
    drug1: str
    drug2: str

class QueryRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=20)
    region: Optional[str] = None

class SignupRequest(BaseModel):
    name: str
    email: str
    password: str
    clinicName: Optional[str] = None
    specialty: Optional[str] = None
    phone: Optional[str] = None
    region: Optional[str] = None

class LoginRequest(BaseModel):
    email: str
    password: str

@app.get("/api/health")
async def health_check():
    """Returns the health status of the API and RAG database."""
    stats = get_collection_stats() if RAG_AVAILABLE else {}
    return {
        "status": "healthy",
        "revision": os.getenv("RENDER_GIT_COMMIT", "local")[:12],
        "retrieval": "full-text" if os.getenv("MEDIMATE_INDEX") else "vector",
        "rag_available": RAG_AVAILABLE,
        "draft_engine": MODEL_ID if MODEL_DIR else "rules",
        "code_edition": "ICD-10-CM FY 2027" if os.getenv("MEDIMATE_INDEX") else "local",
        "collection_stats": stats
    }

@app.post("/api/generate-soap/text")
def generate_soap_from_text(request: TranscriptRequest):
    """Keep blocking inference off the event loop and reject simulated results."""
    text = request.transcript.strip()
    if not text:
        raise HTTPException(400, "Transcript cannot be empty.")
    soap = generate_soap_note(text, region=request.region)
    if soap.get("mode") == "mock":
        raise HTTPException(503, "AI generation is not configured. You can still write a note manually.")
    if soap.get("mode") == "error":
        raise HTTPException(502, "AI generation failed. Try again or write a note manually.")
    if not any(section != "Not documented" for section in soap["sections"].values()):
        raise HTTPException(422, "No visit details found. Add the patient's responses or the clinician's findings.")
    return {
        "soap": soap,
        # A full conversation is not a diagnosis or a coding query.
        "icd10": [],
        "tests": suggest_tests(text, top_k=5, region=request.region),
        "extracted_entities": extract_clinical_entities(text)
    }


@app.post("/api/transcribe")
def transcribe(file: UploadFile = File(...)):
    suffix = os.path.splitext(file.filename or "")[1].lower()
    if suffix not in {".mp3", ".wav", ".webm", ".m4a", ".mp4", ".ogg"}:
        raise HTTPException(400, "Unsupported audio format.")
    if file.size is None or not 0 < file.size <= 25 * 1024 * 1024:
        raise HTTPException(413, "Choose a nonempty recording up to 25 MB.")
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "audio" + suffix)
        with open(path, "wb") as output:
            while chunk := file.file.read(1024 * 256):
                output.write(chunk)
        try:
            transcript = process_audio(path)
        except Exception as exc:
            raise HTTPException(422, "Could not transcribe this audio. Try a shorter MP3 or WAV file.") from exc
    if not transcript:
        raise HTTPException(422, "No speech detected. Try another recording.")
    return {"transcript": transcript}


@app.post("/api/generate-soap/audio")
def generate_soap_from_audio(file: UploadFile = File(...), region: Optional[str] = Form(None)):
    transcript = transcribe(file)["transcript"]
    if len(transcript) > 24000:
        raise HTTPException(413, "Please use a shorter recording.")
    return {"transcript": transcript, **generate_soap_from_text(TranscriptRequest(transcript=transcript, region=region))}


@app.post("/api/tools/drug-interaction")
def check_interaction(request: DrugInteractionRequest):
    """Check FDA co-reports. These cannot determine interaction status."""
    result = check_drug_interaction(request.drug1, request.drug2)
    return {"interaction": result}

@app.get("/api/tools/guidelines")
def get_guidelines(query: str, region: Optional[str] = None):
    """Searches clinical guidelines."""
    result = lookup_guideline(query, region=region)
    return {"result": result}

@app.get("/api/tools/drug-info")
def get_drug_info(drug_name: str):
    """Looks up drug information from local RAG."""
    result = lookup_drug_info(drug_name)
    return {"result": result}

@app.post("/api/tools/icd10")
def get_icd10(request: QueryRequest):
    """Suggests ICD-10 codes based on clinical query."""
    result = suggest_icd10(request.query, top_k=request.top_k)
    return {"suggestions": result}

@app.post("/api/tools/tests")
def get_tests(request: QueryRequest):
    """Find explicitly documented tests in a plan."""
    result = suggest_tests(request.query, top_k=request.top_k, region=request.region)
    return {"suggestions": result}

# --- Authentication Endpoints ---

@app.post("/api/auth/signup")
async def signup(request: SignupRequest):
    """Registers a new user."""
    # The dictionary conversion lets us pass it directly to create_user
    user_data = request.model_dump()
    
    # Validation checks
    if not user_data.get('name') or not user_data['name'].strip():
        raise HTTPException(status_code=400, detail="Name is required.")
    if not user_data.get('email') or '@' not in user_data['email']:
        raise HTTPException(status_code=400, detail="Valid email is required.")
    if not user_data.get('password') or len(user_data['password']) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
        
    created_user = create_user(user_data)
    if not created_user:
        # Email already exists
        raise HTTPException(status_code=409, detail="An account with this email already exists. Try signing in instead.")
        
    return {"user": created_user}

@app.post("/api/auth/login")
async def login(request: LoginRequest):
    """Logs in an existing user."""
    user = get_user_by_email(request.email)
    
    if not user or not verify_password(request.password, user['password_hash']):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
        
    # Return user details without password hash
    user_response = {
        "id": user['id'],
        "name": user['name'],
        "email": user['email'],
        "clinicName": user['clinicName'],
        "specialty": user['specialty'],
        "phone": user['phone'],
        "region": user['region'],
        "role": user['role']
    }
    return {"user": user_response}

@app.get("/api/auth/me")
async def get_me():
    """Dummy endpoint to satisfy frontend session check."""
    # Since we are not actually setting cookies in this basic setup,
    # we just return unauthorized so the frontend forces a login.
    raise HTTPException(status_code=401, detail="Not authenticated")

@app.post("/api/auth/logout")
async def logout():
    """Logout endpoint stub."""
    return {}

@app.patch("/api/auth/profile")
async def update_profile():
    """Profile update endpoint stub."""
    raise HTTPException(status_code=501, detail="Profile update not yet implemented")
