"""Demo backend + phone UI. Run: uv run uvicorn owed.server:app --port 8080

API (the phone UI and the benchmark use these):
  GET  /api/state                 {items:[{id,source,title,amount,urgency,deadline,user_step,status,
                                    confirmation,detail,trace_id,real}], busy:bool, log:[str]}
  POST /api/trigger/flight        simulate the cancellation email arriving -> Live triage
  POST /api/sweep                 scan every source
  POST /api/approve {ids:[...]}   one-tap approve -> claims filed
"""
import os
import threading
import uuid
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from owed import agent, sms
from owed.models import ClaimStatus, Finding
from owed.persona import load

app = FastAPI()
UI = Path(__file__).parent / "ui" / "index.html"
ITEMS: dict[str, dict] = {}
LOG: list[str] = []
BUSY = threading.Event()


def _add(findings: list[Finding], include_pending: bool = False) -> list[tuple[str, dict]]:
    """Add new findings. include_pending also returns already-known items still awaiting approval
    (e.g. the sweep found the flight refund before the live alert, which should still mention it)."""
    new = []
    for f in findings:
        same = [(id_, i) for id_, i in ITEMS.items() if i["finding"].source == f.source and (
            i["finding"].title == f.title or round(i["finding"].amount_est, 2) == round(f.amount_est, 2))]
        if same:
            if include_pending:
                new += [(id_, i) for id_, i in same if i["status"] == ClaimStatus.NEEDS_APPROVAL]
            continue
        status = ClaimStatus.NEEDS_USER_STEP if f.user_step else ClaimStatus.NEEDS_APPROVAL
        id_ = uuid.uuid4().hex[:8]
        ITEMS[id_] = {"finding": f, "status": status, "confirmation": None, "detail": "", "trace_id": None}
        new.append((id_, ITEMS[id_]))
    return new


def _bg(label, fn):
    def run():
        BUSY.set()
        LOG.append(f"{label}: started")
        try:
            fn()
            LOG.append(f"{label}: done")
        except Exception as e:
            LOG.append(f"{label}: error {e}")
        finally:
            BUSY.clear()
    threading.Thread(target=run, daemon=True).start()
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(UI)


@app.get("/api/state")
def state():
    items = []
    for id_, i in ITEMS.items():
        f = i["finding"]
        items.append({"id": id_, "source": f.source, "title": f.title, "amount": f.amount_est,
                      "urgency": f.urgency.value, "deadline": f.deadline.isoformat() if f.deadline else None,
                      "user_step": f.user_step, "status": i["status"].value, "confirmation": i["confirmation"],
                      "detail": i["detail"], "trace_id": i["trace_id"],
                      "real": not agent.SOURCES[f.source].simulated, "why": f.evidence.get("why", "")})
    return {"items": items, "busy": BUSY.is_set(), "log": LOG[-20:], "thread": sms.THREAD[-50:]}


@app.post("/api/trigger/flight")
def trigger_flight():
    email = next(e for e in load().inbox if "cancelled" in e["subject"].lower())
    return _bg("live: flight cancellation", lambda: sms.notify_live(_add(agent.live_triage(email), include_pending=True)))


@app.post("/api/sweep")
def sweep(live: bool = False):
    """live=true reruns the inbox + settlement agents (minutes, costs tokens); default replays the last run."""
    def run():
        new = _add(agent.sweep(live=live))
        if new:
            sms.notify_sweep(new)
    return _bg("sweep: all sources", run)


class Approve(BaseModel):
    ids: list[str]


def _file(ids: list[str]):
    picked = [(i, ITEMS[i]) for i in ids if i in ITEMS and ITEMS[i]["status"] == ClaimStatus.NEEDS_APPROVAL]
    if not picked:
        return
    for _, it in picked:
        it["status"] = ClaimStatus.FOUND  # in progress; stops a double approval filing twice
    results = agent.claim([it["finding"] for _, it in picked])
    for (id_, it), r in zip(picked, results):
        it.update(status=r.status, confirmation=r.confirmation_id, detail=r.detail, trace_id=r.trace_id)
    sms.notify_filed(picked)


@app.post("/api/approve")
def approve(body: Approve):
    return _bg(f"claim: {len(body.ids)} approved", lambda: _file(body.ids))


class Inbound(BaseModel):
    text: str
    sender: str = Field("", alias="from")


@app.post("/api/inbound")
def inbound(body: Inbound):
    """Reply texted by the user (from the Photon bridge, or the presenter panel)."""
    phone = os.environ.get("USER_PHONE", "")
    if phone and body.sender and body.sender.replace(" ", "") != phone:
        return {"ok": False, "error": "unknown sender"}  # only the account owner can approve claims

    def run():
        ids, reply = sms.handle_reply(body.text, dict(ITEMS))
        if reply:
            sms.send(reply)
        _file(ids)
    return _bg("text from user", run)


@app.post("/api/reset")
def reset():
    ITEMS.clear(); LOG.clear(); sms.THREAD.clear(); sms.LAST_OFFER.clear()
    return {"ok": True}
