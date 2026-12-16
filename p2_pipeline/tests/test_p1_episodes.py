"""p1_episodes: split loading, truth tags, and the bundle identity pin. No Docker, no model."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

P2 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(P2))
import p1_episodes as P1E  # noqa: E402
import worker as W  # noqa: E402

DIGEST = "sha256:" + "a" * 64
TRUTH = {"governing_revision": "Rev 07", "clause": "6.3", "violations": ["Viability"],
         "record_parameters": ["Viability"], "disagreement_parameters": []}


def item(i=0, split="dev", family="F001", case="normal_new"):
    return {"id": f"p1-{split}-{i:06d}", "split": split, "family_id": family, "case_type": case,
            "prompt": [{"role": "system", "content": "sys"}, {"role": "user", "content": f"user {i}"}],
            "truth": TRUTH}


def write_splits(root: Path, **per_split):
    (root / "splits").mkdir(parents=True)
    for name, items in per_split.items():
        (root / "splits" / f"{name}.jsonl").write_text("".join(json.dumps(it) + "\n" for it in items))


# ------------------------------------------------------------------ load_items

def test_load_items_accepts_dev_train_and_train_hardneg(tmp_path):
    write_splits(tmp_path, dev=[item(0, "dev"), item(1, "dev")], train=[item(0, "train")],
                 train_hardneg=[item(0, "train_hardneg")])
    assert [i["id"] for i in P1E.load_items("dev", p1_dir=tmp_path)] == ["p1-dev-000000", "p1-dev-000001"]
    assert [i["split"] for i in P1E.load_items("train", p1_dir=tmp_path)] == ["train"]
    assert [i["split"] for i in P1E.load_items("train_hardneg", p1_dir=tmp_path)] == ["train_hardneg"]
    assert len(P1E.load_items("dev", limit=1, p1_dir=tmp_path)) == 1


def test_load_items_refuses_heldout_and_unknown_splits_naming_the_frozen_harness(tmp_path):
    # no heldout file exists in tmp_path at all: the refusal must come before any file is opened
    write_splits(tmp_path, dev=[item(0)])
    with pytest.raises(ValueError, match="frozen evaluation harness"):
        P1E.load_items("heldout", p1_dir=tmp_path)
    with pytest.raises(ValueError, match="frozen evaluation harness"):
        P1E.load_items("held-out", p1_dir=tmp_path)
    with pytest.raises(ValueError):
        P1E.load_items("test", p1_dir=tmp_path)


def test_load_items_refuses_a_file_holding_items_of_another_split(tmp_path):
    write_splits(tmp_path, train=[item(0, "train"), item(1, "heldout")])
    with pytest.raises(ValueError, match="heldout"):
        P1E.load_items("train", p1_dir=tmp_path)


# ------------------------------------------------------------------ tags in truth.json

def test_truth_json_carries_tags_and_bundle_does_not(tmp_path):
    spec = P1E.build_episode(item(3, "train", "F009", "by_date_old"), bundles_root=tmp_path,
                             image_digest=DIGEST, model_id="m", model_revision="r")
    d = W.bundle_dir(tmp_path, spec["input_bundle_hash"])
    t = json.loads((d / "truth.json").read_text())
    assert t["tags"] == {"split": "train", "family_id": "F009", "case_type": "by_date_old"}
    assert t["item_id"] == "p1-train-000003" and t["truth"] == TRUTH
    raw = (d / "bundle.json").read_bytes()
    assert b"F009" not in raw and b"by_date_old" not in raw and b"tags" not in raw


# ------------------------------------------------------------------ bundle identity pin

def test_bundle_bytes_and_hash_are_pinned(tmp_path):
    """bundle.json bytes define episode identity. If this fails, every recorded episode hash is orphaned."""
    it = {"id": "p1-dev-synth-0", "split": "dev",
          "prompt": [{"role": "system", "content": "sys"}, {"role": "user", "content": "user 0"}],
          "truth": {"governing_revision": "Rev 07"}}
    spec = P1E.build_episode(it, bundles_root=tmp_path, image_digest=DIGEST, model_id="m", model_revision="r")
    raw = W.bundle_path_for(tmp_path, spec).read_bytes()
    assert raw == (b'{"messages":[{"content":"sys","role":"system"},{"content":"user 0","role":"user"}],'
                   b'"model":"m","params":{"max_tokens":768,"mode":"chat","temperature":0.0}}')
    assert hashlib.sha256(raw).hexdigest() == "47794fe53d0e0ad36c8fd784642eaca2f9d18b66a21b270381c3fe1f91bd70d6"
    assert spec["input_bundle_hash"] == "sha256:47794fe53d0e0ad36c8fd784642eaca2f9d18b66a21b270381c3fe1f91bd70d6"
