"""Local sentence similarity, limited to short passages. No remote model calls."""
from functools import lru_cache
from pathlib import Path
import os
from threading import Lock

MODEL_DIR = os.getenv("MEDIMATE_MINILM")
MODEL_ID = "sentence-transformers/all-MiniLM-L12-v2"
_inference = Lock()


@lru_cache(maxsize=1)
def engine():
    from tokenizers import Tokenizer
    import onnxruntime as ort
    root = Path(MODEL_DIR)
    tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    model = ort.InferenceSession(str(root / "model.onnx"), sess_options=options,
                                 providers=["CPUExecutionProvider"])
    return tokenizer, model


def encode(texts):
    import numpy as np
    vectors = []
    with _inference:
        tokenizer, model = engine()
        for i in range(0, len(texts), 4):
            tokens = tokenizer.encode_batch(texts[i:i + 4])
            ids = np.asarray([t.ids for t in tokens], dtype=np.int64)
            mask = np.asarray([t.attention_mask for t in tokens], dtype=np.int64)
            inputs = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
            hidden = model.run(None, inputs)[0]
            pooled = (hidden * mask[..., None].astype(np.float32)).sum(axis=1)
            vectors.append(pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9))
    return np.concatenate(vectors)


# Compare against fixed fictional examples. Never cache an encounter or query.
EXAMPLES = {
    "subjective": ["The patient reports dizziness and a sore throat since yesterday.",
                   "I have been feeling unwell. My mother has a similar history.",
                   "Denies pain. Taking medication at home. Allergies reported."],
    "objective": ["On examination lungs clear, heart sounds normal.",
                  "Blood pressure 120/75, pulse 74, temperature 37 C, oxygen saturation 98%.",
                  "Lab results show a normal blood count."],
    "plan": ["We agreed to review the diary at a follow-up appointment next week.",
             "I will order blood tests and refer to a specialist.",
             "We should meet again in one month for review."],
}


@lru_cache(maxsize=1)
def _examples():
    return encode([item for group in EXAMPLES.values() for item in group])


def classify(sentences):
    """Only group source text. Similarity must never infer an assessment."""
    labels = ["subjective"] * len(sentences)
    if MODEL_DIR and sentences:
        similarities = encode(sentences[:64]) @ _examples().T
        for i, row in enumerate(similarities):
            scores = row.reshape(len(EXAMPLES), -1).max(axis=1)
            first, second = scores.argsort()[-2:][::-1]
            if scores[first] >= .55 and scores[first] - scores[second] >= .12:
                labels[i] = list(EXAMPLES)[first]
    return labels


def equivalent_pairs(pairs):
    """Confirm narrowly normalized paraphrases. Exact matches need no inference."""
    if not pairs or not MODEL_DIR:
        return set()
    # A bounded number of distinct source sentences per visit. Never cache their vectors.
    texts = list(dict.fromkeys(line for pair in pairs for line in pair))[:96]
    vectors = dict(zip(texts, encode(texts)))
    return {(a, b) for a, b in pairs if a in vectors and b in vectors and
            float(vectors[a] @ vectors[b]) >= .85}


def rerank(query, matches):
    """Rerank only candidates already matched by topic and region."""
    if not MODEL_DIR or len(matches) < 2:
        return matches
    vectors = encode([query] + [m["text"][:550] for m in matches])
    scores = vectors[1:] @ vectors[0]
    return [matches[i] for i in sorted(range(len(matches)), key=lambda i: scores[i] - .025 * i, reverse=True)]
