"""Source interface. One subclass per place money can be owed."""
from owed.models import ClaimResult, ClaimStatus, Finding
from owed.persona import Persona


class Source:
    key: str = ""
    name: str = ""
    category: str = ""          # government | settlement | refund | other
    simulated: bool = True      # False = real browser claim on a fake portal via Notte/Playwright

    def scan(self, persona: Persona) -> list[Finding]:
        raise NotImplementedError

    def claim(self, finding: Finding, approved: bool) -> ClaimResult:
        if not approved:
            return ClaimResult(finding, ClaimStatus.NEEDS_APPROVAL)
        return ClaimResult(finding, ClaimStatus.SUBMITTED, confirmation_id=f"SIM-{self.key}-001",
                           detail="simulated submission")
