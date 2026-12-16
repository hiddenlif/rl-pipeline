"""Paired pass difference between two harness runs, with an interval that treats SOP families as the unit.

  python tools/family_interval.py runs/heldout_3b_sft runs/heldout_3b_grpo2

The frozen harness resamples items, which assumes items in one family are independent. This resamples whole
families. It reads only the per-family pass counts in each run's summary.json, which the harness wrote. It never
opens items, truths or answers, so it is safe to use on held-out runs.
"""
import json
import random
import sys
from pathlib import Path

SEED, RESAMPLES = 20261216, 20000


def family_counts(run):
    s = json.loads((Path(run) / "summary.json").read_text())
    return {f: (v["pass"]["count"], v["pass"]["denominator"]) for f, v in s["by_family_id"].items()}


def interval(a, b, resamples=RESAMPLES, seed=SEED):
    """a, b: {family: (passes, items)} for the same items. Returns points difference b - a with a 95% interval."""
    if {f: n for f, (_, n) in a.items()} != {f: n for f, (_, n) in b.items()}:
        raise ValueError("the two runs do not cover the same families and item counts")
    d = [(b[f][0] - a[f][0], a[f][1]) for f in sorted(a)]
    rng, out = random.Random(seed), []
    for _ in range(resamples):
        pick = rng.choices(d, k=len(d))
        out.append(100 * sum(x for x, _ in pick) / sum(n for _, n in pick))
    out.sort()
    return {"net_points": 100 * sum(x for x, _ in d) / sum(n for _, n in d), "ci95": (out[int(.025 * resamples)], out[int(.975 * resamples) - 1]),
            "families": len(d), "up": sum(x > 0 for x, _ in d), "flat": sum(x == 0 for x, _ in d), "down": sum(x < 0 for x, _ in d)}


if __name__ == "__main__":
    r = interval(family_counts(sys.argv[1]), family_counts(sys.argv[2]))
    print(f"{sys.argv[2]} vs {sys.argv[1]}: {r['net_points']:+.1f} points, 95% interval by family [{r['ci95'][0]:+.1f}, {r['ci95'][1]:+.1f}], "
          f"{r['families']} families (up {r['up']}, flat {r['flat']}, down {r['down']})")
