"""From the temperature probe's scored.jsonl: per source x temperature, how many groups contain at least one
completion with the right revision, and how many mix right and wrong revisions (signal on the revision term)."""
import collections
import json
import sys
from pathlib import Path

rows = [json.loads(l) for l in open(Path(sys.argv[1]) / "scored.jsonl")]
grp = collections.defaultdict(list)
for r in rows:
    grp[(r["temperature"], r["source"], r["hn_kind"] or "train", r["item_id"])].append(r)
cells = collections.defaultdict(lambda: [0, 0, 0, 0])
for (t, src, kind, _), g in grp.items():
    for key in ((t, src), (t, kind)):
        c = cells[key]
        revs = {x["revision_correct"] for x in g}
        c[0] += 1
        c[1] += True in revs
        c[2] += revs == {True, False}
        c[3] += any(x["passed"] for x in g)
print("temp  slice                     groups  >=1 right revision   mixed revision   >=1 pass")
for (t, k), (n, a, m, p) in sorted(cells.items(), key=lambda x: (x[0][1], x[0][0])):
    print(f"{t:.1f}   {k:24s} {n:5d}   {a:3d} = {100*a/n:5.1f}%       {m:3d} = {100*m/n:5.1f}%   {p:3d} = {100*p/n:5.1f}%")
