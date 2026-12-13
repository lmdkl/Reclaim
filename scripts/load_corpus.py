"""Rebuild data/corpus/inbox.db from the committed data/corpus/inbox.jsonl.gz (no raw datasets needed).

uv run python scripts/load_corpus.py
"""
import gzip
import json
from pathlib import Path

from owed.corpus.build import write_db

D = Path(__file__).resolve().parents[1] / "data" / "corpus"
rows = [json.loads(line) for line in gzip.open(D / "inbox.jsonl.gz", "rt")]
write_db(rows, D / "inbox.db")
print(f"wrote {D / 'inbox.db'} with {len(rows)} emails")
