"""Stop limits for GRPO run 2 (RUN2_PLAN.md section 3), read from the trainer's own rollouts.jsonl.

  python tools/watch_run.py ../checkpoints/grpo_v2/rollouts.jsonl

Prints one line per complete block of 20 steps. Exit code 0: within limits. 3: a limit was hit, stop the run.
It never stops the run itself.
"""
import collections
import json
import sys

BLOCK, MAX_FLAGS, MIN_CAUGHT, MAX_UNPARSED = 20, 3.0, 0.50, 0.05


def blocks(rows):
    by = collections.defaultdict(list)
    for r in rows:
        by[(r["step"] - 1) // BLOCK].append(r)
    last = max(r["step"] for r in rows) if rows else 0
    for b in sorted(by):
        if (b + 1) * BLOCK > last:  # incomplete block: wait for it
            continue
        w = by[b]
        tp, fp, v = (sum(r[k] for r in w) for k in ("tp", "fp", "n_violations"))
        m = {"steps": f"{b * BLOCK + 1}-{(b + 1) * BLOCK}", "n": len(w), "flags": (tp + fp) / len(w),
             "caught": tp / v if v else 1.0, "unparsed": sum(not r["parse_ok"] for r in w) / len(w), "passed": sum(r["passed"] for r in w) / len(w)}
        m["hit"] = [n for n, bad in (("too many flags", m["flags"] > MAX_FLAGS), ("too few violations caught", m["caught"] < MIN_CAUGHT),
                                     ("too many unparsed", m["unparsed"] > MAX_UNPARSED)) if bad]
        yield m


def main(path):
    rows = []
    for line in open(path):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            break  # the trainer is part-way through writing the last line
    hit = False
    for m in blocks(rows):
        print(f"steps {m['steps']:>9}  n={m['n']}  flags/record {m['flags']:.2f}  caught {100 * m['caught']:.0f}%  unparsed {100 * m['unparsed']:.1f}%  passed {100 * m['passed']:.0f}%  {'STOP: ' + ', '.join(m['hit']) if m['hit'] else 'ok'}")
        hit |= bool(m["hit"])
    return 3 if hit else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
