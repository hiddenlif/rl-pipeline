"""Build Project 1 episode specs and input bundles from dev, train and train_hardneg items.

Layout (content-addressed, see worker.bundle_dir):
  <bundles_root>/<sha256 hex of bundle.json>/bundle.json   mounted read-only into the container
  <bundles_root>/<sha256 hex of bundle.json>/truth.json    host only; read by P1Grader, never mounted

bundle.json is {"messages": <item prompt>, "params": {...}, "model": "<served model name>"} serialized
deterministically, and the spec's input_bundle_hash is sha256 over those exact bytes. The model name is
inside the bundle, so the same item run against a different served model is a different bundle and a
different episode.

Only the dev, train and train_hardneg splits can be loaded here. The held-out split is touched only by the
frozen eval harness.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from ledger import default_attempt_policy  # noqa: E402
from worker import bundle_dir, sha256_bytes, sha256_file  # noqa: E402

P1_DIR = _HERE.parent / "p1_rl"

# Scaffold = how an item becomes a model request. v1: the item's `prompt` chat messages verbatim, sent to
# an OpenAI-compatible vLLM server's /v1/chat/completions (default chat template), no extra system text,
# no tools, one turn. Same prompt and decode as eval_harness's LLM.chat call. Bump on any change to that.
SCAFFOLD_VERSION = "p1-chat-v1"
DEFAULT_SEED = 1234
DEFAULT_PARAMS = {"mode": "chat", "temperature": 0.0, "max_tokens": 768}


LOADABLE_SPLITS = ("dev", "train", "train_hardneg")


def load_items(split: str = "dev", limit: int | None = None, p1_dir: Path = P1_DIR) -> list[dict]:
    """Items of the dev, train or train_hardneg split. The held-out split is refused before any file is
    opened; every item must carry the split it was loaded as."""
    if split not in LOADABLE_SPLITS:
        raise ValueError(f"p1_episodes cannot load split {split!r}: only {list(LOADABLE_SPLITS)}. Held-out data "
                         "is touched only by the frozen evaluation harness")
    items = []
    with open(Path(p1_dir) / "splits" / f"{split}.jsonl", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                it = json.loads(line)
                if it.get("split") != split:
                    raise ValueError(f"item {it.get('id')} in {split}.jsonl has split {it.get('split')!r}")
                items.append(it)
                if limit is not None and len(items) >= limit:
                    break
    return items


def local_image_id(docker_client, tag: str) -> str:
    """The local image ID ('sha256:<64 hex>'), the digest the spec pins and the worker runs."""
    return docker_client.images.get(tag).id


def resolve_model_revision(model_id: str) -> str:
    """Commit hash from the HF cache refs/main (offline, same source the eval harness records)."""
    from huggingface_hub import constants
    ref = Path(constants.HF_HUB_CACHE) / ("models--" + model_id.replace("/", "--")) / "refs" / "main"
    if not ref.exists():
        raise FileNotFoundError(f"no cached revision for {model_id} at {ref}")
    return ref.read_text().strip()


def adapter_sha256(adapter_dir: str | Path | None) -> str | None:
    if adapter_dir is None:
        return None
    for name in ("adapter_model.safetensors", "adapter_model.bin"):
        p = Path(adapter_dir) / name
        if p.exists():
            return sha256_file(p)
    raise FileNotFoundError(f"no adapter weights in {adapter_dir}")


def build_episode(item: dict, *, bundles_root: str | Path, image_digest: str, model_id: str,
                  model_revision: str, served_model: str | None = None, adapter_sha: str | None = None,
                  time_budget_s: float = 300, seed: int = DEFAULT_SEED, params: dict | None = None,
                  attempt_policy: dict | None = None) -> dict:
    """Write the item's bundle dir (idempotent) and return the episode spec."""
    params = dict(DEFAULT_PARAMS if params is None else params)
    bundle = {"messages": item["prompt"], "params": params, "model": served_model or model_id}
    raw = json.dumps(bundle, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    h = "sha256:" + sha256_bytes(raw)
    d = bundle_dir(bundles_root, h)
    d.mkdir(parents=True, exist_ok=True)
    if (d / "bundle.json").exists():
        if (d / "bundle.json").read_bytes() != raw:
            raise RuntimeError(f"bundle dir {d} holds different bytes than its name says")
    else:
        (d / "bundle.json").write_bytes(raw)
    # host only. `tags` is what the exporter checks and records; the container never sees this file.
    tags = {"split": item.get("split"), "family_id": item.get("family_id"), "case_type": item.get("case_type")}
    (d / "truth.json").write_text(json.dumps({"item_id": item["id"], "truth": item["truth"], "tags": tags},
                                             sort_keys=True, ensure_ascii=False))
    return {"task_id": item["id"], "input_bundle_hash": h, "image_digest": image_digest,
            "model_id": model_id, "model_revision": model_revision, "adapter_sha256": adapter_sha,
            "scaffold_version": SCAFFOLD_VERSION, "seed": seed, "params": params,
            "time_budget_s": time_budget_s, "attempt_policy": attempt_policy or default_attempt_policy()}
