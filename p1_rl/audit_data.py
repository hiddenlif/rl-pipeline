"""Read-only audit of generated splits against the frozen grader.

1. Every SFT demonstration must pass grader.grade (the generator and grader agree).
2. Per case_type, how often the newer revision carries an early-adoption line or a
   dropped-code line. If one of these appeared only in one case type, the model could
   read the case type off the line's presence instead of applying the rule.
3. Scores of two degenerate baselines, to know what a model gets without learning the task:
   - newest_revision: always names the higher revision (clause and flags taken from truth)
   - flag_all: flags every record parameter (revision and clause taken from truth)

Usage: python p1_rl/audit_data.py [--splits train dev]   (held-out is excluded by default)
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

P1 = Path(__file__).resolve().parent
sys.path.insert(0, str(P1))
import grader  # noqa: E402


def read_jsonl(p):
    return [json.loads(line) for line in open(p, encoding="utf-8")]


def answer(rev, clause, flags):
    return "<answer>" + json.dumps({"governing_revision": rev, "clause": clause, "flags": flags}) + "</answer>"


def docs(item):
    parts = re.split(r"=== SOP DOCUMENT [AB] ===|=== BATCH RECORD ===", item["prompt"][1]["content"])
    pair = parts[1:3]
    revs = [int(re.search(r"Revision: Rev (\d+)", d).group(1)) for d in pair]
    return pair, revs


def newer_doc(item):
    pair, revs = docs(item)
    return pair[revs.index(max(revs))]


def newest_revision(item):
    _, revs = docs(item)
    return answer(f"Rev {max(revs):02d}", item["truth"]["clause"], item["truth"]["violations"])


def flag_all(item):
    t = item["truth"]
    return answer(t["governing_revision"], t["clause"], t["record_parameters"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits", nargs="+", default=["train", "dev"])
    args = ap.parse_args()

    train = {x["id"]: x for x in read_jsonl(P1 / "splits" / "train.jsonl")}
    demos = read_jsonl(P1 / "demonstrations.jsonl")
    bad = [d["id"] for d in demos if not grader.grade(d["messages"][-1]["content"], train[d["id"]]["truth"]).passed]
    print(f"demonstrations failing grader: {len(bad)} of {len(demos)} {bad[:5]}")

    for split in args.splits:
        items = read_jsonl(P1 / "splits" / f"{split}.jsonl")
        counts = collections.defaultdict(lambda: [0, 0, 0])  # n, early-adoption line, dropped-code line
        for it in items:
            d = newer_doc(it)
            c = counts[it["case_type"]]
            c[0] += 1
            c[1] += "Mandatory early adoption" in d
            c[2] += bool(re.search(r"no longer|moved to", d, re.IGNORECASE))
        print(f"\n[{split}] newer revision contains, by case_type:")
        for ct, (n, ea, dr) in sorted(counts.items()):
            print(f"  {ct:15s} n={n:4d}  early-adoption line {ea / n:5.0%}  dropped-code line {dr / n:5.0%}")
        for name, policy in (("newest_revision", newest_revision), ("flag_all", flag_all)):
            gs = [grader.grade(policy(it), it["truth"]) for it in items]
            n = len(gs)
            print(f"  baseline {name:16s} pass {sum(g.passed for g in gs) / n:6.1%}"
                  f"  revision acc {sum(g.revision_correct for g in gs) / n:6.1%}")


if __name__ == "__main__":
    main()
