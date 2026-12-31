"""Hosted API contract, with no inference calls or real patient data."""
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import main

client = TestClient(main.app)


@pytest.mark.parametrize("mode, status", [("mock", 503), ("error", 502)])
def test_no_simulated_or_failed_draft(monkeypatch, mode, status):
    monkeypatch.setattr(main, "generate_soap_note", lambda *_args, **_kwargs: {"mode": mode})
    response = client.post("/api/generate-soap/text", json={"transcript": "Fictional visit"})
    assert response.status_code == status
    assert "soap" not in response.json()


def test_transcribe_cleans_up_and_does_not_generate(monkeypatch):
    temporary_paths = []

    def transcribe(path):
        temporary_paths.append(Path(path))
        assert Path(path).read_bytes() == b"example audio"
        return "Example transcript"

    monkeypatch.setattr(main, "process_audio", transcribe)
    response = client.post("/api/transcribe", files={"file": ("clip.webm", b"example audio", "audio/webm")})
    assert response.json() == {"transcript": "Example transcript"}
    assert not temporary_paths[0].exists()


def test_reject_empty_and_unsupported_input():
    assert client.post("/api/generate-soap/text", json={"transcript": "  "}).status_code == 400
    assert client.post("/api/transcribe", files={"file": ("empty.wav", b"")}).status_code == 413
    assert client.post("/api/transcribe", files={"file": ("bad.txt", b"example")}).status_code == 400


def test_region_filter_in_small_host_index(tmp_path, monkeypatch):
    import lite_index

    monkeypatch.setattr(lite_index, 'INDEX', str(tmp_path / "references.sqlite"))
    monkeypatch.setattr(lite_index, 'process_all_data', lambda: {
        'nice_guidelines': [{'text': 'Sample reference', 'metadata': {'region': 'UK'}}],
        'who_guidelines': [{'text': 'Sample reference', 'metadata': {'region': 'Global'}}],
    })
    lite_index.build()
    assert lite_index.stats() == {'clinical_guidelines': 2}
    matches = lite_index.search('clinical_guidelines', 'sample', 2, 'UK')
    assert [r['metadata']['region'] for r in matches] == ['UK']
