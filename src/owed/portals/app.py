"""Fake claim websites for the demo. Deployed to a smol cloud machine so Notte can reach them.

Routes per site: GET form page, POST submit -> confirmation page. /api/submissions lists everything
received, so the agent and the benchmark can verify a claim actually landed.
"""
import json
import os
import secrets
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

app = FastAPI()
SUBMISSIONS: list[dict] = []

# State treasurer claim portal requires an account login, like the real ones.
ACCOUNT_EMAIL = "riley.park@gmail.com"
ACCOUNT_PASSWORD = os.environ.get("PORTAL_PASSWORD", "")
SESSIONS: set[str] = set()
LOGIN_REQUIRED = {"unclaimed"}


def _logged_in(request: Request) -> bool:
    return request.cookies.get("sid") in SESSIONS

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>{title}</title>
<style>body{{font-family:sans-serif;max-width:560px;margin:40px auto;padding:0 16px}}
label{{display:block;margin-top:12px}}input,select{{width:100%;padding:6px}}button{{margin-top:16px;padding:8px 16px}}</style>
</head><body><h1>{title}</h1>{body}</body></html>"""

SITES = {
    "skyward": ("Skyward Air: Refund request", [
        ("confirmation", "Confirmation code"), ("last_name", "Last name"), ("flight", "Flight number"),
        ("reason", "Reason"), ("refund_method", "Refund to original form of payment (yes/no)")]),
    "cardbenefits": ("Sapphire Card Benefits: Trip delay claim", [
        ("card_last4", "Card last 4"), ("name", "Cardholder name"), ("flight", "Flight number"),
        ("delay_hours", "Delay in hours"), ("expenses", "Expenses claimed (USD)")]),
    "unclaimed": ("State Treasurer: Unclaimed property claim", [
        ("property_id", "Property ID"), ("name", "Owner name"), ("ssn_last4", "SSN last 4"),
        ("address", "Current address"), ("attest", "I attest this property is mine (type YES)")]),
    "settlement": ("Settlement Administrator: Submit a claim", [
        ("claim_id", "Claim ID from notice"), ("name", "Full name"), ("email", "Email"),
        ("attest", "I declare under penalty of perjury this is true (type YES)")]),
}


# Settlement catalog site (like the public "open class action settlements" listing sites)
_here = Path(__file__).parent
_sfile = _here / "settlements.json"  # deployed copy sits next to app.py
if not _sfile.exists():
    _sfile = _here.parents[2] / "data" / "settlements.json"  # running from the repo
SETTLEMENTS = {s["id"]: s for s in json.loads(_sfile.read_text())}


@app.get("/settlements", response_class=HTMLResponse)
def settlements(q: str = "", status: str = "open"):
    words = q.lower().split()
    rows = [s for s in SETTLEMENTS.values()
            if (status == "all" or s["status"] == status)
            and all(w in json.dumps(s).lower() for w in words)]
    items = "".join(
        f'<li><a href="/settlements/{s["id"]}">{s["name"]}</a> (deadline {s["claim_deadline"]}, '
        f'est. ${s["est_payment"]:.2f})</li>' for s in rows)
    form = (f'<form><input name="q" value="{q}" placeholder="Search settlements">'
            '<select name="status"><option>open</option><option>all</option><option>closed</option></select>'
            '<button>Search</button></form>')
    return PAGE.format(title="Open Class Action Settlements", body=f"{form}<p>{len(rows)} results</p><ul>{items}</ul>")


@app.get("/settlements/{sid}", response_class=HTMLResponse)
def settlement(sid: str):
    s = SETTLEMENTS[sid]
    states = ", ".join(s["states"]) if s["states"] else "All US"
    body = (f"<p><b>Defendant:</b> {s['defendant']}</p><p>{s['summary']}</p>"
            f"<p><b>Who is eligible:</b> {s['eligibility']}</p><p><b>Class period:</b> {s['class_period']}</p>"
            f"<p><b>States:</b> {states}</p><p><b>Proof required:</b> {s['proof_required']}</p>"
            f"<p><b>Estimated payment:</b> ${s['est_payment']:.2f}</p>"
            f"<p><b>Claim deadline:</b> {s['claim_deadline']} ({s['status']})</p>")
    if s["status"] == "open":
        body += f'<p><a href="/settlements/{sid}/claim">File a claim</a></p>'
    return PAGE.format(title=s["name"], body=body)


CLAIM_FIELDS = [("name", "Full name"), ("email", "Email"), ("address", "Mailing address"),
                ("proof", "Proof (order number, account, or description)"),
                ("attest", "I declare under penalty of perjury this is true (type YES)")]


@app.get("/settlements/{sid}/claim", response_class=HTMLResponse)
def settlement_claim_form(sid: str):
    inputs = "".join(f'<label>{lbl}<input name="{n}" id="{n}"></label>' for n, lbl in CLAIM_FIELDS)
    return PAGE.format(title=f"Claim: {SETTLEMENTS[sid]['name']}",
                       body=f'<form method="post">{inputs}<button type="submit">Submit claim</button></form>')


@app.post("/settlements/{sid}/claim", response_class=HTMLResponse)
async def settlement_claim(sid: str, request: Request):
    data = dict(await request.form())
    conf = f"CLM-{uuid.uuid4().hex[:8].upper()}"
    SUBMISSIONS.append({"site": f"settlement:{sid}", "confirmation": conf, "data": data, "at": datetime.now().isoformat()})
    return PAGE.format(title=SETTLEMENTS[sid]["name"],
                       body=f'<p id="result">Claim received. Confirmation number: <b id="confirmation">{conf}</b></p>')


# Government lookup databases (state unclaimed property, Treasury Hunt, PBGC, DOL Lost and Found)
_lfile = _here / "lookups.json"
if not _lfile.exists():
    _lfile = _here.parents[2] / "data" / "lookups.json"
LOOKUPS = json.loads(_lfile.read_text())
DBS = {
    "unclaimed": ("Unclaimed Property Search (all participating states)", ["name", "state"]),
    "treasury": ("Treasury Hunt: Matured Savings Bonds", ["name", "ssn_last4"]),
    "pbgc": ("PBGC Unclaimed Pension Search", ["name"]),
    "lostfound": ("Retirement Savings Lost and Found", ["name", "ssn_last4"]),
}


def _match(rec: dict, field: str, value: str) -> bool:
    if not value:
        return True
    if field == "name":  # last name must match as a whole word, like the real search tools
        last = value.strip().split()[-1].upper()
        return last in (rec.get("owner") or rec.get("name", "")).replace(",", " ").split()
    return str(rec.get(field, "")).upper() == value.strip().upper()


@app.get("/lookup/{db}", response_class=HTMLResponse)
def lookup(db: str, request: Request):
    title, fields = DBS[db]
    q = dict(request.query_params)
    inputs = "".join(f'<label>{f}<input name="{f}" value="{q.get(f, "")}"></label>' for f in fields)
    body = f"<form>{inputs}<button>Search</button></form>"
    if any(q.get(f) for f in fields):
        if db in ("treasury", "lostfound") and not q.get("ssn_last4"):
            body += "<p>SSN last 4 is required.</p>"
        else:
            rows = [r for r in LOOKUPS[db] if all(_match(r, f, q.get(f, "")) for f in fields)]
            body += f"<p>{len(rows)} records found</p><ul>" + "".join(
                "<li>" + "; ".join(f"{k}: {v}" for k, v in r.items() if k != "ssn_last4") + "</li>" for r in rows) + "</ul>"
    return PAGE.format(title=title, body=body)


@app.get("/account/login", response_class=HTMLResponse)
def login_form(next: str = "/account"):
    body = (f'<form method="post" action="/account/login?next={next}">'
            '<label>Email<input name="email" id="email" type="email"></label>'
            '<label>Password<input name="password" id="password" type="password"></label>'
            '<button type="submit">Sign in</button></form>')
    return PAGE.format(title="State Treasurer: Sign in to your claims account", body=body)


@app.post("/account/login")
async def login(request: Request, next: str = "/account"):
    form = dict(await request.form())
    if not ACCOUNT_PASSWORD or form.get("email", "").lower() != ACCOUNT_EMAIL or form.get("password") != ACCOUNT_PASSWORD:
        return HTMLResponse(PAGE.format(title="Sign in failed", body='<p id="error">Wrong email or password.</p>'
                                        f'<p><a href="/account/login?next={next}">Try again</a></p>'), status_code=401)
    sid = secrets.token_hex(16)
    SESSIONS.add(sid)
    resp = RedirectResponse(next if next.startswith("/") else "/account", status_code=303)
    resp.set_cookie("sid", sid, httponly=True, samesite="lax")
    return resp


@app.get("/account", response_class=HTMLResponse)
def account(request: Request):
    if not _logged_in(request):
        return RedirectResponse("/account/login?next=/account", status_code=303)
    mine = [x for x in SUBMISSIONS if x["site"] in LOGIN_REQUIRED]
    rows = "".join(f'<li>{x["data"].get("property_id", "")}: confirmation <b class="conf">{x["confirmation"]}</b> '
                   f'(received {x["at"][:16]})</li>' for x in mine)
    body = (f"<p>Signed in as {ACCOUNT_EMAIL}</p><p><a href=\"/unclaimed\">File a new claim</a></p>"
            f"<h2>Your claims</h2><ul id=\"claims\">{rows or '<li>No claims yet</li>'}</ul>")
    return PAGE.format(title="Your claims account", body=body)


@app.get("/", response_class=HTMLResponse)
def index():
    links = "".join(f'<li><a href="/{k}">{t}</a></li>' for k, (t, _) in SITES.items())
    links += '<li><a href="/settlements">Open Class Action Settlements</a></li>'
    links += "".join(f'<li><a href="/lookup/{k}">{t}</a></li>' for k, (t, _) in DBS.items())
    return PAGE.format(title="Demo portals", body=f"<ul>{links}</ul>")


@app.get("/{site}", response_class=HTMLResponse)
def form(site: str, request: Request):
    if site in LOGIN_REQUIRED and not _logged_in(request):
        return RedirectResponse(f"/account/login?next=/{site}", status_code=303)
    title, fields = SITES[site]
    inputs = "".join(f'<label>{lbl}<input name="{n}" id="{n}"></label>' for n, lbl in fields)
    return PAGE.format(title=title, body=f'<form method="post">{inputs}<button type="submit">Submit claim</button></form>')


@app.post("/{site}", response_class=HTMLResponse)
async def submit(site: str, request: Request):
    if site in LOGIN_REQUIRED and not _logged_in(request):
        return HTMLResponse(PAGE.format(title="Not signed in", body="<p>Sign in first.</p>"), status_code=401)
    data = dict(await request.form())
    conf = f"{site[:3].upper()}-{uuid.uuid4().hex[:8].upper()}"
    SUBMISSIONS.append({"site": site, "confirmation": conf, "data": data, "at": datetime.now().isoformat()})
    return PAGE.format(title=SITES[site][0],
                       body=f'<p id="result">Claim received. Confirmation number: <b id="confirmation">{conf}</b></p>')


@app.get("/api/submissions")
def submissions():
    return SUBMISSIONS
