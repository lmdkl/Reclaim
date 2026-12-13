Kaching: an AI agent that finds money owed to you and claims it (hackathon demo, fake data only)
Slogan: "They automated taking your money. We automate getting it back."
Code package is still named `owed`.

Setup:   uv sync && cp your keys into .env (SMOL_CLOUD_TOKEN, OPENAI_API_KEY, NOTTE_API_KEY,
         TRACEROOT_API_KEY, PORTALS_URL, optional OPENAI_MODEL, BROWSER=local|notte)
Portals: uv run python scripts/deploy_portals.py   (prints PORTALS_URL; --down deletes)
Run:     uv run uvicorn owed.server:app --port 8080   then open http://127.0.0.1:8080
Dev:     BROWSER=local uses local Playwright (needs: uv run playwright install chromium) to save Notte credit.
Docs:    AGENTS.md, docs/build-plan.txt
