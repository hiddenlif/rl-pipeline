"""Grader fixtures for reward.py. Runs under pytest or plain `python3 p1_rl/tests/test_reward.py`."""
import json
import sys
from pathlib import Path

P1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P1))

import reward  # noqa: E402

FIXTURES = json.loads((P1 / "fixtures" / "reward_v1_fixtures.json").read_text())
GRADE_KEYS = ("parse_ok", "passed", "revision_correct", "clause_correct", "tp", "fp", "fn", "invented")


def check_fixture(fx):
    truth = FIXTURES["truths"][fx["truth"]]
    result = reward.score(fx["completion"], truth, reward_version="v1")
    exp = fx["expect"]
    diffs = {k: (result[k], exp[k]) for k in GRADE_KEYS if result[k] != exp[k]}
    if result["reward"] != exp["reward_v1"]:
        diffs["reward_v1"] = (result["reward"], exp["reward_v1"])
    return diffs


def test_fixtures():
    failures = {fx["name"]: d for fx in FIXTURES["fixtures"] if (d := check_fixture(fx))}
    assert not failures, f"grader fails its own fixtures (got, expected): {failures}"


def test_provenance_fields():
    r = reward.score("", FIXTURES["truths"]["A"])
    assert r["grader_version"] == reward.GRADER_VERSION
    assert r["reward_version"] == reward.REWARD_VERSION
    assert len(r["grader_hash"]) == 64


def test_grpo_adapter_conversational_and_plain():
    fn = reward.make_grpo_reward("v1")
    perfect = FIXTURES["fixtures"][0]["completion"]
    truth = FIXTURES["truths"]["A"]
    out = fn(prompts=[None, None], completions=[[{"role": "assistant", "content": perfect}], perfect],
             truth=[truth, truth], split=["train", "train"])
    assert out == [3.0, 3.0]


def test_grpo_adapter_refuses_heldout():
    fn = reward.make_grpo_reward("v1")
    try:
        fn(prompts=[None], completions=["x"], truth=[FIXTURES["truths"]["A"]], split=["heldout"])
    except RuntimeError:
        return
    raise AssertionError("training reward accepted a held-out item")


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {t.__name__}: {e}")
    print(f"{len(tests) - failed}/{len(tests)} passed, {len(FIXTURES['fixtures'])} fixtures")
    sys.exit(1 if failed else 0)
