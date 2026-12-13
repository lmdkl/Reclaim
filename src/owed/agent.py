"""Orchestrator: Live triage of incoming events and Sweep across every source."""
import json
import os
from concurrent.futures import ThreadPoolExecutor

import traceroot
from dotenv import load_dotenv
from openai import OpenAI

from owed.models import ClaimResult, Finding, Urgency
from owed.persona import Persona, load
from owed.sources.catalog import all_sources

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


@traceroot.observe(name="sweep", type="agent")
def sweep(persona: Persona | None = None) -> list[Finding]:
    persona = persona or load()
    with ThreadPoolExecutor(max_workers=16) as pool:
        results = pool.map(lambda s: s.scan(persona), SOURCES.values())
    return [f for found in results for f in found]


@traceroot.observe(name="claim_approved", type="agent")
def claim(findings: list[Finding]) -> list[ClaimResult]:
    """Called only after the user's one-tap approval."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda f: SOURCES[f.source].claim(f, approved=True), findings))
