"""Every source on the list. Simulated ones return seeded data from the persona."""
from datetime import date

from owed.models import Finding, Urgency
from owed.persona import Persona
from owed.sources.base import Source

# key, name, category, urgency, step only the user can do (None = one-tap approve is enough)
CATALOG = [
    # government
    ("state_unclaimed", "State unclaimed property (all states)", "government", Urgency.SWEEP, None),
    ("irs_unclaimed_refund", "Unclaimed federal tax refund", "government", Urgency.SOON, "Sign and file prior-year return"),
    ("irs_returned_check", "Returned/uncashed IRS refund check", "government", Urgency.SWEEP, None),
    ("tax_credits", "Missed tax credits (EITC, CTC, education, energy)", "government", Urgency.SOON, "Sign amended return 1040-X"),
    ("state_tax_refund", "State tax refund / overpaid estimates", "government", Urgency.SWEEP, None),
    ("treasury_hunt", "Treasury Hunt matured savings bonds", "government", Urgency.SWEEP, "ID verification on TreasuryDirect"),
    ("savings_bonds_lost", "Lost paper savings bonds", "government", Urgency.SWEEP, "Notarized FS Form 1048"),
    ("pbgc", "PBGC unclaimed pensions", "government", Urgency.SWEEP, None),
    ("life_insurance", "Unclaimed life insurance (NAIC, VA)", "government", Urgency.SWEEP, "Death certificate upload"),
    ("fdic", "FDIC failed bank deposits", "government", Urgency.SWEEP, None),
    ("hud_fha", "HUD/FHA mortgage insurance refund", "government", Urgency.SWEEP, None),
    ("ssa", "Social Security underpayments / survivor benefits", "government", Urgency.SWEEP, "Login.gov / SSA identity check"),
    ("va", "Unclaimed VA benefits / back pay", "government", Urgency.SWEEP, "ID.me identity check"),
    ("court_overpayment", "Court overpayments (bail, fines, restitution)", "government", Urgency.SWEEP, None),
    ("foreclosure_surplus", "Tax-lien / foreclosure surplus", "government", Urgency.SOON, "Notarized surplus claim"),
    ("property_tax", "Property tax overpayment / homestead exemption", "government", Urgency.SOON, None),
    ("student_loans", "Student loan overpayment / discharge", "government", Urgency.SWEEP, None),
    ("state_deposits", "State-held utility/rental deposits", "government", Urgency.SWEEP, None),
    ("compensation_funds", "Victim compensation funds", "government", Urgency.SWEEP, None),
    # settlements
    ("class_actions", "Open class action settlements", "settlement", Urgency.SOON, None),
    ("data_breach", "Data breach settlements", "settlement", Urgency.SOON, None),
    ("privacy", "Privacy settlements (BIPA etc.)", "settlement", Urgency.SOON, None),
    ("antitrust", "Price-fixing / antitrust settlements", "settlement", Urgency.SOON, None),
    ("overdraft", "Bank overdraft fee settlements", "settlement", Urgency.SOON, None),
    ("tcpa", "Robocall / TCPA settlements", "settlement", Urgency.SOON, None),
    ("securities", "Securities class actions", "settlement", Urgency.SOON, None),
    ("ftc_refunds", "FTC refunds", "settlement", Urgency.SWEEP, None),
    ("cfpb_relief", "CFPB victims relief fund", "settlement", Urgency.SWEEP, None),
    ("sec_fair_funds", "SEC Fair Funds", "settlement", Urgency.SWEEP, None),
    ("state_ag", "State attorney general settlements", "settlement", Urgency.SWEEP, None),
    ("doj_remission", "DOJ remission for fraud victims", "settlement", Urgency.SWEEP, None),
    # refunds and other
    ("airline", "Airline refund for cancellation/delay (DOT, EU261)", "refund", Urgency.LIVE, None),
    ("card_trip_delay", "Credit card trip delay / baggage coverage", "refund", Urgency.LIVE, None),
    ("baggage", "Lost or delayed baggage", "refund", Urgency.LIVE, None),
    ("price_protection", "Price drop protection", "refund", Urgency.LIVE, None),
    ("chargeback", "Double charges / undelivered orders", "refund", Urgency.LIVE, None),
    ("wages", "Unpaid final paycheck / wage theft", "other", Urgency.SOON, None),
    ("escrow", "Mortgage escrow refund", "other", Urgency.SWEEP, None),
    ("insurance_premium", "Refundable insurance premiums / GAP / warranty", "other", Urgency.SWEEP, None),
    ("security_deposit", "Unreturned security deposit", "other", Urgency.SOON, None),
    ("retirement", "Lost 401(k)/IRA (DOL Lost and Found)", "other", Urgency.SWEEP, None),
    ("utility", "Utility overcharges / rebates", "other", Urgency.SWEEP, None),
]


class SimulatedSource(Source):
    def __init__(self, key, name, category, urgency, user_step):
        self.key, self.name, self.category = key, name, category
        self.urgency, self.user_step = urgency, user_step

    def scan(self, persona: Persona) -> list[Finding]:
        return [
            Finding(
                source=self.key,
                title=item["title"],
                amount_est=item["amount"],
                urgency=self.urgency,
                deadline=date.fromisoformat(item["deadline"]) if item.get("deadline") else None,
                evidence=item.get("evidence", {}),
                user_step=self.user_step,
            )
            for item in persona.seeded(self.key)
        ]


def all_sources() -> list[Source]:
    """Simulated defaults; real browser-backed sources override by key in owed.sources.real."""
    sources = {row[0]: SimulatedSource(*row) for row in CATALOG}
    try:
        from owed.sources.real import REAL
        sources.update({s.key: s for s in REAL})
    except ImportError:
        pass
    return list(sources.values())
