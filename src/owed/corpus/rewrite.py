"""Rewrite normalized records into Riley Park's inbox: consistent fake cast, shifted dates, no dataset tells."""
from __future__ import annotations

import base64
import random
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .cast import (ALL, REL_KIND, RILEY_ADDR, RILEY_FIRST, RILEY_LAST, RILEY_NAME, contact_for, h)

T0 = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
T1 = datetime(2026, 12, 12, 23, 59, tzinfo=timezone.utc)
PT = ZoneInfo("America/Los_Angeles")

HON = r"(?:Dr|Mr|Mrs|Ms|Miss|Prof|Professor|Sir)\.?"
GENERIC = {"team", "all", "everyone", "everybody", "there", "folks", "friend", "friends", "customer", "user", "member",
           "valued", "client", "account", "holder", "sir", "madam", "sirs", "colleagues", "hello", "hi", "sir/madam",
           "reader", "readers", "subscriber", "guest", "partner", "professional", "business", "owner", "winner",
           "applicant", "beneficiary", "buyer", "shopper", "student", "teacher", "educator", "educators", "parent",
           "parents", "neighbor", "neighbour", "fellow", "good", "dear", "amazing", "wonderful", "greetings",
           "mate", "boss", "man", "dude", "folk", "again", "to", "whom", "it", "may", "concern", "you", "guys",
           "gentlemen", "ladies", "evening", "morning", "afternoon", "mr", "ms", "mrs", "dr", "prof", "paypal",
           "creative", "marketing", "sales", "support", "admin", "administrator", "manager", "director"}
BIZ_WORDS = re.compile(
    r"\b(inc|llc|ltd|corp|co|company|team|support|news|newsletter|alert|alerts|service|services|bank|group|mail|online|"
    r"store|shop|update|updates|security|center|centre|dept|department|notifications?|noreply|no-reply|admin|"
    r"administrator|info|billing|account|accounts|customer|care|club|daily|weekly|digest|list|lists|club|network|"
    r"systems|solutions|technologies|media|press|times|post|journal|magazine|institute|association|society|university|"
    r"foundation|insurance|financial|credit|card|express|pay|payments?|rewards|offers?|deals?|sales|orders?|"
    r"subscriptions?|promotions?|marketing|helpdesk|webmaster|postmaster|bounce|robot|daemon|mailer|web|net|"
    r"com|org|app|apps|labs|studio|games?|travel|airlines?|hotels?|bulletin|report|reports|digest|membership)\b", re.I)
FREEMAIL = {"gmail.com", "yahoo.com", "hotmail.com", "aol.com", "msn.com", "outlook.com", "comcast.net", "att.net",
            "verizon.net", "earthlink.net", "mac.com", "icloud.com", "live.com", "yahoo.co.uk", "hotmail.co.uk",
            "rediffmail.com", "mail.com", "juno.com", "netscape.net", "sbcglobal.net", "bellsouth.net", "cox.net",
            "web.de", "gmx.de", "gmx.net", "freenet.de", "t-online.de", "wanadoo.fr", "free.fr", "libero.it",
            "ireland.com", "eircom.net", "indigo.ie", "tinet.ie", "iol.ie", "yahoo.ie", "mail.ru", "yahoo.fr",
            "yahoo.de", "yahoo.ca", "sympatico.ca", "shaw.ca", "rogers.com", "optonline.net", "ntlworld.com",
            "btinternet.com", "blueyonder.co.uk", "tiscali.co.uk", "freeserve.co.uk", "virgin.net", "orange.fr"}
PLACEHOLDER_DOM = re.compile(r"\b[\w-]+(?:\.[\w-]+)*\.(?:example|test|invalid|localhost)\b|\bexample\.(?:com|org|net|edu)\b", re.I)
TELLS = re.compile(
    r"spam\s?assassin|distilabel|taint\.org|netnoteinc|jmason|justin mason|X-Spam|nazario|\[SPAM\]|"
    r"am9zZUBt|monkey\.org|as an ai\b|language model|<thinking>|persona\.json|sinabis|razor-users|spambayes|"
    r"\bsa-(?:talk|devel)\b|\bpyzor\b|hugging ?face|test environment", re.I)
PLACEHOLDER_BRACKET = re.compile(r"\[(?:[^\]\n]{0,40})?(?:mention|insert|your |name|specific|e\.g\.|relevant|company|date|topic|link|"
                                 r"first name|recipient|sender|title|position|time|number|project)[^\]\n]*\]", re.I)
CLOSERS = re.compile(r"^(best|best regards|thanks|thank you|cheers|regards|sincerely|warm regards|kind regards|take care|"
                     r"talk soon|best wishes|thanks again|all the best|yours|respectfully|cordially|many thanks|"
                     r"with appreciation|warmly|later|ciao|peace|yours truly|yours sincerely|best,? regards|thx|"
                     r"thanks so much|thanks a lot|looking forward|until then|see you soon|catch you later)[,!.\s]*$", re.I)
GREET = re.compile(r"^\s*(?:hi|hey|hello|dear|hiya|hola|morning|good morning|good afternoon|good evening|yo|howdy)\b[ ,]*(.*)$", re.I)
NAME_TOKEN = re.compile(r"^[A-Z][a-zA-Z'’-]{1,18}(?: [A-Z][a-zA-Z'’-]{1,18}){0,2}$")


CAST_ADDRS = {c["addr"] for c in ALL}
SIN_DROP = re.compile(r"\b(oil|gas|drill\w*|rigs?|wells?|refiner\w*|pipelines?|hydrocarbon\w*|crude|pumps?|offshore|reservoir|barrels?|bbl|LNG|North Sea|GmbH|EUR|wellhead|seismic|upstream|downstream|tank\w*|vessel|turbine|compressor|valve|petro\w*|fuel|trading desk|E&P|JV|tanker|platform|flare|methane|emissions?|shutdown|turnaround|subsea|tariff|nominations?|contractor|plant)\b|€", re.I)


# ------------------------------------------------------------------ names

def strip_hon(s: str) -> str:
    return re.sub(rf"^{HON}\s+", "", s.strip(), flags=re.I)


def split_name(name: str) -> tuple[str, str]:
    """-> (first, last) with honorifics removed; handles 'Last, First'."""
    n = re.sub(r"\(.*?\)|\[.*?\]", "", name or "").strip().strip('"\'')
    n = strip_hon(n)
    if "," in n:
        a, _, b = n.partition(",")
        a, b = a.strip(), strip_hon(b.strip())
        if a and b and " " not in a:
            return b.split()[0], a
    toks = n.split()
    if not toks:
        return "", ""
    if len(toks) == 1:
        return toks[0], ""
    return toks[0], toks[-1]


ROLE = re.compile(r"news|info|mail|list|admin|editor|subscri|noreply|no-reply|support|service|bounce|owner|request|digest|alert|team|hello|contact|sales|webmaster")


def is_person(name: str, addr: str) -> bool:
    n = re.sub(r"\(.*?\)", "", name or "").strip().strip('"\'')
    if n:
        n = re.sub(r"\b(?:Jr|Sr|II|III|IV|PhD|MD)\b\.?", "", strip_hon(n)).strip(" ,")
        if BIZ_WORDS.search(n) or re.search(r"[\d@!$%&/:#*]", n):
            return False
        toks = n.replace(",", " ").split()
        if len(toks) == 1:
            dom = (addr or "").split("@")[-1].split(".")
            stem = dom[-2] if len(dom) >= 2 else ""
            local = (addr or "").split("@")[0].lower()
            t = re.sub(r"[^a-z]", "", toks[0].lower())
            if (t == stem or t in stem or stem in t and len(stem) > 3 or ROLE.search(local) or len(t) < 3
                    or re.fullmatch(r"[A-Z]{3,}", toks[0])):
                return False
            return bool(re.fullmatch(r"[A-Za-z][A-Za-z_'-]+", toks[0]))
        if not (2 <= len(toks) <= 5):
            return False
        if not all(re.fullmatch(r"[A-Za-z][A-Za-z'\u2019-]*\.?", t) for t in toks):
            return False
        if sum(1 for t in toks if len(t.rstrip(".")) > 2) < 1:
            return False
        if all(t.isupper() and len(t) > 1 for t in toks):
            return False
        return True
    local = (addr or "").split("@")[0]
    return bool(re.fullmatch(r"[a-z]{2,}[._][a-z]{2,}", local))


def name_from_addr(addr: str) -> str:
    local = (addr or "").split("@")[0]
    parts = re.split(r"[._-]+", local)
    return " ".join(p.capitalize() for p in parts if p.isalpha())


def key_of(name: str, addr: str) -> str:
    f, l = split_name(name or name_from_addr(addr))
    k = f"{f} {l}".strip().lower()
    return k or (addr or "").lower()


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


class Ctx:
    """Per-record replacement context."""

    def __init__(self, group: str):
        self.group = group
        self.name_pairs: list[tuple[str, dict | None, bool]] = []  # (orig name, contact, is_riley)
        self.addr_map: dict[str, str] = {}
        self.alias: dict[str, str] = {}

    def add_person(self, orig_name: str, orig_addr: str, contact: dict | None, riley: bool):
        if orig_name:
            self.name_pairs.append((orig_name, contact, riley))
        if orig_addr:
            self.addr_map[orig_addr.lower()] = RILEY_ADDR if riley else contact["addr"]

    def compile(self):
        rep: dict[str, str] = {}
        self.lastfirst: dict[str, str] = {}
        for orig, c, riley in self.name_pairs:
            first, last = split_name(orig)
            nf, nl, nfull = (RILEY_FIRST, RILEY_LAST, RILEY_NAME) if riley else (c["first"], c["last"], c["name"])
            if first and last:
                rep.setdefault(f"{first} {last}", nfull)
                rep.setdefault(f"{last}, {first}", nfull)
                rep.setdefault(f"{last} {first}", nfull)
                if len(last) >= 4:
                    rep.setdefault(last, nl)
                    self.lastfirst.setdefault(last, nf)
            if first and len(first) >= 3:
                rep.setdefault(first, nf)
            # middle names: "Jean-Luc A. Smith" etc. fall through to first/last
        for a, b in self.alias.items():
            rep.setdefault(a, b)
        self.rep = rep
        keys = sorted(rep, key=len, reverse=True)
        self.rx = re.compile(rf"(?<![\w@.])(?:{HON}\s+)?({'|'.join(re.escape(k) for k in keys)})(?![\w@])") if keys else None

    def _sub(self, m):
        r = self.rep[m.group(1)]
        if m.group(0) != m.group(1) and m.group(1) in self.lastfirst:
            return self.lastfirst[m.group(1)]
        return r

    def apply(self, text: str) -> str:
        if self.addr_map:
            for a, b in self.addr_map.items():
                text = re.sub(re.escape(a), b, text, flags=re.I)
        if self.rx:
            text = self.rx.sub(self._sub, text)
        return text


def greeting_names(body: str) -> tuple[list[str], int]:
    """Names addressed in the greeting line -> (tokens, line index)."""
    lines = body.split("\n")
    for i, ln in enumerate(lines[:4]):
        if not ln.strip():
            continue
        m2 = re.match(rf"\s*(?:hi|hey|hello|dear)\s+({HON}\s+[A-Z])(?![a-z])", ln, re.I)
        if m2 and m2.group(1)[-1].isupper():
            return [m2.group(1)], i
        m = GREET.match(ln)
        if not m:
            return [], -1
        rest = m.group(1).strip().rstrip(",:;!").strip()
        if re.fullmatch(rf"{HON}\s+[A-Z]\.?", rest):
            return [rest], i
        rest = re.sub(r"\band\b|&", ",", rest)
        toks = [strip_hon(t.strip()) for t in rest.split(",") if t.strip()]
        out = []
        for t in toks:
            words = t.split()
            if (NAME_TOKEN.match(t) and not any(w.lower() in GENERIC for w in words)):
                out.append(t)
            else:
                return [], -1 if not out else i
        return out, i
    return [], -1


def signoff(body: str) -> tuple[str, int]:
    lines = body.rstrip().split("\n")
    n = len(lines)
    for i in range(n - 1, max(-1, n - 14), -1):
        if CLOSERS.match(lines[i].strip()):
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            if j < n:
                cand = strip_hon(lines[j].strip().rstrip(",."))
                if NAME_TOKEN.match(cand):
                    return cand, j
            return "", -1
    return "", -1


# ------------------------------------------------------------------ dates

class DateShifter:
    def __init__(self, stamps: list[datetime]):
        s = sorted(stamps)
        if len(s) >= 20:
            self.lo = s[int(len(s) * 0.01)]
            self.hi = s[int(len(s) * 0.99) - 1]
        elif s:
            self.lo, self.hi = s[0], s[-1]
        else:
            self.lo = self.hi = None
        if self.lo is not None and self.hi <= self.lo:
            self.hi = self.lo + timedelta(days=1)

    def shift(self, ts: datetime) -> datetime:
        c = min(max(ts, self.lo), self.hi)
        f = (c - self.lo) / (self.hi - self.lo)
        return T0 + (T1 - T0 - timedelta(days=1)) * f


def realistic_time(base: datetime, kind: str, key: str) -> datetime:
    """Keep the (Pacific) calendar day, pick a plausible time of day."""
    loc = base.astimezone(PT)
    x = h("tod", key) % 10000 / 10000
    if kind == "work":
        hour = 8 + int(x ** 1.1 * 10.5)  # 8-18
        if loc.weekday() >= 5 and h("wk", key) % 100 < 85:
            loc += timedelta(days=(7 - loc.weekday()))
    elif kind in ("spam", "phishing"):
        hour = int(x * 24)
    elif kind == "receipt":
        hour = 6 + int(x * 17)
    elif kind in ("promo", "list"):
        hour = 5 + int(x * 15)
    else:
        hour = 7 + int(x * 17)
    minute = h("min", key) % 60
    sec = h("sec", key) % 60
    out = loc.replace(hour=hour % 24, minute=minute, second=sec, microsecond=0)
    return min(out.astimezone(timezone.utc), T1)


# ------------------------------------------------------------------ helpers

EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
NAME_ADDR_RX = re.compile(r'"?([A-Z][A-Za-z.\'-]+(?: [A-Za-z.\'-]+){0,3})"?\s*<([\w.+-]+@[\w.-]+)>')
ADDR_PAREN_RX = re.compile(r"([\w.+-]+@[\w.-]+)\s*\(([A-Z][A-Za-z.' -]{2,35})\)")
WROTE_RX = re.compile(r"(?m)^(?P<pre>[> ]*(?:On [^\n]{0,90}?,\s*)?)(?P<n>[A-Z][A-Za-z.'-]+(?: [A-Za-z.'-]+){0,3})\s+wrote:")


def brand_domain(brand: str) -> str:
    return slug(brand) + ".com"


def fix_placeholder(text: str, dom: str) -> str:
    text = re.sub(r"\bexample\.(?:com|org|net|edu)\b", dom, text, flags=re.I)
    text = re.sub(r"\.(?:example|test|invalid|localhost)\b", ".com", text, flags=re.I)
    return text


def clean_body_common(body: str, subject: str) -> str:
    body = re.sub(r"(?mi)^\s*(?:X-Spam[\w-]*|X-Mailer|Content-Type|MIME-Version|Message-ID|Return-Path|Received|"
                  r"X-Originating-IP|X-MS[\w-]*|X-Priority)\s*:.*$", "", body)
    body = re.sub(r"(?m)^[ \t]*-{10,}[ \t]*$\n?", "", body) if False else body
    # duplicated Subject line at the top of body
    body = re.sub(r"\A\s*Subject:[^\n]*\n+", "", body, flags=re.I)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return body


def _contact_key(name: str, addr: str, group: str) -> dict:
    return contact_for(key_of(name, addr), group)


# ------------------------------------------------------------------ main rewrite

def rewrite(rec: dict, riley_orig: str | None = None, shifter: DateShifter | None = None) -> dict | None:
    """riley_orig: for conversation threads, the original address playing Riley."""
    ds, group, kind = rec["ds"], rec["group"], rec["kind"]
    key = rec["key"]
    body = clean_body_common(rec["body"], rec["subject"])
    subject = rec["subject"]
    subject = re.sub(r"^\s*(?:\[\s*SPAM\s*\]|\*+\s*SPAM\s*\*+)\s*", "", subject, flags=re.I)
    subject = re.sub(r"\bSM-(?=\d|[A-Z0-9]{6})", "", subject)
    subject = re.sub(r"^\s*Subject:\s*", "", subject, flags=re.I)
    from_name, from_addr = rec["from_name"], rec["from_addr"]
    orig_rcpts = [a for a in rec["orig_rcpts"] if a]
    synthetic = ds in ("marketing", "settlemate", "fp_unfriendly", "fp_unprof", "sinabis")

    if (synthetic and PLACEHOLDER_BRACKET.search(body)) or re.search(r"(?i)\[\s*(?:your|recipient|sender|company)[^\]]*\]", body):
        return None

    ctx = Ctx(group)
    holds: list[str] = []
    sender_contact = None
    out_from_name, out_from_addr, out_to = from_name, from_addr, RILEY_ADDR
    brand = None
    outbound = False
    other_rel = None

    # ---------------- settlemate: derive merchant/newsletter sender
    if ds == "settlemate":
        mm = re.search(r"Merchant:\s*(.+)", body)
        wm = re.search(r"Website:\s*(https?://\S+)", body)
        if mm:
            brand = mm.group(1).strip()
            dom = re.sub(r"^https?://(www\.)?", "", wm.group(1)).split("/")[0] if wm else brand_domain(brand)
            if brand == "BestBuy Online":
                new_dom = "bestbuy.com"
            elif re.search(r"store\.com|example", dom):
                new_dom = brand_domain(brand)
            else:
                new_dom = dom
            body = re.sub(rf"(?:www\.)?{re.escape(dom)}", "www." + new_dom, body)
            body = re.sub(r"(?m)^(?:Product URL|Image|UPC|Category|Subcategory|SKU|Currency):.*\n?", "", body)
            body = re.sub(r"(?m)^This email was intended for .*\n+", "", body)
            body = re.sub(r"(?m)^Attributes:\n(?:\s*- .*\n?)+", "", body)
            body = re.sub(r"(?m)^(?:Merchant Sku|Sku|Upc|Imageurl|Image Url|Product Id|Merchant Product Url|Name|Category|Subcategory|Currency)\s*:.*\n+", "", body)
            body = re.sub(r"(?m)^(?:Subtotal|Tax|Shippingcost|Shipping Cost|Totalamount|Total Amount):\s*[\d.]+\n+(?=\S)", "", body)
            body = re.sub(r"\bSM-(?=[A-Z0-9]{6})", "", body)
            body = re.sub(r"(?m)^-{10,}\s*$\n?", "", body).strip()
            body = re.sub(r"\n{3,}", "\n\n", body)
            local = ("orders", "no-reply", "receipts", "support")[h("loc", key) % 4]
            out_from_name, out_from_addr = brand, f"{local}@{new_dom}"
            kind = "receipt"
        else:
            lines = [l for l in body.split("\n") if l.strip() and not re.fullmatch(r"-{10,}", l.strip())]
            org = lines[-1].strip() if lines else ""
            org = re.sub(r"^The\s+", "", org)
            if not org or len(org) > 50 or len(lines) < 3:
                return None
            brand = re.sub(r"\s+Team$", "", org)
            body = "\n".join(l for l in body.split("\n") if not re.fullmatch(r"-{10,}", l.strip()))
            # drop the repeated subject line inside the body
            body = re.sub(rf"(?m)^{re.escape(subject)}\s*\n\n?", "", body, count=1) if subject else body
            body = body.strip()
            out_from_name, out_from_addr = brand, f"hello@{brand_domain(brand)}" if "hello" else ""
            out_from_addr = ("news", "hello", "info")[h("loc", key) % 3] + "@" + brand_domain(brand)
            kind = "list"
        gm, _ = greeting_names(body)
        if gm:
            ctx.alias[gm[0]] = RILEY_FIRST
        if kind == "receipt" and re.search(r"Order #", subject):
            pass

    # ---------------- marketing: sender from signature, recipient Riley
    elif ds == "marketing":
        so, si = signoff(body)
        if so:
            contact = _contact_key(so, "", "work")
            sender_contact = contact
            ctx.alias[so] = contact["first"] if " " not in so else contact["name"]
            ctx.add_person(so, "", contact, False)
            lines = body.split("\n")
            tail = [k for k in range(si + 1, len(lines)) if lines[k].strip()]
            if len(tail) == 2:
                lines[tail[-1]] = "Corvid Health"
            body = "\n".join(lines)
        else:
            sender_contact = contact_for(key, "work")
        gm, _ = greeting_names(body)
        for i, g in enumerate(gm):
            if i == 0:
                ctx.alias[g] = RILEY_FIRST
            else:
                ctx.alias[g] = _contact_key(g, "", "work")["first"]
        out_from_name, out_from_addr = sender_contact["name"], sender_contact["addr"]
        other_rel = sender_contact["rel"]
        body = re.sub(r"(?m)^(Best|Regards|Thanks|Cheers|Sincerely|Best regards)(,?)$", r"\1\2", body)

    # ---------------- conversations (finepersonas) and sinabis
    elif ds in ("fp_unfriendly", "fp_unprof", "sinabis"):
        fa = rec["from_addr"]
        if ds == "sinabis":
            riley_is_to = True
            rn = rec["orig_to_names"]
            to_name0 = rn[0] if rn else ""
            fn = from_name
            if not fn:
                return None
            body = "\n".join(l for l in body.split("\n") if not re.search(r"sinabis|GmbH|Oil\s*&\s*Gas|Gruppe|save a tree|Handelsregister|^\\s*(?:tel|phone|mobile|fax)?[:.]?\\s*\\+49|^(?:this email and any attachments|confidentiality notice|vertraulichkeit)", l, re.I))
            if SIN_DROP.search(subject + " " + body):
                return None
            sender_contact = _contact_key(fn, fa, "work")
            ctx.add_person(fn, fa, sender_contact, False)
            for k, nm in enumerate(rn):
                a = rec["orig_rcpts"][k] if k < len(rec["orig_rcpts"]) else ""
                if k == 0:
                    ctx.add_person(nm, a, None, True)
                else:
                    ctx.add_person(nm, a, _contact_key(nm, a, "work"), False)
            out_from_name, out_from_addr = sender_contact["name"], sender_contact["addr"]
            other_rel = sender_contact["rel"]
            body = re.sub(r"(?s)\n\s*[^\n]*(?:Sinabis-Gruppe|Handelsregister|Geschaeftsfuehrung|Aufsichtsrat)[^\n]*(?:\n.*)?$", "", body)
            body = re.sub(r"Sinabis[- ](?:Oil|Elektronik|Logistik|Gruppe|AG|GmbH)?", "Corvid Health", body, flags=re.I)
            subject = re.sub(r"Sinabis[- ]?\w*", "Corvid Health", subject, flags=re.I)
        else:
            outbound = bool(riley_orig and fa == riley_orig)
            to_orig_name = rec["orig_to_names"][0] if rec["orig_to_names"] else ""
            ta = rec["to_addr"]
            if outbound:
                other = _contact_key(to_orig_name, ta, "conv")
                ctx.add_person(from_name, fa, None, True)
                ctx.add_person(to_orig_name, ta, other, False)
                out_from_name, out_from_addr = RILEY_NAME, RILEY_ADDR
                out_to = other["addr"]
                other_rel = other["rel"]
                sender_contact = None
            else:
                sender_contact = _contact_key(from_name, fa, "conv")
                ctx.add_person(from_name, fa, sender_contact, False)
                ctx.add_person(to_orig_name, ta, None, True)
                out_from_name, out_from_addr = sender_contact["name"], sender_contact["addr"]
                other_rel = sender_contact["rel"]
        gm, _ = greeting_names(body)
        rcpt_known = {split_name(n)[0] for n in rec["orig_to_names"]}
        for i, g in enumerate(gm):
            if g.split()[0] in rcpt_known:
                continue
            if i == 0 and len(gm) == 1:
                ctx.alias[g] = (out_to and not outbound) and RILEY_FIRST or _contact_for_to(rec, out_to)
            elif i > 0:
                ctx.alias[g] = _contact_key(g, "", "work")["first"]
        so, _ = signoff(body)
        if so and " " not in so:
            ctx.alias.setdefault(so, RILEY_FIRST if outbound else sender_contact["first"])
        elif so:
            ctx.alias.setdefault(so, RILEY_NAME if outbound else sender_contact["name"])
        body = re.sub(r"\A\s*Subject:[^\n]*\n+", "", body, flags=re.I)
        if ds != "sinabis":
            kind = REL_KIND.get(other_rel, "work")

    # ---------------- SpamAssassin / Nazario
    else:
        person = is_person(from_name, from_addr)
        if group == "ham" and person:
            nm = from_name or name_from_addr(from_addr)
            sender_contact = _contact_key(nm, from_addr, "ham")
            ctx.add_person(nm, from_addr, sender_contact, False)
            out_from_name, out_from_addr = sender_contact["name"], sender_contact["addr"]
        else:
            if group == "ham":
                brand = from_name or name_from_addr(from_addr)
            else:
                brand = from_name if from_name and not person else None
            if group == "ham" and kind == "personal":
                kind = "promo"
            if not from_name:
                out_from_name = ""
            out_from_addr = from_addr
        # recipients: original names -> Riley
        for nm, ad in zip(rec["orig_to_names"], orig_rcpts + [""] * 10):
            if nm and len(nm) > 2 and "@" not in nm and is_person(nm, ad) and not re.search(r"list|admin|undisclosed|recipient", nm, re.I):
                ctx.add_person(nm, ad, None, True)
        if group == "ham":
            gm, _ = greeting_names(body)
            if len(gm) == 1 and not sender_contact:
                ctx.alias[gm[0]] = RILEY_FIRST
            elif len(gm) == 1 and gm[0].split()[0] != split_name(from_name)[0]:
                ctx.alias[gm[0]] = RILEY_FIRST if kind != "list" else _contact_key(gm[0], "", "ham")["first"]
            so, _ = signoff(body)
            if so and sender_contact:
                ctx.alias.setdefault(so, sender_contact["first"] if " " not in so else sender_contact["name"])
            # "Name <addr>" pairs and "X wrote:" attributions inside the body
            def _hold(t):
                holds.append(t)
                return f"\x01{len(holds) - 1}\x01"

            def _pair(m):
                nm, ad = m.group(1), m.group(2).lower()
                if ad in ctx.addr_map or not is_person(nm, ad):
                    return m.group(0) if ad not in ctx.addr_map else _hold(f"{_nm_for(ctx, nm)} <{ctx.addr_map[ad]}>")
                c = _contact_key(nm, ad, "ham")
                ctx.addr_map[ad] = c["addr"]
                ctx.name_pairs.append((nm, c, False))
                return _hold(f"{c['name']} <{c['addr']}>")
            body = NAME_ADDR_RX.sub(_pair, body)

            def _wrote(m):
                nm = m.group("n")
                if not is_person(nm, "") or nm.split()[0].lower() in ("on", "the", "in"):
                    return m.group(0)
                c = _contact_key(nm, "", "ham")
                ctx.name_pairs.append((nm, c, False))
                return m.group("pre") + _hold(f"{c['name']} wrote:")
            body = WROTE_RX.sub(_wrote, body)
        kind = rec["kind"]
        if group == "ham" and kind == "personal" and brand:
            kind = "promo"

    # ---------------- recipient address replacement
    for a in orig_rcpts:
        if a and a not in ctx.addr_map:
            ctx.addr_map[a] = RILEY_ADDR
    if group in ("spam", "phish", "ham"):
        for a in list(ctx.addr_map):
            pass
    ctx.compile()
    # recipient-style domains
    body = re.sub(r"[\w.+-]+@(?:netnoteinc\.com|spamassassin\.taint\.org|jmason\.org|monkey\.org)", RILEY_ADDR, body, flags=re.I)
    body = re.sub(r"am9zZUBtb25rZXkub3Jn\w*", base64.b64encode(RILEY_ADDR.encode()).decode().rstrip("="), body)
    body = re.sub(r"monkey\.org", "gmail.com", body, flags=re.I)
    body = re.sub(r"\[\s*SPAM\s*\]\s*", "", body, flags=re.I)
    out_from_addr = re.sub(r"monkey\.org|netnoteinc\.com", "gmail.com", out_from_addr, flags=re.I)
    if group == "phish":
        body = re.sub(r"\bjose\b", "riley", body, flags=re.I)
        subject = re.sub(r"\bjose\b", "Riley", subject, flags=re.I)
    subject = re.sub(r"monkey\.org", "gmail.com", subject, flags=re.I)
    body = ctx.apply(body)
    subject = ctx.apply(subject)
    if group == "ham":
        body = re.sub(r"\x01(\d+)\x01", lambda m: holds[int(m.group(1))], body)
    out_from_name = out_from_name  # already mapped

    # free-mail / personal addresses elsewhere in ham bodies
    if group == "ham":
        def _addr(m):
            a = m.group(0).lower()
            dom = a.split("@")[1]
            if a in ctx.addr_map:
                return ctx.addr_map[a]
            if a in CAST_ADDRS or a == RILEY_ADDR:
                return m.group(0)
            if dom in FREEMAIL or re.fullmatch(r"[a-z]{2,}[._][a-z]{2,}", a.split("@")[0]):
                c = contact_for(a, "ham")
                ctx.addr_map[a] = c["addr"]
                return c["addr"]
            return m.group(0)
        body = EMAIL_RX.sub(_addr, body)

    dom_for_fix = out_from_addr.split("@")[-1] if "@" in out_from_addr and not out_from_addr.endswith("example.com") else "mail-service.com"
    body = fix_placeholder(body, dom_for_fix)
    subject = fix_placeholder(subject, dom_for_fix)
    if PLACEHOLDER_DOM.search(out_from_addr) or out_from_addr.endswith(".example"):
        out_from_addr = re.sub(r"@.*", "@" + (brand_domain(out_from_name) if out_from_name else "mail-service.com"), out_from_addr)

    if not synthetic:
        yr = None  # filled after date known
    body = clean_body_common(body, subject)

    # ---------------- final tell check
    full = f"{subject}\n{body}\n{out_from_addr}\n{out_from_name}"
    if TELLS.search(full):
        return None
    if ds in ("fp_unfriendly", "fp_unprof") and re.search(r"persona|synthetic", full, re.I):
        return None
    if len(body) < 25:
        return None
    if kind == "spam" and not subject:
        subject = "(no subject)"
    return {
        "key": key, "ds": ds, "kind": kind, "from_name": out_from_name, "from_addr": out_from_addr,
        "to_addr": out_to, "subject": subject.strip() or "(no subject)", "body": body, "brand": brand,
        "orig_ts": rec["orig_ts"], "thread": rec["thread"], "seq": rec.get("seq", 0), "synthetic": synthetic,
    }


def _nm_for(ctx: Ctx, nm: str) -> str:
    for orig, c, riley in ctx.name_pairs:
        if orig == nm:
            return RILEY_NAME if riley else c["name"]
    return nm


def _contact_for_to(rec: dict, addr: str) -> str:
    for c in ALL:
        if c["addr"] == addr:
            return c["first"]
    return RILEY_FIRST


def assign_date(out: dict, shifter: DateShifter | None) -> datetime:
    key = out["key"]
    thread = out["thread"]
    if out["orig_ts"] is not None and shifter is not None and shifter.lo is not None:
        base = shifter.shift(out["orig_ts"])
    elif thread:
        frac = h("tbase", thread) % 100000 / 100000
        base = T0 + (T1 - T0 - timedelta(days=12)) * frac
        for j in range(out["seq"]):
            base += timedelta(days=(h("gap", thread, str(j)) % 4), hours=1 + h("gaph", thread, str(j)) % 20)
    else:
        frac = h("date", key) % 1000000 / 1000000
        base = T0 + (T1 - T0 - timedelta(days=1)) * frac
    return realistic_time(base, out["kind"], key)


def shift_years(body: str, subject: str, new_year: int) -> tuple[str, str]:
    f = lambda t: re.sub(r"(?<![$\d,.#:/-])\b(?:200\d|201\d|202[0-4])\b(?![\d,]|\.\d|\s?(?:MB|KB|GB|USD|dollars|euros?|%))", str(new_year), t)
    return f(body), f(subject)
