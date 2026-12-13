"""Fake claim websites for the demo. Deployed to a smol cloud machine so Notte can reach them.

Routes per site: GET form page, POST submit -> confirmation page. /api/submissions lists everything
received, so the agent and the benchmark can verify a claim actually landed.
"""
import uuid
from datetime import datetime

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse

app = FastAPI()
SUBMISSIONS: list[dict] = []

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


@app.get("/", response_class=HTMLResponse)
def index():
    links = "".join(f'<li><a href="/{k}">{t}</a></li>' for k, (t, _) in SITES.items())
    return PAGE.format(title="Demo portals", body=f"<ul>{links}</ul>")


@app.get("/{site}", response_class=HTMLResponse)
def form(site: str):
    title, fields = SITES[site]
    inputs = "".join(f'<label>{lbl}<input name="{n}" id="{n}"></label>' for n, lbl in fields)
    return PAGE.format(title=title, body=f'<form method="post">{inputs}<button type="submit">Submit claim</button></form>')


@app.post("/{site}", response_class=HTMLResponse)
async def submit(site: str, request: Request):
    data = dict(await request.form())
    conf = f"{site[:3].upper()}-{uuid.uuid4().hex[:8].upper()}"
    SUBMISSIONS.append({"site": site, "confirmation": conf, "data": data, "at": datetime.now().isoformat()})
    return PAGE.format(title=SITES[site][0],
                       body=f'<p id="result">Claim received. Confirmation number: <b id="confirmation">{conf}</b></p>')


@app.get("/api/submissions")
def submissions():
    return SUBMISSIONS
