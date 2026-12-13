"""Per-source parsers -> common raw record dicts.

Records here are PRE-rewrite: they still carry original names/addresses plus hint fields
(group, thread, orig_ts, orig_to_names, orig_rcpts, extra). Nothing from data/raw is executed,
only parsed.
"""
from __future__ import annotations

import email
import email.policy
import email.utils
import hashlib
import html
import json
import mailbox
import random
import re
import tarfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw"

# ---------------------------------------------------------------- text helpers

_BLOCK = {"p", "div", "br", "tr", "li", "ul", "ol", "table", "h1", "h2", "h3", "h4", "h5", "h6",
          "blockquote", "hr", "section", "article", "header", "footer", "pre"}
_SKIP = {"style", "script", "head", "title"}


class _Strip(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0
        self.href: list[str | None] = []
        self.anchor_start: list[int] = []

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP:
            self.skip += 1
        if tag in _BLOCK:
            self.out.append("\n")
        if tag == "td" or tag == "th":
            self.out.append(" ")
        if tag == "a":
            self.href.append(dict(attrs).get("href"))
            self.anchor_start.append(len(self.out))

    def handle_endtag(self, tag):
        if tag in _SKIP and self.skip:
            self.skip -= 1
        if tag in _BLOCK:
            self.out.append("\n")
        if tag == "a" and self.href:
            href = self.href.pop()
            start = self.anchor_start.pop()
            text = "".join(self.out[start:]).strip().lower()
            norm = lambda u: re.sub(r"^https?://(www\.)?|/$", "", u.strip().lower())
            if (href and href.startswith("http") and len(href) < 110 and not self.skip
                    and norm(href) not in norm(text) and norm(text) not in norm(href)):
                self.out.append(f" <{href}>")
            elif href and href.startswith("http") and not text and len(href) < 110:
                self.out.append(f"<{href}>")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(s: str) -> str:
    p = _Strip()
    try:
        p.feed(s)
        p.close()
    except Exception:
        s2 = re.sub(r"<[^>]+>", " ", s)
        return clean_text(html.unescape(s2))
    return clean_text("".join(p.out))


def clean_text(t: str) -> str:
    t = t.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("͏", "")
    t = re.sub(r"[​‌‍⁠﻿­]", "", t)
    t = "\n".join(re.sub(r"[ \t]+", " ", ln).rstrip() for ln in t.split("\n"))
    t = "\n".join(ln.strip() if not ln.startswith(">") else ln for ln in t.split("\n")) if False else t
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _payload_text(part) -> str | None:
    try:
        return part.get_content()
    except Exception:
        pass
    try:
        raw = part.get_payload(decode=True)
        if raw is None:
            return None
        cs = part.get_content_charset() or "utf-8"
        try:
            return raw.decode(cs, errors="replace")
        except LookupError:
            return raw.decode("latin-1", errors="replace")
    except Exception:
        return None


def msg_body(msg) -> str:
    plains, htmls = [], []
    for part in msg.walk():
        if part.is_multipart():
            continue
        ct = part.get_content_type()
        if part.get_content_disposition() == "attachment":
            continue
        if ct == "text/plain":
            t = _payload_text(part)
            if t:
                plains.append(t)
        elif ct == "text/html":
            t = _payload_text(part)
            if t:
                htmls.append(t)
    if plains and sum(len(p.strip()) for p in plains) > 15:
        return clean_text("\n\n".join(plains))
    if htmls:
        return html_to_text("\n".join(htmls))
    return clean_text("\n\n".join(plains))


def hdr(msg, name: str) -> str:
    try:
        v = msg[name]
        return "" if v is None else str(v)
    except Exception:
        try:
            return str(msg.get(name, "") or "")
        except Exception:
            return ""


def parse_dt(s: str) -> datetime | None:
    try:
        d = email.utils.parsedate_to_datetime(s)
    except Exception:
        return None
    if d is None:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    try:
        return d.astimezone(timezone.utc)
    except Exception:
        return None


def addr_of(s: str) -> tuple[str, str]:
    try:
        n, a = email.utils.parseaddr(s)
    except Exception:
        return "", ""
    return n.strip().strip('"'), a.strip().lower()


def _all_rcpts(msg) -> tuple[list[str], list[str]]:
    addrs, names = [], []
    for h in ("To", "Cc", "Delivered-To", "X-Original-To", "Envelope-To", "Apparently-To", "X-Envelope-To"):
        v = hdr(msg, h)
        if not v:
            continue
        try:
            for n, a in email.utils.getaddresses([v]):
                if a:
                    addrs.append(a.lower())
                if n and h in ("To", "Cc"):
                    names.append(n.strip('"'))
        except Exception:
            pass
    return addrs, names


def mime_record(msg, ds: str, key: str, kind: str, group: str) -> dict | None:
    body = msg_body(msg)
    if len(body) < 25:
        return None
    fn, fa = addr_of(hdr(msg, "From"))
    if not fa:
        return None
    subj = re.sub(r"\s+", " ", hdr(msg, "Subject")).strip()
    rc, rn = _all_rcpts(msg)
    listy = any(hdr(msg, h) for h in ("List-Id", "Mailing-List", "X-Mailing-List", "List-Post", "List-Unsubscribe")) \
        or hdr(msg, "Precedence").lower() in ("list", "bulk")
    return {
        "key": key, "ds": ds, "kind": kind, "group": group,
        "from_name": fn, "from_addr": fa, "to_addr": rc[0] if rc else "", "subject": subj,
        "orig_ts": parse_dt(hdr(msg, "Date")), "body": body,
        "orig_rcpts": sorted(set(rc)), "orig_to_names": rn, "listy": bool(listy), "thread": None,
        "outbound": False,
    }


# ---------------------------------------------------------------- sources

def spamassassin(limit: int | None = None) -> Iterator[dict]:
    spec = {
        "20030228_easy_ham.tar.bz2": ("sa_easy_ham", "ham"),
        "20030228_easy_ham_2.tar.bz2": ("sa_easy_ham2", "ham"),
        "20030228_hard_ham.tar.bz2": ("sa_hard_ham", "ham"),
        "20030228_spam.tar.bz2": ("sa_spam", "spam"),
        "20050311_spam_2.tar.bz2": ("sa_spam2", "spam"),
    }
    for fn, (ds, cat) in spec.items():
        n = 0
        with tarfile.open(RAW / "spamassassin" / fn, "r:bz2") as tf:
            for m in tf:
                if not m.isfile() or "cmds" in m.name:
                    continue
                if limit and n >= limit:
                    break
                try:
                    raw = tf.extractfile(m).read()
                    msg = email.message_from_bytes(raw, policy=email.policy.default)
                    rec = mime_record(msg, ds, f"{ds}/{m.name}", "spam" if cat == "spam" else "personal",
                                      "spam" if cat == "spam" else "ham")
                except Exception:
                    continue
                if not rec:
                    continue
                if cat == "ham":
                    if rec["listy"]:
                        rec["kind"] = "list"
                    elif re.search(r"unsubscribe|opt[- ]out|remove yourself", rec["body"], re.I):
                        rec["kind"] = "promo"
                n += 1
                yield rec


def nazario(limit: int | None = None) -> Iterator[dict]:
    for p in sorted((RAW / "nazario").glob("phishing-20*")):
        n = 0
        try:
            mb = mailbox.mbox(str(p), factory=lambda f: email.message_from_binary_file(f, policy=email.policy.default))
        except Exception:
            continue
        for i, msg in enumerate(mb):
            if limit and n >= limit:
                break
            try:
                if "MAILER-DAEMON" in hdr(msg, "From") and "FOLDER INTERNAL DATA" in hdr(msg, "Subject"):
                    continue
                rec = mime_record(msg, "nazario", f"nazario/{p.name}/{i}", "phishing", "phish")
            except Exception:
                continue
            if rec:
                n += 1
                yield rec


def marketing(limit: int | None = None) -> Iterator[dict]:
    with open(RAW / "hf/marketing/train_0.jsonl") as f:
        for i, line in enumerate(f):
            if limit and i >= limit:
                break
            try:
                t = json.loads(line)["0"]
            except Exception:
                continue
            m = re.match(r"\s*Subject:\s*(.*?)\n\s*\n(.*)", t, re.S)
            if not m:
                continue
            subj, body = m.group(1).strip(), clean_text(m.group(2))
            if len(body) < 80:
                continue
            yield {"key": f"mkt/{i}", "ds": "marketing", "kind": "work", "group": "work",
                   "from_name": "", "from_addr": "", "to_addr": "", "subject": subj, "orig_ts": None,
                   "body": body, "orig_rcpts": [], "orig_to_names": [], "listy": False, "thread": None,
                   "outbound": False}


def settlemate(limit: int | None = None) -> Iterator[dict]:
    import pyarrow.parquet as pq
    rows = pq.read_table(RAW / "hf/settlemate/train.parquet", columns=["subject", "content"]).to_pylist()
    for i, r in enumerate(rows):
        if limit and i >= limit:
            break
        c = r["content"] or ""
        c = re.sub(r"\\u[0-9a-fA-F]{4}", lambda m: "" if m.group(0).lower() == "\\u034f" else chr(int(m.group(0)[2:], 16)), c)
        c = c.replace("\\r", "\r").replace("\\n", "\n").replace("\\t", " ").replace('\\"', '"').replace("\\/", "/")
        body = html_to_text(c) if "<" in c and re.search(r"<(p|div|br|table|h\d)\b", c) else clean_text(c)
        if len(body) < 40:
            continue
        yield {"key": f"settle/{i}", "ds": "settlemate", "kind": "receipt", "group": "work",
               "from_name": "", "from_addr": "", "to_addr": "", "subject": (r["subject"] or "").strip(),
               "orig_ts": None, "body": body, "orig_rcpts": [], "orig_to_names": [], "listy": False,
               "thread": None, "outbound": False}


def finepersonas(n_conv: int = 1050, seed: int = 7, limit: int | None = None) -> Iterator[dict]:
    import pyarrow.parquet as pq
    rng = random.Random(seed)
    for fname, ds in (("unfriendly0.parquet", "fp_unfriendly"), ("unprof0.parquet", "fp_unprof")):
        col = pq.read_table(RAW / "hf/finepersonas" / fname, columns=["formatted_emails"]).column(0)
        idx = rng.sample(range(len(col)), min(n_conv if not limit else max(1, limit // 4), len(col)))
        for ci in idx:
            msgs = col[ci].as_py() or []
            if not (2 <= len(msgs) <= 8):
                continue
            for j, m in enumerate(msgs):
                body = clean_text(m.get("body") or "")
                if len(body) < 40:
                    continue
                fn, fa = addr_of(m.get("from") or "")
                tn, ta = addr_of(m.get("to") or "")
                yield {"key": f"{ds}/{ci}/{j}", "ds": ds, "kind": "work", "group": "conv",
                       "from_name": fn, "from_addr": fa, "to_addr": ta, "subject": (m.get("subject") or "").strip(),
                       "orig_ts": None, "body": body, "orig_rcpts": [ta] if ta else [],
                       "orig_to_names": [tn] if tn else [], "listy": False, "thread": f"{ds}/{ci}",
                       "seq": j, "outbound": False}


def sinabis(n_target: int = 6000, seed: int = 11, limit: int | None = None) -> Iterator[dict]:
    import pyarrow.parquet as pq
    cols = ["case_id", "position", "date", "lang", "subject", "from", "to", "cc", "body", "idx"]
    rows = [r for r in pq.read_table(RAW / "hf/sinabis/train.parquet", columns=cols).to_pylist()
            if r["lang"] == "en" and (r["body"] or "").strip()]
    cases: dict[str, list[dict]] = {}
    for r in rows:
        cases.setdefault(r["case_id"], []).append(r)
    ids = sorted(cases)
    random.Random(seed).shuffle(ids)
    total = 0
    target = limit or n_target
    for cid in ids:
        if total >= target:
            break
        for r in sorted(cases[cid], key=lambda r: r["position"]):
            body = clean_text(r["body"])
            if len(body) < 40:
                continue
            total += 1
            f = r["from"] or {}
            to = r["to"] or []
            names = [t.get("name", "") for t in to + (r["cc"] or []) if t.get("name")]
            yield {"key": f"sin/{r['idx']}", "ds": "sinabis", "kind": "work", "group": "work",
                   "from_name": f.get("name", ""), "from_addr": (f.get("email") or "").lower(),
                   "to_addr": (to[0].get("email") if to else "") or "", "subject": (r["subject"] or "").strip(),
                   "orig_ts": r["date"].astimezone(timezone.utc) if r["date"] else None, "body": body,
                   "orig_rcpts": [t.get("email", "").lower() for t in to + (r["cc"] or [])],
                   "orig_to_names": names, "listy": False, "thread": f"sin/{cid}", "seq": r["position"],
                   "outbound": False}


SOURCES = {
    "spamassassin": spamassassin, "nazario": nazario, "marketing": marketing, "settlemate": settlemate,
    "finepersonas": finepersonas, "sinabis": sinabis,
}
