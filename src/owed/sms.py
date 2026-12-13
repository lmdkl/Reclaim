"""Texting channel. The agent talks to the user over iMessage via Photon Spectrum (bridge/bridge.mjs).

Outbound: notify_live / notify_sweep / notify_filed. Inbound: handle_reply turns free text into actions.
USER_PHONE in .env is the only number the agent will text or accept replies from.
"""
import json
import os
import urllib.request
from datetime import datetime
from pathlib import Path

import traceroot

from owed import agent

BRIDGE = os.environ.get("BRIDGE_URL", "http://127.0.0.1:8790")
THREAD: list[dict] = []  # {"dir": "out"|"in", "text": str}, mirrored in the UI
LAST_OFFER: list[str] = []  # item ids offered in the most recent message; a bare "yes" approves only these
CHAT_LOG = Path(__file__).resolve().parents[2] / "data" / "runtime" / "chat.jsonl"  # every message, for review


def _log(direction: str, text: str) -> None:
    THREAD.append({"dir": direction, "text": text})
    CHAT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(CHAT_LOG, "a") as f:
        f.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "dir": direction, "text": text}) + "\n")


def send(text: str) -> None:
    text = text.replace(" \u2014 ", ", ").replace("\u2014", ", ")  # house style: no em dashes in texts
    _log("out", text)
    phone = os.environ.get("USER_PHONE")
    if not phone:
        return  # dry run: thread still shows in the UI
    req = urllib.request.Request(f"{BRIDGE}/send", data=json.dumps({"to": phone, "text": text}).encode(),
                                 headers={"content-type": "application/json"})
    urllib.request.urlopen(req, timeout=30)


def _money(x: float) -> str:
    return f"${x:,.2f}"


def notify_live(items: list[tuple[str, dict]]) -> None:
    LAST_OFFER[:] = [id_ for id_, _ in items]
    lines = [f"- {_money(i['finding'].amount_est)}: {i['finding'].title}" for _, i in items]
    total = sum(i["finding"].amount_est for _, i in items)
    send("Heads up, your flight got cancelled. I already checked what you're owed:\n" + "\n".join(lines) +
         f"\n\nThat's up to {_money(total)}. Reply YES and I'll file all of it now, or tell me what to skip.")


def notify_sweep(items: list[tuple[str, dict]]) -> None:
    ready = [i for _, i in items if not i["finding"].user_step]
    LAST_OFFER[:] = [id_ for id_, i in items if not i["finding"].user_step]
    needs = [i for _, i in items if i["finding"].user_step]
    total = sum(i["finding"].amount_est for _, i in items)
    top = sorted(ready, key=lambda i: -i["finding"].amount_est)[:5]
    msg = (f"I finished checking {len(agent.SOURCES)} places money hides. Found {len(items)} things worth "
           f"{_money(total)}.\n\nReady to file for you:\n" +
           "\n".join(f"- {_money(i['finding'].amount_est)}: {i['finding'].title}" for i in top))
    if len(ready) > len(top):
        msg += f"\n...and {len(ready) - len(top)} more"
    if needs:
        msg += f"\n\n{len(needs)} need a quick step from you (like an ID check). I'll walk you through those."
    send(msg + "\n\nReply YES to file everything that's ready.")


def notify_filed(results: list[tuple[str, dict]]) -> None:
    ok = [i for _, i in results if i["status"].value == "submitted"]
    bad = [i for _, i in results if i["status"].value == "failed"]
    total = sum(i["finding"].amount_est for i in ok)
    top = sorted(ok, key=lambda i: -i["finding"].amount_est)[:5]
    msg = (f"Done. Filed {len(ok)} claim{'s' if len(ok) != 1 else ''} worth {_money(total)}:\n" +
           "\n".join(f"- {i['finding'].title} (conf {i['confirmation']})" for i in top))
    if len(ok) > len(top):
        msg += f"\n...and {len(ok) - len(top)} more"
    if bad:
        msg += "\n\nCouldn't file " + ", ".join(i["finding"].title for i in bad) + ". I'll retry."
    send(msg + "\n\nI'll text you when the money lands.")


REPLY_PROMPT = """You are Kaching, a confident, slightly cocky money-recovery agent texting your user.
You get the recent conversation, and every item you know about with its status:
pending (waiting for the user's OK), filed (submitted, with confirmation number), needs_user_step
(something only the user can do, like an ID check or a notarized form), failed.
Interpret the user's latest text. Return JSON {"approve": [pending ids to file now], "reply": "text back"}.
- A bare yes/ok/do it approves ONLY pending items marked in_latest_message. Approve other pending items only
  if the user names them or says "everything"/"all of it".
- Questions: answer from the items and the conversation. "How much" means totals: filed so far, still
  pending, and waiting on the user. If they ask about steps, list each needs_user_step item and what to do.
- Never claim something doesn't exist if it is in the items or conversation.
- If you approve anything, say exactly how many items you are filing.
Keep replies under 400 chars, casual, plain text, at most one emoji."""

STATUS = {"needs_approval": "pending", "submitted": "filed", "paid": "paid", "needs_user_step": "needs_user_step",
          "failed": "failed", "found": "filing"}


@traceroot.observe(name="sms_reply", type="agent")
def handle_reply(text: str, items: dict[str, dict]) -> tuple[list[str], str]:
    """items: every known item (any status). Returns (pending ids to file, reply text)."""
    _log("in", text)
    view = {id_: {"title": i["finding"].title, "amount": i["finding"].amount_est,
                  "status": STATUS.get(i["status"].value, i["status"].value),
                  "user_step": i["finding"].user_step, "confirmation": i.get("confirmation"),
                  "in_latest_message": id_ in LAST_OFFER}
            for id_, i in items.items()}
    totals = {}
    for v in view.values():
        totals[v["status"]] = round(totals.get(v["status"], 0) + v["amount"], 2)
    resp = agent.llm.chat.completions.create(
        model=agent.MODEL, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": REPLY_PROMPT},
                  {"role": "user", "content": json.dumps({"conversation": THREAD[-12:-1], "items": view,
                                                          "totals_by_status": totals, "text": text})}])
    out = json.loads(resp.choices[0].message.content)
    pending = {id_ for id_, v in view.items() if v["status"] == "pending"}
    return [i for i in out.get("approve", []) if i in pending], out.get("reply", "")
