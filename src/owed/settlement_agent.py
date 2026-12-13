"""Settlement matching: browse open settlements, check eligibility against email, documents and the user's profile.

uv run python -m owed.settlement_agent  -> writes data/corpus/settlement_matches.json
"""
import json
import os
from pathlib import Path

import traceroot
from dotenv import load_dotenv
from openai import OpenAI

from owed import tools

load_dotenv()
traceroot.initialize(integrations=[traceroot.Integration.OPENAI])
llm = OpenAI()
MODEL = os.environ.get("OPENAI_MODEL", "gpt-6.2-sol")
OUT = Path(__file__).resolve().parents[2] / "data" / "corpus" / "settlement_matches.json"

SYSTEM = f"""You are Kaching, an agent that gets your user, Riley Park, money from class action settlements.
Today is 2026-12-12. Settlement listings are at {os.environ.get('PORTALS_URL', '').rstrip('/')}/settlements
(searchable with ?q=...&status=open|all|closed).

Work like a careful paralegal:
1. Build Riley's profile from email and documents: every place Riley has lived (with years), products
   bought, services and accounts used, employers.
2. Go through every open settlement, one by one. For each, search email for the defendant name, the
   brand/product/model, and the harm itself (e.g. robocall, fee, renewal), and check documents too. Some
   settlements already sent Riley a notice email: that counts as evidence. Check the class period, the
   states, and the product/model.
3. Riley signs the claim under oath, so you need a reasonable basis, not certainty: if the evidence makes
   eligibility likely (e.g. Riley used the service in the right state during the class period), report it
   and say what Riley should confirm. Only report settlements where Riley qualifies and the claim deadline has not passed. A settlement
   that needs no proof counts if Riley plausibly fits (for example, any US buyer of a grocery staple).
   Skip settlements for products Riley does not own, places Riley never lived, or deadlines that passed.
Call report_matches once at the end."""

FINAL = {"type": "function", "function": {"name": "report_matches", "description": "Final list of settlements Riley qualifies for.",
         "parameters": {"type": "object", "properties": {
             "profile": {"type": "string", "description": "short summary of Riley's profile you built"},
             "matches": {"type": "array", "items": {"type": "object", "properties": {
                 "settlement_id": {"type": "string"}, "est_payment": {"type": "number"},
                 "deadline": {"type": "string"},
                 "evidence": {"type": "array", "items": {"type": "string"},
                              "description": "email ids or document names that prove eligibility"},
                 "why": {"type": "string"}}, "required": ["settlement_id", "evidence", "why"]}}},
             "required": ["matches"]}}}


@traceroot.observe(name="settlement_match", type="agent")
def match() -> dict:
    return tools.run_loop(llm, MODEL, SYSTEM, "Find every settlement I can claim.",
                          ["search_email", "read_email", "list_documents", "read_document", "browse"], FINAL,
                          max_turns=80)


if __name__ == "__main__":
    out = match()
    OUT.write_text(json.dumps(out, indent=2))
    print(out.get("profile", ""))
    for m in out.get("matches", []):
        print(f"- {m['settlement_id']}: {m.get('est_payment')} | {', '.join(m['evidence'])} | {m['why'][:120]}")
    traceroot.flush()
