"""Government database lookups: unclaimed property, savings bonds, pensions, lost retirement accounts.

The agent reconstructs the user's identity history (past addresses, employers, name variants) from email
and documents, searches each database, and keeps only records that really belong to the user.
uv run python -m owed.lookup_agent  -> writes data/corpus/lookup_matches.json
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
OUT = Path(__file__).resolve().parents[2] / "data" / "corpus" / "lookup_matches.json"
BASE = os.environ.get("PORTALS_URL", "").rstrip("/")

SYSTEM = f"""You are Kaching, an agent that finds money held for your user in government databases.
Today is 2026-12-12. Databases (GET forms, pass fields as query parameters):
- {BASE}/lookup/unclaimed?name=...&state=XX   state unclaimed property, search each state the user lived in
- {BASE}/lookup/treasury?name=...&ssn_last4=NNNN   matured savings bonds
- {BASE}/lookup/pbgc?name=...   unclaimed pensions
- {BASE}/lookup/lostfound?name=...&ssn_last4=NNNN   lost 401(k)/403(b) accounts

1. Get the sign-up profile with user_profile. It has only the current address, so reconstruct the history
   from email and documents: every past address and state, every employer, name variants.
2. Search every relevant database and state.
3. Databases return everyone with the same last name. Keep a record only if it matches the user: an address
   the user actually lived at, an employer the user worked for, the right SSN. Reject records for other
   people. Weigh evidence like a claims examiner: an address or employer the user really had is strong
   evidence even when the record's formatting differs (an extra middle initial, a missing apartment number,
   abbreviations), because old records are messy. A city/state the user never lived in, a different surname,
   or an employer the user never had is strong evidence against.
Call report_records once at the end."""

FINAL = {"type": "function", "function": {"name": "report_records", "description": "Records that belong to the user.",
         "parameters": {"type": "object", "properties": {
             "history": {"type": "string", "description": "addresses, employers and name variants you found"},
             "records": {"type": "array", "items": {"type": "object", "properties": {
                 "record_id": {"type": "string"}, "database": {"type": "string"},
                 "amount": {"type": "number"}, "why": {"type": "string"}},
                 "required": ["record_id", "database", "amount", "why"]}},
             "rejected": {"type": "array", "items": {"type": "string"}, "description": "record ids rejected, with reason"}},
             "required": ["records"]}}}


@traceroot.observe(name="gov_lookups", type="agent")
def lookup() -> dict:
    return tools.run_loop(llm, MODEL, SYSTEM, "Check every government database for money held for me.",
                          ["user_profile", "search_email", "read_email", "list_documents", "read_document", "browse"],
                          FINAL, max_turns=60)


if __name__ == "__main__":
    out = lookup()
    OUT.write_text(json.dumps(out, indent=2))
    print(out.get("history", ""))
    for r in out.get("records", []):
        print(f"- {r['record_id']} ({r['database']}) ${r['amount']}: {r['why'][:110]}")
    traceroot.flush()
