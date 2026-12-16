"""Stage 5 proof that an export trains (EXPORT_SPEC.md section 5).

    python p2_pipeline/train_on_export.py <export_dir> --steps 5 [--scratch DIR]

Reads <export_dir>/manifest.json, checks the sha256 of episodes.jsonl and not_exported.jsonl against it,
requires the manifest's split and every row's tags.split to be `train`, keeps the rows with passed true, and
runs a short TRL SFT job that CONTINUES the 3B SFT adapter (checkpoints/sft_3b) on them, in bf16 like
p1_rl/train_sft.py. Nothing is edited between the export and the job.

It writes only to a scratch directory (never under checkpoints/, p1_rl/splits or the export): the loss at
each step, the export's sha256 and the input adapter's sha256 go into train_report.json, and the resulting
adapter is saved there next to SCRATCH_ONLY.txt. That adapter is never used for anything else.

Heavy imports (torch, transformers, trl, peft) happen inside run_training, so the guards import and test on a
CPU-only box. The training itself needs the GPU and is not run by the tests.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
REPO = _HERE.parent
P1 = REPO / "p1_rl"
DEFAULT_ADAPTER_DIR = REPO / "checkpoints" / "sft_3b"
DEFAULT_SCRATCH_ROOT = Path.home() / "scratch" / "train_on_export"
REQUIRED_SPLIT = "train"
EXPORT_FILES = ("episodes.jsonl", "not_exported.jsonl")


class TrainOnExportError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


# ------------------------------------------------------------------ guards

def load_export(export_dir) -> tuple[dict, list[dict]]:
    """Manifest and rows of a train export, after every guard: manifest present, manifest split train, file
    hashes match the manifest, row count matches, every row tagged split train."""
    export_dir = Path(export_dir)
    mpath = export_dir / "manifest.json"
    if not mpath.is_file():
        raise TrainOnExportError(f"no manifest.json in {export_dir}")
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    if manifest.get("split") != REQUIRED_SPLIT:
        raise TrainOnExportError(f"export split is {manifest.get('split')!r}; only a {REQUIRED_SPLIT!r} export "
                                 "can be trained on (nothing trains on dev or held-out data)")
    for name in EXPORT_FILES:
        p = export_dir / name
        if not p.is_file():
            raise TrainOnExportError(f"{name} missing from {export_dir}")
        want, got = manifest.get("files", {}).get(name), sha256_file(p)
        if want != got:
            raise TrainOnExportError(f"{name} sha256 {got} does not match the manifest's {want}")
    rows = [json.loads(x) for x in (export_dir / "episodes.jsonl").read_text(encoding="utf-8").splitlines() if x]
    if len(rows) != manifest["counts"]["exported"]:
        raise TrainOnExportError(f"episodes.jsonl has {len(rows)} rows, manifest count says "
                                 f"{manifest['counts']['exported']}")
    for r in rows:
        got = (r.get("tags") or {}).get("split")
        if got != REQUIRED_SPLIT:
            raise TrainOnExportError(f"row {r.get('task_id')!r} ({r.get('attempt_id')}) has split {got!r}, "
                                     f"not {REQUIRED_SPLIT!r}")
    return manifest, rows


def select_passing(rows: list[dict]) -> list[dict]:
    kept = [r for r in rows if r.get("passed") is True]
    if not kept:
        raise TrainOnExportError(f"no passing rows among {len(rows)} exported rows; nothing to train on")
    return kept


def to_examples(rows: list[dict]) -> list[dict]:
    """TRL conversational prompt-completion examples, taken verbatim from the export."""
    out = []
    for r in rows:
        prompt, completion = r["prompt"], r["completion"]
        if not prompt or prompt[-1]["role"] != "user" or [m["role"] for m in completion] != ["assistant"]:
            raise TrainOnExportError(f"row {r.get('task_id')!r}: prompt must end with a user turn and the "
                                     "completion be one assistant message")
        out.append({"prompt": prompt, "completion": completion})
    return out


def check_scratch(scratch, export_dir, adapter_dir=DEFAULT_ADAPTER_DIR) -> Path:
    scratch = Path(scratch).expanduser().resolve()
    for forbidden, why in ((REPO / "checkpoints", "checkpoints"), (P1 / "splits", "p1_rl/splits"),
                           (Path(export_dir), "the export"), (Path(adapter_dir), "the input adapter")):
        if _is_under(scratch, forbidden):
            raise TrainOnExportError(f"scratch dir {scratch} is under {why}; refusing")
    if scratch.exists() and any(scratch.iterdir()):
        raise TrainOnExportError(f"scratch dir {scratch} is not empty; refusing to overwrite")
    return scratch


def prepare(export_dir, scratch, adapter_dir=DEFAULT_ADAPTER_DIR) -> dict:
    manifest, rows = load_export(export_dir)
    kept = select_passing(rows)
    to_examples(kept)   # validate shape now, not after the model has loaded
    return {"export_dir": str(Path(export_dir).resolve()), "manifest": manifest, "rows": kept,
            "n_exported": len(rows), "episodes_sha256": manifest["files"]["episodes.jsonl"],
            "manifest_sha256": sha256_file(Path(export_dir) / "manifest.json"),
            "scratch": check_scratch(scratch, export_dir, adapter_dir), "adapter_dir": Path(adapter_dir)}


# ------------------------------------------------------------------ training (GPU; not run by the tests)

def run_training(prep: dict, args) -> dict:
    import torch
    if not torch.cuda.is_available():
        raise TrainOnExportError("torch.cuda.is_available() is False; fix the driver/build first (CLAUDE.md)")
    sys.path.append(str(P1))
    import train_sft as S   # p1_rl/train_sft.py: base-model loading, truncation check, provenance helpers
    from datasets import Dataset
    from peft import PeftModel
    from transformers import AutoTokenizer, set_seed
    from trl import SFTConfig, SFTTrainer

    adapter_dir = Path(prep["adapter_dir"])
    acfg = json.loads((adapter_dir / "adapter_config.json").read_text())
    base = acfg["base_model_name_or_path"]
    examples = to_examples(prep["rows"])
    started = S.utc_now()
    set_seed(args.seed)
    revision = S.resolve_base_revision(base)
    tokenizer = AutoTokenizer.from_pretrained(base, revision=revision)
    length_stats = S.check_no_truncation(tokenizer, examples, args.max_length)

    model = S.build_model({"base_model": base, "quantization": "none"}, revision)   # bf16, as train_sft.py
    model = PeftModel.from_pretrained(model, str(adapter_dir), is_trainable=True)   # continue the SFT adapter
    n_train = sum(p.numel() for p in model.parameters() if p.requires_grad)
    if n_train == 0:
        raise TrainOnExportError("adapter loaded with no trainable parameters")

    scratch = Path(prep["scratch"])
    scratch.mkdir(parents=True, exist_ok=True)
    cfg = SFTConfig(
        output_dir=str(scratch / "trainer_state"), report_to="none", seed=args.seed, data_seed=args.seed,
        max_steps=args.steps, learning_rate=args.learning_rate, lr_scheduler_type="constant",
        per_device_train_batch_size=1, gradient_accumulation_steps=args.grad_accum, bf16=True,
        gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
        max_length=args.max_length, completion_only_loss=True, packing=False,
        logging_steps=1, logging_first_step=True, save_strategy="no", eval_strategy="no",
        dataloader_num_workers=0)
    trainer = SFTTrainer(model=model, args=cfg, train_dataset=Dataset.from_list(examples), processing_class=tokenizer)
    if len(trainer.train_dataset) != len(examples):
        raise TrainOnExportError("TRL dropped examples during preparation")
    result = trainer.train()
    loss_per_step = [{"step": h["step"], "loss": h["loss"]} for h in trainer.state.log_history if "loss" in h]

    adapter_out = scratch / "adapter"
    trainer.save_model(str(adapter_out))
    (scratch / "SCRATCH_ONLY.txt").write_text("Adapter from the Stage 5 export-trains proof. Never serve, "
                                              "evaluate or build on it.\n")
    report = {"export_dir": prep["export_dir"], "export_episodes_sha256": prep["episodes_sha256"],
              "export_manifest_sha256": prep["manifest_sha256"], "export_split": REQUIRED_SPLIT,
              "n_exported_rows": prep["n_exported"], "n_training_rows": len(examples),
              "batch_id": prep["manifest"]["batch_id"], "grader_version": prep["manifest"]["grader_version"],
              "grader_hash": prep["manifest"]["grader_hash"],
              "input_adapter": str(adapter_dir), "input_adapter_sha256": sha256_file(adapter_dir / "adapter_model.safetensors"),
              "base_model": base, "base_model_revision": revision, "trainable_parameters": n_train,
              "steps_requested": args.steps, "steps_done": result.global_step, "learning_rate": args.learning_rate,
              "grad_accum": args.grad_accum, "seed": args.seed, "max_length": args.max_length,
              "token_lengths": length_stats, "loss_per_step": loss_per_step,
              "output_adapter": str(adapter_out), "output_adapter_sha256": sha256_file(adapter_out / "adapter_model.safetensors"),
              "output_adapter_use": "scratch only; never used for anything else",
              "libraries": S.lib_versions(), "started_utc": started, "ended_utc": S.utc_now()}
    (scratch / "train_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export_dir")
    ap.add_argument("--steps", type=int, default=5)
    ap.add_argument("--scratch", default=None, help=f"default {DEFAULT_SCRATCH_ROOT}/<episodes sha256[:12]>")
    ap.add_argument("--adapter-dir", default=str(DEFAULT_ADAPTER_DIR))
    ap.add_argument("--learning-rate", type=float, default=5e-5)
    ap.add_argument("--grad-accum", type=int, default=1)
    ap.add_argument("--max-length", type=int, default=2048)
    ap.add_argument("--seed", type=int, default=20261216)
    args = ap.parse_args(argv)
    try:
        if args.steps < 1:
            raise TrainOnExportError("--steps must be at least 1")
        scratch = args.scratch
        if scratch is None:
            manifest = json.loads((Path(args.export_dir) / "manifest.json").read_text())
            scratch = DEFAULT_SCRATCH_ROOT / manifest["files"]["episodes.jsonl"][:12]
        prep = prepare(args.export_dir, scratch, args.adapter_dir)
        report = run_training(prep, args)
    except (TrainOnExportError, OSError, KeyError, ValueError) as e:
        print(f"train_on_export refused: {e}", file=sys.stderr)
        return 2
    print(json.dumps({k: report[k] for k in ("export_episodes_sha256", "n_training_rows", "steps_done",
                                             "loss_per_step")}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
