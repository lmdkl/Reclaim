"""Sources that file real browser claims (Notte or local Playwright) on the fake portals."""
import os

import traceroot

from owed.browser import submit_form
from owed.models import ClaimResult, ClaimStatus, Finding
from owed.persona import Persona, load
from owed.sources.catalog import CATALOG, SimulatedSource

ROW = {r[0]: r for r in CATALOG}


class PortalSource(SimulatedSource):
    """Scan from seeded data (or the agent), claim by filling a portal form."""
    site = ""
    simulated = False
    needs_login = False  # site requires the user's account (credentials come from the Notte vault)

    def __init__(self):
        super().__init__(*ROW[self.key])

    def form_values(self, finding: Finding, persona: Persona) -> dict:
        raise NotImplementedError

    def path(self, finding: Finding) -> str:
        return self.site

    @traceroot.observe(name="claim", type="tool")
    def claim(self, finding: Finding, approved: bool) -> ClaimResult:
        if not approved:
            return ClaimResult(finding, ClaimStatus.NEEDS_APPROVAL)
        url = f"{os.environ['PORTALS_URL'].rstrip('/')}/{self.path(finding)}"
        try:
            login = f"{os.environ['PORTALS_URL'].rstrip('/')}/account/login" if self.needs_login else None
            out = submit_form(url, self.form_values(finding, load()), login_url=login)
        except Exception as e:  # portal changed, timeout, etc.
            return ClaimResult(finding, ClaimStatus.FAILED, detail=str(e)[:300])
        return ClaimResult(finding, ClaimStatus.SUBMITTED, confirmation_id=out["confirmation"],
                           detail=f"browser session {out['browser_session']}",
                           trace_id=traceroot.get_current_trace_id())


class Airline(PortalSource):
    key, site = "airline", "skyward"

    def form_values(self, f, p):
        e = f.evidence
        return {"confirmation": e.get("confirmation", "K7QXRT"), "last_name": p.name.split()[-1],
                "flight": e.get("flight", "SW 482"), "reason": "Flight cancelled by airline; declined rebooking",
                "refund_method": "yes"}


class CardTripDelay(PortalSource):
    key, site = "card_trip_delay", "cardbenefits"

    def form_values(self, f, p):
        e = f.evidence
        return {"card_last4": p.raw["cards"][0]["last4"], "name": p.name, "flight": e.get("flight", "SW 482"),
                "delay_hours": str(e.get("delay_hours", 16)), "expenses": f"{f.amount_est:.2f}"}


class StateUnclaimed(PortalSource):
    key, site = "state_unclaimed", "unclaimed"
    needs_login = True

    def form_values(self, f, p):
        a = p.raw["addresses"][0]
        return {"property_id": f.evidence.get("portal_id") or "", "name": p.name,
                "ssn_last4": p.raw["ssn_fake"][-4:], "address": f"{a['street']}, {a['city']} {a['state']} {a['zip']}",
                "attest": "YES"}  # only after the user's one-tap approval


class DataBreach(PortalSource):
    key, site = "data_breach", "settlement"

    def form_values(self, f, p):
        return {"claim_id": f.evidence.get("claim_id") or "MT-88213", "name": p.name, "email": p.raw["email"],
                "attest": "YES"}  # user attested via one-tap approval


class Settlement(PortalSource):
    """Any matched settlement: files on that settlement's claim page."""
    key = "class_actions"

    def path(self, finding):
        # matched from the catalog -> that settlement's page; known only from a notice email -> administrator form
        sid = finding.evidence.get("settlement_id")
        return f"settlements/{sid}/claim" if sid else "settlement"

    def form_values(self, f, p):
        if not f.evidence.get("settlement_id"):
            return DataBreach().form_values(f, p)
        a = p.raw["addresses"][0]
        return {"name": p.name, "email": p.raw["email"],
                "address": f"{a['street']}, {a['city']} {a['state']} {a['zip']}",
                "proof": "; ".join(f.evidence.get("proof", []))[:200] or "See attached records",
                "attest": "YES"}  # user attested via one-tap approval


REAL = [Airline(), CardTripDelay(), StateUnclaimed(), DataBreach(), Settlement()]
