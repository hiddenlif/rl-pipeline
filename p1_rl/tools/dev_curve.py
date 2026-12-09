"""Table of frozen-harness dev results for a series of runs, each paired against a reference run.

Usage: python tools/dev_curve.py runs/dev_3b_sft runs/dev_3b_grpo1_s50 runs/dev_3b_grpo1_s100 ...
The first run is the reference; every later run must have compare_vs_<ref>.json written by eval_harness compare.
"""
import json
import os
import sys

runs = sys.argv[1:]
ref = os.path.basename(runs[0].rstrip("/"))


def g(d, *ks):
    for k in ks:
        d = d[k]
    return d


print("Denominator: 200 dev items per run (greedy), 800 sampled attempts (k=4); nothing excluded.")
print("run                     pass   prec   recall flags/rec rev    pass^4  flips+/-  net    95% CI (points)")
for r in runs:
    s = json.load(open(os.path.join(r, "summary.json")))
    gr = s["greedy"]
    name = os.path.basename(r.rstrip("/"))
    pa = gr["pass"]
    row = (
        f"{name:22s} {100*pa['rate']:5.1f}% {100*gr['flag_precision']['value']:5.1f}% "
        f"{100*gr['flag_recall']['value']:5.1f}% {gr['mean_flags_raised_per_record']['value']:6.2f}   "
        f"{100*gr['revision_accuracy']['rate']:5.1f}% {100*s['sampled']['pass_pow_k']['rate']:5.1f}%"
    )
    cpath = os.path.join(r, f"compare_vs_{ref}.json")
    if r != runs[0] and os.path.exists(cpath):
        c = json.load(open(cpath))
        p = c["greedy_pass_paired"]
        bs = c["paired_bootstrap"]["metrics"]["greedy_pass"]
        row += (
            f"  {p['flips_to_pass']:3d}/{p['flips_to_fail']:<3d}  {p['net_change_points']:+6.2f}  "
            f"[{100*bs['ci95'][0]:+.2f}, {100*bs['ci95'][1]:+.2f}]"
        )
    print(row)
