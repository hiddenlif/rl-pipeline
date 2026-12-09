#!/usr/bin/env python3
"""Stage 3 GRPO run 1 for Project 1: continue training the SFT LoRA adapter with GRPO on train-split items.

    python p1_rl/train_grpo.py --config p1_rl/configs/grpo_v1.yaml [--max-steps N] [--output-dir DIR]

What it does (see PROJECT-LOG.md, "P1 Stage 3, GRPO run 1 (setup)"):
  * loads the bf16 base, then the SFT adapter as a trainable PeftModel (the SAME adapter keeps training;
    no merge, no second adapter) and hands that PeftModel to trl.GRPOTrainer without a peft_config;
  * reward = reward.make_grpo_reward("v1"), wrapped only to log (rollouts.jsonl + tensorboard diagnostics);
    the wrapper returns the base function's list object unchanged and asserts its own grading agrees;
  * the only data files it reads are splits/train.jsonl, splits/manifest.json (for the train families) and,
    only if the config lists it under `extra_train_data`, splits/train_hardneg.jsonl (Stage 5 hard negatives,
    checked against splits/hardneg_manifest.json). It never opens dev.jsonl or heldout.jsonl.

Heavy imports (torch, transformers, trl, peft, vllm) happen inside the functions that need them, so the
config, data-guard, dataset and reward-wrapper code can be imported and tested on a CPU-only box.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

# Must be set before vllm is imported (no nvcc on this box; the eval harness does the same).
os.environ.setdefault("VLLM_USE_FLASHINFER_SAMPLER", "0")
os.environ.setdefault("HF_HUB_OFFLINE", "1")

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import reward  # noqa: E402  (p1_rl/reward.py; never edited here)
from train_sft import (  # noqa: E402  (shared helpers, same patterns as the SFT script)
    MANIFEST_PATH, REPO, SPLITS_DIR, TRAIN_ID_PREFIX, git_info, load_train_families,
    read_demonstrations, resolve_base_revision, resolve_repo_path, sha256_file, utc_now, _is_under,
)

TRAIN_PATH = SPLITS_DIR / "train.jsonl"
HARDNEG_PATH = SPLITS_DIR / "train_hardneg.jsonl"
HARDNEG_MANIFEST_PATH = SPLITS_DIR / "hardneg_manifest.json"
HARDNEG_SPLIT = "train_hardneg"
HARDNEG_ID_PREFIX = "p1-train_hardneg-"
SFT_DIR = REPO / "checkpoints" / "sft_3b"

REQUIRED_CONFIG_KEYS = (
    "name", "base_model", "sft_adapter", "sft_adapter_sha256_prefix", "train_data", "manifest",
    "reward_version", "seed", "grpo",
)
REQUIRED_GRPO_KEYS = (
    "num_generations", "temperature", "use_vllm", "vllm_mode", "max_completion_length", "learning_rate",
    "lr_scheduler_type", "warmup_steps", "beta", "bf16", "gradient_checkpointing", "logging_steps",
    "save_strategy", "save_steps", "per_device_train_batch_size", "gradient_accumulation_steps",
    "generation_batch_size", "vllm_gpu_memory_utilization", "vllm_max_model_length",
    "vllm_enable_sleep_mode",
)
DATASET_COLUMNS = ("prompt", "truth", "split", "id", "family_id", "case_type")


class GRPOError(RuntimeError):
    pass


# ---------------------------------------------------------------- config

def load_config(path: str | Path) -> dict:
    import yaml
    path = Path(path)
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise GRPOError(f"{path}: config must be a YAML mapping")
    missing = [k for k in REQUIRED_CONFIG_KEYS if k not in cfg]
    if missing:
        raise GRPOError(f"{path}: missing config keys {missing}")
    if not isinstance(cfg["grpo"], dict):
        raise GRPOError(f"{path}: 'grpo' must be a mapping")
    missing = [k for k in REQUIRED_GRPO_KEYS if k not in cfg["grpo"]]
    if missing:
        raise GRPOError(f"{path}: missing grpo keys {missing}")
    g = cfg["grpo"]
    if g["use_vllm"] is not True or g["vllm_mode"] != "colocate":
        raise GRPOError("this run is vLLM colocate by design: use_vllm: true and vllm_mode: colocate")
    if int(g["generation_batch_size"]) % int(g["num_generations"]) != 0:
        raise GRPOError("generation_batch_size must be a multiple of num_generations")
    if "extra_train_data" in cfg and not (isinstance(cfg["extra_train_data"], list)
                                          and all(isinstance(x, str) for x in cfg["extra_train_data"])):
        raise GRPOError(f"{path}: extra_train_data must be a list of paths")
    if str(cfg["reward_version"]) not in reward.PRICING:
        raise GRPOError(f"unknown reward_version {cfg['reward_version']!r}; have {sorted(reward.PRICING)}")
    return cfg


# ---------------------------------------------------------------- data guard

def check_paths(cfg: dict, output_dir: Path) -> tuple[Path, Path, Path]:
    """Return (train_path, manifest_path, sft_dir). Refuse anything but splits/train.jsonl."""
    train = resolve_repo_path(cfg["train_data"])
    manifest = resolve_repo_path(cfg["manifest"])
    sft = resolve_repo_path(cfg["sft_adapter"])
    if train != TRAIN_PATH.resolve():
        raise GRPOError(f"train_data must be exactly {TRAIN_PATH}, got {train}")
    if manifest != MANIFEST_PATH.resolve():
        raise GRPOError(f"manifest must be {MANIFEST_PATH}, got {manifest}")
    if _is_under(output_dir, SPLITS_DIR):
        raise GRPOError(f"output dir {output_dir} is under p1_rl/splits/; refusing")
    if output_dir == sft or _is_under(output_dir, sft) or _is_under(sft, output_dir):
        raise GRPOError(f"output dir {output_dir} overlaps the SFT adapter dir {sft}; refusing")
    return train, manifest, sft


def guard_rows(rows: list[dict], train_families: set[str]) -> None:
    """Raise unless every row is a train-split item from a manifest train family."""
    if not rows:
        raise GRPOError("no training rows")
    bad_split = [r.get("id") for r in rows if r.get("split") != "train"]
    if bad_split:
        raise GRPOError(f"{len(bad_split)} row(s) whose split is not 'train': {bad_split[:5]}")
    bad_id = [r.get("id") for r in rows if not str(r.get("id", "")).startswith(TRAIN_ID_PREFIX)]
    if bad_id:
        raise GRPOError(f"{len(bad_id)} row(s) with an id that is not {TRAIN_ID_PREFIX}*: {bad_id[:5]}")
    bad_fam = sorted({str(r.get("family_id")) for r in rows if r.get("family_id") not in train_families})
    if bad_fam:
        raise GRPOError(f"family_id(s) not in the manifest's train families: {bad_fam[:5]}")
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise GRPOError("duplicate row ids")


def check_extra_paths(cfg: dict, allowed: Path = HARDNEG_PATH) -> list[Path]:
    """Resolve cfg['extra_train_data'] (optional). The only allowed entry is splits/train_hardneg.jsonl."""
    entries = cfg.get("extra_train_data") or []
    if not isinstance(entries, list):
        raise GRPOError("extra_train_data must be a list")
    out = []
    for e in entries:
        p = resolve_repo_path(e)
        if p != Path(allowed).resolve():
            raise GRPOError(f"extra_train_data entry {p} refused; the only allowed entry is {allowed}")
        if p in out:
            raise GRPOError(f"extra_train_data lists {p} twice")
        out.append(p)
    return out


def guard_hardneg_rows(rows: list[dict], train_families: set[str]) -> None:
    """Raise unless every row is a train_hardneg item (split 'train_hardneg') from a manifest train family."""
    if not rows:
        raise GRPOError("no hard-negative rows")
    bad_split = [r.get("id") for r in rows if r.get("split") != HARDNEG_SPLIT]
    if bad_split:
        raise GRPOError(f"{len(bad_split)} hard-negative row(s) whose split is not '{HARDNEG_SPLIT}': {bad_split[:5]}")
    bad_id = [r.get("id") for r in rows if not str(r.get("id", "")).startswith(HARDNEG_ID_PREFIX)]
    if bad_id:
        raise GRPOError(f"{len(bad_id)} row(s) with an id that is not {HARDNEG_ID_PREFIX}*: {bad_id[:5]}")
    bad_fam = sorted({str(r.get("family_id")) for r in rows if r.get("family_id") not in train_families})
    if bad_fam:
        raise GRPOError(f"family_id(s) not in the manifest's train families: {bad_fam[:5]}")
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise GRPOError("duplicate hard-negative row ids")


def load_extra_examples(cfg: dict, manifest_path: Path, allowed: Path = HARDNEG_PATH,
                        hn_manifest_path: Path = HARDNEG_MANIFEST_PATH) -> tuple[list[dict], list[dict]]:
    """Examples from cfg['extra_train_data'] plus one record per file {path, sha256, n_rows}.
    Each file must be the allowed hard-negative file, its sha256 must equal the one in hardneg_manifest.json,
    and every row must be split 'train_hardneg' from a train family."""
    paths = check_extra_paths(cfg, allowed)
    examples, records = [], []
    for p in paths:
        if not Path(hn_manifest_path).exists():
            raise GRPOError(f"{hn_manifest_path} is missing; cannot verify {p}")
        recorded = json.loads(Path(hn_manifest_path).read_text(encoding="utf-8")).get("sha256", {}).get(p.name)
        actual = sha256_file(p)
        if recorded != actual:
            raise GRPOError(f"{p.name} sha256 {actual} does not match hardneg manifest {recorded}")
        rows = read_demonstrations(p)
        guard_hardneg_rows(rows, load_train_families(manifest_path))
        examples += build_examples(rows)
        records.append({"path": str(p), "sha256": actual, "n_rows": len(rows)})
    return examples, records


def to_example(row: dict) -> dict:
    """Train row -> GRPO dataset example. `prompt` is the conversational [system, user]; `truth` stays a dict
    (the reward reads it as a keyword list); split/id/family_id/case_type ride along for guards and logging."""
    prompt = row["prompt"]
    roles = [m.get("role") for m in prompt]
    if roles != ["system", "user"]:
        raise GRPOError(f"{row.get('id')}: expected prompt roles [system, user], got {roles}")
    if not isinstance(row.get("truth"), dict):
        raise GRPOError(f"{row.get('id')}: truth must be a dict")
    return {
        "prompt": [{"role": m["role"], "content": m["content"]} for m in prompt],
        "truth": row["truth"],
        "split": row["split"],
        "id": row["id"],
        "family_id": row["family_id"],
        "case_type": row["case_type"],
    }


def build_examples(rows: list[dict]) -> list[dict]:
    return [to_example(r) for r in rows]


def load_train_examples(train_path: Path, manifest_path: Path) -> list[dict]:
    rows = read_demonstrations(train_path)  # plain JSONL reader
    guard_rows(rows, load_train_families(manifest_path))
    return build_examples(rows)


def prompt_token_lengths(tokenizer, examples: list[dict]) -> list[int]:
    """Prompt length as TRL tokenizes it for generation (chat template + generation prompt)."""
    out = []
    for ex in examples:
        enc = tokenizer.apply_chat_template(ex["prompt"], add_generation_prompt=True, tokenize=True,
                                            return_dict=True)
        out.append(len(enc["input_ids"]))
    return out


# ---------------------------------------------------------------- reward wrapper (logging only)

GRADE_LOG_FIELDS = ("revision_correct", "clause_correct", "tp", "fp", "fn", "invented", "n_violations",
                    "passed", "parse_ok", "pred_flags")


class RolloutLogReward:
    """Wraps reward.make_grpo_reward(version). The returned rewards ARE the base function's output (same list
    object); this class only appends to rollouts.jsonl and reports diagnostics through TRL's `log_metric`.
    After the base call it re-grades every completion with reward.score and raises if that disagrees."""

    def __init__(self, rollouts_path: Path, version: str = "v1", num_generations: int = 8,
                 max_completion_length: int | None = None):
        self.version = version
        self.num_generations = num_generations
        self.max_completion_length = max_completion_length
        self._base = reward.make_grpo_reward(version)
        self.__name__ = self._base.__name__
        self.path = Path(rollouts_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.path, "a", encoding="utf-8")
        self.n_logged = 0
        self.calls = 0

    def close(self):
        self._fh.close()

    def __call__(self, prompts, completions, truth, split=None, trainer_state=None, log_metric=None,
                 completion_ids=None, **kwargs):
        rewards = self._base(prompts, completions, truth, split=split, **kwargs)  # refuses held-out rows
        if len(rewards) != len(completions):
            raise GRPOError("base reward returned the wrong number of rewards")
        step = (int(trainer_state.global_step) + 1) if trainer_state is not None else None
        ids = kwargs.get("id")
        fams = kwargs.get("family_id")
        cts = kwargs.get("case_type")
        n = len(completions)
        stats = {"flags": [], "viol": [], "fp": [], "passed": [], "parse_fail": [], "rev_ok": [], "maxlen": []}
        seen: dict = {}
        for i in range(n):
            text = reward._completion_text(completions[i])
            s = reward.score(text, truth[i], reward_version=self.version)
            if s["reward"] != rewards[i]:
                raise GRPOError(f"rollout logger disagrees with the reward function on completion {i}: "
                                f"{s['reward']} vs {rewards[i]}")
            item = ids[i] if ids is not None else None
            k = seen.get(item, 0)
            seen[item] = k + 1
            ntok = len(completion_ids[i]) if completion_ids is not None else None
            hit_max = (ntok is not None and self.max_completion_length is not None
                       and ntok >= self.max_completion_length)
            rec = {"step": step, "item_id": item, "family_id": fams[i] if fams is not None else None,
                   "case_type": cts[i] if cts is not None else None, "sample_idx": k,
                   "completion": text, "completion_tokens": ntok, "hit_max_len": hit_max,
                   "reward": rewards[i], "reward_version": self.version}
            rec.update({f: s[f] for f in GRADE_LOG_FIELDS})
            self._fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            stats["flags"].append(len(s["pred_flags"]))
            stats["viol"].append(s["n_violations"])
            stats["fp"].append(s["fp"])
            stats["passed"].append(float(s["passed"]))
            stats["parse_fail"].append(float(not s["parse_ok"]))
            stats["rev_ok"].append(float(s["revision_correct"]))
            stats["maxlen"].append(float(hit_max))
        self._fh.flush()
        self.n_logged += n
        self.calls += 1

        if log_metric is not None:
            mean = lambda xs: sum(xs) / len(xs) if xs else 0.0  # noqa: E731
            log_metric("diag/flags_raised_per_completion", mean(stats["flags"]))
            log_metric("diag/true_violations_per_completion", mean(stats["viol"]))
            log_metric("diag/false_positives_per_completion", mean(stats["fp"]))
            log_metric("diag/pass_rate", mean(stats["passed"]))
            log_metric("diag/parse_fail_rate", mean(stats["parse_fail"]))
            log_metric("diag/revision_correct_rate", mean(stats["rev_ok"]))
            log_metric("diag/hit_max_len_frac", mean(stats["maxlen"]))
            log_metric("diag/zero_variance_group_frac",
                       self.zero_variance_group_fraction(rewards, ids, self.num_generations))
        return rewards

    @staticmethod
    def zero_variance_group_fraction(rewards, item_ids, num_generations: int) -> float:
        """Fraction of prompt groups whose rewards are all equal (no gradient signal after normalization)."""
        groups: dict = {}
        for i, r in enumerate(rewards):
            key = item_ids[i] if item_ids is not None else i // num_generations
            groups.setdefault(key, []).append(r)
        if not groups:
            return 0.0
        return sum(1 for g in groups.values() if len(set(g)) == 1) / len(groups)


# ---------------------------------------------------------------- GPU memory sampling (outside torch's counter)

class GpuMemSampler(threading.Thread):
    """Samples nvidia-smi memory.used every few seconds: vLLM allocates outside torch's allocator counters."""

    def __init__(self, interval_s: float = 3.0):
        super().__init__(daemon=True)
        self.interval_s = interval_s
        self.max_used_mib = 0
        self.baseline_mib = self.read()
        self._stop_evt = threading.Event()

    @staticmethod
    def read() -> int | None:
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=10).stdout.strip().splitlines()
            return int(out[0])
        except Exception:
            return None

    def run(self):
        while not self._stop_evt.wait(self.interval_s):
            v = self.read()
            if v is not None:
                self.max_used_mib = max(self.max_used_mib, v)

    def stop(self):
        self._stop_evt.set()


# ---------------------------------------------------------------- adapter checks

def adapter_numel(weights_path: Path) -> int:
    from safetensors import safe_open
    total = 0
    with safe_open(str(weights_path), framework="pt") as f:
        for k in f.keys():
            n = 1
            for d in f.get_slice(k).get_shape():
                n *= d
            total += n
    return total


def assert_adapter_matches_file(model, weights_path: Path) -> dict:
    """The live adapter must be exactly the SFT file: same trainable count, same values for every tensor."""
    import torch
    from safetensors.torch import load_file
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    expected = adapter_numel(weights_path)
    if trainable != expected:
        raise GRPOError(f"trainable params {trainable} != SFT adapter params {expected}")
    non_lora = [n for n, p in model.named_parameters() if p.requires_grad and "lora_" not in n]
    if non_lora:
        raise GRPOError(f"non-LoRA trainable parameters: {non_lora[:5]}")
    file_t = load_file(str(weights_path))
    live = {n.replace(".default", ""): p for n, p in model.named_parameters() if "lora_" in n}
    if set(live) != set(file_t):
        only_live, only_file = sorted(set(live) - set(file_t))[:3], sorted(set(file_t) - set(live))[:3]
        raise GRPOError(f"adapter tensor names differ from the file (live-only {only_live}, file-only {only_file})")
    for k, v in file_t.items():
        a = live[k].detach().to("cpu")
        if not torch.equal(a.to(v.dtype), v):
            raise GRPOError(f"adapter tensor {k} differs from the SFT file")
    return {"trainable_params": trainable, "tensors_compared": len(file_t),
            "live_dtype": str(next(iter(live.values())).dtype), "file_dtype": str(next(iter(file_t.values())).dtype)}


# ---------------------------------------------------------------- provenance

def lib_versions() -> dict:
    from importlib import metadata
    out = {}
    for n in ("torch", "transformers", "trl", "peft", "vllm", "accelerate", "datasets", "safetensors"):
        try:
            out[n] = metadata.version(n)
        except metadata.PackageNotFoundError:
            out[n] = None
    return out


# ---------------------------------------------------------------- training

def build_base_model(cfg: dict, revision: str | None):
    import torch
    from transformers import AutoModelForCausalLM
    model = AutoModelForCausalLM.from_pretrained(
        cfg["base_model"], dtype=torch.bfloat16, attn_implementation="sdpa", revision=revision,
        device_map={"": 0})
    model.config.use_cache = False
    return model


def run(cfg: dict, cfg_path: Path, output_dir: Path, max_steps: int | None, save_steps: int | None = None) -> dict:
    import torch
    if not torch.cuda.is_available():
        raise GRPOError("torch.cuda.is_available() is False; fix the driver/build first (CLAUDE.md)")

    train_path, manifest_path, sft_dir = check_paths(cfg, output_dir)
    sft_weights = sft_dir / "adapter_model.safetensors"
    sft_cfg_file = sft_dir / "adapter_config.json"
    if not sft_weights.exists() or not sft_cfg_file.exists():
        raise GRPOError(f"no SFT adapter in {sft_dir}")
    sft_sha = sha256_file(sft_weights)
    if not sft_sha.startswith(str(cfg["sft_adapter_sha256_prefix"])):
        raise GRPOError(f"SFT adapter sha256 {sft_sha} does not start with {cfg['sft_adapter_sha256_prefix']}")
    for stale in ("rollouts.jsonl", "adapter_model.safetensors", "train_manifest.json"):
        if (output_dir / stale).exists():
            raise GRPOError(f"{output_dir / stale} exists; refusing to overwrite a previous run's records")

    examples = load_train_examples(train_path, manifest_path)
    data_files = [{"role": "train", "path": str(train_path), "sha256": sha256_file(train_path),
                   "n_rows": len(examples)}]
    extra, extra_records = load_extra_examples(cfg, manifest_path)
    if {e["id"] for e in extra} & {e["id"] for e in examples}:
        raise GRPOError("extra_train_data ids collide with train.jsonl ids")
    examples = examples + extra  # TRL's sampler shuffles with the seed; nothing is ordered here
    data_files += [dict(rec, role="extra_train") for rec in extra_records]

    from datasets import Dataset
    from peft import PeftModel
    from transformers import AutoTokenizer, TrainerCallback, set_seed
    from trl import GRPOConfig, GRPOTrainer

    started = utc_now()
    seed = int(cfg["seed"])
    set_seed(seed)
    g = dict(cfg["grpo"])
    revision = resolve_base_revision(cfg["base_model"])
    tokenizer = AutoTokenizer.from_pretrained(cfg["base_model"], revision=revision)

    plens = prompt_token_lengths(tokenizer, examples)
    max_prompt = max(plens)
    need = max_prompt + int(g["max_completion_length"])
    if need > int(g["vllm_max_model_length"]):
        raise GRPOError(f"max prompt {max_prompt} + max_completion_length {g['max_completion_length']} = {need} "
                        f"exceeds vllm_max_model_length {g['vllm_max_model_length']}")
    prompt_stats = {"max": max_prompt, "mean": sum(plens) / len(plens), "min": min(plens), "n": len(plens),
                    "vllm_max_model_length": int(g["vllm_max_model_length"])}
    print(f"prompt tokens: {prompt_stats}", flush=True)

    output_dir.mkdir(parents=True, exist_ok=True)
    # Start from a COPY of the SFT adapter; nothing is ever written under checkpoints/sft_3b.
    start_dir = output_dir / "sft_start"
    start_dir.mkdir(exist_ok=True)
    shutil.copy2(sft_weights, start_dir / "adapter_model.safetensors")
    shutil.copy2(sft_cfg_file, start_dir / "adapter_config.json")
    if sha256_file(start_dir / "adapter_model.safetensors") != sft_sha:
        raise GRPOError("copied SFT adapter differs from the source")

    gpu = GpuMemSampler()
    gpu.start()

    base = build_base_model(cfg, revision)
    model = PeftModel.from_pretrained(base, str(start_dir), is_trainable=True)
    model.print_trainable_parameters()

    os.environ["TENSORBOARD_LOGGING_DIR"] = str(output_dir / "tensorboard")
    grpo_kwargs = dict(g)
    grpo_kwargs.update(
        output_dir=str(output_dir), report_to=cfg.get("report_to", "tensorboard"),
        seed=seed, data_seed=seed, remove_unused_columns=False, dataloader_num_workers=0,
        max_steps=int(max_steps) if max_steps else int(g.get("max_steps", -1)),
    )
    if save_steps:
        grpo_kwargs["save_steps"] = int(save_steps)
    args = GRPOConfig(**grpo_kwargs)

    reward_fn = RolloutLogReward(output_dir / "rollouts.jsonl", version=str(cfg["reward_version"]),
                                 num_generations=int(args.num_generations),
                                 max_completion_length=int(args.max_completion_length))

    class StepTimer(TrainerCallback):
        def __init__(self):
            self.t = []

        def on_train_begin(self, args, state, control, **kw):
            self.t0 = time.time()
            self.last = self.t0

        def on_step_end(self, args, state, control, **kw):
            now = time.time()
            self.t.append(now - self.last)
            self.last = now

    timer = StepTimer()
    trainer = GRPOTrainer(model=model, reward_funcs=[reward_fn], args=args,
                          train_dataset=Dataset.from_list(examples), processing_class=tokenizer,
                          callbacks=[timer])

    # Properties this script promises, checked on the model the trainer actually holds.
    adapter_check = assert_adapter_matches_file(trainer.model, start_dir / "adapter_model.safetensors")
    print(f"adapter check: {adapter_check}", flush=True)
    ds = trainer.train_dataset
    if len(ds) != len(examples) or ds[0]["truth"] != examples[0]["truth"]:
        raise GRPOError("dataset changed between construction and the trainer (length or truth mismatch)")

    batch_layout = {
        "prompts_per_optimizer_step": int(args.generation_batch_size) // int(args.num_generations),
        "num_generations": int(args.num_generations),
        "completions_per_optimizer_step": int(args.generation_batch_size),
        "per_device_train_batch_size": int(args.per_device_train_batch_size),
        "gradient_accumulation_steps": int(args.gradient_accumulation_steps),
        "steps_per_generation": int(args.steps_per_generation),
    }
    manifest = {
        "status": "started", "started_utc": started,
        "config_path": str(cfg_path), "config_sha256": sha256_file(cfg_path),
        "train_data_path": str(train_path), "train_data_sha256": data_files[0]["sha256"], "n_rows": len(examples),
        "data_files": data_files,
        "base_model": cfg["base_model"], "base_model_revision": revision,
        "sft_adapter_path": str(sft_dir), "sft_adapter_sha256": sft_sha,
        "sft_adapter_start_copy": str(start_dir), "adapter_check": adapter_check,
        "reward_version": str(cfg["reward_version"]),
        "reward_hash": reward.REWARD_HASH, "grader_version": reward.GRADER_VERSION,
        "grader_hash": reward.GRADER_HASH,
        "kl_term": "off (beta == 0.0, no reference model)" if float(args.beta) == 0.0 else f"beta={args.beta}",
        "loss_type": args.loss_type, "scale_rewards": args.scale_rewards,
        "prompt_token_stats": prompt_stats, "batch_layout": batch_layout,
        "sampler": "trl.trainer.utils.RepeatSampler, shuffle=True, seeded torch.Generator "
                   "(a fresh permutation each pass over the data)",
        "grpo_config_resolved": json.loads(json.dumps(args.to_dict(), default=str)),
        "libraries": lib_versions(), "git": git_info(),
        "gpu_baseline_used_mib": gpu.baseline_mib,
    }
    (output_dir / "train_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    torch.cuda.reset_peak_memory_stats()
    try:
        result = trainer.train()
    finally:
        gpu.stop()
        reward_fn.close()
    peak = torch.cuda.max_memory_allocated()
    ended = utc_now()

    trainer.save_model(str(output_dir))  # PEFT: adapter_model.safetensors + adapter_config.json
    tokenizer.save_pretrained(str(output_dir))
    weights = output_dir / "adapter_model.safetensors"
    adapter_cfg = json.loads((output_dir / "adapter_config.json").read_text())
    if adapter_cfg.get("modules_to_save"):
        raise GRPOError(f"adapter_config has modules_to_save={adapter_cfg['modules_to_save']}")
    if sha256_file(sft_weights) != sft_sha:
        raise GRPOError("the SFT adapter file changed during the run")

    steps = sorted(int(p.name.split("-")[1]) for p in output_dir.glob("checkpoint-*") if p.is_dir())
    st = timer.t
    steady = sorted(st[1:]) if len(st) > 1 else sorted(st)
    manifest.update({
        "status": "finished", "ended_utc": ended, "total_steps": result.global_step,
        "train_runtime_s": result.metrics.get("train_runtime"),
        "step_seconds": [round(x, 2) for x in st],
        "step_seconds_median_excluding_first": round(steady[len(steady) // 2], 2) if steady else None,
        "peak_gpu_memory_allocated_bytes": peak, "peak_gpu_memory_allocated_gib": round(peak / 2**30, 3),
        "gpu_used_mib_max_nvidia_smi": gpu.max_used_mib,
        "rollouts_logged": reward_fn.n_logged, "reward_calls": reward_fn.calls,
        "saved_checkpoint_steps": steps,
        "final_adapter_sha256": sha256_file(weights),
    })
    (output_dir / "train_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({k: manifest[k] for k in (
        "total_steps", "train_runtime_s", "step_seconds_median_excluding_first", "peak_gpu_memory_allocated_gib",
        "gpu_used_mib_max_nvidia_smi", "rollouts_logged", "saved_checkpoint_steps", "final_adapter_sha256")},
        indent=2))
    return manifest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--max-steps", type=int, default=None, help="smoke-test override; total optimizer steps")
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--save-steps", type=int, default=None, help="smoke-test override of the checkpoint interval")
    a = ap.parse_args(argv)
    cfg_path = Path(a.config).resolve()
    cfg = load_config(cfg_path)
    out = resolve_repo_path(a.output_dir or cfg.get("output_dir") or f"checkpoints/{cfg['name']}")
    run(cfg, cfg_path, out, a.max_steps, a.save_steps)
    return 0


if __name__ == "__main__":
    sys.exit(main())
