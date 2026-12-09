"""Grader fixtures and pricing properties for reward.py.
Runs under pytest or plain `python3 p1_rl/tests/test_reward.py`."""
import itertools
import json
import sys
from pathlib import Path

P1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P1))

import reward  # noqa: E402

FIXTURES = json.loads((P1 / "fixtures" / "reward_v1_fixtures.json").read_text())
GRADE_KEYS = ("parse_ok", "passed", "revision_correct", "clause_correct", "tp", "fp", "fn", "invented")
VERSIONS = ("v1", "v2")

# Pinned per-version pricing hashes. A change to one of these is a pricing change for that
# version: it needs a new version, not an edit. v1 is pinned so v2's arrival provably left it alone.
PINNED_PRICING_HASH = {
    "v1": "33f7fcab0e6f9c52b0e1ec3068ed4c2eb41556c2fb3dee0c0ffed850e59f7ec6",
    "v2": "e788900c3bc6a1a24f12edb36bd7ddeaa8d17feab3a88adf5a9c5f4467c81ccd",
}


def check_fixture(fx):
    truth = FIXTURES["truths"][fx["truth"]]
    exp = fx["expect"]
    diffs = {}
    for v in VERSIONS:
        result = reward.score(fx["completion"], truth, reward_version=v)
        diffs.update({k: (result[k], exp[k]) for k in GRADE_KEYS if result[k] != exp[k]})
        if result["reward"] != exp[f"reward_{v}"]:
            diffs[f"reward_{v}"] = (result["reward"], exp[f"reward_{v}"])
    return diffs


def test_fixtures():
    failures = {fx["name"]: d for fx in FIXTURES["fixtures"] if (d := check_fixture(fx))}
    assert not failures, f"grader fails its own fixtures (got, expected): {failures}"


def test_every_fixture_prices_every_version():
    missing = [fx["name"] for fx in FIXTURES["fixtures"] for v in VERSIONS if f"reward_{v}" not in fx["expect"]]
    assert not missing, f"fixtures without an expected reward for some version: {missing}"


def test_pricing_hashes_pinned():
    assert reward.PRICING_HASH == PINNED_PRICING_HASH, reward.PRICING_HASH


def test_provenance_fields():
    r = reward.score("", FIXTURES["truths"]["A"])
    assert r["grader_version"] == reward.GRADER_VERSION
    assert r["reward_version"] == reward.REWARD_VERSION == "v2"
    assert len(r["grader_hash"]) == 64
    assert r["pricing_hash"] == reward.PRICING_HASH["v2"]


def test_grpo_adapter_conversational_and_plain():
    perfect = FIXTURES["fixtures"][0]["completion"]
    truth = FIXTURES["truths"]["A"]
    for v in VERSIONS:
        fn = reward.make_grpo_reward(v)
        out = fn(prompts=[None, None], completions=[[{"role": "assistant", "content": perfect}], perfect],
                 truth=[truth, truth], split=["train", "train_hardneg"])
        assert out == [3.0, 3.0], (v, out)


def test_grpo_adapter_refuses_heldout():
    for v in VERSIONS:
        fn = reward.make_grpo_reward(v)
        try:
            fn(prompts=[None], completions=["x"], truth=[FIXTURES["truths"]["A"]], split=["heldout"])
        except RuntimeError:
            continue
        raise AssertionError(f"training reward {v} accepted a held-out item")


# ---------------------------------------------------------------- exhaustive pricing properties

def _completion(rev, flags):
    return "<answer>" + json.dumps({"governing_revision": rev, "clause": "1.1", "flags": list(flags)}) + "</answer>"


def _all_answers(truth):
    """Every (revision right/wrong) x subset of record parameters plus two invented names."""
    pool = list(truth["record_parameters"]) + ["Invented one", "Invented two"]
    right = truth["governing_revision"]
    for rev in (right, "Rev 99"):
        for k in range(len(pool) + 1):
            for flags in itertools.combinations(pool, k):
                yield rev, frozenset(flags)


def _priced(truth, v):
    return {(rev, flags): reward.price(reward.grade(_completion(rev, flags), truth), v)
            for rev, flags in _all_answers(truth)}


def test_v2_exact_answer_is_unique_maximum():
    for name, truth in FIXTURES["truths"].items():
        p = _priced(truth, "v2")
        best = max(p.values())
        argmax = [k for k, x in p.items() if x == best]
        assert argmax == [(truth["governing_revision"], frozenset(truth["violations"]))], (name, best, argmax)


def test_v1_flaw_documented_flag_all_ties_perfect():
    truth = FIXTURES["truths"]["A"]
    p = _priced(truth, "v1")
    perfect = p[(truth["governing_revision"], frozenset(truth["violations"]))]
    flag_all = p[(truth["governing_revision"], frozenset(truth["record_parameters"]))]
    assert flag_all == perfect


def test_v2_removing_a_false_flag_never_lowers_reward():
    for name, truth in FIXTURES["truths"].items():
        viol = set(truth["violations"])
        p = _priced(truth, "v2")
        for (rev, flags), x in p.items():
            for f in flags - viol:
                assert p[(rev, flags - {f})] >= x, (name, rev, sorted(flags), f)


def test_v2_dropping_all_false_flags_strictly_helps():
    """Strict gain from removing every false flag, so no false-flag set is ever a free ride."""
    for name, truth in FIXTURES["truths"].items():
        viol = set(truth["violations"])
        p = _priced(truth, "v2")
        for (rev, flags), x in p.items():
            if flags - viol:
                assert p[(rev, flags & viol)] > x, (name, rev, sorted(flags))


def test_v2_adding_a_true_flag_within_ceiling_raises_reward():
    for name, truth in FIXTURES["truths"].items():
        viol = set(truth["violations"])
        p = _priced(truth, "v2")
        for (rev, flags), x in p.items():
            for f in viol - flags:
                if len(flags) + 1 <= reward.FLAG_CEILING:
                    assert p[(rev, flags | {f})] == x + 1, (name, rev, sorted(flags), f)


def test_v2_parse_failure_below_every_parsed_answer():
    for truth in FIXTURES["truths"].values():
        worst_parsed = min(_priced(truth, "v2").values())
        assert reward.PARSE_FAIL_V2 < worst_parsed
        assert reward.price(reward.grade("", truth), "v2") == reward.PARSE_FAIL_V2


def test_v2_ceiling_covers_every_train_item():
    """No correct train answer is over the ceiling. Reads train only (held-out is the harness's)."""
    path = P1 / "splits" / "train.jsonl"
    if not path.exists():
        return
    worst = max(len(json.loads(line)["truth"]["violations"]) for line in path.open())
    assert worst <= reward.FLAG_CEILING, worst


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
