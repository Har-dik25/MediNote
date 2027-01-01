"""Prepare pinned public artifacts. No token or model inference service is needed."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path
import urllib.request
import zipfile

DATA = Path(__file__).parent / "data"
CDC = "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Publications/ICD10CM/2027/icd10cm-code-descriptions-2027.zip"
MODEL = "https://huggingface.co/sentence-transformers/all-MiniLM-L12-v2/resolve/a50ef00143b4d5391434df20ae11632588ac25be"
FILES = {
    "tokenizer.json": ("tokenizer.json", "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
    "model.onnx": ("onnx/model_quint8_avx2.onnx", "3c5e33c478496a43413086336955119154d56f3c3d0dccadb484041dc1ce762d"),
}


def download(url):
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def verify(data, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected download. Review the resource before updating the pinned hash.")


def codes(archive=None):
    data = Path(archive).read_bytes() if archive else download(CDC)
    verify(data, "93e3ad6004badf470c55bfe679b748ae88fd9b2b421851e409eec382c7713b9a")
    with zipfile.ZipFile(io.BytesIO(data)) as bundle:
        raw = bundle.read("icd10cm-code-descriptions-2027/icd10cm-codes-2027.txt")
    if len(raw.splitlines()) != 74879:
        raise ValueError("Unexpected number of diagnosis codes")
    (DATA / "icd10cm-2027.txt.gz").write_bytes(gzip.compress(raw, mtime=0))


def model(folder):
    dest = Path(folder)
    dest.mkdir(exist_ok=True, parents=True)
    for name, (url, sha) in FILES.items():
        data = download(f"{MODEL}/{url}")
        verify(data, sha)
        (dest / name).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--codes", action="store_true")
    parser.add_argument("--archive")
    parser.add_argument("--model", metavar="DIR")
    args = parser.parse_args()
    if args.codes:
        codes(args.archive)
    if args.model:
        model(args.model)
