"""Orchestrator: Live triage of incoming events and Sweep across every source."""
import json
import os
import re
from datetime import date, datetime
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

LIVE_PROMPT = """Extract facts from this email for a consumer-protection agent. Use the user's profile to fill
in fare, card and original departure time from their bookings. Return JSON:
{"kind": "flight_cancelled"|"flight_delayed"|"other", "airline": str|null, "flight": str|null,
 "confirmation": str|null, "original_departure": "YYYY-MM-DDTHH:MM"|null,
 "new_departure": "YYYY-MM-DDTHH:MM"|null, "fare_paid": number|null, "card_last4": str|null}
Use null for anything not stated or inferable. Do not guess."""

# Rules applied in code, not by the model, so the same event always gives the same answer.
TRIP_DELAY_MIN_HOURS = 6  # typical card trip delay trigger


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
    facts = json.loads(resp.choices[0].message.content)
    if facts.get("kind") not in ("flight_cancelled", "flight_delayed"):
        return []
    delay = None
    if facts.get("original_departure") and facts.get("new_departure"):
        t0 = datetime.fromisoformat(facts["original_departure"])
        t1 = datetime.fromisoformat(facts["new_departure"])
        delay = round((t1 - t0).total_seconds() / 3600, 1)
    ev = {"confirmation": facts.get("confirmation"), "flight": facts.get("flight"), "delay_hours": delay,
          "card_last4": facts.get("card_last4"), "email": email.get("id")}
    out = []
    if facts["kind"] == "flight_cancelled" and facts.get("fare_paid"):
        out.append(Finding("airline", f"{facts.get('airline') or 'Airline'} refund for cancelled {facts.get('flight')}",
                           float(facts["fare_paid"]), Urgency.LIVE, evidence={
                               **ev, "why": "DOT rule: if the airline cancels and you decline the rebooking, "
                                            "you are owed a full cash refund."}))
    card = next((c for c in persona.raw.get("cards", []) if c["last4"] == facts.get("card_last4")), None)
    benefit = next((b for b in (card or {}).get("benefits", []) if b.startswith("trip_delay_")), None)
    if benefit and delay is not None and delay >= TRIP_DELAY_MIN_HOURS:
        limit = float(benefit.rsplit("_", 1)[1])
        out.append(Finding("card_trip_delay", f"{card['issuer']} trip delay coverage", limit, Urgency.LIVE, evidence={
            **ev, "why": f"Paid with card {card['last4']}; a {delay:.0f} hour delay is over the "
                         f"{TRIP_DELAY_MIN_HOURS} hour trigger, so hotel, meals and transport are covered "
                         f"up to ${limit:.0f}. Stacks with the refund."}))
    return out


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


def _lookup_source(record_id: str) -> str:
    rid = record_id.upper()
    if rid.startswith("PBGC"):
        return "pbgc"
    if rid.startswith("DOL"):
        return "retirement"
    if re.match(r"^(EE|I|E|HH)-", rid):
        return "treasury_hunt"
    return "state_unclaimed"


def _from_lookup(r: dict) -> Finding:
    src = _lookup_source(r["record_id"])
    label = {"state_unclaimed": "Unclaimed property", "treasury_hunt": "Matured savings bond",
             "pbgc": "Unclaimed pension", "retirement": "Lost retirement account"}[src]
    return Finding(source=src, title=f"{label} {r['record_id']}", amount_est=float(r["amount"]),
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
    # a database record already announced by email (same reference id, or the exact same amount) is a duplicate
    known = {(f.evidence.get("reference") or "").upper() for f in out} | {round(f.amount_est, 2) for f in out}
    for r in records:
        if r["record_id"].upper() not in known and round(float(r["amount"]), 2) not in known:
            out.append(_from_lookup(r))
    return out


@traceroot.observe(name="claim_approved", type="agent")
def claim(findings: list[Finding]) -> list[ClaimResult]:
    """Called only after the user's one-tap approval."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda f: SOURCES[f.source].claim(f, approved=True), findings))
