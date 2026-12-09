"""CPU-only tests for train_grpo.py: config loading, data guard, dataset construction (truth survives
`datasets`), and the logging reward wrapper. No GPU, no model, no vLLM. Reads only splits/train.jsonl
(for the real-data round trip), splits/train_hardneg.jsonl (+ its manifest) and splits/manifest.json."""
import copy
import json
import sys
from pathlib import Path

import pytest

P1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P1))

import reward  # noqa: E402
import train_grpo as tg  # noqa: E402

FIX = json.loads((P1 / "fixtures" / "reward_v1_fixtures.json").read_text())
TRUTH = FIX["truths"]["A"]
PERFECT = FIX["fixtures"][0]["completion"]
TRAIN_FAMS = {"F001", "F002"}
CFG_PATH = P1 / "configs" / "grpo_v1.yaml"

ROW = {
    "id": "p1-train-000000", "split": "train", "family_id": "F002", "case_type": "normal_new",
    "prompt": [{"role": "system", "content": "SYS"}, {"role": "user", "content": "USER"}],
    "truth": TRUTH, "meta": {},
}


# ---------------------------------------------------------------- config

def test_config_loads_and_has_the_decided_settings():
    cfg = tg.load_config(CFG_PATH)
    g = cfg["grpo"]
    assert cfg["reward_version"] == "v1"
    assert g["num_generations"] == 8 and g["temperature"] == 0.9
    assert g["use_vllm"] is True and g["vllm_mode"] == "colocate"
    assert g["beta"] == 0.0 and g["learning_rate"] == 1.0e-5
    assert g["generation_batch_size"] // g["num_generations"] == 4  # 4 distinct prompts per step
    assert g["save_strategy"] == "steps" and g["save_steps"] == 50 and g["logging_steps"] == 1
    assert cfg["seed"] == 20261122


def test_config_rejects_missing_keys_non_colocate_and_bad_batch(tmp_path):
    import yaml
    cfg = yaml.safe_load(CFG_PATH.read_text())
    p = tmp_path / "bad.yaml"

    bad = copy.deepcopy(cfg)
    del bad["grpo"]["temperature"]
    p.write_text(yaml.safe_dump(bad))
    with pytest.raises(tg.GRPOError, match="temperature"):
        tg.load_config(p)

    bad = copy.deepcopy(cfg)
    bad["grpo"]["vllm_mode"] = "server"
    p.write_text(yaml.safe_dump(bad))
    with pytest.raises(tg.GRPOError, match="colocate"):
        tg.load_config(p)

    bad = copy.deepcopy(cfg)
    bad["grpo"]["generation_batch_size"] = 30
    p.write_text(yaml.safe_dump(bad))
    with pytest.raises(tg.GRPOError, match="multiple"):
        tg.load_config(p)


# ---------------------------------------------------------------- data guard

def test_guard_accepts_train_rows():
    tg.guard_rows([ROW], TRAIN_FAMS)


def test_guard_rejects_non_train_split():
    for split in ("dev", "heldout"):
        bad = dict(ROW, id="p1-train-000001", split=split)
        with pytest.raises(tg.GRPOError, match="split"):
            tg.guard_rows([ROW, bad], TRAIN_FAMS)


def test_guard_rejects_non_train_family_id_and_duplicates():
    with pytest.raises(tg.GRPOError, match="train families"):
        tg.guard_rows([dict(ROW, id="p1-train-000001", family_id="F999")], TRAIN_FAMS)
    with pytest.raises(tg.GRPOError, match="not p1-train-"):
        tg.guard_rows([dict(ROW, id="p1-dev-000001")], TRAIN_FAMS)
    with pytest.raises(tg.GRPOError, match="duplicate"):
        tg.guard_rows([ROW, ROW], TRAIN_FAMS)
    with pytest.raises(tg.GRPOError):
        tg.guard_rows([], TRAIN_FAMS)


def test_check_paths_refuses_other_split_files_and_sft_dir(tmp_path):
    cfg = tg.load_config(CFG_PATH)
    tg.check_paths(cfg, tmp_path / "out")
    for name in ("dev.jsonl", "heldout.jsonl"):
        bad = dict(cfg, train_data=f"p1_rl/splits/{name}")
        with pytest.raises(tg.GRPOError, match="train_data"):
            tg.check_paths(bad, tmp_path / "out")
    with pytest.raises(tg.GRPOError, match="SFT adapter"):
        tg.check_paths(cfg, tg.SFT_DIR)
    with pytest.raises(tg.GRPOError, match="SFT adapter"):
        tg.check_paths(cfg, tg.SFT_DIR / "sub")
    with pytest.raises(tg.GRPOError, match="splits"):
        tg.check_paths(cfg, tg.SPLITS_DIR / "x")


def test_real_train_file_passes_the_guard_and_round_trips_through_datasets():
    """The real 1,800 rows (train.jsonl only): guard passes, and `truth` comes back from `datasets` unchanged."""
    from datasets import Dataset
    examples = tg.load_train_examples(tg.TRAIN_PATH, tg.MANIFEST_PATH)
    assert len(examples) == 1800
    ds = Dataset.from_list(examples)
    assert set(ds.column_names) == set(tg.DATASET_COLUMNS)
    for ex, row in zip(examples, ds):
        assert row["truth"] == ex["truth"]            # nested dict intact, no added None keys
        assert row["prompt"] == ex["prompt"]
        assert row["split"] == "train"
    assert isinstance(ds[0]["truth"], dict)


def test_example_shape():
    ex = tg.to_example(ROW)
    assert set(ex) == set(tg.DATASET_COLUMNS)
    assert [m["role"] for m in ex["prompt"]] == ["system", "user"]
    with pytest.raises(tg.GRPOError):
        tg.to_example(dict(ROW, prompt=ROW["prompt"][:1]))
    with pytest.raises(tg.GRPOError):
        tg.to_example(dict(ROW, truth="x"))


# ---------------------------------------------------------------- extra_train_data (hard negatives)

def _hn_rows(n=3):
    rows = [json.loads(l) for l in tg.HARDNEG_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    return rows[:n]


def _write_hn(tmp_path, rows, manifest_sha=None):
    """A temp stand-in for train_hardneg.jsonl plus a matching (or deliberately wrong) hardneg manifest."""
    f = tmp_path / "train_hardneg.jsonl"
    f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    m = tmp_path / "hardneg_manifest.json"
    m.write_text(json.dumps({"sha256": {f.name: manifest_sha or tg.sha256_file(f)}}), encoding="utf-8")
    return f, m


def _extra_cfg(path):
    return {"extra_train_data": [str(path)]}


def test_extra_train_data_accepts_the_real_hard_negative_file():
    cfg = {"extra_train_data": ["p1_rl/splits/train_hardneg.jsonl"]}
    ex, recs = tg.load_extra_examples(cfg, tg.MANIFEST_PATH)
    assert len(ex) == 240 and all(e["split"] == "train_hardneg" for e in ex)
    assert recs == [{"path": str(tg.HARDNEG_PATH), "sha256": tg.sha256_file(tg.HARDNEG_PATH), "n_rows": 240}]
    assert all(e["id"].startswith("p1-train_hardneg-") for e in ex)
    # no extra_train_data -> nothing added
    assert tg.load_extra_examples({}, tg.MANIFEST_PATH) == ([], [])


def test_extra_train_data_refuses_wrong_paths():
    for rel in ("p1_rl/splits/dev.jsonl", "p1_rl/splits/heldout.jsonl", "p1_rl/splits/train.jsonl",
                "p1_rl/demonstrations.jsonl", "p1_rl/splits/train_hardneg_copy.jsonl"):
        with pytest.raises(tg.GRPOError, match="only allowed entry"):
            tg.load_extra_examples({"extra_train_data": [rel]}, tg.MANIFEST_PATH)
    with pytest.raises(tg.GRPOError, match="twice"):
        tg.check_extra_paths({"extra_train_data": ["p1_rl/splits/train_hardneg.jsonl"] * 2})


def test_extra_train_data_refuses_hash_mismatch(tmp_path):
    f, m = _write_hn(tmp_path, _hn_rows(), manifest_sha="0" * 64)
    with pytest.raises(tg.GRPOError, match="sha256"):
        tg.load_extra_examples(_extra_cfg(f), tg.MANIFEST_PATH, allowed=f, hn_manifest_path=m)
    # the same rows with a matching hash pass, so the refusal above was the hash
    f, m = _write_hn(tmp_path, _hn_rows())
    ex, recs = tg.load_extra_examples(_extra_cfg(f), tg.MANIFEST_PATH, allowed=f, hn_manifest_path=m)
    assert len(ex) == 3 and recs[0]["n_rows"] == 3
    # a file edited after the manifest was written is refused
    f.write_text(f.read_text(encoding="utf-8").replace("p1-train_hardneg-000000", "p1-train_hardneg-000009"),
                 encoding="utf-8")
    with pytest.raises(tg.GRPOError, match="sha256"):
        tg.load_extra_examples(_extra_cfg(f), tg.MANIFEST_PATH, allowed=f, hn_manifest_path=m)


def test_extra_train_data_refuses_non_train_family(tmp_path):
    rows = _hn_rows()
    rows[1] = dict(rows[1], family_id="F999")
    f, m = _write_hn(tmp_path, rows)
    with pytest.raises(tg.GRPOError, match="train families"):
        tg.load_extra_examples(_extra_cfg(f), tg.MANIFEST_PATH, allowed=f, hn_manifest_path=m)
    # a real dev or heldout family id (from the manifest) is refused too
    mf = json.loads(tg.MANIFEST_PATH.read_text(encoding="utf-8"))["splits"]
    for s in ("dev", "heldout"):
        rows = _hn_rows()
        rows[0] = dict(rows[0], family_id=mf[s]["family_ids"][0])
        f, m = _write_hn(tmp_path, rows)
        with pytest.raises(tg.GRPOError, match="train families"):
            tg.load_extra_examples(_extra_cfg(f), tg.MANIFEST_PATH, allowed=f, hn_manifest_path=m)


def test_extra_train_data_refuses_dev_heldout_and_train_split_values(tmp_path):
    for split in ("dev", "heldout", "train"):
        rows = _hn_rows()
        rows[2] = dict(rows[2], split=split)
        f, m = _write_hn(tmp_path, rows)
        with pytest.raises(tg.GRPOError, match="split"):
            tg.load_extra_examples(_extra_cfg(f), tg.MANIFEST_PATH, allowed=f, hn_manifest_path=m)


def test_extra_train_data_refuses_bad_ids(tmp_path):
    rows = _hn_rows()
    rows[0] = dict(rows[0], id="p1-dev-000001")
    f, m = _write_hn(tmp_path, rows)
    with pytest.raises(tg.GRPOError, match="p1-train_hardneg-"):
        tg.load_extra_examples(_extra_cfg(f), tg.MANIFEST_PATH, allowed=f, hn_manifest_path=m)
    f, m = _write_hn(tmp_path, [_hn_rows()[0]] * 2)
    with pytest.raises(tg.GRPOError, match="duplicate"):
        tg.load_extra_examples(_extra_cfg(f), tg.MANIFEST_PATH, allowed=f, hn_manifest_path=m)


def test_hard_negative_rows_pass_the_reward_split_guard_and_train_guard_still_refuses_them():
    ex, _ = tg.load_extra_examples({"extra_train_data": ["p1_rl/splits/train_hardneg.jsonl"]}, tg.MANIFEST_PATH)
    comps = [[{"role": "assistant", "content": "no answer here"}]] * 2
    got = reward.make_grpo_reward("v1")([None] * 2, comps, [ex[0]["truth"]] * 2, split=[ex[0]["split"]] * 2)
    assert len(got) == 2  # 'train_hardneg' is not 'heldout'
    # the plain train.jsonl guard still refuses hard-negative rows (split / id prefix)
    with pytest.raises(tg.GRPOError):
        tg.guard_rows(_hn_rows(1), tg.load_train_families(tg.MANIFEST_PATH))


def test_config_extra_train_data_must_be_a_list(tmp_path):
    import yaml
    cfg = yaml.safe_load(CFG_PATH.read_text())
    cfg["extra_train_data"] = "p1_rl/splits/train_hardneg.jsonl"
    p = tmp_path / "bad.yaml"
    p.write_text(yaml.safe_dump(cfg))
    with pytest.raises(tg.GRPOError, match="list"):
        tg.load_config(p)


def test_v2_configs_differ_from_v1_only_where_intended():
    import yaml
    v1 = yaml.safe_load(CFG_PATH.read_text())
    for name, steps in (("grpo_v2", None), ("grpo_v2_smoke", 20)):
        cfg = tg.load_config(P1 / "configs" / f"{name}.yaml")
        want = copy.deepcopy(v1)
        want.update(name=name, output_dir=f"checkpoints/{name}", reward_version="v2",
                    extra_train_data=["p1_rl/splits/train_hardneg.jsonl"])
        if steps:
            want["grpo"].update(max_steps=steps, save_strategy="no")
        assert cfg == want
        assert tg.check_extra_paths(cfg) == [tg.HARDNEG_PATH.resolve()]


# ---------------------------------------------------------------- reward wrapper

def _batch(n_items=2, g=3):
    ids = [f"p1-train-{i:06d}" for i in range(n_items) for _ in range(g)]
    comps = [[{"role": "assistant", "content": PERFECT}]] * g + ["no answer here"] * g
    return dict(prompts=[None] * len(ids), completions=comps, truth=[TRUTH] * len(ids),
                split=["train"] * len(ids), id=ids, family_id=["F002"] * len(ids),
                case_type=["normal_new"] * len(ids), completion_ids=[[1, 2, 3]] * len(ids))


class _State:
    global_step = 6


def test_wrapper_returns_exactly_the_base_rewards_and_logs_every_completion(tmp_path):
    w = tg.RolloutLogReward(tmp_path / "rollouts.jsonl", "v1", num_generations=3, max_completion_length=512)
    batch = _batch()
    metrics = {}
    got = w(**batch, trainer_state=_State(), log_metric=lambda k, v: metrics.setdefault(k, []).append(v))
    w.close()
    expected = reward.make_grpo_reward("v1")(batch["prompts"], batch["completions"], batch["truth"],
                                             split=batch["split"])
    assert got == expected and got == [3.0, 3.0, 3.0, 0.0, 0.0, 0.0]
    lines = [json.loads(l) for l in (tmp_path / "rollouts.jsonl").read_text().splitlines()]
    assert len(lines) == 6 and w.n_logged == 6
    first = lines[0]
    assert first["step"] == 7 and first["item_id"] == "p1-train-000000" and first["sample_idx"] == 0
    assert first["reward"] == 3.0 and first["passed"] is True and first["parse_ok"] is True
    assert first["tp"] == 2 and first["fp"] == 0 and first["completion_tokens"] == 3
    assert first["completion"] == PERFECT
    for k in ("family_id", "case_type", "revision_correct", "clause_correct", "fn", "invented",
              "n_violations", "pred_flags", "hit_max_len", "reward_version"):
        assert k in first
    assert lines[3]["parse_ok"] is False and lines[3]["reward"] == 0.0 and lines[5]["sample_idx"] == 2
    # group 0 is all 3.0 and group 1 is all 0.0, so both groups have zero reward variance
    assert metrics["diag/zero_variance_group_frac"] == [1.0]
    assert metrics["diag/pass_rate"] == [0.5] and metrics["diag/parse_fail_rate"] == [0.5]
    assert metrics["diag/flags_raised_per_completion"] == [1.0]


def test_wrapper_zero_variance_fraction_mixed_groups():
    f = tg.RolloutLogReward.zero_variance_group_fraction
    assert f([1.0, 1.0, 2.0, 3.0], ["a", "a", "b", "b"], 2) == 0.5
    assert f([1.0, 1.0, 2.0, 3.0], None, 2) == 0.5


def test_wrapper_appends_not_overwrites(tmp_path):
    p = tmp_path / "r.jsonl"
    w = tg.RolloutLogReward(p, "v1", num_generations=3)
    w(**_batch())
    w.close()
    w2 = tg.RolloutLogReward(p, "v1", num_generations=3)
    w2(**_batch())
    w2.close()
    assert len(p.read_text().splitlines()) == 12


def test_wrapper_refuses_heldout_row_and_writes_nothing(tmp_path):
    w = tg.RolloutLogReward(tmp_path / "r.jsonl", "v1", num_generations=3)
    batch = _batch()
    batch["split"] = ["train"] * 5 + ["heldout"]
    with pytest.raises(RuntimeError, match="held-out"):
        w(**batch)
    w.close()
    assert (tmp_path / "r.jsonl").read_text() == ""


def test_wrapper_detects_a_disagreeing_base(tmp_path):
    w = tg.RolloutLogReward(tmp_path / "r.jsonl", "v1", num_generations=3)
    w._base = lambda prompts, completions, truth, split=None, **kw: [99.0] * len(completions)
    with pytest.raises(tg.GRPOError, match="disagrees"):
        w(**_batch())
    w.close()


def test_wrapper_name_matches_base_and_works_without_trainer_state(tmp_path):
    w = tg.RolloutLogReward(tmp_path / "r.jsonl", "v1", num_generations=3)
    assert w.__name__ == reward.make_grpo_reward("v1").__name__
    out = w(**_batch())
    w.close()
    assert len(out) == 6
    assert json.loads((tmp_path / "r.jsonl").read_text().splitlines()[0])["step"] is None
