"""Counts per split: true violations per item, record parameters, case types, families.
Reads train and dev only (held-out is the frozen harness's alone)."""
import collections
import json
import sys
from pathlib import Path

P1 = Path(__file__).resolve().parents[1]
for split in ("train", "dev"):
    items = [json.loads(l) for l in open(P1 / "splits" / f"{split}.jsonl")]
    nv = collections.Counter(len(i["truth"]["violations"]) for i in items)
    nr = collections.Counter(len(i["truth"]["record_parameters"]) for i in items)
    ct = collections.Counter(i["case_type"] for i in items)
    fam = collections.Counter(i["family_id"] for i in items)
    print(f"== {split}: {len(items)} items, {len(fam)} families")
    print("  violations/item:", dict(sorted(nv.items())))
    print("  record params/item:", dict(sorted(nr.items())))
    print("  case types:", dict(ct))
    print("  meta keys:", sorted(items[0]["meta"].keys()))
    print("  truth keys:", sorted(items[0]["truth"].keys()))
if len(sys.argv) > 1:
    items = [json.loads(l) for l in open(P1 / "splits" / "train.jsonl")]
    it = next(i for i in items if i["case_type"] == "date_trap")
    print(json.dumps({k: v for k, v in it.items() if k != "prompt"}, indent=1))
    print(it["prompt"][-1]["content"] if isinstance(it["prompt"], list) else it["prompt"])
