"""Build a read-only SQLite FTS index for small hosts without a vector model."""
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


def build():
    data = process_all_data()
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
                db.execute("INSERT INTO docs VALUES (?, ?, ?, ?, ?)", (
                    title.replace('_', ' '), doc['text'], category, meta.get('region'), json.dumps(meta)))


def _reader():
    uri = Path(INDEX).resolve().as_uri()
    return closing(sqlite3.connect(f"{uri}?mode=ro", uri=True))


def search(category, query, top_k, region=None):
    words = [w for w in re.findall(r'[a-z0-9]{3,}', query.lower()) if w not in STOP_WORDS]
    if not words:
        return []
    match = ' OR '.join(f'"{w}"' for w in list(dict.fromkeys(words))[:32])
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
