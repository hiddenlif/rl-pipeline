"""Frozen evaluation harness for Project 1 (contract: TASK_SPEC.md).

Subcommands:  generate | grade | summary | compare | freeze

* generate -- decodes only. Never grades. Writes completions.jsonl + provenance.json.
* grade    -- offline, after generation has finished. Calls reward.score as-is.
* summary  -- every figure states its denominator; parse failures are failures.
* compare  -- paired B-vs-A comparison on identical items, same split, same grader.
* freeze   -- records the held-out split / harness / grader hashes in FROZEN.json.
             reward.py (pricing) is deliberately not frozen: it changes between runs.

Rules this file enforces (CLAUDE.md): held-out data is touched only here; grading
is offline; every score carries provenance; comparisons are paired.

The vllm import is lazy: the `fake` backend and the tests never import it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

HARNESS_VERSION = "1.1.0"  # 1.1.0: --quantization (7B on a 16 GB card)
REWARD_VERSION = "v1"
BOOTSTRAP_RESAMPLES = 10_000
BOOTSTRAP_SEED = 20240611

_THIS = Path(__file__).resolve()
P1_DIR = _THIS.parent  # the "repo root" for splits/ and FROZEN.json; tests override via p1_dir args
sys.path.insert(0, str(P1_DIR))
import reward  # noqa: E402  (the grader, used as-is)


class HarnessError(Exception):
    """A refusal or a precondition failure. The CLI prints it and exits 2."""


# ---------------------------------------------------------------- small utils

def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_jsonl(path) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_jsonl(path, rows) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")


def write_json(path, obj) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def split_path(p1_dir: Path, split: str) -> Path:
    return Path(p1_dir) / "splits" / f"{split}.jsonl"


def derive_seed(base_seed: int, item_id: str, decode: str, sample_idx: int) -> int:
    h = hashlib.sha256(f"{base_seed}|{item_id}|{decode}|{sample_idx}".encode()).digest()
    return int.from_bytes(h[:4], "big") % (2**31 - 1)


def make_attempt_id(run_name: str, item_id: str, decode: str, sample_idx: int) -> str:
    return hashlib.sha256(f"{run_name}|{item_id}|{decode}|{sample_idx}".encode()).hexdigest()[:16]


# ---------------------------------------------------------------- freeze + guard

def _frozen_paths(p1_dir: Path) -> dict[str, Path]:
    p1_dir = Path(p1_dir)
    return {
        "heldout_sha256": split_path(p1_dir, "heldout"),
        "eval_harness_sha256": p1_dir / "eval_harness.py",
        "grader_sha256": p1_dir / "grader.py",
    }


def freeze(p1_dir: Path = P1_DIR) -> Path:
    p1_dir = Path(p1_dir)
    out = p1_dir / "FROZEN.json"
    if out.exists():
        raise HarnessError(f"{out} already exists. Unfreezing is a manual, logged decision; "
                           "there is no --force.")
    hashes = {}
    for key, path in _frozen_paths(p1_dir).items():
        if not path.exists():
            raise HarnessError(f"cannot freeze: {path} does not exist")
        hashes[key] = sha256_file(path)
    hashes["frozen_at_utc"] = utc_now()
    hashes["harness_version"] = HARNESS_VERSION
    write_json(out, hashes)
    return out


def check_heldout_guard(p1_dir: Path = P1_DIR) -> None:
    p1_dir = Path(p1_dir)
    frozen = p1_dir / "FROZEN.json"
    if not frozen.exists():
        raise HarnessError("--split heldout refused: FROZEN.json does not exist. "
                           "Run `eval_harness.py freeze` first.")
    rec = json.loads(frozen.read_text(encoding="utf-8"))
    bad = []
    for key, path in _frozen_paths(p1_dir).items():
        if not path.exists():
            bad.append(f"{path.name}: missing")
        elif sha256_file(path) != rec.get(key):
            bad.append(f"{path.name}: sha256 does not match FROZEN.json")
    if bad:
        raise HarnessError("--split heldout refused: frozen files changed (" + "; ".join(bad) + ")")


# ---------------------------------------------------------------- provenance helpers

def resolve_model_revision(model: str, allow_network: bool) -> dict:
    """Resolved commit hash of the model. Order: local snapshot path, HF cache refs/main,
    then huggingface_hub (network, only when allow_network)."""
    p = Path(model)
    if p.exists():
        if p.parent.name == "snapshots":
            return {"revision": p.name, "source": "local snapshot dir"}
        return {"revision": None, "source": "local path (no revision recorded)"}
    try:
        from huggingface_hub import constants
        cache = Path(constants.HF_HUB_CACHE)
    except Exception:
        cache = Path.home() / ".cache" / "huggingface" / "hub"
    ref = cache / ("models--" + model.replace("/", "--")) / "refs" / "main"
    if ref.exists():
        return {"revision": ref.read_text().strip(), "source": "hf cache refs/main"}
    if allow_network:
        try:
            from huggingface_hub import HfApi
            return {"revision": HfApi().model_info(model).sha, "source": "huggingface_hub"}
        except Exception as e:  # pragma: no cover
            return {"revision": None, "source": f"unresolved ({type(e).__name__})"}
    return {"revision": None, "source": "unresolved (not in cache)"}


def adapter_info(adapter: str | None) -> dict | None:
    if not adapter:
        return None
    d = Path(adapter)
    for name in ("adapter_model.safetensors", "adapter_model.bin"):
        if (d / name).exists():
            return {"path": str(adapter), "weights_file": name, "weights_sha256": sha256_file(d / name)}
    raise HarnessError(f"no adapter_model.safetensors or adapter_model.bin in {adapter}")


# FlashInfer's top-k/top-p sampler JIT-compiles a kernel on first use, which needs nvcc.
# This machine deliberately has no CUDA toolkit (PyTorch ships its own runtime), so the
# vLLM backend uses vLLM's PyTorch sampler instead. Recorded in provenance.
VLLM_ENV = {"VLLM_USE_FLASHINFER_SAMPLER": "0"}


def lib_versions() -> dict:
    from importlib import metadata
    out = {}
    for name in ("vllm", "torch", "transformers"):
        try:
            out[name] = metadata.version(name)
        except Exception:
            out[name] = None
    out["vllm_env"] = {k: os.environ.get(k) for k in VLLM_ENV}
    return out


# ---------------------------------------------------------------- backends

class FakeBackend:
    """Test backend. `source` is a callable (item, decode, sample_idx, seed) -> str or
    -> (text, finish_reason), or a dict / JSONL path keyed by item_id (+ optional decode,
    sample_idx). Most specific match wins; a missing completion is an error."""

    def __init__(self, source):
        self.fn = None
        self.map = {}
        if callable(source):
            self.fn = source
            return
        rows = source if isinstance(source, list) else read_jsonl(source)
        for r in rows:
            self.map[(r["item_id"], r.get("decode"), r.get("sample_idx"))] = (
                r["completion"], r.get("finish_reason", "stop"))

    def complete(self, item, decode, sample_idx, seed, temperature, max_tokens):
        if self.fn is not None:
            res = self.fn(item, decode, sample_idx, seed)
        else:
            iid = item["id"]
            for key in ((iid, decode, sample_idx), (iid, decode, None), (iid, None, None)):
                if key in self.map:
                    res = self.map[key]
                    break
            else:
                raise HarnessError(f"fake backend has no completion for {iid} {decode} {sample_idx}")
        text, finish = res if isinstance(res, tuple) else (res, "stop")
        return {"completion": text, "finish_reason": finish,
                "n_output_tokens": len(text.split())}  # whitespace proxy, fake only


class VLLMBackend:
    def __init__(self, model: str, adapter: str | None, quantization: str | None = None):
        for k, v in VLLM_ENV.items():
            os.environ.setdefault(k, v)
        from vllm import LLM  # lazy: never imported by the fake backend or tests
        from vllm.lora.request import LoRARequest
        kwargs = dict(model=model, max_model_len=4096, gpu_memory_utilization=0.85)
        if quantization:
            # 7B in bf16 (15.2 GB) does not fit the 16 GB card. "bitsandbytes" loads the
            # base in 4-bit NF4, the same base a QLoRA SFT adapter was trained against.
            kwargs["quantization"] = quantization
        self.lora = None
        if adapter:
            kwargs["enable_lora"] = True
            rank = 16
            cfg = Path(adapter) / "adapter_config.json"
            if cfg.exists():
                rank = int(json.loads(cfg.read_text()).get("r", 16))
            kwargs["max_lora_rank"] = next(r for r in (8, 16, 32, 64, 128, 256, 320, 512) if r >= rank)
            self.lora = LoRARequest("adapter", 1, str(adapter))
        self.llm = LLM(**kwargs)

    def batch(self, requests, temperature, max_tokens):
        """requests: list of (messages, decode, seed). One llm.chat call over all of them."""
        from vllm import SamplingParams
        params = [SamplingParams(temperature=0.0 if dec == "greedy" else temperature,
                                 max_tokens=max_tokens, seed=seed)
                  for _, dec, seed in requests]
        outs = self.llm.chat([m for m, _, _ in requests], params, lora_request=self.lora,
                             use_tqdm=True)
        res = []
        for o in outs:
            c = o.outputs[0]
            res.append({"completion": c.text, "finish_reason": c.finish_reason,
                        "n_output_tokens": len(c.token_ids)})
        return res


# ---------------------------------------------------------------- generate

def run_generate(*, model, split, out, k=4, temperature=0.2, seed=1234, max_tokens=768,
                 limit=None, backend="vllm", adapter=None, quantization=None, fake_source=None,
                 p1_dir: Path = P1_DIR, cli_args: dict | None = None) -> Path:
    p1_dir = Path(p1_dir)
    if k < 1:
        raise HarnessError("--k must be >= 1")
    if split == "heldout":
        check_heldout_guard(p1_dir)
    sp = split_path(p1_dir, split)
    if not sp.exists():
        raise HarnessError(f"split file not found: {sp}")
    out = Path(out)
    if (out / "completions.jsonl").exists():
        raise HarnessError(f"{out}/completions.jsonl already exists; use a new run name")
    items = read_jsonl(sp)
    if limit is not None:
        items = items[:limit]
    run_name = out.name

    plan = []  # (item, decode, sample_idx, seed)
    for it in items:
        plan.append((it, "greedy", 0, derive_seed(seed, it["id"], "greedy", 0)))
        for j in range(k):
            plan.append((it, "sampled", j, derive_seed(seed, it["id"], "sampled", j)))

    if backend == "fake":
        be = FakeBackend(fake_source)
        results = [be.complete(it, dec, j, sd, temperature, max_tokens) for it, dec, j, sd in plan]
    elif backend == "vllm":
        be = VLLMBackend(model, adapter, quantization)
        results = be.batch([(it["prompt"], dec, sd) for it, dec, j, sd in plan], temperature, max_tokens)
    else:
        raise HarnessError(f"unknown backend {backend}")

    rows = []
    for (it, dec, j, sd), r in zip(plan, results):
        rows.append({
            "attempt_id": make_attempt_id(run_name, it["id"], dec, j),
            "item_id": it["id"], "family_id": it["family_id"], "case_type": it["case_type"],
            "decode": dec, "sample_idx": j, "seed": sd,
            "temperature": 0.0 if dec == "greedy" else temperature,
            "completion": r["completion"], "finish_reason": r["finish_reason"],
            "n_output_tokens": r["n_output_tokens"],
        })

    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "completions.jsonl", rows)
    prov = {
        "run_name": run_name,
        "model": model,
        "model_revision": resolve_model_revision(model, allow_network=(backend == "vllm")),
        "adapter": adapter_info(adapter),
        "quantization": quantization,
        "split": {"name": split, "path": f"splits/{split}.jsonl", "sha256": sha256_file(sp),
                  "n_items": len(items), "limit": limit,
                  "item_ids_sha256": hashlib.sha256("\n".join(i["id"] for i in items).encode()).hexdigest()},
        "k": k, "temperature": temperature, "seed": seed, "max_tokens": max_tokens,
        "backend": backend,
        "harness": {"version": HARNESS_VERSION, "sha256": sha256_file(_THIS)},
        "grader": {"version": reward.GRADER_VERSION, "hash": reward.GRADER_HASH},
        "libraries": lib_versions(),
        "cli_args": cli_args or {},
        "generated_at_utc": utc_now(),
    }
    write_json(out / "provenance.json", prov)
    return out


# ---------------------------------------------------------------- grade

def _load_run(run_dir) -> dict:
    run_dir = Path(run_dir)
    pp = run_dir / "provenance.json"
    if not pp.exists():
        raise HarnessError(f"{run_dir}: provenance.json missing")
    return json.loads(pp.read_text(encoding="utf-8"))


def run_grade(run_dir, p1_dir: Path = P1_DIR) -> dict:
    run_dir, p1_dir = Path(run_dir), Path(p1_dir)
    prov = _load_run(run_dir)
    cp = run_dir / "completions.jsonl"
    if not cp.exists():
        raise HarnessError(f"{run_dir}: completions.jsonl missing")
    sp = p1_dir / prov["split"]["path"]
    if not sp.exists():
        raise HarnessError(f"split file not found: {sp}")
    if sha256_file(sp) != prov["split"]["sha256"]:
        raise HarnessError(f"{sp} changed since generation (sha256 differs from provenance)")
    items = read_jsonl(sp)
    if prov["split"].get("limit") is not None:
        items = items[: prov["split"]["limit"]]
    by_id = {it["id"]: it for it in items}
    rows = read_jsonl(cp)

    # completeness: a lost or duplicated attempt is an error, never silently dropped
    k = prov["k"]
    expected = {(it["id"], "greedy", 0) for it in items}
    expected |= {(it["id"], "sampled", j) for it in items for j in range(k)}
    seen = [(r["item_id"], r["decode"], r["sample_idx"]) for r in rows]
    if len(seen) != len(set(seen)):
        raise HarnessError("duplicate attempts in completions.jsonl")
    if set(seen) != expected:
        raise HarnessError(f"attempt set mismatch: {len(expected - set(seen))} missing, "
                           f"{len(set(seen) - expected)} unexpected")

    scored = []
    for r in rows:
        s = reward.score(r["completion"], by_id[r["item_id"]]["truth"], reward_version=REWARD_VERSION)
        scored.append({**r, **s})
    write_jsonl(run_dir / "scored.jsonl", scored)
    summ = compute_summary(scored, prov)
    write_json(run_dir / "summary.json", summ)
    return summ


# ---------------------------------------------------------------- statistics

def wilson(successes: int, n: int, z: float = 1.959963984540054):
    if n == 0:
        return None
    p = successes / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, centre - half), min(1.0, centre + half)]


def mcnemar_exact(b: int, c: int) -> float:
    """Exact two-sided McNemar p: binomial(n=b+c, 0.5) on the discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1))
    return min(1.0, 2 * tail / 2**n)


def _ratio(num, den):
    return num / den if den else None


def paired_bootstrap(arrays: dict, stat_fns: dict, n_items: int,
                     resamples: int = BOOTSTRAP_RESAMPLES, seed: int = BOOTSTRAP_SEED) -> dict:
    """Item-level paired bootstrap. The same resampled index list is applied to every
    array in every statistic, so A and B (and all statistics) share one resampling.
    arrays: name -> list per item. stat_fns: name -> f(idx, arrays) -> float|None
    (the B-minus-A difference). Resamples where a statistic is undefined are skipped
    for that statistic and counted."""
    rng = random.Random(seed)
    draws = {name: [] for name in stat_fns}
    skipped = {name: 0 for name in stat_fns}
    rng_range = range(n_items)
    for _ in range(resamples):
        idx = rng.choices(rng_range, k=n_items)
        for name, fn in stat_fns.items():
            v = fn(idx, arrays)
            if v is None:
                skipped[name] += 1
            else:
                draws[name].append(v)
    out = {}
    for name, d in draws.items():
        d.sort()
        if not d:
            out[name] = {"ci95": None, "skipped_resamples": skipped[name]}
            continue
        lo = d[int(0.025 * len(d))]
        hi = d[min(len(d) - 1, math.ceil(0.975 * len(d)) - 1)]
        out[name] = {"ci95": [lo, hi], "skipped_resamples": skipped[name], "resamples": resamples}
    return out


# ---------------------------------------------------------------- summary

def _greedy_metrics(g_rows: list[dict]) -> dict:
    n = len(g_rows)
    passed = sum(r["passed"] for r in g_rows)
    tp = sum(r["tp"] for r in g_rows)
    fp = sum(r["fp"] for r in g_rows)
    fn = sum(r["fn"] for r in g_rows)
    n_true = sum(r["n_violations"] for r in g_rows)
    rev = sum(r["revision_correct"] for r in g_rows)
    cla = sum(r["clause_correct"] for r in g_rows)
    pf = sum(not r["parse_ok"] for r in g_rows)
    return {
        "n_items": n,
        "pass": {"count": passed, "denominator": n, "rate": _ratio(passed, n), "wilson95": wilson(passed, n)},
        "flag_precision": {"tp": tp, "tp_plus_fp": tp + fp, "value": _ratio(tp, tp + fp)},
        "flag_recall": {"tp": tp, "tp_plus_fn": tp + fn, "value": _ratio(tp, tp + fn)},
        "mean_flags_raised_per_record": {"flags": tp + fp, "records": n, "value": _ratio(tp + fp, n)},
        "mean_true_violations_per_record": {"violations": n_true, "records": n, "value": _ratio(n_true, n)},
        "revision_accuracy": {"correct": rev, "denominator": n, "rate": _ratio(rev, n)},
        "clause_accuracy": {"correct": cla, "denominator": n, "rate": _ratio(cla, n)},
        "parse_failure_rate": {"failures": pf, "denominator": n, "rate": _ratio(pf, n)},
        "invented_flags": {"count": sum(r["invented"] for r in g_rows), "flags_raised": tp + fp},
    }


def compute_summary(scored: list[dict], prov: dict) -> dict:
    g_rows = [r for r in scored if r["decode"] == "greedy"]
    s_rows = [r for r in scored if r["decode"] == "sampled"]
    k = prov["k"]
    by_item: dict[str, list[dict]] = {}
    for r in s_rows:
        by_item.setdefault(r["item_id"], []).append(r)
    n_items = len(g_rows)
    at_k = sum(any(x["passed"] for x in v) for v in by_item.values())
    all_k = sum(all(x["passed"] for x in v) for v in by_item.values())
    s_pass = sum(r["passed"] for r in s_rows)
    s_pf = sum(not r["parse_ok"] for r in s_rows)
    truncated = sum(r["finish_reason"] == "length" for r in scored)

    groups = {}
    for field in ("case_type", "family_id"):
        keys = sorted({r[field] for r in g_rows})
        groups[field] = {key: _greedy_metrics([r for r in g_rows if r[field] == key]) for key in keys}

    graders = {(r["grader_version"], r["grader_hash"]) for r in scored}
    if len(graders) != 1:
        raise HarnessError("scored.jsonl mixes grader versions")
    gv, gh = graders.pop()
    return {
        "provenance": {
            "run_name": prov["run_name"], "model": prov["model"],
            "model_revision": prov["model_revision"]["revision"],
            "adapter_weights_sha256": (prov["adapter"] or {}).get("weights_sha256"),
            "split": prov["split"]["name"], "split_sha256": prov["split"]["sha256"],
            "seed": prov["seed"], "k": k, "temperature": prov["temperature"],
            "harness_version": prov["harness"]["version"], "harness_sha256": prov["harness"]["sha256"],
            "grader_version": gv, "grader_hash": gh, "reward_version_graded": REWARD_VERSION,
            "container_image_digest": None,
        },
        "denominators": {
            "items": n_items, "greedy_attempts": len(g_rows), "sampled_attempts": len(s_rows),
            "excluded": "nothing: parse failures count as failures; no attempt is dropped",
        },
        "greedy": _greedy_metrics(g_rows),
        "sampled": {
            "k": k,
            "mean_pass": {"count": s_pass, "denominator": len(s_rows), "rate": _ratio(s_pass, len(s_rows))},
            "pass_at_k": {"items_with_any_pass": at_k, "denominator": len(by_item),
                          "rate": _ratio(at_k, len(by_item))},
            "pass_pow_k": {"items_with_all_pass": all_k, "denominator": len(by_item),
                           "rate": _ratio(all_k, len(by_item))},
            "parse_failure_rate": {"failures": s_pf, "denominator": len(s_rows),
                                   "rate": _ratio(s_pf, len(s_rows))},
        },
        "truncated_attempts": {"count": truncated, "denominator": len(scored),
                               "rate": _ratio(truncated, len(scored))},
        "by_case_type": groups["case_type"],
        "by_family_id": groups["family_id"],
    }


def _pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def _ci(ci):
    return "n/a" if not ci else f"[{100 * ci[0]:.1f}%, {100 * ci[1]:.1f}%]"


def _metric_row(label, m):
    p, pr, rc = m["pass"], m["flag_precision"], m["flag_recall"]
    return (f"| {label} | {m['n_items']} | {p['count']}/{p['denominator']} = {_pct(p['rate'])} {_ci(p['wilson95'])} "
            f"| {pr['tp']}/{pr['tp_plus_fp']} = {_pct(pr['value'])} "
            f"| {rc['tp']}/{rc['tp_plus_fn']} = {_pct(rc['value'])} "
            f"| {m['revision_accuracy']['correct']}/{m['revision_accuracy']['denominator']} "
            f"| {m['clause_accuracy']['correct']}/{m['clause_accuracy']['denominator']} "
            f"| {m['parse_failure_rate']['failures']}/{m['parse_failure_rate']['denominator']} "
            f"| {m['invented_flags']['count']} |")


def summary_markdown(s: dict) -> str:
    p, g, sm = s["provenance"], s["greedy"], s["sampled"]
    L = [f"# Run summary: {p['run_name']}", "",
         f"- Model: `{p['model']}` revision `{p['model_revision']}`; adapter sha256 `{p['adapter_weights_sha256']}`",
         f"- Split: {p['split']} (sha256 `{p['split_sha256'][:16]}...`); seed {p['seed']}; k={p['k']}; "
         f"temperature {p['temperature']}",
         f"- Harness {p['harness_version']}; grader {p['grader_version']} (`{p['grader_hash'][:16]}...`); "
         f"reward {p['reward_version_graded']}",
         f"- Denominators: {s['denominators']['items']} items, {s['denominators']['greedy_attempts']} greedy "
         f"attempts, {s['denominators']['sampled_attempts']} sampled attempts. "
         f"Excluded: {s['denominators']['excluded']}.", "", "## Greedy", ""]
    gp = g["pass"]
    L += [f"- Pass rate: {gp['count']}/{gp['denominator']} = {_pct(gp['rate'])}, 95% Wilson {_ci(gp['wilson95'])}",
          f"- Flag precision: {g['flag_precision']['tp']}/{g['flag_precision']['tp_plus_fp']} = "
          f"{_pct(g['flag_precision']['value'])}",
          f"- Flag recall: {g['flag_recall']['tp']}/{g['flag_recall']['tp_plus_fn']} = "
          f"{_pct(g['flag_recall']['value'])}"]
    mf, mv = g["mean_flags_raised_per_record"], g["mean_true_violations_per_record"]
    L += [f"- Mean flags raised per record: {mf['flags']}/{mf['records']} = {mf['value']:.3f}; "
          f"mean true violations per record: {mv['violations']}/{mv['records']} = {mv['value']:.3f}",
          f"- Revision accuracy: {g['revision_accuracy']['correct']}/{g['revision_accuracy']['denominator']} = "
          f"{_pct(g['revision_accuracy']['rate'])}",
          f"- Clause accuracy: {g['clause_accuracy']['correct']}/{g['clause_accuracy']['denominator']} = "
          f"{_pct(g['clause_accuracy']['rate'])}",
          f"- Parse-failure rate: {g['parse_failure_rate']['failures']}/{g['parse_failure_rate']['denominator']} = "
          f"{_pct(g['parse_failure_rate']['rate'])}",
          f"- Invented flags: {g['invented_flags']['count']} of {g['invented_flags']['flags_raised']} flags raised",
          "", f"## Sampled (k={sm['k']})", "",
          f"- Mean pass rate: {sm['mean_pass']['count']}/{sm['mean_pass']['denominator']} = "
          f"{_pct(sm['mean_pass']['rate'])}",
          f"- pass@{sm['k']} (any of k passes): {sm['pass_at_k']['items_with_any_pass']}/"
          f"{sm['pass_at_k']['denominator']} items = {_pct(sm['pass_at_k']['rate'])}",
          f"- pass^{sm['k']} (all k pass): {sm['pass_pow_k']['items_with_all_pass']}/"
          f"{sm['pass_pow_k']['denominator']} items = {_pct(sm['pass_pow_k']['rate'])}",
          f"- Parse-failure rate: {sm['parse_failure_rate']['failures']}/{sm['parse_failure_rate']['denominator']} "
          f"= {_pct(sm['parse_failure_rate']['rate'])}",
          f"- Truncated (finish_reason=length), all attempts: {s['truncated_attempts']['count']}/"
          f"{s['truncated_attempts']['denominator']}", ""]
    head = ("| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok "
            "| parse fail | invented |\n|---|---|---|---|---|---|---|---|---|")
    L += ["## By case_type (greedy)", "", head]
    L += [_metric_row(k, v) for k, v in s["by_case_type"].items()]
    L += ["", "## By family_id (greedy)", "", head]
    L += [_metric_row(k, v) for k, v in s["by_family_id"].items()]
    return "\n".join(L) + "\n"


def run_summary(run_dir) -> dict:
    run_dir = Path(run_dir)
    sp = run_dir / "scored.jsonl"
    if not sp.exists():
        raise HarnessError(f"{run_dir}: scored.jsonl missing; run `grade` first")
    summ = compute_summary(read_jsonl(sp), _load_run(run_dir))
    write_json(run_dir / "summary.json", summ)
    (run_dir / "summary.md").write_text(summary_markdown(summ), encoding="utf-8", newline="\n")
    return summ


# ---------------------------------------------------------------- compare

def _load_scored_run(run_dir, p1_dir=None) -> dict:
    run_dir = Path(run_dir)
    prov = _load_run(run_dir)
    sp = run_dir / "scored.jsonl"
    if not sp.exists():
        raise HarnessError(f"{run_dir}: scored.jsonl missing; run `grade` first")
    rows = read_jsonl(sp)
    greedy = {r["item_id"]: r for r in rows if r["decode"] == "greedy"}
    sampled: dict[str, list] = {}
    for r in rows:
        if r["decode"] == "sampled":
            sampled.setdefault(r["item_id"], []).append(r)
    graders = {(r["grader_version"], r["grader_hash"]) for r in rows}
    if len(graders) != 1:
        raise HarnessError(f"{run_dir}: scored.jsonl mixes grader versions")
    return {"dir": str(run_dir), "name": prov["run_name"], "prov": prov, "greedy": greedy,
            "sampled": sampled, "grader": graders.pop()}


def _require_comparable(a: dict, b: dict, label_a: str, label_b: str) -> None:
    if set(a["greedy"]) != set(b["greedy"]):
        raise HarnessError(f"refusing to compare {label_a} and {label_b}: item sets differ "
                           f"({len(set(a['greedy']) ^ set(b['greedy']))} items in only one run)")
    if a["prov"]["split"]["sha256"] != b["prov"]["split"]["sha256"]:
        raise HarnessError(f"refusing to compare {label_a} and {label_b}: split file sha256 differs")
    if a["grader"] != b["grader"]:
        raise HarnessError(f"refusing to compare {label_a} and {label_b}: GRADER_VERSION/GRADER_HASH differ "
                           f"({a['grader'][0]} {a['grader'][1][:12]} vs {b['grader'][0]} {b['grader'][1][:12]})")


def run_compare(dir_a, dir_b, regression_ref=None, out=None,
                resamples: int = BOOTSTRAP_RESAMPLES, seed: int = BOOTSTRAP_SEED) -> dict:
    A, B = _load_scored_run(dir_a), _load_scored_run(dir_b)
    R = _load_scored_run(regression_ref) if regression_ref else A
    _require_comparable(A, B, "A", "B")
    _require_comparable(A, R, "A", "regression-ref")

    ids = sorted(A["greedy"])
    n = len(ids)
    ga, gb = [A["greedy"][i] for i in ids], [B["greedy"][i] for i in ids]
    pa = [int(r["passed"]) for r in ga]
    pb = [int(r["passed"]) for r in gb]
    to_pass = [i for i, x, y in zip(ids, pa, pb) if not x and y]
    to_fail = [i for i, x, y in zip(ids, pa, pb) if x and not y]
    both_pass = sum(1 for x, y in zip(pa, pb) if x and y)
    both_fail = sum(1 for x, y in zip(pa, pb) if not x and not y)

    arrays = {"pa": pa, "pb": pb,
              "tpa": [r["tp"] for r in ga], "fpa": [r["fp"] for r in ga],
              "tpb": [r["tp"] for r in gb], "fpb": [r["fp"] for r in gb]}
    kA, kB = A["prov"]["k"], B["prov"]["k"]
    pow_note = None
    if kA == kB and all(len(A["sampled"].get(i, [])) == kA == len(B["sampled"].get(i, [])) for i in ids):
        arrays["qa"] = [int(all(x["passed"] for x in A["sampled"][i])) for i in ids]
        arrays["qb"] = [int(all(x["passed"] for x in B["sampled"][i])) for i in ids]
    else:
        pow_note = f"pass^k not compared: k differs (A k={kA}, B k={kB})"

    def d_rate(ka, kb):
        return lambda idx, a: (sum(a[kb][i] for i in idx) - sum(a[ka][i] for i in idx)) / len(idx)

    def d_prec(idx, a):
        da = sum(a["tpa"][i] + a["fpa"][i] for i in idx)
        db = sum(a["tpb"][i] + a["fpb"][i] for i in idx)
        if da == 0 or db == 0:
            return None
        return sum(a["tpb"][i] for i in idx) / db - sum(a["tpa"][i] for i in idx) / da

    fns = {"greedy_pass": d_rate("pa", "pb"), "flag_precision": d_prec}
    if "qa" in arrays:
        fns["pass_pow_k"] = d_rate("qa", "qb")
    boot = paired_bootstrap(arrays, fns, n, resamples=resamples, seed=seed)

    def prec(g):
        tp, fp = sum(r["tp"] for r in g), sum(r["fp"] for r in g)
        return _ratio(tp, tp + fp)

    pt = {
        "greedy_pass": {"A": sum(pa) / n, "B": sum(pb) / n, "diff": (sum(pb) - sum(pa)) / n},
        "flag_precision": {"A": prec(ga), "B": prec(gb),
                           "diff": None if prec(ga) is None or prec(gb) is None else prec(gb) - prec(ga)},
    }
    if "qa" in arrays:
        pt["pass_pow_k"] = {"A": sum(arrays["qa"]) / n, "B": sum(arrays["qb"]) / n,
                            "diff": (sum(arrays["qb"]) - sum(arrays["qa"])) / n}
    for name in pt:
        pt[name].update(boot[name])

    # regression: items R passed on greedy that B fails
    r_passed = [i for i in ids if R["greedy"][i]["passed"]]
    reg = [{"item_id": i, "family_id": B["greedy"][i]["family_id"], "case_type": B["greedy"][i]["case_type"]}
           for i in r_passed if not B["greedy"][i]["passed"]]

    def tag(run):
        p = run["prov"]
        return {"run_name": p["run_name"], "model": p["model"], "model_revision": p["model_revision"]["revision"],
                "adapter_weights_sha256": (p["adapter"] or {}).get("weights_sha256"), "seed": p["seed"], "k": p["k"]}

    result = {
        "A": tag(A), "B": tag(B), "regression_ref": tag(R),
        "split": {"name": A["prov"]["split"]["name"], "sha256": A["prov"]["split"]["sha256"]},
        "grader": {"version": A["grader"][0], "hash": A["grader"][1]},
        "n_items": n, "excluded": "nothing; same item set in all runs",
        "greedy_pass_paired": {
            "flips_to_pass": len(to_pass), "flips_to_fail": len(to_fail),
            "both_pass": both_pass, "both_fail": both_fail,
            "net_change_points": 100 * (sum(pb) - sum(pa)) / n,
            "net_change_items": len(to_pass) - len(to_fail),
            "mcnemar_exact_p_two_sided": mcnemar_exact(len(to_pass), len(to_fail)),
            "flips_to_pass_ids": to_pass, "flips_to_fail_ids": to_fail,
        },
        "paired_bootstrap": {"resamples": resamples, "seed": seed, "metrics": pt, "note": pow_note},
        "regression_check": {
            "reference_run": R["prov"]["run_name"], "denominator_items_ref_passed": len(r_passed),
            "count_B_fails": len(reg), "items": reg,
        },
    }
    md = compare_markdown(result)
    if out is None:
        out = Path(dir_b) / f"compare_vs_{A['name']}.md"
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8", newline="\n")
    write_json(out.with_suffix(".json"), result)
    result["_markdown"] = md
    return result


def compare_markdown(r: dict) -> str:
    g, bs = r["greedy_pass_paired"], r["paired_bootstrap"]["metrics"]
    L = [f"# Paired comparison: B = {r['B']['run_name']} vs A = {r['A']['run_name']}", "",
         f"- A: `{r['A']['model']}` rev `{r['A']['model_revision']}` adapter `{r['A']['adapter_weights_sha256']}`",
         f"- B: `{r['B']['model']}` rev `{r['B']['model_revision']}` adapter `{r['B']['adapter_weights_sha256']}`",
         f"- Split {r['split']['name']} sha256 `{r['split']['sha256'][:16]}...`; grader {r['grader']['version']} "
         f"`{r['grader']['hash'][:16]}...`",
         f"- Denominator: {r['n_items']} items, identical in A and B. Excluded: {r['excluded']}.", "",
         "## Greedy pass (paired)", "",
         f"- Flips to pass (A fail, B pass): {g['flips_to_pass']}",
         f"- Flips to fail (A pass, B fail): {g['flips_to_fail']}",
         f"- Both pass: {g['both_pass']}; both fail: {g['both_fail']}",
         f"- Net change: {g['net_change_items']:+d} items = {g['net_change_points']:+.2f} points of {r['n_items']}",
         f"- McNemar exact two-sided p (discordant pairs b={g['flips_to_pass']}, c={g['flips_to_fail']}): "
         f"{g['mcnemar_exact_p_two_sided']:.6f}", "",
         f"## Paired bootstrap, B minus A ({r['paired_bootstrap']['resamples']} item-level resamples, "
         f"seed {r['paired_bootstrap']['seed']})", "",
         "| metric | A | B | diff | 95% CI of diff |", "|---|---|---|---|---|"]
    for name, m in bs.items():
        ci = "n/a" if not m["ci95"] else f"[{100 * m['ci95'][0]:+.2f}, {100 * m['ci95'][1]:+.2f}] points"
        d = "n/a" if m["diff"] is None else f"{100 * m['diff']:+.2f} points"
        L.append(f"| {name} | {_pct(m['A'])} | {_pct(m['B'])} | {d} | {ci} |")
    L.append("")
    L.append("Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.")
    if r["paired_bootstrap"]["note"]:
        L.append(r["paired_bootstrap"]["note"])
    rc = r["regression_check"]
    L += ["", f"## Regression check (reference run {rc['reference_run']})", "",
          f"Among {rc['denominator_items_ref_passed']} items the reference passed on greedy, "
          f"B fails {rc['count_B_fails']}."]
    if rc["items"]:
        L += ["", "| item_id | family_id | case_type |", "|---|---|---|"]
        L += [f"| {x['item_id']} | {x['family_id']} | {x['case_type']} |" for x in rc["items"]]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- CLI

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="eval_harness.py", description="Frozen evaluation harness (see TASK_SPEC.md).")
    ap.add_argument("--p1-dir", default=str(P1_DIR), help=argparse.SUPPRESS)  # tests: temporary repo root
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="decode only (1 greedy + k sampled per item); does not grade")
    g.add_argument("--model", required=True, help="HF id or local path")
    g.add_argument("--adapter", help="LoRA adapter directory")
    g.add_argument("--quantization", choices=["none", "bitsandbytes", "fp8"], default="none",
                   help="load the base model quantized (7B needs it on a 16 GB card)")
    g.add_argument("--split", required=True, choices=["dev", "heldout"])
    g.add_argument("--out", required=True, help="run directory, e.g. runs/<name>")
    g.add_argument("--k", type=int, default=4)
    g.add_argument("--temperature", type=float, default=0.2)
    g.add_argument("--seed", type=int, default=1234)
    g.add_argument("--max-tokens", type=int, default=768)
    g.add_argument("--limit", type=int, help="first N items of the split")
    g.add_argument("--backend", choices=["vllm", "fake"], default="vllm")
    g.add_argument("--fake-completions", help="JSONL map for the fake backend (item_id, [decode, sample_idx], completion)")

    gr = sub.add_parser("grade", help="offline grading of a finished run via reward.score")
    gr.add_argument("run")
    s = sub.add_parser("summary", help="print and write summary.json and summary.md")
    s.add_argument("run")
    c = sub.add_parser("compare", help="paired comparison of run B against run A")
    c.add_argument("run_a")
    c.add_argument("run_b")
    c.add_argument("--regression-ref", help="run whose greedy passes define the regression set (default A)")
    c.add_argument("--out", help="markdown path; JSON is written beside it")
    sub.add_parser("freeze", help="write FROZEN.json (sha256 of heldout split, eval_harness.py, grader.py)")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    p1 = Path(args.p1_dir)
    try:
        if args.cmd == "generate":
            fake = None
            if args.backend == "fake":
                if not args.fake_completions:
                    raise HarnessError("--backend fake needs --fake-completions <jsonl>")
                fake = args.fake_completions
            out = run_generate(model=args.model, split=args.split, out=args.out, k=args.k,
                               temperature=args.temperature, seed=args.seed, max_tokens=args.max_tokens,
                               limit=args.limit, backend=args.backend, adapter=args.adapter,
                               quantization=None if args.quantization == "none" else args.quantization,
                               fake_source=fake, p1_dir=p1,
                               cli_args={k: v for k, v in vars(args).items() if k != "p1_dir"})
            print(f"wrote {out}/completions.jsonl and provenance.json (not graded)")
        elif args.cmd == "grade":
            s = run_grade(args.run, p1)
            print(f"graded {args.run}: greedy pass {s['greedy']['pass']['count']}/{s['greedy']['pass']['denominator']}")
        elif args.cmd == "summary":
            print(summary_markdown(run_summary(args.run)))
        elif args.cmd == "compare":
            r = run_compare(args.run_a, args.run_b, args.regression_ref, args.out)
            print(r["_markdown"])
        elif args.cmd == "freeze":
            print(f"wrote {freeze(p1)}")
    except HarnessError as e:
        print(f"eval_harness: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
