"""Independent check of train_hardneg.jsonl from the prompt text alone (inspect_run's parser),
not from the generator's own bookkeeping. Compares margin bands with train.jsonl.
Margin = |value - nearest limit of the governing clause| / |limit|, as in the Stage 4 report."""
import collections
import json
import sys
from pathlib import Path

P1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P1 / "tools"))
from inspect_run import derive  # noqa: E402

BANDS = [(0, .02, "<2%"), (.02, .05, "2-5%"), (.05, .10, "5-10%"), (.10, .20, "10-20%"), (.20, .50, "20-50%"), (.50, 9e9, ">50%")]


def margins(item):
    d = derive(item)
    out = []
    for k, lim in d["limits"].items():
        if k not in d["values"]:
            continue
        v = d["values"][k]["v"]
        ms = [abs(v - x) / abs(x) for x in (lim["lo"], lim["hi"]) if x not in (None, 0)]
        if ms:
            out.append(min(ms))
    return d, out


def band(m):
    return next(lbl for a, b, lbl in BANDS if a <= m < b)


def hist(ms):
    c = collections.Counter(band(m) for m in ms)
    n = len(ms)
    return "  ".join(f"{lbl}:{100*c[lbl]/n:4.1f}%" for _, _, lbl in BANDS) + f"   (n={n})"


hn = [json.loads(l) for l in open(P1 / "splits" / "train_hardneg.jsonl")]
tr = [json.loads(l) for l in open(P1 / "splits" / "train.jsonl")]

agree = 0
days = collections.defaultdict(list)
mby = collections.defaultdict(list)
for it in hn:
    d, ms = margins(it)
    t = it["truth"]
    agree += (d["governing_revision"] == t["governing_revision"] and d["clause"] == t["clause"]
              and sorted(d["violations"]) == sorted(t["violations"]))
    docs, rec = d["docs"], d["rec"]
    new = max(docs, key=lambda x: x["rev"])
    kind = it["meta"]["hn_kind"]
    days[kind].append((rec["date"] - new["approved"]).days)
    on_early = rec["code"] in new["early"]
    assert on_early == (kind != "pending_after_approval"), it["id"]
    assert (rec["date"] < new["effective"]), it["id"]
    mby["hardneg near_limit" if it["meta"]["near_limit"] else "hardneg normal"] += ms
for it in tr:
    mby["train"] += margins(it)[1]

print(f"derive() agrees with stored truth: {agree}/{len(hn)}")
print("execution date minus new-revision approval date, days (min, max, n):")
for k, v in days.items():
    print(f"  {k:24s} {min(v):4d} {max(v):4d}  n={len(v)}")
print("margin bands, governing-clause parameters present in the record:")
for k in ("train", "hardneg normal", "hardneg near_limit"):
    print(f"  {k:20s} {hist(mby[k])}")
