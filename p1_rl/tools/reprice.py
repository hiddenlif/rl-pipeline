"""Reprice finished attempts under every reward version (offline; no generation, no grading change).

Usage:
  python tools/reprice.py rollouts ../checkpoints/grpo_v1/rollouts.jsonl
  python tools/reprice.py runs runs/dev_3b_sft runs/dev_3b_grpo1_s450

Prices come from reward.price() on a Grade rebuilt from the stored grade fields, which are
the only fields pricing reads. Refuses held-out run directories: those belong to the harness.
"""
import collections
import json
import statistics
import sys
from pathlib import Path

P1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P1))
import reward  # noqa: E402
from grader import Grade  # noqa: E402

VERSIONS = list(reward.PRICING)


def price_row(row, v):
    g = Grade(parse_ok=row["parse_ok"], revision_correct=row["revision_correct"], tp=row["tp"], fp=row["fp"])
    return reward.price(g, v)


def groups_zero_var(rows, key, v):
    by = collections.defaultdict(list)
    for r in rows:
        by[key(r)].append(price_row(r, v))
    n = len(by)
    z = sum(1 for xs in by.values() if len(set(xs)) == 1)
    return z, n


def rollouts(path):
    rows = [json.loads(l) for l in open(path)]
    windows = [(1, 10), (1, 50), (51, 100), (201, 250), (401, 450)]
    print(f"Training rollouts: {path}, {len(rows)} completions, groups of 8 per prompt per step; nothing excluded.")
    print("steps     n      flags/rec  " + "  ".join(f"mean_{v:>3s}  zero-var groups {v}" for v in VERSIONS))
    for a, b in windows:
        w = [r for r in rows if a <= r["step"] <= b]
        if not w:
            continue
        fl = statistics.mean(r["tp"] + r["fp"] for r in w)
        cells = []
        for v in VERSIONS:
            m = statistics.mean(price_row(r, v) for r in w)
            z, n = groups_zero_var(w, lambda r: (r["step"], r["item_id"]), v)
            cells.append(f"{m:+7.3f}  {z:3d}/{n:<3d} = {100*z/n:5.1f}%     ")
        print(f"{a:3d}-{b:<3d} {len(w):6d}  {fl:6.2f}     " + "  ".join(cells))


def runs(dirs):
    print("Frozen-harness dev runs, repriced; greedy = 1 attempt per item, sampled = k attempts per item.")
    print("run                       decode    n     " + "  ".join(f"mean_{v}" for v in VERSIONS) + "   zero-var items (sampled, v2)")
    for d in dirs:
        d = Path(d)
        if "heldout" in d.name:
            raise SystemExit(f"refusing held-out run {d}: held-out is read by the frozen harness only")
        rows = [json.loads(l) for l in open(d / "scored.jsonl")]
        for dec in ("greedy", "sampled"):
            w = [r for r in rows if r["decode"] == dec]
            if not w:
                continue
            means = "  ".join(f"{statistics.mean(price_row(r, v) for r in w):+7.3f}" for v in VERSIONS)
            extra = ""
            if dec == "sampled":
                z, n = groups_zero_var(w, lambda r: r["item_id"], "v2")
                extra = f"   {z}/{n}"
            print(f"{d.name:25s} {dec:8s} {len(w):5d}  {means}{extra}")


if __name__ == "__main__":
    mode, args = sys.argv[1], sys.argv[2:]
    if any("heldout" in a for a in args):
        raise SystemExit("refusing held-out input")
    rollouts(args[0]) if mode == "rollouts" else runs(args)
