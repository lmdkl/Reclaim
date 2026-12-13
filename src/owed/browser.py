"""Fill and submit a claim form.

BROWSER=notte: real Notte cloud browser over CDP (costs Notte credit; use for the demo).
BROWSER=local: local Playwright Chromium (needs system X libs this machine lacks).
BROWSER=http (default): no browser, posts the form directly. Free, for development and tests.
"""
import os
import re
import urllib.parse
import urllib.request
from contextlib import contextmanager

from playwright.sync_api import sync_playwright


@contextmanager
def _page():
    with sync_playwright() as pw:
        if os.environ.get("BROWSER", "notte") == "local":
            browser = pw.chromium.launch()
            try:
                yield browser.new_page(), None
            finally:
                browser.close()
            return
        from notte_sdk import NotteClient
        client = NotteClient(api_key=os.environ["NOTTE_API_KEY"])
        with client.Session(timeout_minutes=3) as session:  # closes the paid session on exit
            browser = pw.chromium.connect_over_cdp(session.cdp_url())
            ctx = browser.contexts[0] if browser.contexts else browser.new_context()
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            yield page, session.session_id


def _submit_http(url: str, values: dict[str, str]) -> dict:
    hdr = {"User-Agent": "Mozilla/5.0 (kaching agent)"}
    page = urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=30).read().decode()
    missing = [f for f in values if f'id="{f}"' not in page]
    if missing:
        raise RuntimeError(f"form fields not found: {missing}")
    data = urllib.parse.urlencode(values).encode()
    out = urllib.request.urlopen(urllib.request.Request(url, data=data, headers=hdr), timeout=30).read().decode()
    conf = re.search(r'id="confirmation">([^<]+)<', out)
    if not conf:
        raise RuntimeError("no confirmation on result page")
    return {"confirmation": conf.group(1), "browser_session": "http-no-browser"}


def submit_form(url: str, values: dict[str, str]) -> dict:
    """Open url, fill inputs by id, submit, return confirmation number and browser session id."""
    if os.environ.get("BROWSER", "http") == "http":
        return _submit_http(url, values)
    with _page() as (page, session_id):
        page.goto(url, wait_until="domcontentloaded")
        for field, value in values.items():
            page.fill(f"#{field}", str(value))
        page.click("button[type=submit]")
        page.wait_for_selector("#confirmation", timeout=20000)
        return {"confirmation": page.inner_text("#confirmation"), "browser_session": session_id}
