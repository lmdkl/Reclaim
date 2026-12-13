# pahackathon: "Owed"

Vision: US personal agent that finds all money owed to a person (unclaimed property, gov refunds,
settlements, airline/card refunds) and claims it on their behalf, one-tap approve when legally needed.
Live mode (urgent, e.g. flight cancelled) + Sweep mode (every source). Detail: docs/build-plan.txt.
Hackathon hosts: Notte (browser), smolmachines (VMs), traceroot (traces). Photon (sponsor) for messaging: user wants the agent to talk over SMS/iMessage instead of an app. docs/sponsor-tools.txt.

Layout
- src/owed/models.py: Finding, ClaimResult, enums. Shared contract (benchmark uses it too).
- src/owed/sources/: catalog.py (all 42 sources, simulated from data/persona.json "seeded"),
  real.py (4 sources that file real browser claims on fake portals), base.py (interface).
- src/owed/agent.py: OpenAI live triage, sweep, claim; traceroot spans.
- src/owed/browser.py: form fill via Notte CDP or local Playwright (BROWSER env).
- src/owed/portals/app.py: fake claim websites, deployed to smol cloud by scripts/deploy_portals.py.
- src/owed/sms.py + bridge/bridge.mjs: agent texts the user over iMessage via Photon Spectrum (TS SDK,
  local npm in .tools/). Run bridge: set -a; . ./.env; set +a; node bridge/bridge.mjs
- src/owed/server.py: demo API; src/owed/ui/index.html: iMessage-style mirror + presenter panel.
- data/persona.json: fake persona Riley Park + seeded ground truth.

Build/run: see README.md. Python + uv. Fake data only.

Rules: ask user before important decisions; no em dashes; plain text docs; nothing outside this dir;
Notte credit is only $10: develop with BROWSER=local, close sessions; clean up background processes.

State (2026-12-13): portals live on smol cloud, real Notte claim verified, OpenAI live triage verified,
sweep+approve API verified. iMessage-style UI built (not yet viewed in a browser).
Next: smolmachines isolation for agent jobs (pending user OK), demo rehearsal, backup recording.
Model: gpt-6.2-sol (user choice). Waiting on user: USER_PHONE in .env for real iMessage test,
whether Photon iMessage line is set up, smolmachines job isolation OK?, teammate split, benchmark hookup.
