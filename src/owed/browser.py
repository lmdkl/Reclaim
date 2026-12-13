"""Fill and submit a claim form in a real browser.

BROWSER=notte (default) uses a Notte cloud browser over CDP; BROWSER=local uses local Playwright
Chromium to save Notte credits while developing. Same code path for both.
"""
import os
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


def submit_form(url: str, values: dict[str, str]) -> dict:
    """Open url, fill inputs by id, submit, return confirmation number and browser session id."""
    with _page() as (page, session_id):
        page.goto(url, wait_until="domcontentloaded")
        for field, value in values.items():
            page.fill(f"#{field}", str(value))
        page.click("button[type=submit]")
        page.wait_for_selector("#confirmation", timeout=20000)
        return {"confirmation": page.inner_text("#confirmation"), "browser_session": session_id}
