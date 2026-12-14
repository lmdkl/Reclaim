Kaching: an AI agent that finds money owed to you and claims it (hackathon demo, fake data only)
Slogan: "They automated taking your money. We automate getting it back."
Code package is still named `owed`.

Setup:   uv sync && cp your keys into .env (SMOL_CLOUD_TOKEN, OPENAI_API_KEY, NOTTE_API_KEY,
         TRACEROOT_API_KEY, PORTALS_URL, optional OPENAI_MODEL, BROWSER=local|notte)
Data:    uv run python scripts/load_corpus.py   (builds data/corpus/inbox.db from the committed inbox.jsonl.gz)
Portals: uv run python scripts/deploy_portals.py   (prints PORTALS_URL; --down deletes)
Run:     uv run uvicorn owed.server:app --app-dir src --port 8080   then open http://127.0.0.1:8080
Browser: BROWSER=http (default, free, no browser) for dev/tests; BROWSER=notte for the live demo (spends Notte credit).
Demo:    BROWSER=notte uv run uvicorn owed.server:app --app-dir src --port 8080
Agents:  uv run python -m owed.inbox_agent | owed.settlement_agent | owed.lookup_agent (then scripts/score_*.py)
Docs:    AGENTS.md, docs/build-plan.txt

[ReclaimBench notice tasks](benchmarks/harbor-notices/README.md) compares saved GPT-6.2 Sol replies on 20 synthetic conversations. Harbor pass rate rose from 5% to 100% after the agent received notice details. The benchmark includes the chart and both TraceRoot runs.
