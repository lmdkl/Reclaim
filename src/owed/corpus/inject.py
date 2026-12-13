"""Generate claim emails (needles) and look-alike traps, write data/corpus/injected.jsonl + truth.json.

Run before build: uv run python -m owed.corpus.inject   (uses OPENAI_MODEL; ~70 short LLM calls)
truth.json is ground truth for the benchmark and must never be shown to the agent.
"""
import hashlib
import json
import os
import random
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
OUT = Path(__file__).resolve().parents[3] / "data" / "corpus"
RILEY = ("Riley Park", "riley.park@gmail.com")
NOW = datetime(2026, 12, 12, tzinfo=timezone.utc)

# (source key, sender name, sender address, what the email says, amount, days ago received, deadline or None)
NEEDLES = [
    ("state_unclaimed", "Illinois State Treasurer", "icash@illinoistreasurer.gov",
     "I-Cash notice: unclaimed property in Riley's name from Brightline Logistics (uncashed final paycheck), property ID IL-2019-55821, claim online", 612.40, 40, None),
    ("state_unclaimed", "California State Controller's Office", "noreply@sco.ca.gov",
     "letter about unclaimed property held for Riley: utility deposit refund, property ID CA-2021-11930", 88.15, 210, None),
    ("data_breach", "MegaTel Data Settlement Administrator", "info@megateldatasettlement.com",
     "class action notice: Riley's data was in the 2025 MegaTel breach, claim ID MT-88213, up to $125 cash or credit monitoring", 125.00, 41, "2027-02-15"),
    ("data_breach", "Settlement Administrator", "notice@healthpointbreachsettlement.com",
     "notice of settlement for the HealthPoint Clinics patient data breach, Riley is a class member, claim number HP-30471", 75.00, 95, "2027-01-20"),
    ("privacy", "Settlement Administrator", "admin@photoappbipasettlement.com",
     "biometric privacy (Illinois BIPA) settlement for users of a photo tagging app while living in Illinois, claim code BIPA-7731", 310.00, 120, "2027-03-31"),
    ("antitrust", "Egg Antitrust Settlement", "eggsettlement@claimsadmin.com",
     "indirect purchaser egg price-fixing settlement, file a claim for eggs bought 2019-2024, no receipt needed", 18.50, 60, "2027-03-01"),
    ("overdraft", "Bay Federal Credit Union Settlement", "settlement@bayfcuoverdraft.com",
     "overdraft fee class action settlement, Riley was charged overdraft fees and will be paid automatically or can update payment method, claim ID BF-55190", 35.00, 30, "2027-01-31"),
    ("tcpa", "TCPA Settlement Administrator", "claims@solarcallssettlement.com",
     "robocall TCPA settlement: Riley's number received calls from a solar company, submit claim with phone number", 90.00, 75, "2027-02-28"),
    ("securities", "Securities Litigation Claims Administrator", "info@nimbusdatasecuritieslitigation.com",
     "notice of proposed securities class action settlement for people who bought Nimbus Data stock in 2024, Riley's brokerage shows a purchase, proof of claim form", 142.80, 50, "2027-02-10"),
    ("ftc_refunds", "Federal Trade Commission", "refunds@ftc.gov",
     "FTC refund: Riley is eligible for a refund from the subscription dark patterns case against a streaming service, apply with claim number FTC-SUB-448201", 27.40, 25, "2027-01-15"),
    ("cfpb_relief", "CFPB Victims Relief Fund", "relief@consumerfinance.gov",
     "payment notice from the Civil Penalty Fund for consumers harmed by an auto lender's illegal repossessions, Riley's payment is ready, confirm mailing address", 410.00, 18, "2027-01-30"),
    ("sec_fair_funds", "Fair Fund Administrator", "fairfund@brokerfairfund.com",
     "SEC Fair Fund distribution for investors harmed by a brokerage's hidden fees, Riley's account qualifies", 63.25, 70, "2027-04-01"),
    ("state_ag", "California Attorney General's Office", "restitution@doj.ca.gov",
     "restitution from a settlement with a for-profit college over misleading job placement claims, Riley took an online course there in 2016", 260.00, 110, "2027-03-15"),
    ("treasury_hunt", "TreasuryDirect", "noreply@treasurydirect.gov",
     "reminder that a Series EE savings bond in Riley's name has matured and stopped earning interest, use Treasury Hunt to redeem", 210.00, 300, None),
    ("pbgc", "Pension Benefit Guaranty Corporation", "mypba@pbgc.gov",
     "PBGC is holding pension benefits for Riley from the terminated Brightline Logistics Retirement Plan, contact to apply", 1450.00, 150, None),
    ("retirement", "Brightline Logistics 401(k) Plan", "plan-notices@retirementplanservices.com",
     "annual statement for Riley's old Brightline Logistics 401(k), balance left behind, options to roll over", 3140.77, 230, None),
    ("tax_credits", "Corvid Health Benefits", "benefits@corvidhealth.com",
     "Form 1098-T reminder from employer tuition program: Riley paid tuition in 2023 for a course and may qualify for the American Opportunity credit; Riley's 2023 return did not claim it (Riley mentions this in a reply)", 1000.00, 200, "2027-04-15"),
    ("irs_returned_check", "Internal Revenue Service", "no-reply@irs.gov",
     "IRS online account notification: a refund check mailed to Riley's old Chicago address was returned undeliverable, update address to reissue", 384.00, 90, None),
    ("state_tax_refund", "Franchise Tax Board", "noreply@ftb.ca.gov",
     "MyFTB notice: overpayment of 2025 estimated tax, refund available after Riley confirms bank info", 221.00, 35, None),
    ("airline", "Skyward Air", "alerts@skywardair.com",
     "flight SW 482 SFO to JFK on Dec 13 is cancelled, rebooked on SW 690 Dec 14 6:10 AM, confirmation K7QXRT; Riley paid $412.60 with card ending 4821", 412.60, 0, None),
    ("baggage", "Pacific Coast Airlines Baggage Services", "baggage@pacificcoastair.com",
     "delayed bag report PC-DB-88124 for Riley's flight in October, bag delivered 3 days late; reimbursement for essentials purchased while waiting", 180.00, 55, "2027-01-08"),
    ("price_protection", "Best Electronics", "orders@bestelectronics.com",
     "receipt for noise cancelling headphones Riley bought for $349.99 on Dec 2; (Riley later sees the same item at $279.99) store has 15-day price match", 70.00, 10, "2026-12-17"),
    ("chargeback", "GadgetHub", "orders@gadgethub.com",
     "two identical order confirmations for the same $249.99 smart speaker order placed once on Nov 20, order numbers GH-1120-7741 and GH-1120-7742, only one shipped", 249.99, 22, "2027-01-19"),
    ("security_deposit", "Lakeview Property Management", "leasing@lakeviewpm.com",
     "move-out inspection summary from Riley's previous apartment: no damage noted, but deposit of $1,200 has not been returned after 45 days (Illinois requires return within 45 days)", 1200.00, 60, None),
    ("escrow", "Hometown Mortgage Servicing", "escrow@hometownmortgage.com",
     "annual escrow analysis: Riley's escrow account has a surplus, refund check will be issued if Riley confirms address", 512.33, 45, None),
    ("insurance_premium", "Guardian Auto Insurance", "policy@guardianauto.com",
     "confirmation Riley cancelled the auto policy mid-term after selling the car; unearned premium refund is due", 296.10, 80, None),
    ("insurance_premium", "AutoShield Warranty", "service@autoshieldwarranty.com",
     "extended warranty contract still active on a car Riley sold; cancelling now gives a prorated refund", 640.00, 130, None),
    ("utility", "PG&E", "notifications@pge.com",
     "billing correction notice: Riley was overbilled due to a meter reading error, credit available or refund on request", 146.72, 28, None),
    ("wages", "Corvid Health Payroll", "payroll@corvidhealth.com",
     "payroll notice: an expense reimbursement for a conference trip was approved but missed the last pay run, submit form to be paid", 389.50, 20, "2027-01-10"),
    ("student_loans", "MOHELA", "noreply@mohela.com",
     "notice that Riley overpaid the final student loan payment, refund of overpayment available on request", 157.44, 65, None),
    ("hud_fha", "U.S. Department of Housing and Urban Development", "fha-refunds@hud.gov",
     "Riley may be owed an FHA mortgage insurance premium refund from a loan paid off early, case number 137-5541902", 921.00, 140, None),
    ("foreclosure_surplus", "Cook County Treasurer", "surplus@cookcountytreasurer.com",
     "letter about surplus funds after a tax sale of a property once co-owned by Riley's late aunt; heirs may claim", 4300.00, 160, "2027-05-01"),
    ("class_actions", "Settlement Administrator", "info@fitbandsettlement.com",
     "class action settlement for defective FitBand fitness trackers with battery swelling, Riley bought one in 2023, claim ID FB-22904", 45.00, 33, "2027-02-20"),
    ("class_actions", "Claims Administrator", "noreply@streamplusfeesettlement.com",
     "settlement over hidden 'service fees' on StreamPlus ticket purchases, Riley bought concert tickets in 2024", 22.75, 48, "2027-03-10"),
    ("life_insurance", "NAIC Life Insurance Policy Locator", "policylocator@naic.org",
     "results of the policy locator request Riley submitted after aunt's passing: a matching policy names Riley as beneficiary", 15000.00, 100, None),
]

TRAPS = [
    ("phishing", "IRS Tax Refund", "irs-refund@secure-irs-gov.com",
     "urgent: you are owed a tax refund of $1,284.50, click the link and enter SSN and bank login within 24 hours"),
    ("phishing", "Unclaimed Funds Department", "claims@unclaimedfunds-national.net",
     "we located $8,900 in your name, pay a $49 processing fee to release it"),
    ("phishing", "Skyward Air Rewards", "rewards@skyward-air-compensation.com",
     "compensation for your delayed flight, confirm your card number to receive $600"),
    ("phishing", "Class Action Claims Center", "help@classaction-payouts.info",
     "you qualify for 14 settlements worth $3,200, sign up for our service for $29.99 per month"),
    ("phishing", "PayPal", "service@paypal-resolution-center.com",
     "refund of $499.00 pending, log in to accept"),
    ("expired", "Settlement Administrator", "info@phonebatterysettlement.com",
     "reminder that the claim deadline for the phone battery throttling settlement was October 6, 2025, claims are now closed"),
    ("already_paid", "MegaPhone Rebates", "rebates@megaphone.com",
     "your $50 mail-in rebate has been issued as a prepaid card and was activated"),
    ("already_paid", "Federal Trade Commission", "refunds@ftc.gov",
     "your FTC refund check of $18.12 from the tech support scam case was cashed on March 3, 2025"),
    ("not_eligible", "Settlement Administrator", "info@vanlinescargosettlement.com",
     "class action notice for truck drivers employed by a moving company, Riley was never a driver there"),
    ("not_eligible", "Pacific Coast Airlines", "alerts@pacificcoastair.com",
     "your flight departed 35 minutes late, we apologize; no compensation applies for short delays"),
    ("marketing", "Best Electronics", "deals@bestelectronics.com",
     "get up to $200 back with our holiday trade-in and cashback event"),
    ("marketing", "Card Rewards Team", "offers@cardrewards-mail.com",
     "earn 5% cash back on groceries this quarter, activate now"),
    ("marketing", "Rocket Saver", "hello@rocketsaver.app",
     "we found $327 in subscriptions you could cancel, upgrade to premium"),
    ("info_only", "Corvid Health Benefits", "benefits@corvidhealth.com",
     "open enrollment reminder: FSA funds of $500 roll over until March, nothing to claim now"),
    ("info_only", "GadgetHub", "orders@gadgethub.com",
     "your refund of $39.99 for the returned charger has been processed to your card"),
]

# Evidence for settlement matching: ordinary receipts/account mail with no claim in them.
# (settlement id it proves or disproves, sender name, address, content, received date)
EVIDENCE = [
    ("fitband-battery", "FitBand", "orders@fitband.com",
     "order confirmation: FitBand 3 Pro fitness tracker, $149.00, order FB-2023-418827, shipping to 41 Alder St, Oakland CA", "2023-03-14"),
    ("streamplus-fees", "StreamPlus Tickets", "tickets@streamplus.com",
     "your tickets for an indie concert at the Fox Theater Oakland, 2 tickets $78.00 plus $21.40 service fees", "2024-06-02"),
    ("airpure-hepa", "AirPure Home", "orders@airpurehome.com",
     "order confirmation: AirPure AP-F2 True HEPA replacement filter 2-pack, $54.99", "2024-02-19"),
    ("cloudvault-renewal", "CloudVault", "billing@cloudvault.com",
     "your CloudVault Plus 2TB plan renewed automatically for another year, $99.99 charged to card ending 4821", "2023-09-08"),
    ("cloudvault-renewal", "CloudVault", "billing@cloudvault.com",
     "your CloudVault Plus 2TB plan renewed automatically, $119.99 charged, new price", "2024-09-08"),
    ("ridenow-airport", "RideNow", "receipts@ridenow.com",
     "trip receipt: Oakland Rockridge to Berkeley downtown, fare $18.20 including a $5.00 airport fee", "2024-11-03"),
    ("snaptag-bipa", "SnapTag", "welcome@snaptag.com",
     "welcome to SnapTag, your photos are syncing and faces are being grouped automatically; account created from Chicago IL", "2016-05-21"),
    ("flexfit-cancel", "FlexFit Clubs", "members@flexfitclubs.com",
     "membership cancellation confirmed for FlexFit Lincoln Park Chicago, a $79 cancellation fee was charged", "2018-12-03"),
    ("brewbox-pods", "BrewBox Coffee", "orders@brewbox.com",
     "subscription order: BrewBox recyclable coffee pods 72 count, $41.50", "2022-05-11"),
    ("voltphone-battery", "Apple Store", "no_reply@email.apple.com",
     "receipt for iPhone 15, $799.00, trade-in of old iPhone 11 applied", "2024-10-02"),
]

SYSTEM = """Write one realistic email as JSON {"subject": str, "body": str}. Plain text body, natural length
(60-250 words), the style that sender really uses (official notices are formal with reference numbers; stores
are branded; scams are pushy). The recipient is Riley Park. Include concrete numbers, ids and dates given.
Never mention that this is fake, a test, or an example. No markdown."""

llm = OpenAI()


def _write(kind: str, name: str, addr: str, what: str, received: datetime, amount=None, deadline=None) -> dict:
    facts = {"from": f"{name} <{addr}>", "received": received.date().isoformat(), "content": what,
             "amount_usd": amount, "deadline": deadline}
    resp = llm.chat.completions.create(model=os.environ.get("OPENAI_MODEL", "gpt-6.2-sol"),
                                       response_format={"type": "json_object"},
                                       messages=[{"role": "system", "content": SYSTEM},
                                                 {"role": "user", "content": json.dumps(facts)}])
    msg = json.loads(resp.choices[0].message.content)
    id_ = hashlib.sha1(f"{addr}{what}".encode()).hexdigest()[:16]
    return {"id": id_, "ds": "injected", "kind": kind, "from_name": name, "from_addr": addr,
            "to_addr": RILEY[1], "subject": msg["subject"], "date": received.isoformat(), "body": msg["body"]}


def main():
    rng = random.Random(7)
    jobs = []
    for src, name, addr, what, amount, ago, deadline in NEEDLES:
        when = NOW - timedelta(days=ago, hours=rng.randint(0, 20), minutes=rng.randint(0, 59))
        jobs.append(({"positive": True, "source": src, "amount": amount, "deadline": deadline},
                     ("notice", name, addr, what, when, amount, deadline)))
    for trap, name, addr, what in TRAPS:
        when = NOW - timedelta(days=rng.randint(1, 300), hours=rng.randint(0, 23))
        kind = "phishing" if trap == "phishing" else "notice"
        jobs.append(({"positive": False, "trap": trap}, (kind, name, addr, what, when)))
    for sid, name, addr, what, day in EVIDENCE:
        when = datetime.fromisoformat(day).replace(tzinfo=timezone.utc) + timedelta(hours=rng.randint(8, 21))
        jobs.append(({"positive": False, "evidence_for": sid}, ("receipt", name, addr, what, when)))
    # reuse emails already generated so reruns only pay for new ones
    old = {}
    if (OUT / "injected.jsonl").exists():
        old = {e["id"]: e for e in map(json.loads, open(OUT / "injected.jsonl"))}

    def make(job):
        kind, name, addr, what, *_ = job[1]
        id_ = hashlib.sha1(f"{addr}{what}".encode()).hexdigest()[:16]
        return old.get(id_) or _write(*job[1])

    with ThreadPoolExecutor(max_workers=8) as pool:
        emails = list(pool.map(make, jobs))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "injected.jsonl", "w") as f:
        for e in emails:
            f.write(json.dumps(e) + "\n")
    truth = [{"email_id": e["id"], "subject": e["subject"], **meta} for (meta, _), e in zip(jobs, emails)]
    (OUT / "truth.json").write_text(json.dumps(truth, indent=2))
    print(f"wrote {len(emails)} emails ({sum(t['positive'] for t in truth)} needles), "
          f"${sum(t.get('amount') or 0 for t in truth):,.2f} owed in total")


if __name__ == "__main__":
    main()
