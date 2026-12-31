"""Transcribe on the API host, limiting simultaneous model use on small instances."""
import os
from functools import lru_cache
from threading import Lock

_inference = Lock()


@lru_cache(maxsize=1)
def _model():
    if os.getenv("MEDIMATE_INDEX"):
        from faster_whisper import WhisperModel
        return WhisperModel(os.getenv("MEDIMATE_WHISPER", "/app/whisper-tiny"), device="cpu", compute_type="int8", cpu_threads=2)
    from transformers import pipeline
    return pipeline("automatic-speech-recognition", model="openai/whisper-tiny")


def _samples(path):
    # Browser recordings often have no duration header. Bound the decoded audio.
    import av
    import numpy as np
    rate = 16000
    samples = np.empty(rate * 900, dtype=np.float32)
    offset = 0
    resampler = av.AudioResampler(format="flt", layout="mono", rate=rate)
    with av.open(path, options={"protocol_whitelist": "file"}) as media:
        for frame in media.decode(audio=0):
            for part in resampler.resample(frame):
                end = offset + part.samples
                if end > samples.size:
                    raise ValueError("The recording exceeds 15 minutes.")
                samples[offset:end] = part.to_ndarray().ravel()
                offset = end
    if not offset:
        raise ValueError("Empty recording.")
    return samples[:offset]


def process_audio(audio_path: str) -> str:
    with _inference:
        if os.getenv("MEDIMATE_INDEX"):
            segments, _ = _model().transcribe(
                _samples(audio_path), beam_size=3, temperature=0, vad_filter=True,
                condition_on_previous_text=False,
            )
            return " ".join(s.text.strip() for s in segments).strip()
        return _model()(audio_path).get("text", "").strip()
