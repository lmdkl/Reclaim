"""Orchestrator: Live triage of incoming events and Sweep across every source."""
import json
import os
from datetime import date
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import traceroot
from dotenv import load_dotenv
from openai import OpenAI

from owed.models import ClaimResult, Finding, Urgency
from owed.persona import Persona, load
from owed.sources.catalog import CATALOG, all_sources

load_dotenv()
traceroot.initialize(integrations=[traceroot.Integration.OPENAI])
llm = OpenAI()
MODEL = os.environ.get("OPENAI_MODEL", "gpt-6.2-sol")
SOURCES = {s.key: s for s in all_sources()}

LIVE_PROMPT = """You protect a US consumer's money. Given one email and the user's profile, decide what
money they are owed RIGHT NOW. Only use these keys: airline (DOT cash refund if the airline cancelled and
the user declines rebooking), card_trip_delay (credit card trip delay coverage if the trip was paid with a
card that has it), baggage, price_protection, chargeback. Return JSON:
{"findings":[{"source":key,"title":str,"amount":number,"evidence":{...},"why":str}]}
If the airline cancelled a flight, ALWAYS include the airline refund as an option: the user's approval
counts as declining the rebooking. ALSO include card_trip_delay whenever the booking was paid with a
card whose benefits include trip delay and the delay is over 6 hours: refunds and card coverage stack
(the card covers hotel, meals and transport while stranded). Evidence keys, exactly: confirmation, flight, delay_hours (number,
time from original departure to rebooked departure), card_last4. For card coverage use the coverage limit
as amount. Return {"findings":[]} if nothing is owed."""


@traceroot.observe(name="live_triage", type="agent")
def live_triage(email: dict, persona: Persona | None = None) -> list[Finding]:
    persona = persona or load()
    profile = {k: persona.raw[k] for k in ("name", "cards", "bookings")}
    resp = llm.chat.completions.create(
        model=MODEL,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": LIVE_PROMPT},
                  {"role": "user", "content": json.dumps({"email": email, "profile": profile})}],
    )
    out = json.loads(resp.choices[0].message.content)
    return [Finding(source=f["source"], title=f["title"], amount_est=float(f["amount"]), urgency=Urgency.LIVE,
                    evidence={**f.get("evidence", {}), "why": f.get("why", ""), "email": email.get("id")})
            for f in out.get("findings", []) if f.get("source") in SOURCES]


CORPUS = Path(__file__).resolve().parents[2] / "data" / "corpus"
URGENCY = {row[0]: row[3] for row in CATALOG}
USER_STEP = {row[0]: row[4] for row in CATALOG}


def _from_inbox(f: dict) -> Finding:
    ref = f.get("reference")
    return Finding(source=f["source"], title=f["title"], amount_est=float(f["amount"]),
                   urgency=URGENCY.get(f["source"], Urgency.SWEEP),
                   deadline=_date(f.get("deadline")), user_step=USER_STEP.get(f["source"]),
                   evidence={"email_id": f["email_id"], "why": f["why"], "reference": ref,
                             "portal_id": ref, "claim_id": ref})


def _from_settlement(m: dict, catalog: dict) -> Finding:
    s = catalog.get(m["settlement_id"], {})
    return Finding(source="class_actions", title=s.get("name", m["settlement_id"]),
                   amount_est=float(m.get("est_payment") or s.get("est_payment") or 0), urgency=Urgency.SOON,
                   deadline=_date(m.get("deadline") or s.get("claim_deadline")),
                   evidence={"settlement_id": m["settlement_id"], "proof": m["evidence"], "why": m["why"]})


DB_SOURCE = {"unclaimed": "state_unclaimed", "treasury": "treasury_hunt", "pbgc": "pbgc", "lostfound": "retirement"}


def _from_lookup(r: dict) -> Finding:
    src = DB_SOURCE.get(r["database"].split("/")[-1].split("?")[0], "state_unclaimed")
    return Finding(source=src, title=f"{SOURCES[src].name}: record {r['record_id']}", amount_est=float(r["amount"]),
                   urgency=Urgency.SWEEP, user_step=USER_STEP.get(src),
                   evidence={"portal_id": r["record_id"], "reference": r["record_id"], "why": r["why"]})


def _date(x):
    try:
        return date.fromisoformat(x[:10]) if x else None
    except ValueError:
        return None


@traceroot.observe(name="sweep", type="agent")
def sweep(live: bool = False) -> list[Finding]:
    """Inbox agent + settlement agent. live=False replays their last saved run (a full run takes minutes)."""
    if live:
        from owed import inbox_agent, lookup_agent, settlement_agent
        with ThreadPoolExecutor(max_workers=3) as pool:
            inbox = pool.submit(inbox_agent.scan)
            settle = pool.submit(settlement_agent.match)
            gov = pool.submit(lookup_agent.lookup)
            found, matches, records = inbox.result(), settle.result().get("matches", []), gov.result().get("records", [])
    else:
        found = json.loads((CORPUS / "findings.json").read_text())
        matches = json.loads((CORPUS / "settlement_matches.json").read_text()).get("matches", [])
        lf = CORPUS / "lookup_matches.json"
        records = json.loads(lf.read_text()).get("records", []) if lf.exists() else []
    catalog = {s["id"]: s for s in json.loads((CORPUS.parent / "settlements.json").read_text())}
    out = [_from_inbox(f) for f in found if f["source"] in SOURCES]
    # a settlement that already mailed Riley a notice is found by both agents: keep the inbox one
    notice_ids = {f["email_id"] for f in found}
    out += [_from_settlement(m, catalog) for m in matches
            if m["settlement_id"] in catalog and not notice_ids & set(m["evidence"])]
    # a database record already announced by email (same reference id, or same source and amount) is a duplicate
    known = {(f.evidence.get("reference") or "").upper() for f in out} | {(f.source, round(f.amount_est, 2)) for f in out}
    for r in records:
        f = _from_lookup(r)
        if r["record_id"].upper() not in known and (f.source, round(f.amount_est, 2)) not in known:
            out.append(f)
    return out


@traceroot.observe(name="claim_approved", type="agent")
def claim(findings: list[Finding]) -> list[ClaimResult]:
    """Called only after the user's one-tap approval."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda f: SOURCES[f.source].claim(f, approved=True), findings))
