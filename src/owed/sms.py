"""Texting channel. The agent talks to the user over iMessage via Photon Spectrum (bridge/bridge.mjs).

Outbound: notify_live / notify_sweep / notify_filed. Inbound: handle_reply turns free text into actions.
USER_PHONE in .env is the only number the agent will text or accept replies from.
"""
import json
import os
import urllib.request

import traceroot

from owed import agent

BRIDGE = os.environ.get("BRIDGE_URL", "http://127.0.0.1:8790")
THREAD: list[dict] = []  # {"dir": "out"|"in", "text": str}, mirrored in the UI


def send(text: str) -> None:
    THREAD.append({"dir": "out", "text": text})
    phone = os.environ.get("USER_PHONE")
    if not phone:
        return  # dry run: thread still shows in the UI
    req = urllib.request.Request(f"{BRIDGE}/send", data=json.dumps({"to": phone, "text": text}).encode(),
                                 headers={"content-type": "application/json"})
    urllib.request.urlopen(req, timeout=30)


def _money(x: float) -> str:
    return f"${x:,.2f}"


def notify_live(items: list[tuple[str, dict]]) -> None:
    lines = [f"- {_money(i['finding'].amount_est)}: {i['finding'].title}" for _, i in items]
    total = sum(i["finding"].amount_est for _, i in items)
    send("Heads up, your flight got cancelled. I already checked what you're owed:\n" + "\n".join(lines) +
         f"\n\nThat's up to {_money(total)}. Reply YES and I'll file all of it now, or tell me what to skip.")


def notify_sweep(items: list[tuple[str, dict]]) -> None:
    ready = [i for _, i in items if not i["finding"].user_step]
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
    msg = "Done. Filed:\n" + "\n".join(f"- {i['finding'].title} (conf {i['confirmation']})" for i in ok)
    if bad:
        msg += "\n\nCouldn't file " + ", ".join(i["finding"].title for i in bad) + ". I'll retry."
    send(msg + "\n\nI'll text you when the money lands.")


REPLY_PROMPT = """You are Kaching, a confident, slightly cocky money-recovery agent texting your user. Pending items are below.
Interpret the user's text. Return JSON {"approve": [ids to file now], "reply": "short text back"}.
Only approve ids the user clearly agreed to (YES/ok/do it = all pending). If they ask a question,
answer briefly and approve nothing. Keep replies under 300 chars, casual, no emojis overload."""


@traceroot.observe(name="sms_reply", type="agent")
def handle_reply(text: str, pending: dict[str, dict]) -> tuple[list[str], str]:
    THREAD.append({"dir": "in", "text": text})
    items = {id_: {"title": i["finding"].title, "amount": i["finding"].amount_est,
                   "user_step": i["finding"].user_step} for id_, i in pending.items()}
    resp = agent.llm.chat.completions.create(
        model=agent.MODEL, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": REPLY_PROMPT},
                  {"role": "user", "content": json.dumps({"pending": items, "text": text})}])
    out = json.loads(resp.choices[0].message.content)
    return [i for i in out.get("approve", []) if i in pending], out.get("reply", "")
