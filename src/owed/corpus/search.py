"""Agent-facing mailbox search. Never exposes ds/kind.

search(query, limit=20, since=None) -> [{id, from_name, from_addr, subject, date, snippet}]
get(id) -> {id, from_name, from_addr, to_addr, subject, date, body}
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parents[3] / "data" / "corpus" / "inbox.db"
_conn: sqlite3.Connection | None = None


def _db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
    return _conn


def _fts_queries(q: str) -> list[str]:
    toks = re.findall(r"[\w'@.+-]+", q, flags=re.UNICODE)
    toks = [t.strip(".-'") for t in toks]
    toks = [t for t in toks if t and t.upper() not in ("AND", "OR", "NOT", "NEAR")]
    if not toks:
        return []
    quoted = ['"' + t.replace('"', "") + '"' for t in toks]
    return [" ".join(quoted), " OR ".join(quoted)]


def search(query: str, limit: int = 20, since: str | None = None) -> list[dict]:
    limit = max(1, min(int(limit), 100))
    for fts in _fts_queries(query):
        sql = ("SELECT e.id, e.from_name, e.from_addr, e.subject, e.date, "
               "snippet(emails_fts, 1, '', '', ' ... ', 24) AS snippet "
               "FROM emails_fts JOIN emails e ON e.rowid = emails_fts.rowid "
               "WHERE emails_fts MATCH ?")
        args: list = [fts]
        if since:
            sql += " AND e.date >= ?"
            args.append(since)
        sql += " ORDER BY bm25(emails_fts, 5.0, 1.0, 2.0, 2.0) LIMIT ?"
        args.append(limit)
        try:
            rows = _db().execute(sql, args).fetchall()
        except sqlite3.OperationalError:
            continue
        if rows:
            return [dict(r) for r in rows]
    return []


def get(id: str) -> dict | None:
    r = _db().execute("SELECT id, from_name, from_addr, to_addr, subject, date, body FROM emails WHERE id = ?",
                      (id,)).fetchone()
    return dict(r) if r else None
