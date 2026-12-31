"""Build a read-only SQLite FTS index for topic and code lookups on small hosts."""
import gzip
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from data_processor import process_all_data

INDEX = os.getenv("MEDIMATE_INDEX")
STOP_WORDS = set("""the and for are that with from into was patient reports today has
have not new this his her she they their been over past there presents visit
recommended investigations tests diagnostics symptoms about weeks days""".split())


CATALOG = Path(__file__).parent / "data" / "icd10cm-2027.txt.gz"


def code_rows():
    with gzip.open(CATALOG, "rt", encoding="utf-8") as rows:
        for line in rows:
            raw, description = line.strip().split(maxsplit=1)
            code = raw[:3] + "." + raw[3:] if len(raw) > 3 else raw
            yield {"text": f"ICD-10-CM: {code}\nDescription: {description}",
                   "metadata": {"code": code, "source": "CDC", "category": "ICD-10-CM FY 2027"}}


def build():
    data = process_all_data()
    if "icd10_codes" in data:
        data["icd10_codes"] = code_rows()
    with closing(sqlite3.connect(INDEX)) as db, db:
        db.execute("DROP TABLE IF EXISTS docs")
        db.execute("""CREATE VIRTUAL TABLE docs USING fts5(
            title, body, category UNINDEXED, region UNINDEXED, metadata UNINDEXED,
            tokenize='porter unicode61')""")
        for name, docs in data.items():
            category = 'clinical_guidelines' if name.endswith('_guidelines') else name
            for doc in docs:
                meta = doc['metadata']
                title = ' '.join(str(meta.get(k, '')) for k in ('drug_name', 'brand_name', 'guideline', 'code'))
                if category == "icd10_codes":
                    title = meta["code"].replace(".", "")
                db.execute("INSERT INTO docs VALUES (?, ?, ?, ?, ?)", (
                    title.replace('_', ' '), doc['text'], category, meta.get('region'), json.dumps(meta)))


def _reader():
    uri = Path(INDEX).resolve().as_uri()
    return closing(sqlite3.connect(f"{uri}?mode=ro", uri=True))


def _code_search(query, top_k):
    q = query.strip().lower()
    if re.fullmatch(r"[a-z]\d[\da-z]\.?[a-z\d]{0,4}", q):
        code = q.replace(".", "")
        match = 'title:"' + code + '"*'
        order = "(title = ?) DESC, length(title), title"
    else:
        words = list(dict.fromkeys(re.findall(r"[a-z0-9]+", q)))
        if not words or len(words) > 12 or not any(len(w) >= 3 for w in words):
            return []
        match = " AND ".join(f'body:"{w}"' for w in words)
        code = q
        order = """(instr(lower(body), 'description: ' || ?) > 0) DESC,
            (instr(lower(body), ' without complications') > 0) DESC,
            (length(body) - CASE WHEN instr(lower(body), ', unspecified') > 0 THEN 7 ELSE 0 END), rank"""
    with _reader() as db:
        rows = db.execute(f"""SELECT body, metadata, bm25(docs) FROM docs
            WHERE docs MATCH ? AND category = 'icd10_codes'
            ORDER BY {order} LIMIT ?""", (match, code, min(20, max(1, top_k))))
        return [{"text": text, "metadata": json.loads(meta), "method": "bm25",
                 "distance": 1 / (1 - score)} for text, meta, score in rows]


def search(category, query, top_k, region=None):
    if category == "icd10_codes":
        return _code_search(query, top_k)
    words = [w for w in re.findall(r'[a-z0-9]{3,}', query.lower()) if w not in STOP_WORDS]
    if not words:
        return []
    match = (' AND ' if category == 'clinical_guidelines' else ' OR ').join(f'"{w}"' for w in list(dict.fromkeys(words))[:32])
    with _reader() as db:
        rows = db.execute("""SELECT body, metadata, bm25(docs, 5, 1) AS score FROM docs
            WHERE docs MATCH ? AND category = ? AND (? IS NULL OR region = ?)
            ORDER BY score LIMIT ?""",
            (match, category, region, region, min(20, max(1, top_k))))
        # SQLite returns negative BM25 scores. Preserve the lower-is-closer API.
        return [{"text": text, "metadata": json.loads(meta), "method": "bm25",
                 "distance": 1 / (1 - score)} for text, meta, score in rows]


def stats():
    with _reader() as db:
        return dict(db.execute("SELECT category, count(*) FROM docs GROUP BY category"))


if __name__ == "__main__":
    build()
    print(stats())
