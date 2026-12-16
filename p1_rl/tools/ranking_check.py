"""Go/no-go check for GRPO run 2 (RUN2_PLAN.md section 2): does reward v2 rank answers well WITHIN a group?

Fresh prompts only: every prompt of the first temperature probe is excluded. Generation is written to disk
first; grading runs afterwards. Reads train and train_hardneg only, never dev or held-out.

  python tools/ranking_check.py generate --out runs/stage5_ranking_check
  python tools/ranking_check.py grade --out runs/stage5_ranking_check
"""
import argparse
import collections
import hashlib
import json
import os
import random
import statistics as st
import sys
from pathlib import Path

P1 = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(P1), str(P1 / "tools")]
import temp_probe as tp  # noqa: E402  (model, adapter, sources, group size: the same settings as the first probe)

SEED = 20261216
PLAN = P1 / "RUN2_PLAN.md"
FIRST_PROBE = P1 / "runs" / "stage5_temp_probe" / "provenance.json"
RESAMPLES = 10000


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fresh_items(sources=None, used=None, n=tp.N_PER_SOURCE):
    used = set(json.loads(FIRST_PROBE.read_text())["item_ids"]) if used is None else set(used)
    out = []
    for src, path in (sources or tp.SOURCES).items():
        rows = [json.loads(l) for l in open(path)]
        if any(r["split"] != src for r in rows):
            raise SystemExit(f"{path} holds rows from another split")
        out += [dict(r, _source=src) for r in random.Random(f"{SEED}-{src}").sample([r for r in rows if r["id"] not in used], n)]
    return out


def generate(out):
    if (out / "completions.jsonl").exists():
        raise SystemExit(f"{out} already holds answers; refusing to generate again")
    plan_sha = sha(PLAN)  # taken before any answer exists
    os.environ.setdefault("VLLM_USE_FLASHINFER_SAMPLER", "0")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from vllm import LLM, SamplingParams
    from vllm.lora.request import LoRARequest
    items = fresh_items()
    rank = int(json.loads((tp.ADAPTER / "adapter_config.json").read_text()).get("r", 16))
    llm = LLM(model=tp.MODEL, max_model_len=2048, gpu_memory_utilization=0.85, enable_lora=True,
              max_lora_rank=next(x for x in (8, 16, 32, 64, 128) if x >= rank), seed=SEED)
    lora = LoRARequest("sft_3b", 1, str(tp.ADAPTER))
    out.mkdir(parents=True, exist_ok=True)
    (out / "provenance.json").write_text(json.dumps({
        "plan_sha256_before_generation": plan_sha, "model": tp.MODEL, "adapter_sha256": sha(tp.ADAPTER / "adapter_model.safetensors"),
        "seed": SEED, "temps": tp.TEMPS, "G": tp.G, "max_tokens": tp.MAX_TOKENS, "item_ids": [i["id"] for i in items],
        "source_sha256": {k: sha(p) for k, p in tp.SOURCES.items()}}, indent=1))
    with open(out / "completions.jsonl", "w") as f:
        for t in tp.TEMPS:
            jobs = [(it, g) for it in items for g in range(tp.G)]
            seeds = [int(hashlib.sha256(f"{SEED}|{it['id']}|{t}|{g}".encode()).hexdigest()[:8], 16) for it, g in jobs]
            res = llm.chat([it["prompt"] for it, _ in jobs],
                           [SamplingParams(temperature=t, max_tokens=tp.MAX_TOKENS, seed=s) for s in seeds], lora_request=lora)
            for (it, g), r in zip(jobs, res):
                f.write(json.dumps({"item_id": it["id"], "source": it["_source"], "family_id": it["family_id"], "temperature": t, "g": g,
                                    "finish_reason": r.outputs[0].finish_reason, "completion": r.outputs[0].text}) + "\n")


def top_minus_mean(rows, f):
    best = max(r["reward"] for r in rows)
    return st.mean(f(r) for r in rows if r["reward"] == best) - st.mean(f(r) for r in rows)


def family_ci(pairs, resamples=RESAMPLES):
    """95% interval of the mean of (family, value) pairs, resampling whole families."""
    by = collections.defaultdict(list)
    for fam, x in pairs:
        by[fam].append(x)
    fams, rng = sorted(by), random.Random(SEED)
    sums = {k: (sum(v), len(v)) for k, v in by.items()}
    means = []
    for _ in range(resamples):
        pick = [sums[k] for k in rng.choices(fams, k=len(fams))]
        means.append(sum(a for a, _ in pick) / sum(n for _, n in pick))
    means.sort()
    return means[int(0.025 * resamples)], means[int(0.975 * resamples) - 1]


def evaluate(rows):
    """rows: scored answers at ONE temperature. Returns the five conditions of RUN2_PLAN.md section 2."""
    groups = collections.defaultdict(list)
    for r in rows:
        groups[(r["source"], r["item_id"])].append(r)
    hard = [g for (s, _), g in groups.items() if s == "train_hardneg"]
    res = {}
    spread = {s: [len({r["reward"] for r in g}) > 1 for (x, _), g in groups.items() if x == s] for s in ("train", "train_hardneg")}
    res["1 spread"] = (all(v and st.mean(v) >= 0.75 for v in spread.values()), {s: f"{sum(v)}/{len(v)}" for s, v in spread.items()})

    top = beaten = tied = 0
    for g in groups.values():
        p, q = [r["reward"] for r in g if r["passed"]], [r["reward"] for r in g if not r["passed"]]
        if p:
            beaten += bool(q) and max(q) > min(p)
            tied += bool(q) and max(q) == min(p)
            top += not q or max(q) < min(p)
    n = top + beaten + tied
    res["2 passes rank first"] = (n > 0 and beaten == 0 and tied <= 0.05 * n, {"alone on top": f"{top}/{n}", "tied": tied, "beaten": beaten})

    nopass = [g for g in hard if not any(r["passed"] for r in g)]
    det, ok = {"groups": len(nopass)}, bool(nopass)
    for name, f, sign in (("false flags", lambda r: r["fp"], -1), ("missed", lambda r: r["fn"], -1), ("right revision", lambda r: float(r["revision_correct"]), 1)):
        if not nopass:
            break
        pairs = [(g[0]["family_id"], top_minus_mean(g, f)) for g in nopass]
        lo, hi = family_ci(pairs)
        ok &= lo > 0 if sign > 0 else hi < 0
        det[name] = f"{st.mean(x for _, x in pairs):+.3f} [{lo:+.3f}, {hi:+.3f}]"
    res["3 better failures rank higher"] = (ok, det)

    fav = []
    for g in hard:
        a, b = [r["reward"] for r in g if r["revision_correct"]], [r["reward"] for r in g if not r["revision_correct"]]
        if a and b:
            fav.append(st.mean(a) > st.mean(b))
    res["4 right revision favoured"] = (bool(fav) and st.mean(fav) >= 0.80, f"{sum(fav)}/{len(fav)}")

    w = [r for g in hard for r in g if r["revision_correct"]]
    tpn, fpn = sum(r["tp"] for r in w), sum(r["fp"] for r in w)
    res["5 flagging still pays"] = (tpn > fpn, f"{tpn}/{tpn + fpn}")
    info = {s: f"{sum(not any(r['passed'] for r in g) for (x, _), g in groups.items() if x == s)}/{sum(x == s for x, _ in groups)}" for s in spread}
    return res, info


def decide(clears):
    return 0.9 if clears.get(0.9) else 0.7 if clears.get(0.7) else None


def grade(out):
    import grader
    import reward
    prov = json.loads((out / "provenance.json").read_text())
    if sha(PLAN) != prov["plan_sha256_before_generation"]:
        raise SystemExit("RUN2_PLAN.md changed after generation; refusing to grade against an edited rule")
    truth = {r["id"]: r["truth"] for p in tp.SOURCES.values() for r in map(json.loads, open(p))}
    rows = []
    for l in open(out / "completions.jsonl"):
        c = json.loads(l)
        s = reward.score(c["completion"], truth[c["item_id"]], reward_version="v2")
        rows.append({**{k: v for k, v in c.items() if k != "completion"}, **{k: s[k] for k in (
            "reward", "passed", "parse_ok", "revision_correct", "clause_correct", "tp", "fp", "fn", "reward_version", "pricing_hash", "grader_hash")}})
    (out / "scored.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    used = set(json.loads(FIRST_PROBE.read_text())["item_ids"])
    print(f"plan sha256 {prov['plan_sha256_before_generation'][:12]} (unchanged since before generation); grader {grader.GRADER_VERSION}")
    print(f"answers {len(rows)}; prompts reused from the first probe {len(used & set(prov['item_ids']))}; unparsed {sum(not r['parse_ok'] for r in rows)}; hit length limit {sum(r['finish_reason'] == 'length' for r in rows)}")
    clears, report = {}, {}
    for t in tp.TEMPS:
        res, info = evaluate([r for r in rows if r["temperature"] == t])
        clears[t] = all(ok for ok, _ in res.values())
        report[str(t)] = {"clears": clears[t], "conditions": {k: {"met": bool(ok), "detail": d} for k, (ok, d) in res.items()}, "groups with no pass (not a gate)": info}
        print(f"\nTemperature {t}: {'CLEARS' if clears[t] else 'DOES NOT CLEAR'}")
        for k, (ok, d) in res.items():
            print(f"  {'met ' if ok else 'FAIL'} {k}: {d}")
        print(f"  groups with no pass, not a gate: {info}")
    d = decide(clears)
    print(f"\nDECISION: {'train at ' + str(d) if d else 'stop and report'}")
    (out / "result.json").write_text(json.dumps({"decision": d, "tested_items": len(prov["item_ids"]), "families": {s: len({r['family_id'] for r in rows if r['source'] == s}) for s in tp.SOURCES}, "by_temperature": report, **prov}, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["generate", "grade"])
    ap.add_argument("--out", default="runs/stage5_ranking_check")
    a = ap.parse_args()
    o = Path(a.out) if Path(a.out).is_absolute() else P1 / a.out
    generate(o) if a.cmd == "generate" else grade(o)
