"""Fill and submit a claim form, signing in first when the site needs an account.

BROWSER=notte: real Notte cloud browser over CDP (costs Notte credit; use for the demo). The user's portal
  login lives in a Notte vault. At sign-in we read it from the vault and drive Notte's AI `act()` steps
  with {{email}}/{{password}} variables, which Notte substitutes after the model call, so the password
  never reaches a model. (act() is not available on sessions started with vault_id, hence the read.)
BROWSER=local: local Playwright Chromium (needs system X libs this machine lacks).
BROWSER=http (default): no browser, posts the forms directly. Free, for development and tests.
"""
import http.cookiejar
import os
import re
import urllib.parse
import urllib.request
from contextlib import contextmanager

from playwright.sync_api import sync_playwright

VAULT_NAME = "kaching-riley"
ACCOUNT_EMAIL = "riley.park@gmail.com"


def _notte():
    from notte_sdk import NotteClient
    return NotteClient(api_key=os.environ["NOTTE_API_KEY"])


def ensure_vault(client, site_url: str) -> str:
    """Create (once) the user's Notte vault and store the claims-portal login in it. Returns the vault id."""
    vault = next((v for v in client.vaults.list() if getattr(v, "name", "") == VAULT_NAME), None)
    if vault is None:
        vault = client.vaults.create(name=VAULT_NAME)
    vid = getattr(vault, "vault_id", None) or vault.id
    client.vaults.add_or_update_credentials(vid, url=site_url, email=ACCOUNT_EMAIL,
                                            password=os.environ["PORTAL_PASSWORD"])
    return vid


@contextmanager
def _page(login_url: str | None = None):
    with sync_playwright() as pw:
        if os.environ.get("BROWSER", "notte") == "local":
            browser = pw.chromium.launch()
            try:
                yield browser.new_page(), None
            finally:
                browser.close()
            return
        client = _notte()
        with client.Session(timeout_minutes=3) as session:  # closes the paid session on exit
            if login_url:
                _notte_login(client, session, login_url)
            browser = pw.chromium.connect_over_cdp(session.cdp_url())
            ctx = browser.contexts[0] if browser.contexts else browser.new_context()
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            yield page, session.session_id


def _notte_login(client, session, login_url: str) -> None:
    """Sign in with Notte's AI actions using the credentials stored in the user's Notte vault."""
    creds = client.vaults.get_credentials(ensure_vault(client, login_url), url=login_url).credentials
    session.execute(type="goto", url=login_url)
    get = creds.get if isinstance(creds, dict) else (lambda k: getattr(creds, k, None))
    variables = {"email": get("email") or get("username"), "password": get("password")}
    session.act("type {{email}} in the email field", variables=variables)
    session.act("type {{password}} in the password field", variables=variables)
    session.act("click the sign in button")


def _submit_http(url: str, values: dict[str, str], login_url: str | None = None) -> dict:
    hdr = {"User-Agent": "Mozilla/5.0 (kaching agent)"}
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    if login_url:
        creds = urllib.parse.urlencode({"email": ACCOUNT_EMAIL, "password": os.environ["PORTAL_PASSWORD"]}).encode()
        opener.open(urllib.request.Request(login_url, data=creds, headers=hdr), timeout=30)
    page = opener.open(urllib.request.Request(url, headers=hdr), timeout=30).read().decode()
    missing = [f for f in values if f'id="{f}"' not in page]
    if missing:
        raise RuntimeError(f"form fields not found: {missing}")
    data = urllib.parse.urlencode(values).encode()
    out = opener.open(urllib.request.Request(url, data=data, headers=hdr), timeout=30).read().decode()
    conf = re.search(r'id="confirmation">([^<]+)<', out)
    if not conf:
        raise RuntimeError("no confirmation on result page")
    return {"confirmation": conf.group(1), "browser_session": "http-no-browser"}


def submit_form(url: str, values: dict[str, str], login_url: str | None = None) -> dict:
    """Sign in at login_url if given, open url, fill inputs by id, submit.
    Returns confirmation number and browser session id."""
    if os.environ.get("BROWSER", "http") == "http":
        return _submit_http(url, values, login_url)
    with _page(login_url) as (page, session_id):
        page.goto(url, wait_until="domcontentloaded")
        if "/account/login" in page.url:
            raise RuntimeError("still signed out after login")
        for field, value in values.items():
            page.fill(f"#{field}", str(value))
        page.click("button[type=submit]")
        page.wait_for_selector("#confirmation", timeout=20000)
        return {"confirmation": page.inner_text("#confirmation"), "browser_session": session_id}
