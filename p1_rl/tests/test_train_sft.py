"""CPU-only tests for train_sft.py: conversion, data guard, config loading, truncation check.
No GPU and no model download; the Qwen tokenizer is used only if it is already cached."""
import copy
import json
import sys
from pathlib import Path

import pytest

P1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P1))

import train_sft as ts  # noqa: E402

ROW = {
    "id": "p1-train-000000", "family_id": "F002", "case_type": "normal_new",
    "messages": [
        {"role": "system", "content": "SYS"},
        {"role": "user", "content": "USER"},
        {"role": "assistant", "content": "reasoning\n<answer>\n{}\n</answer>"},
    ],
}
TRAIN_FAMS = {"F001", "F002"}


def test_conversion_prompt_completion():
    ex = ts.to_prompt_completion(ROW)
    assert set(ex) == {"prompt", "completion"}
    assert [m["role"] for m in ex["prompt"]] == ["system", "user"]
    assert ex["completion"] == [ROW["messages"][2]]
    assert ex["completion"][0]["role"] == "assistant"


def test_conversion_rejects_bad_roles():
    bad = copy.deepcopy(ROW)
    bad["messages"] = bad["messages"][:2]
    with pytest.raises(ts.SFTError):
        ts.to_prompt_completion(bad)


def test_guard_accepts_train_rows():
    ts.guard_rows([ROW], TRAIN_FAMS)


def test_guard_rejects_non_train_id():
    for bad_id in ("p1-dev-000001", "p1-heldout-000001", "x-train-1"):
        bad = dict(ROW, id=bad_id)
        with pytest.raises(ts.SFTError, match="not p1-train-"):
            ts.guard_rows([ROW, bad], TRAIN_FAMS)


def test_guard_rejects_non_train_family():
    bad = dict(ROW, id="p1-train-000001", family_id="F999")
    with pytest.raises(ts.SFTError, match="train families"):
        ts.guard_rows([ROW, bad], TRAIN_FAMS)


def test_guard_rejects_duplicates_and_empty():
    with pytest.raises(ts.SFTError):
        ts.guard_rows([ROW, ROW], TRAIN_FAMS)
    with pytest.raises(ts.SFTError):
        ts.guard_rows([], TRAIN_FAMS)


def test_real_demonstrations_pass_guard():
    rows = ts.read_demonstrations(P1 / "demonstrations.jsonl")
    assert len(rows) == 620
    ts.guard_rows(rows, ts.load_train_families(ts.MANIFEST_PATH))


def _cfg(**over):
    cfg = ts.load_config(P1 / "configs" / "sft_3b.yaml")
    cfg.update(over)
    return cfg


def test_configs_load_and_match_spec():
    for name, quant in (("sft_3b", "none"), ("sft_7b", "nf4")):
        cfg = ts.load_config(P1 / "configs" / f"{name}.yaml")
        assert cfg["quantization"] == quant
        assert cfg["seed"] == 20261122
        assert cfg["epochs"] == 3 and cfg["learning_rate"] == 2.0e-4
        assert cfg["lr_scheduler"] == "cosine" and cfg["warmup_ratio"] == 0.03
        assert cfg["per_device_batch_size"] == 1 and cfg["grad_accum"] == 16
        assert cfg["max_length"] <= 4096
        lora = cfg["lora"]
        assert (lora["r"], lora["alpha"], lora["dropout"]) == (16, 32, 0.05)
        assert lora["target_modules"] == ["q_proj", "k_proj", "v_proj", "o_proj",
                                          "gate_proj", "up_proj", "down_proj"]
        assert "modules_to_save" not in lora


def test_config_rejects_missing_key_and_bad_quant(tmp_path):
    import yaml
    good = yaml.safe_load((P1 / "configs" / "sft_3b.yaml").read_text())
    for mutate in (lambda c: c.pop("seed"), lambda c: c.update(quantization="int8"),
                   lambda c: c.update(max_length=8192), lambda c: c["lora"].pop("r")):
        c = copy.deepcopy(good)
        mutate(c)
        p = tmp_path / "c.yaml"
        p.write_text(yaml.safe_dump(c))
        with pytest.raises(ts.SFTError):
            ts.load_config(p)


def test_check_paths_accepts_default_and_rejects_splits(tmp_path):
    cfg = _cfg()
    demos, manifest = ts.check_paths(cfg, tmp_path / "out")
    assert demos == (ts.P1 / "demonstrations.jsonl").resolve()
    assert manifest == ts.MANIFEST_PATH.resolve()
    for bad in ("p1_rl/splits/heldout.jsonl", "p1_rl/splits/dev.jsonl", "p1_rl/splits/train.jsonl",
                "p1_rl/splits/../splits/dev.jsonl"):
        with pytest.raises(ts.SFTError):
            ts.check_paths(_cfg(demonstrations=bad), tmp_path / "out")
    with pytest.raises(ts.SFTError):
        ts.check_paths(_cfg(manifest="p1_rl/splits/dev.jsonl"), tmp_path / "out")
    with pytest.raises(ts.SFTError):
        ts.check_paths(_cfg(demonstrations=str(tmp_path / "heldout_copy.jsonl")), tmp_path / "out")
    with pytest.raises(ts.SFTError):
        ts.check_paths(cfg, ts.SPLITS_DIR / "out")


class _StubTok:
    """Whitespace tokenizer stub with the two methods check_no_truncation uses."""

    def apply_chat_template(self, messages, tokenize=False):
        assert tokenize is False
        return " ".join(m["content"] for m in messages)

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": text.split()}


def _ex(n_words):
    row = copy.deepcopy(ROW)
    row["messages"][1]["content"] = " ".join(["w"] * n_words)
    return ts.to_prompt_completion(row)


def test_truncation_check_with_stub():
    stats = ts.check_no_truncation(_StubTok(), [_ex(5), _ex(50)], max_length=1000)
    assert stats["n"] == 2 and stats["max"] == tokenized_len_stub(_ex(50))
    limit = tokenized_len_stub(_ex(50))
    ts.check_no_truncation(_StubTok(), [_ex(50)], max_length=limit)  # exactly at the limit is fine
    with pytest.raises(ts.SFTError, match="truncated"):
        ts.check_no_truncation(_StubTok(), [_ex(5), _ex(50)], max_length=limit - 1)


def tokenized_len_stub(ex):
    return ts.tokenized_length(_StubTok(), ex)


def _qwen_tokenizer():
    from transformers import AutoTokenizer
    try:
        return AutoTokenizer.from_pretrained("Qwen/Qwen2.5-3B-Instruct", local_files_only=True)
    except Exception:
        pytest.skip("Qwen tokenizer not in the local HF cache")


def test_real_demonstrations_fit_max_length_and_tokenizer_masks():
    tok = _qwen_tokenizer()
    rows = ts.read_demonstrations(P1 / "demonstrations.jsonl")
    examples = [ts.to_prompt_completion(r) for r in rows]
    cfg = ts.load_config(P1 / "configs" / "sft_3b.yaml")
    stats = ts.check_no_truncation(tok, examples, cfg["max_length"])
    assert stats["max"] <= cfg["max_length"]
    with pytest.raises(ts.SFTError):
        ts.check_no_truncation(tok, examples, stats["max"] - 1)


def test_completion_boundary_matches_trl_masking():
    """Reproduce TRL's prompt/completion split (trl/trainer/sft_trainer.py, tokenize_fn) for one
    real example and check the completion is exactly the assistant turn, ending on <|im_end|>."""
    tok = _qwen_tokenizer()
    ex = ts.to_prompt_completion(ts.read_demonstrations(P1 / "demonstrations.jsonl")[0])
    prompt_text = tok.apply_chat_template(ex["prompt"], tokenize=False, add_generation_prompt=True)
    full_text = tok.apply_chat_template(ex["prompt"] + ex["completion"], tokenize=False)
    p_ids = tok(prompt_text, add_special_tokens=False)["input_ids"]
    f_ids = tok(full_text, add_special_tokens=False)["input_ids"]
    assert f_ids[:len(p_ids)] == p_ids, "prompt must be a token prefix of prompt+completion"
    completion_ids = f_ids[len(p_ids):]
    text = tok.decode(completion_ids)
    assert text.startswith(ex["completion"][0]["content"][:30])
    assert "<|im_start|>" not in text and "system" not in text[:10]
    assert tok.decode(completion_ids[-2:-1]) == "<|im_end|>"  # EOS is trained; trailing "\n" follows
