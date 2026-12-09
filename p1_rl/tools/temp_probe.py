"""Stage 5 temperature probe: group signal under reward v2 at the SFT start, by temperature.

Samples G completions per prompt from the SFT 3B adapter, the same start as GRPO run 2, at each
temperature, for N train prompts and N hard-negative prompts. Generation finishes and is written
to disk first; grading runs afterwards (offline grading rule). Reads train and train_hardneg
only. Never dev or held-out.

Usage:
  python tools/temp_probe.py generate --out runs/stage5_temp_probe
  python tools/temp_probe.py grade --out runs/stage5_temp_probe
"""
import argparse
import collections
import hashlib
import json
import os
import random
import statistics
import sys
from pathlib import Path

P1 = Path(__file__).resolve().parents[1]
REPO = P1.parent
sys.path.insert(0, str(P1))

SEED = 20261123
TEMPS = (0.7, 0.9)
G = 8
N_PER_SOURCE = 64
MAX_TOKENS = 512  # = GRPO max_completion_length
MODEL = "Qwen/Qwen2.5-3B-Instruct"
ADAPTER = REPO / "checkpoints" / "sft_3b"
SOURCES = {"train": P1 / "splits" / "train.jsonl", "train_hardneg": P1 / "splits" / "train_hardneg.jsonl"}


def load_items():
    out = []
    for src, path in SOURCES.items():
        rows = [json.loads(l) for l in open(path)]
        assert all(r["split"] == src for r in rows), f"{path} holds rows from another split"
        r = random.Random(f"{SEED}-{src}")
        out += [dict(row, _source=src) for row in r.sample(rows, N_PER_SOURCE)]
    return out


def seed_for(item_id, temp, g):
    return int(hashlib.sha256(f"{SEED}|{item_id}|{temp}|{g}".encode()).hexdigest()[:8], 16)


def generate(out):
    os.environ.setdefault("VLLM_USE_FLASHINFER_SAMPLER", "0")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from vllm import LLM, SamplingParams
    from vllm.lora.request import LoRARequest

    rank = int(json.loads((ADAPTER / "adapter_config.json").read_text()).get("r", 16))
    llm = LLM(model=MODEL, max_model_len=2048, gpu_memory_utilization=0.85, enable_lora=True,
              max_lora_rank=next(x for x in (8, 16, 32, 64, 128) if x >= rank), seed=SEED)
    lora = LoRARequest("sft_3b", 1, str(ADAPTER))
    items = load_items()
    out.mkdir(parents=True, exist_ok=True)
    adapter_sha = hashlib.sha256((ADAPTER / "adapter_model.safetensors").read_bytes()).hexdigest()
    with open(out / "completions.jsonl", "w") as f:
        for t in TEMPS:
            msgs, params, keys = [], [], []
            for it in items:
                for g in range(G):
                    msgs.append(it["prompt"])
                    params.append(SamplingParams(temperature=t, max_tokens=MAX_TOKENS, seed=seed_for(it["id"], t, g)))
                    keys.append((it, g))
            res = llm.chat(msgs, params, lora_request=lora, use_tqdm=True)
            for (it, g), r in zip(keys, res):
                o = r.outputs[0]
                f.write(json.dumps({"item_id": it["id"], "source": it["_source"], "case_type": it["case_type"],
                                    "hn_kind": it["meta"].get("hn_kind"), "near_limit": it["meta"].get("near_limit"),
                                    "temperature": t, "g": g, "finish_reason": o.finish_reason,
                                    "completion": o.text}) + "\n")
    (out / "provenance.json").write_text(json.dumps({
        "model": MODEL, "adapter": str(ADAPTER), "adapter_sha256": adapter_sha, "seed": SEED,
        "temps": TEMPS, "G": G, "n_per_source": N_PER_SOURCE, "max_tokens": MAX_TOKENS,
        "item_ids": [it["id"] for it in items],
        "source_sha256": {k: hashlib.sha256(Path(p).read_bytes()).hexdigest() for k, p in SOURCES.items()},
    }, indent=1))


def grade(out):
    import reward
    truth = {}
    for src, path in SOURCES.items():
        for l in open(path):
            r = json.loads(l)
            truth[r["id"]] = r["truth"]
    rows = []
    for l in open(out / "completions.jsonl"):
        c = json.loads(l)
        s = reward.score(c["completion"], truth[c["item_id"]], reward_version="v2")
        rows.append({**c, **{k: s[k] for k in ("reward", "passed", "parse_ok", "revision_correct", "tp", "fp")},
                     "reward_version": s["reward_version"], "pricing_hash": s["pricing_hash"],
                     "grader_hash": s["grader_hash"]})
    with open(out / "scored.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps({k: v for k, v in r.items() if k != "completion"}) + "\n")

    def table(label, key):
        print(f"\n{label}  (groups of {G}; reward v2; nothing excluded)")
        print("temp  slice                          groups  zero-var       no-pass        mean_v2  flags/rec  rev_acc  pass")
        cells = collections.defaultdict(list)
        for r in rows:
            cells[(r["temperature"], key(r))].append(r)
        for (t, k), rs in sorted(cells.items(), key=lambda x: (str(x[0][1]), x[0][0])):
            grp = collections.defaultdict(list)
            for r in rs:
                grp[r["item_id"]].append(r)
            n = len(grp)
            zv = sum(1 for g in grp.values() if len({x["reward"] for x in g}) == 1)
            np_ = sum(1 for g in grp.values() if not any(x["passed"] for x in g))
            print(f"{t:.1f}   {str(k):30s} {n:5d}   {zv:3d} = {100*zv/n:5.1f}%   {np_:3d} = {100*np_/n:5.1f}%   "
                  f"{statistics.mean(x['reward'] for x in rs):+6.3f}   {statistics.mean(x['tp']+x['fp'] for x in rs):5.2f}   "
                  f"{100*statistics.mean(x['revision_correct'] for x in rs):5.1f}%  {100*statistics.mean(x['passed'] for x in rs):5.1f}%")

    table("By source", lambda r: r["source"])
    table("Hard negatives by kind", lambda r: (r["hn_kind"], "near" if r["near_limit"] else "normal") if r["source"] == "train_hardneg" else "train")
    print(f"\nparse failures: {sum(not r['parse_ok'] for r in rows)}/{len(rows)}; "
          f"length stops: {sum(r['finish_reason'] == 'length' for r in rows)}/{len(rows)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["generate", "grade"])
    ap.add_argument("--out", default="runs/stage5_temp_probe")
    a = ap.parse_args()
    out = Path(a.out)
    if not out.is_absolute():
        out = P1 / out
    generate(out) if a.cmd == "generate" else grade(out)
