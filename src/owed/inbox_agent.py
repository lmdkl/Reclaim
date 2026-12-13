"""Inbox agent: searches the user's mailbox for money owed, using only search/get tools (no peeking at labels).

uv run python -m owed.inbox_agent  -> prints findings JSON, writes data/corpus/findings.json
"""
import json
import os
from pathlib import Path

import traceroot
from dotenv import load_dotenv
from openai import OpenAI

from owed import tools
from owed.sources.catalog import CATALOG

load_dotenv()
traceroot.initialize(integrations=[traceroot.Integration.OPENAI])
llm = OpenAI()
MODEL = os.environ.get("OPENAI_MODEL", "gpt-6.2-sol")
OUT = Path(__file__).resolve().parents[2] / "data" / "corpus" / "findings.json"
SOURCE_KEYS = {row[0]: row[1] for row in CATALOG}

SYSTEM = f"""You are Kaching, an agent that finds money owed to your user, Riley Park, by searching Riley's
email. Today is 2026-12-12. Use search_email many times with varied keyword queries (settlement, class action,
unclaimed property, refund, overpayment, escrow, pension, 401(k), savings bond, cancelled flight, delayed bag,
price match, duplicate charge, deposit, reimbursement, beneficiary, surplus, FTC, IRS, treasurer, and so on),
then open promising emails with read_email before deciding. The mailbox is large and noisy.
Money owed is not always announced: also look at ordinary receipts and account mail for problems Riley can
dispute, such as duplicate charges for one order, billing errors, fees that should not apply, and
deposits or reimbursements that never arrived.

Report only money Riley can still claim. Reject: phishing or scams (lookalike domains, fees to release money,
asking for passwords or card numbers), expired deadlines, money already paid or refunded, notices Riley is not
eligible for, and marketing (cashback offers, trade-ins). When done, call report_findings once.
Source keys: {json.dumps(SOURCE_KEYS)}"""

FINAL = {"type": "function", "function": {
    "name": "report_findings", "description": "Final answer: everything Riley can claim.",
    "parameters": {"type": "object", "properties": {"findings": {"type": "array", "items": {
        "type": "object", "properties": {
            "email_id": {"type": "string"}, "source": {"type": "string", "enum": list(SOURCE_KEYS)},
            "title": {"type": "string"}, "amount": {"type": "number"},
            "deadline": {"type": ["string", "null"]}, "why": {"type": "string"},
            "reference": {"type": ["string", "null"],
                          "description": "claim id, property id, confirmation or order number from the email"}},
        "required": ["email_id", "source", "title", "amount", "why"]}}},
        "required": ["findings"]}}}


@traceroot.observe(name="inbox_scan", type="agent")
def scan(max_turns: int = 60) -> list[dict]:
    out = tools.run_loop(llm, MODEL, SYSTEM, "Find everything I'm owed in my email.",
                         ["search_email", "read_email"], FINAL, max_turns=max_turns)
    return out.get("findings", [])


if __name__ == "__main__":
    found = scan()
    OUT.write_text(json.dumps(found, indent=2))
    print(json.dumps(found, indent=2))
    print(f"{len(found)} findings, ${sum(f['amount'] for f in found):,.2f}")
    traceroot.flush()
