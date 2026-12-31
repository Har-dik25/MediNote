"""Reference lookup is separate from patient documentation."""
from functools import lru_cache
import json
from pathlib import Path
import re

import requests

from llm_core import _parts
from rag_engine import search_guidelines, search_icd10, _resolve_region_filter
from semantic import rerank

DATA = Path(__file__).parent / "data"


def check_drug_interaction(drug1, drug2):
    """Return only a co-report count. A sampled adverse event is not evidence of an interaction."""
    a, b = drug1.strip(), drug2.strip()
    if not all(re.fullmatch(r"[\w .+/-]{1,100}", d) for d in (a, b)) or a.casefold() == b.casefold():
        return "Enter two different drug names."
    query = f'patient.drug.medicinalproduct:"{a}" AND patient.drug.medicinalproduct:"{b}"'
    try:
        response = requests.get("https://api.fda.gov/drug/event.json",
                                params={"search": query, "limit": 1}, timeout=10)
        if response.status_code == 404:
            return ""
        response.raise_for_status()
        data = response.json()
        if not data.get("results"):
            return ""
        total = data["meta"]["results"]["total"]
        return (f"FDA reports mentioning both {a} and {b} · {total:,}\n\n"
                "These reports cannot establish an interaction or prove that a combination is safe. "
                "Review the full labels with a pharmacist.\nhttps://open.fda.gov/apis/drug/event/")
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return "Error reaching FDA reports. Interaction status is unknown."


@lru_cache(maxsize=1)
def _links():
    links = {}
    for path in DATA.glob("*_guidelines/*.txt"):
        with path.open(encoding="utf-8") as file:
            match = re.search(r"^Source: (https://\S+)", file.read(600), re.M)
        if match:
            links[path.stem] = match[1]
    return links


US = {
    "asthma": ("NHLBI · Asthma management updates",
               "https://www.nhlbi.nih.gov/health-topics/asthma-management-guidelines-2020-updates"),
    "hypertension": ("CDC · High blood pressure overview", "https://www.cdc.gov/high-blood-pressure/about/index.html"),
    "type 2 diabetes": ("CDC · Type 2 diabetes overview", "https://www.cdc.gov/diabetes/about/about-type-2-diabetes.html"),
    "copd": ("CDC · COPD overview", "https://www.cdc.gov/copd/about/index.html"),
}
TOPICS = {"high blood pressure": "hypertension", "t2dm": "type 2 diabetes",
          "chronic obstructive pulmonary disease": "copd", "ckd": "chronic kidney disease",
          "t1dm": "type 1 diabetes", "uti": "urinary tract infection"}


def lookup_guideline(condition, top_k=3, region=None):
    """Use a lexical and region gate before reranking. Link to the uncut source."""
    topic = re.sub(r"\b(treatment|management|guidelines?|recommendations?|for|of|the|in)\b", " ",
                   condition.casefold())
    topic = " ".join(topic.split())
    topic = TOPICS.get(topic, topic)
    area = _resolve_region_filter(region)
    missing = "No matching reference in this region. Try the condition name or change region in Settings."
    if not topic or len(topic) > 150:
        return missing
    if area == "North America" and topic in US:
        return "\n".join(US[topic])
    search_topic = re.sub(r"\btype\s*[12]\b", "", topic).strip() if "diabetes" in topic else topic
    results = search_guidelines(search_topic, top_k=20, region=region)
    # Require an actual topic match even when using the optional vector index.
    terms = re.findall(r"\w+", topic)
    type_id = re.search(r"type\s*([12])", topic)
    candidates = []
    for r in results:
        meta = r["metadata"]
        if area and meta.get("region") != area:
            continue
        name = meta.get("guideline", "").lower().replace("_", " ")
        if type_id and "diabetes" in topic and "diabetes" in name:
            if re.search(r"type\s*[12]", name) and not re.search(r"type\s*" + type_id[1], name):
                continue
        title = re.sub(r"type([12])", r"type \1", name)
        key_terms = [t for t in terms if len(t) >= 3 and t not in {"type", "and", "with", "adult", "adults"}]
        if not any(re.search(r"\b" + re.escape(term) + r"s?\b", title) for term in key_terms):
            continue
        full = title + " " + r["text"].lower()
        if terms and all(re.search(r"\b" + re.escape(t) + r"s?\b", full) for t in terms if not t.isdigit()):
            candidates.append(r)
    parts = []
    seen = set()
    for r in rerank(condition, candidates[:10]):
        name = r["metadata"].get("guideline", "")
        url = _links().get(name)
        if not url or name in seen:
            continue
        text = r["text"].split("====\n")[-1]
        # Avoid broken chunk boundaries, navigation and fragments of clinical instructions.
        sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
        excerpt = next((s.strip() for s in sentences if 40 <= len(s) <= 400 and
                        re.match(r"[A-Z]", s) and s.endswith(".") and
                        any(re.search(r"\b" + re.escape(t) + r"s?\b", s.lower()) for t in terms if len(t) > 2)), "")
        if not excerpt:
            continue
        meta = r["metadata"]
        header = f"{meta['source']} · {name.replace('_', ' ')} · {meta['region']}"
        parts.append("\n".join(filter(None, (header, excerpt, url))))
        seen.add(name)
        if len(parts) >= top_k:
            break
    if not parts and candidates:
        name = candidates[0]["metadata"].get("guideline")
        if name in _links():
            parts.append(f"{candidates[0]['metadata']['source']} · {name.replace('_', ' ')} · Full source\n{_links()[name]}")
    if not parts:
        return missing
    return "\n\n".join(parts) + "\n\nReference excerpts may lack context. Check the original publication for current guidance."


def lookup_nice_guideline(condition, top_k=3):
    return lookup_guideline(condition, top_k=top_k, region="UK")


def suggest_icd10(description, top_k=5):
    """Catalog matches for an explicit lookup, not diagnoses inferred from conversation."""
    if not description.strip() or len(description) > 160:
        return []
    results = search_icd10(description, top_k=top_k)
    return [{
        "code": r["metadata"]["code"],
        "description": next((line[13:] for line in r["text"].splitlines() if line.startswith("Description: ")), ""),
        "category": r["metadata"].get("category", "ICD-10-CM"),
        "relevance_score": None if r.get("method") == "bm25" else round(1 - r["distance"], 3),
    } for r in results]


TEST_KEYWORDS = [
    "blood test", "blood count", "full blood count", "FBC",
    "chest x-ray", "chest X-ray", "CXR", "X-ray",
    "ECG", "electrocardiogram", "echocardiogram",
    "CT scan", "MRI", "ultrasound", "imaging",
    "spirometry", "peak flow", "lung function",
    "urinalysis", "urine test", "urine culture",
    "blood glucose", "HbA1c", "glucose tolerance",
    "lipid profile", "cholesterol",
    "liver function", "LFT", "renal function", "eGFR", "creatinine",
    "thyroid function", "TSH",
    "blood pressure", "ambulatory BP",
    "biopsy", "endoscopy", "colonoscopy",
    "sputum culture", "culture and sensitivity",
    "PSA", "mammogram", "cervical screening",
    "bone density", "DEXA",
    "allergy testing", "skin prick test",
    "mental health assessment", "PHQ-9", "GAD-7",
]


TEST_NAME = re.compile(r"\b(" + "|".join(map(re.escape, sorted(TEST_KEYWORDS, key=len, reverse=True))) + r")\b", re.I)


def suggest_tests(transcript, top_k=5, region=None):
    """Only index tests explicitly discussed in the plan. Never suggest a new order."""
    results = []
    seen = set()
    for _, label, line in _parts(transcript):
        if label != "plan" or re.search(r"\b(no|not|avoid|without|declin\w*|cancel\w*|defer\w*|never)\b|n't\b", line, re.I):
            continue
        for match in TEST_NAME.finditer(line):
            name = match.group()
            if name.lower() not in seen:
                seen.add(name.lower())
                results.append({"test": name, "rationale": line, "source": "Transcript",
                                "relevance_score": None})
    return results[:min(8, max(1, top_k))]


@lru_cache(maxsize=1)
def _labels():
    records = json.loads((DATA / "fda_products.json").read_text(encoding="utf-8"))
    legacy = json.loads((DATA / "drug_reference.json").read_text(encoding="utf-8"))["drugs"]
    for row in legacy:
        records.append({"name": row["generic_name"], "brand": row["brand_name"], "route": row["route"],
                        "manufacturer": row["manufacturer"], "class": ", ".join(row.get("pharm_class") or [])})
    return records


def lookup_drug_info(drug_name):
    """Match the product name, never another label's warnings or interaction text."""
    from urllib.parse import quote
    q = " ".join(drug_name.casefold().split())
    q = {"paracetamol": "acetaminophen", "salbutamol": "albuterol"}.get(q, q)
    for drug in _labels():
        name = drug["name"].casefold()
        base = re.sub(r" (hydrochloride|sodium|calcium|potassium|besylate|phosphate|sulfate|tartrate|maleate|fumarate)$", "", name)
        if not q or q not in {name, base, drug["brand"].casefold()}:
            continue
        link = "https://dailymed.nlm.nih.gov/dailymed/"
        title = drug["name"]
        if drug["brand"].casefold() != name:
            title += " · " + drug["brand"]
        lines = [title, drug["route"], drug["manufacturer"], drug["class"]]
        if drug.get("set_id"):
            date = drug["date"]
            lines.append(f"FDA label record · {date[:4]}-{date[4:6]}-{date[6:]}")
            link += "drugInfo.cfm?setid=" + drug["set_id"]
        else:
            lines.append("Archived FDA label metadata · July 2026")
            link += "search.cfm?query=" + quote(drug["name"])
        lines.extend(["Check the current formulation, warnings and interactions on DailyMed.", link])
        return "\n".join(filter(None, lines))
    return "No exact product found. Check the generic name and omit any strength or dose."
