"""Quick self-check of lookup_agent output against data/lookups_truth.json."""
import json
from pathlib import Path

R = Path(__file__).resolve().parents[1] / "data"
truth = json.loads((R / "lookups_truth.json").read_text())
got = {r["record_id"] for r in json.loads((R / "corpus/lookup_matches.json").read_text()).get("records", [])}
mine = set(truth["mine"])
print(f"recall {len(got & mine)}/{len(mine)}  wrong person {len(got & set(truth['not_mine']))}  "
      f"new beyond email {len(got & set(truth['new_vs_email']))}/{len(truth['new_vs_email'])}")
for r in sorted(mine - got):
    print("  missed:", r)
for r in sorted(got & set(truth["not_mine"])):
    print("  wrong:", r, "|", truth["not_mine"][r])
