"""train_on_export guards (spec section 5), on CPU. The training itself is never run here."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
P2 = HERE.parent
sys.path.insert(0, str(P2))
sys.path.insert(0, str(HERE))
import train_on_export as T  # noqa: E402
from test_export import GV, Rig, lines  # noqa: E402,F401


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def make_export(rig, *, split="train", passes=(True, True, False), name="export"):
    for i, p in enumerate(passes):
        rig.done(f"t{i}", p, split=split)
    return rig.export(rig.batch(), rig.tmp / name, split=split)


def rewrite(export, rows, manifest_edit=None):
    """Replace episodes.jsonl and keep the manifest's hash right, so only the guard under test can fire."""
    data = b"".join((json.dumps(r, sort_keys=True) + "\n").encode() for r in rows)
    (export / "episodes.jsonl").write_bytes(data)
    m = json.loads((export / "manifest.json").read_text())
    m["files"]["episodes.jsonl"] = hashlib.sha256(data).hexdigest()
    m["counts"]["exported"] = len(rows)
    (export / "manifest.json").write_text(json.dumps(m, indent=2))


def test_a_train_export_loads_and_only_passing_rows_are_kept(rig):
    export = make_export(rig)
    manifest, rows = T.load_export(export)
    assert manifest["split"] == "train" and len(rows) == 3
    kept = T.select_passing(rows)
    assert [r["task_id"] for r in kept] == ["t0", "t1"] and all(r["passed"] for r in kept)
    ex = T.to_examples(kept)
    assert ex[0]["prompt"][0]["role"] == "system" and ex[0]["completion"][0]["role"] == "assistant"
    assert set(ex[0]) == {"prompt", "completion"}


@pytest.mark.parametrize("split", ["dev", "train_hardneg"])
def test_any_split_other_than_train_is_refused(rig, split):
    export = make_export(rig, split=split)
    with pytest.raises(T.TrainOnExportError, match="split"):
        T.load_export(export)


def test_a_row_tagged_with_another_split_is_refused_even_if_the_manifest_says_train(rig):
    export = make_export(rig)
    rows = lines(export / "episodes.jsonl")
    rows[1]["tags"]["split"] = "dev"
    rewrite(export, rows)
    with pytest.raises(T.TrainOnExportError, match="split.*dev|dev.*split"):
        T.load_export(export)


def test_a_row_without_tags_is_refused(rig):
    export = make_export(rig)
    rows = lines(export / "episodes.jsonl")
    del rows[0]["tags"]
    rewrite(export, rows)
    with pytest.raises(T.TrainOnExportError, match="split"):
        T.load_export(export)


@pytest.mark.parametrize("name", ["episodes.jsonl", "not_exported.jsonl"])
def test_a_hash_mismatch_is_refused(rig, name):
    export = make_export(rig, passes=(True, False))
    with open(export / name, "ab") as f:
        f.write(b"\n" if name == "not_exported.jsonl" else b" ")
    with pytest.raises(T.TrainOnExportError, match="sha256"):
        T.load_export(export)


def test_hand_editing_a_row_after_export_is_caught_by_the_hash(rig):
    export = make_export(rig)
    text = (export / "episodes.jsonl").read_text().replace('"passed":false', '"passed":true')
    (export / "episodes.jsonl").write_text(text)
    with pytest.raises(T.TrainOnExportError, match="sha256"):
        T.load_export(export)


def test_no_passing_rows_is_refused(rig):
    export = make_export(rig, passes=(False, False))
    _, rows = T.load_export(export)
    with pytest.raises(T.TrainOnExportError, match="no passing"):
        T.select_passing(rows)


def test_an_empty_export_is_refused(rig):
    export = make_export(rig, passes=(True,))
    rewrite(export, [])
    _, rows = T.load_export(export)
    with pytest.raises(T.TrainOnExportError, match="no passing"):
        T.select_passing(rows)


def test_missing_manifest_and_row_count_mismatch_are_refused(rig, tmp_path):
    with pytest.raises(T.TrainOnExportError, match="manifest"):
        T.load_export(tmp_path / "nowhere")
    export = make_export(rig)
    m = json.loads((export / "manifest.json").read_text())
    m["counts"]["exported"] = 99
    (export / "manifest.json").write_text(json.dumps(m))
    with pytest.raises(T.TrainOnExportError, match="count"):
        T.load_export(export)


def test_scratch_dir_guard(rig, tmp_path):
    export = make_export(rig)
    ok = tmp_path / "scratch" / "run"
    assert T.check_scratch(ok, export) == ok.resolve()
    for bad in (T.REPO / "checkpoints" / "x", T.REPO / "p1_rl" / "splits" / "x", export / "inside",
                T.DEFAULT_ADAPTER_DIR):
        with pytest.raises(T.TrainOnExportError, match="scratch"):
            T.check_scratch(bad, export)
    full = tmp_path / "full"
    full.mkdir()
    (full / "f").write_text("x")
    with pytest.raises(T.TrainOnExportError, match="scratch"):
        T.check_scratch(full, export)


def test_main_runs_the_guards_before_any_training_and_hands_only_passing_rows_on(rig, monkeypatch, tmp_path):
    export = make_export(rig)
    seen = {}

    def fake_training(prep, args):
        seen["rows"] = [r["task_id"] for r in prep["rows"]]
        seen["sha"] = prep["episodes_sha256"]
        seen["steps"] = args.steps
        return {"export_episodes_sha256": prep["episodes_sha256"], "n_training_rows": len(prep["rows"]),
                "steps_done": args.steps, "loss_per_step": []}
    monkeypatch.setattr(T, "run_training", fake_training)
    rc = T.main([str(export), "--steps", "5", "--scratch", str(tmp_path / "scr")])
    assert rc == 0 and seen["rows"] == ["t0", "t1"] and seen["steps"] == 5
    assert seen["sha"] == json.loads((export / "manifest.json").read_text())["files"]["episodes.jsonl"]

    bad = make_export(Rig(tmp_path / "dev-rig"), split="dev")
    seen.clear()
    assert T.main([str(bad), "--steps", "5", "--scratch", str(tmp_path / "scr2")]) == 2 and not seen
    assert T.main([str(export), "--steps", "0", "--scratch", str(tmp_path / "scr3")]) == 2 and not seen
