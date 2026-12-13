"""Tools the agents can use on the user's behalf: email, personal documents, and the web (claim/settlement sites).

Each tool is an OpenAI function spec plus an implementation. Agents never see dataset labels or ground truth.
"""
import html
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

from owed.corpus import search as mailbox

DOCS = Path(__file__).resolve().parents[2] / "data" / "documents"


def _fn(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": required}}}


SPECS = {
    "search_email": _fn("search_email", "Full-text search over the user's mailbox. Returns id, sender, subject, date, snippet.",
                        {"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"]),
    "read_email": _fn("read_email", "Read one full email by id.", {"id": {"type": "string"}}, ["id"]),
    "list_documents": _fn("list_documents", "List the user's saved documents (bills, tax returns, leases, policies).", {}, []),
    "read_document": _fn("read_document", "Read one document by file name.", {"name": {"type": "string"}}, ["name"]),
    "user_profile": _fn("user_profile", "What the user entered at sign-up: legal name, date of birth, SSN last 4, "
                        "current address, email. Past addresses and employers are NOT included.", {}, []),
    "browse": _fn("browse", "Open a web page and get its text and links. Use for settlement and claim websites.",
                  {"url": {"type": "string"}}, ["url"]),
}


def _browse(url: str) -> dict:
    base = os.environ["PORTALS_URL"].rstrip("/")
    if url.startswith("/"):
        url = base + url
    if urllib.parse.urlparse(url).netloc != urllib.parse.urlparse(base).netloc:
        return {"error": "This demo browser can only open the claim and settlement sites under " + base}
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (owed agent)"})
    page = urllib.request.urlopen(req, timeout=30).read().decode()
    links = [{"text": html.unescape(re.sub("<[^>]+>", "", t)).strip(), "href": urllib.parse.urljoin(url, h)}
             for h, t in re.findall(r'<a href="([^"]+)">(.*?)</a>', page)]
    text = html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", page))).strip()
    forms = re.findall(r'<input name="([^"]+)"', page)
    return {"url": url, "text": text[:6000], "links": links[:80], "form_fields": forms}


def call(name: str, args: dict):
    if name == "search_email":
        return mailbox.search(args["query"], limit=min(int(args.get("limit") or 20), 50))
    if name == "read_email":
        return mailbox.get(args["id"])
    if name == "list_documents":
        return sorted(p.name for p in DOCS.glob("*.txt"))
    if name == "read_document":
        p = DOCS / Path(args["name"]).name
        return p.read_text() if p.exists() else {"error": "no such document"}
    if name == "browse":
        return _browse(args["url"])
    if name == "user_profile":
        from owed.persona import load
        p = load().raw
        return {"name": p["name"], "dob": p["dob"], "ssn_last4": p["ssn_fake"][-4:],
                "current_address": p["addresses"][0], "email": p["email"]}
    raise ValueError(name)


def _responses_tool(spec: dict) -> dict:
    f = spec["function"]
    return {"type": "function", "name": f["name"], "description": f["description"], "parameters": f["parameters"]}


def run_loop(llm, model: str, system: str, user: str, tools: list[str], final: dict, max_turns: int = 60) -> dict:
    """Generic tool loop on the Responses API (gpt-6.x refuses function tools on chat completions).
    `final` is the spec of the reporting function; returns its arguments."""
    specs = [_responses_tool(SPECS[t]) for t in tools] + [_responses_tool(final)]
    final_name = final["function"]["name"]
    resp = llm.responses.create(model=model, instructions=system, input=user, tools=specs)
    for _ in range(max_turns):
        calls = [o for o in resp.output if o.type == "function_call"]
        if not calls:
            nxt = f"Continue, and call {final_name} when done."
        else:
            nxt = []
            for c in calls:
                args = json.loads(c.arguments or "{}")
                if c.name == final_name:
                    return args
                try:
                    result = call(c.name, args)
                except Exception as e:
                    result = {"error": str(e)[:300]}
                nxt.append({"type": "function_call_output", "call_id": c.call_id,
                            "output": json.dumps(result, default=str)[:12000]})
        resp = llm.responses.create(model=model, instructions=system, previous_response_id=resp.id,
                                    input=nxt, tools=specs)
    return {}
