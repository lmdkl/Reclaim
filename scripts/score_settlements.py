"""Quick self-check of settlement_agent output against data/settlements_truth.json."""
import json
from pathlib import Path

R = Path(__file__).resolve().parents[1] / "data"
truth = json.loads((R / "settlements_truth.json").read_text())
catalog = {s["id"] for s in json.loads((R / "settlements.json").read_text())}
all_got = {m["settlement_id"] for m in json.loads((R / "corpus/settlement_matches.json").read_text()).get("matches", [])}
got = all_got & catalog
extra = all_got - catalog  # settlements known only from notice emails; scored by score_inbox.py
want = set(truth["qualifies"])
print(f"recall {len(got & want)}/{len(want)}  precision {len(got & want)}/{len(got)}")
if extra:
    print("  from notice emails (not in catalog):", ", ".join(sorted(extra)))
for s in sorted(want - got):
    print("  missed:", s, "|", truth["qualifies"][s])
for s in sorted(got - want):
    print("  wrong:", s, "|", truth["traps"].get(s, "not eligible"))
