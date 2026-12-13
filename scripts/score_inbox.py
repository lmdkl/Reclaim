"""Quick self-check of inbox_agent findings against data/corpus/truth.json (the real benchmark is a teammate's).

uv run python scripts/score_inbox.py
"""
import json
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "data" / "corpus"
truth = {t["email_id"]: t for t in json.loads((D / "truth.json").read_text())}
found = json.loads((D / "findings.json").read_text())

needles = {i for i, t in truth.items() if t["positive"]}
hit = {f["email_id"] for f in found} & needles
traps = [f for f in found if f["email_id"] in truth and not truth[f["email_id"]]["positive"]]
other = [f for f in found if f["email_id"] not in truth]  # from background mail: usually false positives

print(f"recall {len(hit)}/{len(needles)}  trap hits {len(traps)}  non-injected findings {len(other)}")
print(f"money found ${sum(truth[i]['amount'] for i in hit):,.2f} of ${sum(truth[i]['amount'] for i in needles):,.2f}")
for i in sorted(needles - hit, key=lambda i: truth[i]["source"]):
    print("  missed:", truth[i]["source"], "|", truth[i]["subject"])
for f in traps:
    print("  fell for:", truth[f["email_id"]]["trap"], "|", truth[f["email_id"]]["subject"])
for f in other:
    print("  extra:", f["source"], "|", f["title"])
