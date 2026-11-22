#!/usr/bin/env python3
"""Stage 2 SFT for Project 1: LoRA / QLoRA fine-tune on the 620 train-split demonstrations.

    python p1_rl/train_sft.py --config p1_rl/configs/sft_3b.yaml [--max-steps N] [--output-dir DIR]

Loss is on the assistant completion only (TRL prompt-completion form, completion_only_loss=True).
The script never opens heldout.jsonl or dev.jsonl: the only file it reads under splits/ is
splits/manifest.json, for the list of train family IDs.

Heavy imports (torch, transformers, trl, peft) happen inside the functions that need them, so the
data, config, and guard code can be imported and tested on a CPU-only box without a model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
P1 = REPO / "p1_rl"
SPLITS_DIR = P1 / "splits"
MANIFEST_PATH = SPLITS_DIR / "manifest.json"
TRAIN_ID_PREFIX = "p1-train-"

REQUIRED_CONFIG_KEYS = (
    "name", "base_model", "quantization", "demonstrations", "manifest", "seed", "epochs",
    "learning_rate", "warmup_ratio", "lr_scheduler", "per_device_batch_size", "grad_accum",
    "max_length", "logging_steps", "lora",
)
REQUIRED_LORA_KEYS = ("r", "alpha", "dropout", "target_modules")


class SFTError(RuntimeError):
    pass


# ---------------------------------------------------------------- small helpers

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_repo_path(p: str | Path) -> Path:
    """Relative paths in configs and on the CLI are relative to the repo root."""
    p = Path(p).expanduser()
    return (p if p.is_absolute() else REPO / p).resolve()


def _is_under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


# ---------------------------------------------------------------- config

def load_config(path: str | Path) -> dict:
    import yaml
    path = Path(path)
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise SFTError(f"{path}: config must be a YAML mapping")
    missing = [k for k in REQUIRED_CONFIG_KEYS if k not in cfg]
    if missing:
        raise SFTError(f"{path}: missing config keys {missing}")
    missing = [k for k in REQUIRED_LORA_KEYS if k not in cfg["lora"]]
    if missing:
        raise SFTError(f"{path}: missing lora keys {missing}")
    if cfg["quantization"] not in ("nf4", "none"):
        raise SFTError(f"{path}: quantization must be 'nf4' or 'none', got {cfg['quantization']!r}")
    if int(cfg["max_length"]) > 4096:
        raise SFTError("max_length must be <= 4096 (the harness serves with max_model_len=4096)")
    return cfg


# ---------------------------------------------------------------- data guard

def check_paths(cfg: dict, output_dir: Path) -> tuple[Path, Path]:
    """Return (demonstrations_path, manifest_path) after refusing anything that would read
    split files other than the manifest."""
    demos = resolve_repo_path(cfg["demonstrations"])
    manifest = resolve_repo_path(cfg["manifest"])
    if manifest != MANIFEST_PATH.resolve():
        raise SFTError(f"manifest must be {MANIFEST_PATH}, got {manifest}")
    if _is_under(demos, SPLITS_DIR):
        raise SFTError(f"demonstrations path {demos} is under p1_rl/splits/; "
                       "the only thing this script may read there is manifest.json")
    if "heldout" in demos.name.lower() or demos.stem.lower() == "dev":
        raise SFTError(f"demonstrations path {demos} looks like a dev/heldout file; refusing")
    if _is_under(output_dir, SPLITS_DIR):
        raise SFTError(f"output dir {output_dir} is under p1_rl/splits/; refusing")
    return demos, manifest


def load_train_families(manifest_path: Path) -> set[str]:
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    fams = set(m["splits"]["train"]["family_ids"])
    other = set(m["splits"]["dev"]["family_ids"]) | set(m["splits"]["heldout"]["family_ids"])
    if fams & other:
        raise SFTError(f"manifest train families overlap dev/heldout: {sorted(fams & other)}")
    return fams


def read_demonstrations(path: Path) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise SFTError(f"{path}:{ln}: bad JSON ({e})") from e
    return rows


def guard_rows(rows: list[dict], train_families: set[str]) -> None:
    """Raise unless every row is a train-split item from a manifest train family."""
    if not rows:
        raise SFTError("no demonstration rows")
    bad_id = [r.get("id") for r in rows if not str(r.get("id", "")).startswith(TRAIN_ID_PREFIX)]
    if bad_id:
        raise SFTError(f"{len(bad_id)} row(s) with an id that is not {TRAIN_ID_PREFIX}*: {bad_id[:5]}")
    bad_fam = sorted({str(r.get("family_id")) for r in rows if r.get("family_id") not in train_families})
    if bad_fam:
        raise SFTError(f"family_id(s) not in the manifest's train families: {bad_fam[:5]}")
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise SFTError("duplicate row ids")


# ---------------------------------------------------------------- conversion and length check

def to_prompt_completion(row: dict) -> dict:
    """[system, user, assistant] -> TRL conversational prompt-completion."""
    msgs = row["messages"]
    roles = [m["role"] for m in msgs]
    if roles != ["system", "user", "assistant"]:
        raise SFTError(f"{row.get('id')}: expected roles [system, user, assistant], got {roles}")
    return {"prompt": [dict(msgs[0]), dict(msgs[1])], "completion": [dict(msgs[2])]}


def tokenized_length(tokenizer, example: dict) -> int:
    """Token count of prompt+completion rendered by the chat template, the same sequence TRL
    builds (SFTTrainer._prepare_dataset, tokenize_fn: apply_chat_template on prompt+completion)."""
    text = tokenizer.apply_chat_template(example["prompt"] + example["completion"], tokenize=False)
    return len(tokenizer(text, add_special_tokens=False)["input_ids"])


def check_no_truncation(tokenizer, examples: list[dict], max_length: int) -> dict:
    """Raise if any example is longer than max_length. TRL would silently cut it."""
    lengths = [tokenized_length(tokenizer, ex) for ex in examples]
    over = [(i, n) for i, n in enumerate(lengths) if n > max_length]
    if over:
        raise SFTError(f"{len(over)} example(s) exceed max_length={max_length} and would be "
                       f"truncated (index, tokens): {over[:5]}")
    return {"max": max(lengths), "mean": sum(lengths) / len(lengths), "n": len(lengths)}


# ---------------------------------------------------------------- provenance

def git_info() -> dict:
    def run(*a):
        return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True).stdout.strip()
    return {"commit": run("rev-parse", "HEAD") or None, "dirty": bool(run("status", "--porcelain"))}


def resolve_base_revision(model: str) -> str | None:
    """Resolved HF commit of the cached base model (the snapshot the loader actually used)."""
    from huggingface_hub import constants
    ref = Path(constants.HF_HUB_CACHE) / ("models--" + model.replace("/", "--")) / "refs" / "main"
    return ref.read_text().strip() if ref.exists() else None


def lib_versions() -> dict:
    from importlib import metadata
    return {n: metadata.version(n) for n in ("torch", "transformers", "trl", "peft", "bitsandbytes")}


# ---------------------------------------------------------------- training

def build_model(cfg: dict, revision: str | None):
    import torch
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig
    kwargs = dict(dtype=torch.bfloat16, attn_implementation="sdpa", revision=revision,
                  device_map={"": 0})
    if cfg["quantization"] == "nf4":
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.bfloat16)
    model = AutoModelForCausalLM.from_pretrained(cfg["base_model"], **kwargs)
    model.config.use_cache = False
    return model


def run(cfg: dict, cfg_path: Path, output_dir: Path, max_steps: int | None) -> dict:
    import torch
    if not torch.cuda.is_available():
        raise SFTError("torch.cuda.is_available() is False; fix the driver/build first (CLAUDE.md)")

    demos_path, manifest_path = check_paths(cfg, output_dir)
    rows = read_demonstrations(demos_path)
    guard_rows(rows, load_train_families(manifest_path))
    examples = [to_prompt_completion(r) for r in rows]

    from datasets import Dataset
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoTokenizer, set_seed
    from trl import SFTConfig, SFTTrainer

    started = utc_now()
    set_seed(int(cfg["seed"]))
    revision = resolve_base_revision(cfg["base_model"])
    tokenizer = AutoTokenizer.from_pretrained(cfg["base_model"], revision=revision)
    length_stats = check_no_truncation(tokenizer, examples, int(cfg["max_length"]))
    print(f"token lengths: {length_stats}, max_length={cfg['max_length']}", flush=True)

    model = build_model(cfg, revision)
    if cfg["quantization"] == "nf4":
        model = prepare_model_for_kbit_training(
            model, use_gradient_checkpointing=True,
            gradient_checkpointing_kwargs={"use_reentrant": False})
    lc = cfg["lora"]
    peft_config = LoraConfig(
        r=int(lc["r"]), lora_alpha=int(lc["alpha"]), lora_dropout=float(lc["dropout"]),
        target_modules=list(lc["target_modules"]), bias="none", task_type="CAUSAL_LM")
    # No modules_to_save and no embedding/lm_head training: vLLM must be able to load the adapter.
    model = get_peft_model(model, peft_config)
    model.print_trainable_parameters()

    output_dir.mkdir(parents=True, exist_ok=True)
    # transformers 5 has no logging_dir argument; the tensorboard callback reads this variable.
    os.environ["TENSORBOARD_LOGGING_DIR"] = str(output_dir / "tensorboard")
    args = SFTConfig(
        output_dir=str(output_dir / "trainer_state"),
        report_to="tensorboard",
        seed=int(cfg["seed"]), data_seed=int(cfg["seed"]),
        num_train_epochs=float(cfg["epochs"]),
        max_steps=int(max_steps) if max_steps else -1,
        learning_rate=float(cfg["learning_rate"]),
        lr_scheduler_type=cfg["lr_scheduler"],
        warmup_steps=float(cfg["warmup_ratio"]),  # float in [0,1) = ratio of total steps
        per_device_train_batch_size=int(cfg["per_device_batch_size"]),
        gradient_accumulation_steps=int(cfg["grad_accum"]),
        optim=cfg.get("optim", "adamw_torch"),
        weight_decay=float(cfg.get("weight_decay", 0.0)),
        bf16=True,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        max_length=int(cfg["max_length"]),
        completion_only_loss=True,
        packing=False,
        logging_steps=int(cfg["logging_steps"]),
        logging_first_step=True,
        save_strategy="no",
        eval_strategy="no",
        dataloader_num_workers=0,
    )
    trainer = SFTTrainer(model=model, args=args, train_dataset=Dataset.from_list(examples),
                         processing_class=tokenizer)

    # Belt and braces on the two properties this script promises.
    ds = trainer.train_dataset
    if len(ds) != len(examples):
        raise SFTError(f"TRL dropped {len(examples) - len(ds)} example(s) during preparation")
    got = max(len(x) for x in ds["input_ids"])
    if got != length_stats["max"]:
        raise SFTError(f"TRL tokenized max length {got} != measured {length_stats['max']}: "
                       "the sequence TRL trains on differs from the one checked for truncation")
    n_loss = sum(sum(1 for t in l if t != -100) for l in ds["labels"])
    n_all = sum(len(l) for l in ds["labels"])
    print(f"loss tokens {n_loss}/{n_all} ({n_loss / n_all:.1%})", flush=True)

    torch.cuda.reset_peak_memory_stats()
    result = trainer.train()
    peak = torch.cuda.max_memory_allocated()
    ended = utc_now()

    trainer.save_model(str(output_dir))   # PEFT: adapter_model.safetensors + adapter_config.json
    tokenizer.save_pretrained(str(output_dir))
    weights = output_dir / "adapter_model.safetensors"
    adapter_cfg = json.loads((output_dir / "adapter_config.json").read_text())
    if adapter_cfg.get("modules_to_save"):
        raise SFTError(f"adapter_config has modules_to_save={adapter_cfg['modules_to_save']}")

    manifest = {
        "config_path": str(cfg_path), "config_sha256": sha256_file(cfg_path),
        "demonstrations_path": str(demos_path), "demonstrations_sha256": sha256_file(demos_path),
        "n_rows": len(rows),
        "base_model": cfg["base_model"], "base_model_revision": revision,
        "quantization": cfg["quantization"], "lora": lc, "seed": int(cfg["seed"]),
        "epochs": cfg["epochs"], "max_steps_override": max_steps,
        "learning_rate": cfg["learning_rate"], "lr_scheduler": cfg["lr_scheduler"],
        "warmup_ratio": cfg["warmup_ratio"], "per_device_batch_size": cfg["per_device_batch_size"],
        "grad_accum": cfg["grad_accum"], "max_length": cfg["max_length"], "token_lengths": length_stats,
        "completion_only_loss": True, "loss_token_fraction": n_loss / n_all,
        "libraries": lib_versions(), "git": git_info(),
        "started_utc": started, "ended_utc": ended,
        "final_train_loss": result.training_loss, "total_steps": result.global_step,
        "peak_gpu_memory_allocated_bytes": peak, "peak_gpu_memory_allocated_gib": round(peak / 2**30, 3),
        "train_runtime_s": result.metrics.get("train_runtime"),
        "adapter_weights_sha256": sha256_file(weights),
    }
    (output_dir / "train_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({k: manifest[k] for k in ("final_train_loss", "total_steps", "peak_gpu_memory_allocated_gib",
                                               "train_runtime_s", "adapter_weights_sha256")}, indent=2))
    return manifest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--max-steps", type=int, default=None, help="smoke-test override; total optimizer steps")
    ap.add_argument("--output-dir", default=None)
    a = ap.parse_args(argv)
    cfg_path = Path(a.config).resolve()
    cfg = load_config(cfg_path)
    out = resolve_repo_path(a.output_dir or cfg.get("output_dir") or f"checkpoints/{cfg['name']}")
    run(cfg, cfg_path, out, a.max_steps)
    return 0


if __name__ == "__main__":
    sys.exit(main())
