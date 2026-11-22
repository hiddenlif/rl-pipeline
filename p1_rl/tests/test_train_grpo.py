"""CPU-only tests for train_grpo.py: config loading, data guard, dataset construction (truth survives
`datasets`), and the logging reward wrapper. No GPU, no model, no vLLM. Reads only splits/train.jsonl
(for the real-data round trip) and splits/manifest.json."""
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
