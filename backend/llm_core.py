"""Source-preserving draft generation. All model inference runs on the API host."""
import re

from semantic import MODEL_DIR, MODEL_ID, classify
from dialogue import organize

EMERGENCY_KEYWORDS = [
    "suicidal", "suicide", "self-harm", "overdose",
    "chest pain radiating", "crushing chest pain", "cardiac arrest",
    "stroke symptoms", "sudden weakness", "facial droop",
    "anaphylaxis", "anaphylactic", "severe allergic reaction",
    "seizure", "status epilepticus", "unresponsive",
    "severe bleeding", "hemorrhage", "massive haemorrhage",
    "breathing stopped", "not breathing", "choking",
]


SAFETY_DISCLAIMER = (
    "\n\n---\nAI-GENERATED DRAFT — NOT A MEDICAL DIAGNOSIS\n"
    "Check every section against the source before approval. For fictional examples only."
)

HEADINGS = ("subjective", "objective", "assessment", "plan")
# Speaker labels and measurements have priority over similarity to example sentences.
MARKER = re.compile(
    r"(?i)(?<!\w)(patient|pt|clinician|doctor|dr|provider|physician|nurse|doctor's assessment|"
    r"subjective|objective|assessment|impression|diagnosis|plan|history|exam|vitals|allergies|"
    r"medications|family history|follow[- ]up|[soap])\s*:\s*"
)
EXPLICIT = {
    "s": "subjective", "history": "subjective", "o": "objective", "exam": "objective",
    "vitals": "objective", "a": "assessment", "diagnosis": "assessment",
    "impression": "assessment", "doctor's assessment": "assessment", "p": "plan",
    **{key: key for key in HEADINGS},
}
REPORT = re.compile(r"\b(den(?:y|ied|ies)|report(?:s|ed)?|family history|mother|father|sister|brother|"
                    r"allerg(?:ic|y|ies)|stopped|at home|self[- ]reported|history of|hx of|"
                    r"taking|used to|complains?|describes?|presents? with)\b", re.I)
PLAN = re.compile(r"\b(we (?:will|agreed|plan|discussed|should meet|should review)|i (?:will|recommend|advised|prescribed)|"
                  r"plan (?:is|to)|ordered|prescribed|advised|referred|recommended|review in|return in|"
                  r"follow[- ]?up (?:in|with|arranged|scheduled)|start|continue|recheck|schedule|"
                  r"let['’]s (?:review|arrange|repeat|meet|check|schedule|see)|please (?:bring|return|keep|record)|"
                  r"we['’]ll (?:review|arrange|order|check|repeat|call|meet)|come back in)\b", re.I)
OBJECTIVE = re.compile(r"\b(on (?:exam|examination)|exam(?:ination)? (?:shows?|revealed)|"
                       r"labs? (?:show|result)|measured|observed|(?:lungs?|chest) (?:sound |are )?clear|"
                       r"(?:on repeat|repeat reading|repeat measurement)\b.{0,20}\d|"
                       r"(?:bp|blood pressure|hr|heart rate|pulse|temp(?:erature)?|spo2|"
                       r"oxygen saturation|weight|hba1c|respiratory rate)\b[^\n.!?]{0,28}\d|"
                       r"no (?:vitals|measurements|exam)(?: taken| recorded| performed)?)", re.I)
ASSESSMENT = re.compile(r"\b(?:assessment|impression|diagnosis) (?:is|was|of)|"
                        r"^(?:i suspect\b|i think\b|likely |possible |suspect(?:ed)? |consistent with |"
                        r"(?:this|it) (?:could be|may be|might be|is likely|looks like|is consistent with) |"
                        r"my (?:impression|assessment) is )", re.I)


def flag_out_of_scope(transcript):
    matched = [k for k in EMERGENCY_KEYWORDS if re.search(r"\b" + re.escape(k) + r"\b", transcript, re.I)]
    warning = ""
    if matched:
        warning = ("EMERGENCY keyword review · " + ", ".join(matched) +
                   ". Check the original wording, including denials and past history. "
                   "Escalate any immediate concern to a clinician. This tool cannot triage.")
    return {"is_emergency": bool(matched), "flags": matched, "warning": warning}


def _parts(text):
    """Keep source order, speaker, original units, negations and qualifications intact."""
    role = section = None
    start = 0
    blocks = []
    text = re.sub(r"(?im)(^|(?<=[.!?])\s+)(?:dr\.?|doctor)\s+[A-Z][\w'-]*\s*:", r"\1Doctor:", text)
    for marker in MARKER.finditer(text):
        blocks.append((role, section, text[start:marker.start()]))
        tag = marker[1].lower()
        start = marker.end()
        if tag in EXPLICIT:
            section = EXPLICIT[tag]
            role = None
        elif tag in {"allergies", "medications", "family history", "follow up", "follow-up"}:
            section = "plan" if tag.startswith("follow") else "subjective"
            start = marker.start()  # e.g. "Allergies: none" must retain its subject
            role = None
        else:
            role = {"pt": "Patient", "dr": "Doctor"}.get(tag, tag.capitalize())
            section = None
    blocks.append((role, section, text[start:]))
    for role, section, block in blocks:
        for raw in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z0-9])", block.strip()):
            line = raw.strip()
            if not line:
                continue
            label = section
            if not label:
                if role == "Patient" or line.endswith("?"):
                    label = "subjective"
                elif role and ASSESSMENT.search(line):
                    label = "assessment"
                elif PLAN.search(line) and not re.search(r"^(?:patient |i )?(?:reports?|denies|declined|stopped)\b", line, re.I):
                    label = "plan"
                elif REPORT.search(line):
                    label = "subjective"
                elif ASSESSMENT.search(line):
                    label = "assessment"
                elif OBJECTIVE.search(line):
                    label = "objective"
            yield role, label, line


def extract_clinical_entities(transcript):
    """Only prefill an explicitly stated assessment. Never turn mentions into current drugs."""
    condition = ""
    for _, label, line in _parts(transcript):
        if label == "assessment" and len(line) <= 100 and re.fullmatch(r"[\w '()./-]+", line):
            if not re.search(r"\b(no|not|negative|denies|possible|likely|suspect\w*|rule|family|history|"
                             r"uncertain|excluded|resolved|without|mother|father|versus|vs|may|might|could|think|consistent|looks)\b", line, re.I):
                condition = re.sub(r"^(?:assessment|impression|diagnosis) is\s+", "", line, flags=re.I).rstrip(".")
            break
    return {"drugs": [], "condition": condition}


def generate_soap_note(transcript: str, region: str = None) -> dict:
    """Classify source sentences locally. No reference text is inserted into the draft."""
    parts = list(_parts(transcript))
    unknown = [line for _, label, line in parts if label is None]
    predicted = iter(classify(unknown))
    labeled = [(role, label or next(predicted), line) for role, label, line in parts]
    sections, duplicates, review = organize(labeled, HEADINGS)
    note = "\n\n".join(f"{k.title()}:\n{v}" for k, v in sections.items())
    return {
        "mode": "extractive",
        "model": MODEL_ID if MODEL_DIR else "rules",
        "sections": sections,
        "duplicates_removed": duplicates,
        "review": review,
        "soap_note": note + SAFETY_DISCLAIMER,
        "context_used": "",
        "rag_enabled": False,
        "safety": flag_out_of_scope(transcript),
    }


def suggest_icd10_codes(assessment):
    from tools import suggest_icd10
    return suggest_icd10(assessment)
