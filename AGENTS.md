# pahackathon: "Kaching" (code package: owed)

Slogan (user decision): "They automated taking your money. We automate getting it back."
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
- data/runtime/chat.jsonl: every texted message (review tester chats here); traceroot traces too.
- src/owed/server.py: demo API; src/owed/ui/index.html: iMessage-style mirror + presenter panel.
- data/persona.json: fake persona Riley Park + seeded ground truth.
- src/owed/tools.py, inbox_agent.py, settlement_agent.py: agents over email, docs, settlement site.
- src/owed/corpus/ + data/corpus/: ~40k-email test inbox from small non-Enron datasets, rewritten and with
  injected claim emails. Detail: docs/email-corpus.txt.

Build/run: see README.md. Python + uv. Fake data only.

Rules: ask user before important decisions; no em dashes; plain text docs; nothing outside this dir;
BROWSER defaults to http (free); only BROWSER=notte spends Notte credit;
Notte: $10 credit, ~30 short sessions cost $0.41, so budget is not tight; clean up background processes.

State (2026-12-13): inbox agent 35/35, settlement agent 10/10 on 30k-email corpus (docs/email-corpus.txt). portals live on smol cloud, real Notte claim verified, OpenAI live triage verified,
sweep+approve API verified. iMessage-style UI built (not yet viewed in a browser).
Lookup agent 9/9; server end-to-end flow verified in BROWSER=http mode (free). Demo must set BROWSER=notte.
Demo rehearsed with real Notte (fast, 0 failures). Script draft: docs/demo-script.txt.
Next: team review of script, decide business model answer, view UI in a browser, traceroot receipt links.
(See bottom of docs/email-corpus.txt.)
Model: gpt-6.2-sol (user choice). No real phone test (user privacy); texting runs in dry-run mirror.
Waiting on user:
whether Photon iMessage line is set up, smolmachines job isolation OK?, teammate split, benchmark hookup.
