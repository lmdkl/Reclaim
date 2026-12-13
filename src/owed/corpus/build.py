"""Build the inbox: normalize + rewrite all sources, dedupe, write inbox.jsonl and inbox.db.

uv run python -m owed.corpus.build [--limit N]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from . import normalize as N
from . import rewrite as R

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "corpus"
FIELDS = ["id", "ds", "kind", "from_name", "from_addr", "to_addr", "subject", "date", "body"]

# per-source caps so the final mix is plausible (None = all)
CAPS = {"bestbuy": 250, "nazario": 3000}


def iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def collect(limit):
    recs = []
    for name, fn in N.SOURCES.items():
        t = time.time()
        got = list(fn(limit=limit)) if limit else list(fn())
        print(f"  normalize {name}: {len(got)} ({time.time() - t:.1f}s)", flush=True)
        recs.extend(got)
    return recs


def cap(recs, limit):
    if limit:
        return recs
    rng = random.Random(5)
    by = collections.defaultdict(list)
    for r in recs:
        k = "bestbuy" if (r["ds"] == "settlemate" and "BestBuy Online" in r["body"][:400]) else r["ds"]
        by[k].append(r)
    out = []
    for k, v in by.items():
        c = CAPS.get(k)
        if c and len(v) > c:
            v = rng.sample(v, c)
        out.extend(v)
    return out


def process(recs):
    shifters = {}
    stamps = collections.defaultdict(list)
    for r in recs:
        if r["orig_ts"] is not None:
            stamps[r["ds"]].append(r["orig_ts"])
    for ds, st in stamps.items():
        shifters[ds] = R.DateShifter(st)
    # conversation threads: choose which original address plays Riley
    riley_for = {}
    parts = collections.defaultdict(set)
    for r in recs:
        if r["ds"].startswith("fp_"):
            parts[r["thread"]].add(r["from_addr"])
    for t, s in parts.items():
        s = sorted(s)
        riley_for[t] = s[R.h("riley", t) % len(s)] if s else None
    out, dropped = [], collections.Counter()
    for r in recs:
        try:
            o = R.rewrite(r, riley_orig=riley_for.get(r["thread"]), shifter=shifters.get(r["ds"]))
        except Exception as e:  # keep the build going; count failures
            dropped[f"{r['ds']}:err:{type(e).__name__}"] += 1
            continue
        if o is None:
            dropped[r["ds"]] += 1
            continue
        d = R.assign_date(o, shifters.get(o["ds"]))
        o["_dt"] = d
        if not o["synthetic"] or o["ds"] == "sinabis":
            o["body"], o["subject"] = R.shift_years(o["body"], o["subject"], d.astimezone(R.PT).year)
        out.append(o)
    print("  dropped by rewrite:", dict(dropped))
    return out


def fix_threads(recs):
    groups = collections.defaultdict(list)
    for o in recs:
        if o["thread"]:
            groups[o["thread"]].append(o)
    for g in groups.values():
        g.sort(key=lambda o: o["seq"])
        times = sorted(o["_dt"] for o in g)
        for o, t in zip(g, times):
            o["_dt"] = t


def dedupe(recs):
    seen, out = set(), []
    dup = collections.Counter()
    for o in recs:
        k = hashlib.md5((re.sub(r"\W+", "", o["body"].lower())[:400] + o["from_addr"]).encode()).hexdigest()
        k2 = (re.sub(r"\W+", "", o["subject"].lower()), re.sub(r"\W+", "", o["body"].lower())[:400])
        if k in seen or k2 in seen:
            dup[o["ds"]] += 1
            continue
        seen.add(k)
        seen.add(k2)
        out.append(o)
    print("  deduped:", dict(dup))
    return out


def write_brands(recs):
    c = collections.Counter()
    meta = {}
    for o in recs:
        if o.get("brand") and o["from_name"]:
            dom = o["from_addr"].split("@")[-1]
            k = (o["from_name"], dom)
            c[k] += 1
            meta.setdefault(k, o["kind"])
    rows = [{"brand": b, "domain": d, "kind": meta[(b, d)], "count": n} for (b, d), n in c.most_common()]
    (OUT / "brands.json").write_text(json.dumps(rows, indent=1))
    return rows


def write_db(rows, path):
    if path.exists():
        path.unlink()
    db = sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE emails(id TEXT PRIMARY KEY, ds TEXT, kind TEXT, from_name TEXT, from_addr TEXT, to_addr TEXT,
                        subject TEXT, date TEXT, body TEXT);
    CREATE INDEX emails_date ON emails(date);
    CREATE VIRTUAL TABLE emails_fts USING fts5(subject, body, from_name, from_addr, content='emails',
                                               content_rowid='rowid', tokenize='porter unicode61');
    """)
    db.executemany("INSERT INTO emails VALUES (?,?,?,?,?,?,?,?,?)", [[r[f] for f in FIELDS] for r in rows])
    db.execute("INSERT INTO emails_fts(rowid, subject, body, from_name, from_addr) "
               "SELECT rowid, subject, body, from_name, from_addr FROM emails")
    db.commit()
    db.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="max records per source (quick test)")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    recs = cap(collect(a.limit), a.limit)
    recs = process(recs)
    fix_threads(recs)
    recs = dedupe(recs)
    write_brands(recs)
    final = []
    for o in recs:
        final.append({"id": "m" + hashlib.sha1((o["ds"] + "|" + o["key"]).encode()).hexdigest()[:11], "ds": o["ds"],
                      "kind": o["kind"], "from_name": o["from_name"], "from_addr": o["from_addr"],
                      "to_addr": o["to_addr"], "subject": o["subject"], "date": iso(o["_dt"]), "body": o["body"]})
    inj = OUT / "injected.jsonl"
    n_inj = 0
    if inj.exists():
        for line in inj.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                r["ds"] = "injected"
                try:
                    r["date"] = iso(datetime.fromisoformat(r["date"].replace("Z", "+00:00")))
                except Exception:
                    pass
                final.append({f: r.get(f, "") for f in FIELDS})
                n_inj += 1
    final.sort(key=lambda r: r["date"])
    with open(OUT / "inbox.jsonl", "w") as f:
        for r in final:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    write_db(final, OUT / "inbox.db")
    print(f"\nTOTAL {len(final)} emails (injected {n_inj}) in {time.time() - t0:.0f}s")
    c = collections.Counter((r["ds"], r["kind"]) for r in final)
    for (ds, kind), n in sorted(c.items()):
        print(f"  {ds:14s} {kind:9s} {n}")
    print("by kind:", dict(collections.Counter(r["kind"] for r in final)))


if __name__ == "__main__":
    main()
