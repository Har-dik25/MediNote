"""Fictional conversation checks covering cleanup, attribution and protected details."""
import json
from pathlib import Path

import pytest

import semantic
from llm_core import generate_soap_note, extract_clinical_entities
from main import app
from fastapi.testclient import TestClient

CASES = json.loads(Path(__file__).with_name("dialogues.json").read_text(encoding="utf-8"))


def visit(index):
    return generate_soap_note(CASES[index]["text"])


def test_pair_short_reply_and_drop_greetings():
    result = visit(0)
    fields = result["sections"]
    assert fields["subjective"] == "Dry cough for three days.\nNo fever."
    assert "37.1 °C" in fields["objective"] and "Lungs sound clear." in fields["objective"]
    assert fields["assessment"] == "Suspected viral infection."
    assert "one week" in fields["plan"]
    assert result["duplicates_removed"] == 1


def test_corrected_schedule_is_flagged():
    result = visit(1)
    assert result["sections"]["subjective"] == "Metformin 500 mg once daily (patient correction)."
    assert result["sections"]["objective"].count("126/78") == 1
    assert "Verify" in result["review"][0]


def test_ambiguous_corrections_are_not_silently_resolved():
    for case in ["Patient: I take metformin 500 mg twice daily. Actually, I meant once daily.",
                 "Patient: I take metformin 500 mg twice daily. Doctor: And your other medicine? "
                 "Patient: I meant 5 mg once daily."]:
        result = generate_soap_note(case)
        assert "twice daily" in result["soap_note"] and "once daily" in result["soap_note"]
        assert result["review"]


def test_family_history_is_not_personal():
    result = visit(2)
    assert "My father has diabetes." in result["sections"]["subjective"]
    assert "I do not have diabetes." in result["soap_note"]
    assert "allergic to penicillin" in result["soap_note"]
    assert result["sections"]["assessment"] == "Not documented"


def test_preserve_uncertainty_and_plan():
    result = visit(3)
    assert "No nausea or vomiting." in result["sections"]["subjective"]
    assert result["sections"]["assessment"] == "This could be a migraine, but it is not confirmed."
    assert result["sections"]["plan"].count("headache diary") == 1
    assert extract_clinical_entities(CASES[3]["text"])["condition"] == ""


def test_distinguish_home_and_both_office_measurements():
    result = visit(4)
    fields = result["sections"]
    assert "142/90" in fields["subjective"] and "142/90" not in fields["objective"]
    assert "136/84" in fields["objective"] and "130/82" in fields["objective"]
    assert "bring" in fields["plan"]
    assert result["duplicates_removed"] == 0


def test_preserve_laterality_and_change_over_time():
    fields = visit(5)["sections"]
    assert all(s in fields["subjective"] for s in ("left knee hurt yesterday", "does not hurt today", "right knee hurts today"))
    assert fields["objective"] == "No swelling on examination."
    assert "two weeks" in fields["plan"]


def test_context_for_fragments_and_unanswered_question():
    assert "Duration — about a month." in visit(6)["sections"]["subjective"]
    result = visit(7)
    assert "when I stand up" in result["soap_note"] and "fainting" in result["soap_note"]
    assert "fever" not in result["soap_note"]
    assert "Unanswered" in result["review"][0]
    assert visit(8)["sections"]["subjective"] == "I'm here for a copy of my records."


@pytest.mark.skipif(not semantic.MODEL_DIR, reason="Requires the deployed local encoder")
def test_semantic_restatements_and_per_case_counts():
    assert [visit(i)["duplicates_removed"] for i in range(len(CASES))] == [1, 1, 1, 2, 0, 1, 2, 0, 1]
    assert "two times" not in visit(6)["soap_note"]
    assert visit(6)["sections"]["plan"].count("diary") == 1


@pytest.mark.parametrize("a,b", [
    ("I take 10 mg daily.", "I take 1.0 mg daily."),
    ("The pain is better.", "The pain is worse."),
    ("I take it in the morning.", "I take it in the evening."),
    ("No fever yesterday.", "Fever yesterday."),
    ("My mother has asthma.", "My daughter has asthma."),
    ("My left arm hurts.", "My right arm hurts."),
    ("I take it once daily.", "I take it twice daily."),
    ("The test was positive.", "The test was negative."),
    ("I felt well yesterday.", "I felt well today."),
])
def test_differences_survive_even_perfect_similarity(monkeypatch, a, b):
    import dialogue
    monkeypatch.setattr(dialogue, "equivalent_pairs", lambda pairs: set(pairs))
    response = generate_soap_note(f"Patient: {a} {b}")
    assert response["duplicates_removed"] == 0
    assert len(response["sections"]["subjective"].splitlines()) == 2


def test_question_polarity_and_context():
    text = "Dr. Jones: Any fever? Patient: No. Doctor: Any nausea? Patient: No."
    assert generate_soap_note(text)["sections"]["subjective"] == "No fever.\nNo nausea."
    text = "Doctor: You don't take aspirin? Patient: No."
    assert "You don't take aspirin?" in generate_soap_note(text)["sections"]["subjective"]


def test_recurrence_and_separated_restatement():
    same = generate_soap_note("Patient: Dry cough. No fever. Dry cough.")
    changed = generate_soap_note("Patient: Pain. Pain resolved. Pain.")
    assert same["duplicates_removed"] == 1 and changed["duplicates_removed"] == 0


def test_no_empty_note_after_cleanup():
    with TestClient(app) as client:
        assert client.post("/api/generate-soap/text", json={"transcript": "Doctor: Hello. Patient: Thanks."}).status_code == 422
