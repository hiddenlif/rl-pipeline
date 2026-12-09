"""Summarise a GRPO rollouts.jsonl in fixed step windows (training-split rollouts only).

Usage: python tools/rollout_curve.py ../checkpoints/grpo_v1/rollouts.jsonl [window]
"""
import collections
import json
import sys

path = sys.argv[1]
win = int(sys.argv[2]) if len(sys.argv) > 2 else 50
B = collections.defaultdict(collections.Counter)
for line in open(path):
    d = json.loads(line)
    c = B[(d["step"] - 1) // win]
    c["n"] += 1
    c["r"] += d["reward"]
    for k in ("tp", "fp", "fn", "invented", "n_violations"):
        c[k] += d[k]
    c["flags"] += len(d["pred_flags"])
    c["pass"] += d["passed"]
    c["rev"] += d["revision_correct"]
    c["tok"] += d["completion_tokens"]
    c["maxlen"] += d["hit_max_len"]
    c["noparse"] += not d["parse_ok"]
    c["zero_viol_items"] += d["n_violations"] == 0
    c["zero_viol_flagged"] += d["n_violations"] == 0 and len(d["pred_flags"]) > 0

print(f"window={win} steps; every row is 32 completions x {win} steps unless the run ended early")
print("steps     n     reward pass%  rev%  flags/rec viol/rec prec   recall inv/rec tokens maxlen% noparse cleanrec_flagged%")
for b in sorted(B):
    c = B[b]
    n = c["n"]
    prec = c["tp"] / max(1, c["tp"] + c["fp"])
    rec = c["tp"] / max(1, c["tp"] + c["fn"])
    clean = c["zero_viol_flagged"] / max(1, c["zero_viol_items"])
    print(
        f"{b*win+1:3d}-{b*win+win:3d} {n:5d} {c['r']/n:6.2f} {100*c['pass']/n:5.1f} {100*c['rev']/n:5.1f} "
        f"{c['flags']/n:8.2f} {c['n_violations']/n:8.2f} {prec:.3f}  {rec:.3f} {c['invented']/n:6.2f} "
        f"{c['tok']/n:6.0f} {100*c['maxlen']/n:6.1f} {c['noparse']:6d} {100*clean:8.1f} (of {c['zero_viol_items']})"
    )
