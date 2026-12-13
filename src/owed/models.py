"""Shared data types. Every module and the benchmark talk through these."""
from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Urgency(str, Enum):
    LIVE = "live"    # act within hours (flight cancelled, dispute window)
    SOON = "soon"    # deadline within weeks
    SWEEP = "sweep"  # no rush


class ClaimStatus(str, Enum):
    FOUND = "found"
    NEEDS_APPROVAL = "needs_approval"
    NEEDS_USER_STEP = "needs_user_step"  # ID.me, notary, wet signature
    SUBMITTED = "submitted"
    PAID = "paid"
    FAILED = "failed"


@dataclass
class Finding:
    source: str              # Source.key
    title: str               # "DOT refund for cancelled flight UA 1234"
    amount_est: float        # USD
    urgency: Urgency
    deadline: date | None = None
    evidence: dict = field(default_factory=dict)  # email ids, txn ids, portal record ids
    user_step: str | None = None                  # what only the user can do, if anything


@dataclass
class ClaimResult:
    finding: Finding
    status: ClaimStatus
    confirmation_id: str | None = None
    detail: str = ""
    trace_id: str | None = None
