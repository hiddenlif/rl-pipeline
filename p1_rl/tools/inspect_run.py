"""Stage 4 trace inspection (Opus). Independent of grader.py and generate_data.py.

For every graded attempt in a frozen-harness run (or a GRPO rollouts.jsonl), this tool:
  1. re-derives the answer from the prompt TEXT alone (governing revision, clause, violations),
     and compares it with the stored truth and with the grader's verdict (grader audit);
  2. checks every flag the model raised against the record, the governing clause, and the
     justification sentence the model wrote for it (what kind of false flag it is);
  3. assigns each failed attempt its first consequential error, in answer order:
     format -> revision (document choice) -> clause -> false flags -> missed flags.

Held-out is refused: CLAUDE.md lets only the frozen harness read it.

Usage:
  python tools/inspect_run.py summary runs/dev_3b_grpo1_s450 [--decode greedy|sampled|all]
  python tools/inspect_run.py summary ../checkpoints/grpo_v1/rollouts.jsonl --min-step 250
  python tools/inspect_run.py show runs/dev_3b_grpo1_s450 --ids a,b,c     (print traces with analysis)
  python tools/inspect_run.py sample runs/dev_3b_grpo1_s450 --n-fail 40 --n-pass 40 --rollouts ... --out file.json
"""
import argparse
import collections
import json
import os
import random
import re
import statistics
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SPLITS = os.path.join(HERE, "..", "splits")


# ---------------------------------------------------------------- items
def load_items():
    items = {}
    for name in ("train", "train_hardneg", "dev"):  # never heldout
        with open(os.path.join(SPLITS, f"{name}.jsonl")) as f:
            for line in f:
                d = json.loads(line)
                items[d["id"]] = d
    return items


def norm(s):
    return re.sub(r"[^a-z0-9+]+", " ", s.lower()).strip()


NUM = r"[-+]?\d+(?:\.\d+)?"


def parse_doc(text):
    doc = {}
    doc["rev"] = int(re.search(r"Revision: Rev (\d+)", text).group(1))
    doc["approved"] = date.fromisoformat(re.search(r"Approved: (\d{4}-\d{2}-\d{2})", text).group(1))
    doc["effective"] = date.fromisoformat(re.search(r"Effective: (\d{4}-\d{2}-\d{2})", text).group(1))
    m = re.search(r"applies to product codes: ([^\n]+)", text)
    doc["scope"] = {c.strip() for c in m.group(1).split(",")}
    m = re.search(r"Mandatory early adoption[^:]*: ([^\n]+)", text)
    doc["early"] = {c.strip() for c in m.group(1).split(",")} if m else set()
    doc["clauses"] = {}
    unparsed = []
    for cm in re.finditer(r"§(\d+\.\d+) Acceptance limits for ([^\n]+)\n((?:[^\n§=]+\n?)+)", text):
        limits = {}
        for line in cm.group(3).strip().split("\n"):
            line = line.strip()
            if not line:
                continue
            name, _, rhs = line.partition(":")
            rhs = rhs.strip()
            lm = re.fullmatch(rf"(≥|>=|≤|<=)\s*({NUM})\s*(.*)", rhs)
            rm = re.fullmatch(rf"({NUM})\s*[–-]\s*({NUM})\s*(.*)", rhs)
            if lm:
                v = float(lm.group(2))
                lo, hi = (v, None) if lm.group(1) in ("≥", ">=") else (None, v)
                limits[norm(name)] = {"name": name.strip(), "lo": lo, "hi": hi, "unit": lm.group(3).strip()}
            elif rm:
                limits[norm(name)] = {"name": name.strip(), "lo": float(rm.group(1)), "hi": float(rm.group(2)),
                                      "unit": rm.group(3).strip()}
            else:
                unparsed.append(line)
        doc["clauses"][cm.group(1)] = {"step": cm.group(2).strip().lower(), "limits": limits}
    doc["unparsed_limit_lines"] = unparsed
    return doc


def parse_item(item):
    text = item["prompt"][1]["content"]
    a = text.index("=== SOP DOCUMENT A ===")
    b = text.index("=== SOP DOCUMENT B ===")
    r = text.index("=== BATCH RECORD ===")
    docs = [parse_doc(text[a:b]), parse_doc(text[b:r])]
    rec_text = text[r:]
    rec = {
        "code": re.search(r"Product code: (\S+)", rec_text).group(1),
        "date": date.fromisoformat(re.search(r"Execution date: (\d{4}-\d{2}-\d{2})", rec_text).group(1)),
        "step": re.search(r"Process step: ([^\n]+)", rec_text).group(1).strip().lower(),
        "values": {},
    }
    for line in rec_text.split("Measured values:")[1].strip().split("\n"):
        if "|" not in line:
            continue
        name, val = [x.strip() for x in line.split("|", 1)]
        vm = re.match(rf"({NUM})\s*(.*)", val)
        rec["values"][norm(name)] = {"name": name, "v": float(vm.group(1)), "unit": vm.group(2).strip()}
    return docs, rec


def derive(item):
    """Answer from the text alone."""
    docs, rec = parse_item(item)
    live = []
    for d in docs:
        start = d["approved"] if rec["code"] in d["early"] else d["effective"]
        if rec["code"] in d["scope"] and rec["date"] >= start:
            live.append(d)
    gov = max(live, key=lambda d: d["rev"]) if live else None
    out = {"governing_revision": f"Rev {gov['rev']:02d}" if gov else None, "clause": None, "violations": [],
           "limits": {}, "values": rec["values"], "unit_mismatch": [], "docs": docs, "rec": rec}
    if gov:
        steps = [(k, c) for k, c in gov["clauses"].items() if c["step"] == rec["step"]]
        if len(steps) == 1:
            out["clause"], cl = steps[0]
            out["limits"] = cl["limits"]
            for k, lim in cl["limits"].items():
                if k not in rec["values"]:
                    continue
                v = rec["values"][k]
                if v["unit"] != lim["unit"]:
                    out["unit_mismatch"].append(k)
                if (lim["lo"] is not None and v["v"] < lim["lo"]) or (lim["hi"] is not None and v["v"] > lim["hi"]):
                    out["violations"].append(rec["values"][k]["name"])
    return out


# ---------------------------------------------------------------- completions
CLAIM = re.compile(
    rf"(?P<name>[A-Za-z0-9+/()\- ]+?)(?: is| was| of|:) (?P<v>{NUM})\s*(?P<vu>[^,.;]*?),?\s+"
    rf"(?P<dir>above|below|outside|exceeding|under|over)\s+(?:the\s+)?(?:Rev \d+\s+)?"
    rf"(?P<kind>maximum|minimum|range|limit|upper limit|lower limit)?\s*(?:of\s+)?(?P<l>{NUM})"
    rf"(?:\s*[–-]\s*(?P<l2>{NUM}))?"
)


def claims_in(text):
    body = text.split("<answer>")[0]
    out = {}
    for m in CLAIM.finditer(body):
        name = norm(m.group("name").split(". ")[-1])
        # keep the longest suffix that is a plausible name; resolved against record names later
        out.setdefault(name, m.groupdict())
    return out


def find_claim(claims, pname):
    for k, c in claims.items():
        if k == pname or k.endswith(" " + pname):
            return c
    return None


def analyse_flags(att, der):
    """Per raised flag: tp, or which kind of false flag."""
    gov_rev = der["governing_revision"]
    pred_rev = att.get("pred_revision")
    pred_rev = f"Rev {int(pred_rev):02d}" if isinstance(pred_rev, (int, float)) else None
    # limits the model should have used = the revision IT named (to separate value errors from doc errors)
    named = None
    for d in der["docs"]:
        if pred_rev and f"Rev {d['rev']:02d}" == pred_rev:
            named = d
    named_limits = {}
    if named:
        for c in named["clauses"].values():
            if c["step"] == der["rec"]["step"]:
                named_limits = c["limits"]
    true_v = {norm(v) for v in der["violations"]}
    claims = claims_in(att.get("completion") or "")
    res = []
    for f in att.get("pred_flags") or []:
        k = norm(f)
        if k in true_v:
            res.append((f, "tp"))
            continue
        if k not in der["values"]:
            res.append((f, "fp_not_in_record"))
            continue
        if k not in der["limits"]:
            res.append((f, "fp_no_limit_in_governing_clause"))
            continue
        val = der["values"][k]["v"]
        c = find_claim(claims, k)
        if c is None:
            res.append((f, "fp_no_justification"))
            continue
        sv, sl = float(c["v"]), float(c["l"])
        if c["l2"]:
            sl_lo, sl_hi = sl, float(c["l2"])
        else:
            sl_lo = sl_hi = sl
        d = c["dir"]
        if d in ("above", "exceeding", "over"):
            consistent = sv > sl_hi
        elif d in ("below", "under"):
            consistent = sv < sl_lo
        else:
            consistent = sv < sl_lo or sv > sl_hi
        stated_ok = abs(sv - val) < 1e-9

        def limit_match(lim):
            if lim is None:
                return None
            if c["l2"]:
                return "same" if (lim["lo"] == sl_lo and lim["hi"] == sl_hi) else None
            says_min = d in ("below", "under") or (c["kind"] or "").startswith(("minimum", "lower"))
            if lim["lo"] is not None and abs(sl - lim["lo"]) < 1e-9:
                return "same" if says_min else "flipped"
            if lim["hi"] is not None and abs(sl - lim["hi"]) < 1e-9:
                return "flipped" if says_min else "same"
            return None

        gm = limit_match(der["limits"][k])
        nm = limit_match(named_limits.get(k)) if pred_rev != gov_rev else None
        if not consistent:
            kind = "fp_false_comparison" if (stated_ok and (gm or nm)) else "fp_false_comparison_misquoted"
        elif not stated_ok:
            kind = "fp_misquoted_value"
        elif gm == "flipped" or nm == "flipped":
            kind = "fp_limit_type_flipped"  # a maximum restated as a minimum, or the reverse
        elif nm == "same":
            kind = "fp_true_under_named_wrong_revision"  # fallout of the revision error
        elif gm is None and nm is None:
            kind = "fp_misquoted_limit"
        else:
            kind = "fp_other"
        res.append((f, kind))
    return res


def first_error(att, der, flagres):
    if not att.get("parse_ok", True) or att.get("finish_reason") == "length" or att.get("hit_max_len"):
        return "format_or_truncated"
    if not att["revision_correct"]:
        return "wrong_revision"
    if not att["clause_correct"]:
        return "wrong_clause"
    if any(k != "tp" for _, k in flagres):
        return "false_flag"
    if att["fn"] > 0:
        return "missed_violation"
    return "unexplained"


def load_attempts(path, decode, min_step):
    if os.path.isdir(path):
        if "heldout" in os.path.basename(path.rstrip("/")):
            sys.exit("refused: held-out traces are read only by the frozen harness (CLAUDE.md)")
        p = os.path.join(path, "scored.jsonl")
    else:
        p = path
    rows = [json.loads(l) for l in open(p)]
    for r in rows:
        r.setdefault("decode", "rollout")
        r.setdefault("attempt_id", f"s{r.get('step')}-{r['item_id']}-{r.get('sample_idx')}")
        if "heldout" in r["item_id"]:
            sys.exit("refused: held-out item found")
    if decode != "all":
        rows = [r for r in rows if r["decode"] == decode or r["decode"] == "rollout"]
    if min_step:
        rows = [r for r in rows if r.get("step", 10**9) >= min_step]
    return rows


def analyse(rows, items):
    cache = {}
    out = []
    for r in rows:
        it = items[r["item_id"]]
        if r["item_id"] not in cache:
            cache[r["item_id"]] = derive(it)
        der = cache[r["item_id"]]
        t = it["truth"]
        audit = []
        if der["governing_revision"] != t["governing_revision"]:
            audit.append("revision")
        if der["clause"] != t["clause"]:
            audit.append("clause")
        if sorted(map(norm, der["violations"])) != sorted(map(norm, t["violations"])):
            audit.append("violations")
        fr = analyse_flags(r, der)
        # grader verdict re-derived from the independent answer
        pred = {norm(f) for f in r.get("pred_flags") or []}
        indep_pass = (r.get("parse_ok", True) and r["revision_correct"] and r["clause_correct"]
                      and pred == {norm(v) for v in der["violations"]})
        out.append({"r": r, "der": der, "audit": audit, "flags": fr, "indep_pass": bool(indep_pass),
                    "first": None if r["passed"] else first_error(r, der, fr)})
    return out


# ---------------------------------------------------------------- commands
def cmd_summary(a, items):
    rows = load_attempts(a.path, a.decode, a.min_step)
    an = analyse(rows, items)
    n = len(an)
    print(f"source: {a.path}  decode={a.decode}  min_step={a.min_step}  attempts={n} (denominator; nothing excluded)")
    aud = collections.Counter(x for e in an for x in e["audit"])
    items_seen = {e["r"]["item_id"] for e in an}
    print(f"grader audit: independent derivation disagrees with stored truth on: {dict(aud) or 'nothing'} "
          f"({len(items_seen)} distinct items)")
    unit = sum(bool(e["der"]["unit_mismatch"]) for e in an)
    unparsed = sum(len(d["unparsed_limit_lines"]) for e in an for d in e["der"]["docs"])
    print(f"  record/limit unit mismatches: {unit} attempts; unparsed limit lines: {unparsed}")
    vdis = [e for e in an if e["indep_pass"] != bool(e["r"]["passed"])]
    print(f"  grader pass/fail vs independent verdict: {n - len(vdis)}/{n} agree; disagree on {len(vdis)}")
    for e in vdis[:10]:
        print("   ", e["r"]["attempt_id"], e["r"]["item_id"], "grader", e["r"]["passed"], "indep", e["indep_pass"])
    passed = sum(bool(e["r"]["passed"]) for e in an)
    print(f"passed {passed}/{n}")
    fl = [len(e["r"].get("pred_flags") or []) for e in an]
    tv = [len(e["der"]["violations"]) for e in an]
    print(f"flags raised per record: mean {statistics.mean(fl):.2f}, median {statistics.median(fl)}; "
          f"true violations per record: mean {statistics.mean(tv):.2f}, median {statistics.median(tv)}")
    nrec = [len(e["der"]["values"]) for e in an]
    nlim = [len([k for k in e["der"]["limits"] if k in e["der"]["values"]]) for e in an]
    print(f"record parameters per record: mean {statistics.mean(nrec):.2f}; with a limit in the governing clause: "
          f"mean {statistics.mean(nlim):.2f}")
    allf = sum(fl)
    every = sum(1 for e, k in zip(an, nlim) if k and
                {norm(f) for f in e["r"].get("pred_flags") or []} >= {kk for kk in e["der"]["limits"] if kk in e["der"]["values"]})
    print(f"attempts that flag every limited parameter in the record: {every}/{n}")
    fk = collections.Counter(k for e in an for _, k in e["flags"])
    print(f"flags raised: {allf}; by kind:")
    for k, c in fk.most_common():
        print(f"   {k:34s} {c:5d}  {100*c/max(1,allf):5.1f}%")
    fails = [e for e in an if not e["r"]["passed"]]
    fe = collections.Counter(e["first"] for e in fails)
    print(f"failed attempts: {len(fails)}; first consequential error:")
    for k, c in fe.most_common():
        print(f"   {k:22s} {c:5d}  {100*c/max(1,len(fails)):5.1f}%")
    # wrong revision by case type
    wr = collections.Counter(e["r"]["case_type"] for e in fails if e["first"] == "wrong_revision")
    if wr:
        print(f"   wrong_revision by case_type: {dict(wr)}")
    # would they have failed without false flags?
    ff = [e for e in fails if e["first"] == "false_flag"]
    only_ff = sum(1 for e in ff if e["r"]["fn"] == 0)
    print(f"   of false_flag failures, {only_ff}/{len(ff)} caught every true violation (would pass with false flags removed)")


def fmt_trace(e):
    r, der = e["r"], e["der"]
    lines = [f"### {r['attempt_id']} item {r['item_id']} {r['family_id']} {r['case_type']} decode={r['decode']} "
             f"passed={r['passed']} first={e['first']} audit={e['audit'] or 'ok'}",
             f"truth: {r_truth(der)} | pred rev={r.get('pred_revision')} clause={r.get('pred_clause')} "
             f"tp/fp/fn={r['tp']}/{r['fp']}/{r['fn']}",
             "completion: " + (r.get("completion") or "").replace("\n", " ")[:1400],
             "flags: " + "; ".join(f"{f} [{k}]" for f, k in e["flags"])]
    return "\n".join(lines)


def r_truth(der):
    return f"{der['governing_revision']} §{der['clause']} viol={der['violations']}"


def cmd_show(a, items):
    rows = load_attempts(a.path, "all", a.min_step)
    want = set(a.ids.split(","))
    an = analyse([r for r in rows if r["attempt_id"] in want], items)
    for e in an:
        print(fmt_trace(e))
        print()


def stratified(pool, n, seed):
    rnd = random.Random(seed)
    by = collections.defaultdict(list)
    for e in pool:
        by[e["r"]["family_id"]].append(e)
    for v in by.values():
        rnd.shuffle(v)
    out = []
    while len(out) < n and any(by.values()):
        for fam in sorted(by):
            if by[fam] and len(out) < n:
                out.append(by[fam].pop())
    return out


def cmd_sample(a, items):
    rows = load_attempts(a.path, "all", 0)
    an = analyse(rows, items)
    fails = [e for e in an if not e["r"]["passed"] and e["r"]["decode"] == "greedy"]
    passes = [e for e in an if e["r"]["passed"]]
    fs = stratified(fails, a.n_fail, a.seed)
    ps = stratified(passes, a.n_pass, a.seed)
    src = {"fail": f"{a.path} greedy failures", "pass": f"{a.path} passes (greedy+sampled)"}
    if len(ps) < a.n_pass and a.rollouts:
        rr = analyse(load_attempts(a.rollouts, "all", a.min_step), items)
        extra = stratified([e for e in rr if e["r"]["passed"]], a.n_pass - len(ps), a.seed)
        src["pass"] += f" + {len(extra)} passing rollouts from {a.rollouts} (step >= {a.min_step})"
        ps += extra
    for title, group in (("FAILED", fs), ("PASSED", ps)):
        print(f"======== {title}: {len(group)} traces; families {dict(collections.Counter(e['r']['family_id'] for e in group))}; "
              f"case types {dict(collections.Counter(e['r']['case_type'] for e in group))}")
        for e in group:
            print(fmt_trace(e))
            print()
    if a.out:
        json.dump({"sources": src, "fail": [e["r"]["attempt_id"] for e in fs],
                   "pass": [e["r"]["attempt_id"] for e in ps], "seed": a.seed}, open(a.out, "w"), indent=1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["summary", "show", "sample"])
    p.add_argument("path")
    p.add_argument("--decode", default="greedy", choices=["greedy", "sampled", "all"])
    p.add_argument("--min-step", type=int, default=0)
    p.add_argument("--ids", default="")
    p.add_argument("--n-fail", type=int, default=40)
    p.add_argument("--n-pass", type=int, default=40)
    p.add_argument("--rollouts", default="")
    p.add_argument("--seed", type=int, default=20261122)
    p.add_argument("--out", default="")
    a = p.parse_args()
    items = load_items()
    {"summary": cmd_summary, "show": cmd_show, "sample": cmd_sample}[a.cmd](a, items)


if __name__ == "__main__":
    main()
