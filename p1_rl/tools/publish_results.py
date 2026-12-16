"""Copy the recorded run summaries into results/, where Git tracks them. Aggregates only.

  python p1_rl/tools/publish_results.py

Takes each scored run's summary, provenance and paired comparisons, plus training curves averaged over blocks of
steps. Raw answers stay out: they include held-out answers, which nothing may read or tune against.
"""
import collections
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RUNS, OUT = REPO / "p1_rl" / "runs", REPO / "results"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from family_interval import family_counts, interval  # noqa: E402

PAIRS = [("heldout_3b_base", "heldout_3b_sft"), ("heldout_3b_sft", "heldout_3b_grpo1"), ("heldout_3b_sft", "heldout_3b_grpo2"),
         ("heldout_3b_grpo1", "heldout_3b_grpo2"), ("heldout_7b_base_nf4", "heldout_7b_sft_nf4")]
CASES = ["normal_new", "date_trap", "by_date_old", "pending_old", "scope_excluded"]


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8", newline="\n")


def curve(run, block):
    """Training answers averaged per block of steps. The last block keeps any remainder."""
    rows = [json.loads(line) for line in open(REPO / "checkpoints" / run / "rollouts.jsonl")]
    last = max(r["step"] for r in rows)
    n_blocks = max(1, last // block)
    by = collections.defaultdict(list)
    for r in rows:
        by[min((r["step"] - 1) // block, n_blocks - 1)].append(r)
    out = []
    for b in sorted(by):
        w = by[b]
        out.append({"steps": [b * block + 1, max(r["step"] for r in w)], "answers": len(w), "passed": sum(r["passed"] for r in w),
                    "correct_flags": sum(r["tp"] for r in w), "false_flags": sum(r["fp"] for r in w), "violations": sum(r["n_violations"] for r in w),
                    "right_revision": {c: [sum(r["revision_correct"] for r in w if r["case_type"] == c), sum(r["case_type"] == c for r in w)] for c in CASES}})
    return out


def main():
    for d in sorted(RUNS.iterdir()):
        if d.is_dir() and d.name.startswith(("dev_", "heldout_")):
            dst = OUT / "evals" / d.name
            dst.mkdir(parents=True, exist_ok=True)
            for f in d.iterdir():
                if f.name in ("summary.json", "summary.md", "provenance.json") or f.name.startswith("compare_vs_"):
                    shutil.copyfile(f, dst / f.name)
    rows = []
    for a, b in PAIRS:
        r = interval(family_counts(RUNS / a), family_counts(RUNS / b))
        g = json.loads((RUNS / b / f"compare_vs_{a}.json").read_text())["greedy_pass_paired"]
        rows.append({"a": a, "b": b, "net_points": round(r["net_points"], 2), "ci95_by_family": [round(x, 2) for x in r["ci95"]],
                     "families_up_flat_down": [r["up"], r["flat"], r["down"]], "both_pass": g["both_pass"], "gained": g["flips_to_pass"],
                     "lost": g["flips_to_fail"], "both_fail": g["both_fail"]})
    dump(OUT / "paired_comparisons.json", rows)
    dump(OUT / "training_curves.json", {"run_1_per_20_steps": curve("grpo_v1", 20), "run_2_per_20_steps": curve("grpo_v2", 20), "run_2_per_50_steps": curve("grpo_v2", 50)})
    print(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
