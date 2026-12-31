"""Regression cases are synthetic. These are source-fidelity checks, not clinical validation."""
from pathlib import Path
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lite_index
import main
import semantic
from llm_core import generate_soap_note
from tools import lookup_drug_info, lookup_guideline, suggest_icd10, suggest_tests

client = TestClient(main.app)


@pytest.fixture(scope="module")
def catalog(tmp_path_factory):
    original = lite_index.INDEX
    lite_index.INDEX = str(tmp_path_factory.mktemp("catalog") / "test.sqlite")
    try:
        lite_index.build()
        yield
    finally:
        lite_index.INDEX = original


def draft(text):
    response = client.post("/api/generate-soap/text", json={"transcript": text, "region": "UK"})
    assert response.status_code == 200
    result = response.json()
    assert result["soap"]["mode"] == "extractive"
    assert result["icd10"] == []
    assert result["soap"]["context_used"] == ""
    return result


def test_denied_symptoms_never_generate_codes_or_investigations():
    result = draft("Patient: I have had a dry cough for three days. I deny fever or chest pain. I have not taken any medications.")
    assert "deny fever or chest pain" in result["soap"]["sections"]["subjective"]
    assert result["tests"] == []
    assert result["soap"]["sections"]["assessment"] == "Not documented"


def test_family_history_stopped_drug_and_allergy():
    result = draft("Patient: My mother has diabetes, but I do not. I stopped metformin last year. I am allergic to penicillin. Clinician: Blood pressure today is 128/76. We will review in 2 weeks.")
    fields = result["soap"]["sections"]
    assert "mother has diabetes, but I do not" in fields["subjective"]
    assert "stopped metformin" in fields["subjective"] and "allergic to penicillin" in fields["subjective"]
    assert fields["objective"] == "Clinician: Blood pressure today is 128/76."
    assert fields["plan"] == "Clinician: We will review in 2 weeks."
    assert not result["tests"]
    assert result["extracted_entities"] == {"condition": "", "drugs": []}


def test_preserve_uncertainty_and_exact_value():
    result = draft("Clinician: Today the temperature is 37.2 C. Patient: I have a headache since yesterday. No nausea. Clinician: Assessment is possible migraine. We discussed keeping a headache diary.")
    assert "possible migraine" in result["soap"]["sections"]["assessment"]
    assert "37.2 C" in result["soap"]["sections"]["objective"]
    assert not result["extracted_entities"]["condition"]
    assert not result["tests"]


def test_administrative_visit():
    fields = draft("Patient: I am here to pick up my paperwork. No symptoms.")["soap"]["sections"]
    assert all(fields[k] == "Not documented" for k in ("objective", "assessment", "plan"))


def test_testing_is_mentioned_only_if_documented():
    assert suggest_tests("No fever or chest pain.") == []
    assert suggest_tests("Plan: No MRI is needed.") == []
    result = draft("Assessment: hypertension. Plan: ECG tomorrow. We ordered a chest X-ray.")
    assert [t["test"] for t in result["tests"]] == ["ECG", "chest X-ray"]
    assert result["extracted_entities"]["condition"] == "hypertension"


def test_missing_input_and_explicit_sections():
    assert client.post("/api/generate-soap/text", json={"transcript": "S: O: A: P:"}).status_code == 422
    fields = draft("S: I use 2.5 mg daily. O: HR 82. A: Uncertain. P: Review next week.")["soap"]["sections"]
    assert fields == {"subjective": "I use 2.5 mg daily.", "objective": "HR 82.",
                      "assessment": "Uncertain.", "plan": "Review next week."}


def test_no_model_key_or_outbound_requests(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr("requests.sessions.Session.request", lambda *a, **k: pytest.fail("External call"))
    fields = draft("We should meet again in one month.")["soap"]["sections"]
    assert fields["plan"] == "We should meet again in one month."


def test_cdc_catalog_and_exact_codes(catalog):
    assert lite_index.stats()["icd10_codes"] == 74879
    for query, code in [("E11.9", "E11.9"), ("E119", "E11.9"), ("I10", "I10"),
                        ("type 2 diabetes", "E11.9"), ("headache", "R51.9"),
                        ("essential hypertension", "I10")]:
        top = suggest_icd10(query, 1)[0]
        assert top["code"] == code and top["description"]
        assert top["category"] == "ICD-10-CM FY 2027"
    assert not suggest_icd10("zzunknown hypertension")
    assert client.post("/api/tools/icd10", json={"query": "asthma", "top_k": -1}).status_code == 422


@pytest.mark.parametrize("query,expected", [("metformin", "METFORMIN HYDROCHLORIDE"),
                                              ("Lisinopril", "LISINOPRIL"), ("amoxicillin", "AMOXICILLIN")])
def test_exact_single_ingredients(query, expected):
    label = lookup_drug_info(query)
    assert label.startswith(expected) and " AND " not in label
    assert "https://dailymed.nlm.nih.gov/" in label
    assert "No exact" in lookup_drug_info("nonexistent metformin")


def test_topic_and_region_gates(catalog):
    assert "NICE" in lookup_guideline("asthma management", region="UK")
    assert "NHLBI" in lookup_guideline("asthma", region="US (USPSTF)")
    assert "WHO" in lookup_guideline("high blood pressure", region="WHO (Global)")
    assert "No matching" in lookup_guideline("eczema treatment", region="UK")
    assert "No matching" in lookup_guideline("asthma", region="Europe")
    diabetes = lookup_guideline("type 2 diabetes", region="UK")
    assert "ng28" in diabetes and "ng136" not in diabetes and "ng17" not in diabetes


@pytest.mark.skipif(not os.getenv("MEDIMATE_MINILM"), reason="Requires a prepared local ONNX model")
def test_local_model():
    assert semantic.encode(["visit"]).shape == (1, 384)
    assert semantic.classify(["My throat is sore.", "Examination shows clear breath sounds"]) == [
        "subjective", "objective"]
    assert generate_soap_note("Lungs clear bilaterally.")["model"] == semantic.MODEL_ID
