"""Tests for the run 2 decision tools: each condition must be able to fail."""
import json
import sys
from pathlib import Path

import pytest

P1 = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(P1), str(P1 / "tools")]
import family_interval as fi  # noqa: E402
import ranking_check as rc  # noqa: E402
import watch_run as wr  # noqa: E402


def row(src, item, reward, passed=False, rev=True, tp=1, fp=0, fn=0, fam=None):
    return dict(source=src, item_id=item, family_id=fam or item, reward=reward, passed=passed, revision_correct=rev, tp=tp, fp=fp, fn=fn)


def good_rows():
    rows = []
    for i in range(10):
        rows += [row("train", f"t{i}", 3, passed=True), row("train", f"t{i}", 1, fp=1)]
        rows += [row("train_hardneg", f"p{i}", 3, passed=True, tp=3), row("train_hardneg", f"p{i}", 0, rev=False, fp=1)]
        rows += [row("train_hardneg", f"h{i}", 2, tp=2, fn=1), row("train_hardneg", f"h{i}", -1, rev=False, tp=0, fp=2, fn=3)]
    return rows


def met(rows):
    return {k[0]: ok for k, (ok, _) in rc.evaluate(rows)[0].items()}


def test_good_rows_clear_every_condition():
    assert met(good_rows()) == {c: True for c in "12345"}


@pytest.mark.parametrize("cond,change", [
    ("1", lambda r: r.update(reward=2) if r["source"] == "train" else None),
    ("2", lambda r: r.update(reward=9) if r["item_id"] == "t0" and not r["passed"] else None),
    ("3", lambda r: r.update(fp=5) if r["item_id"][0] == "h" and r["reward"] == 2 else None),
    ("4", lambda r: r.update(revision_correct=not r["revision_correct"]) if r["item_id"][0] == "h" else None),
    ("5", lambda r: r.update(fp=9) if r["item_id"][0] == "p" and r["passed"] else None),
])
def test_each_condition_can_fail(cond, change):
    rows = good_rows()
    for r in rows:
        change(r)
    assert met(rows)[cond] is False


def test_ties_over_five_percent_fail():
    rows = good_rows()
    for r in rows:
        if r["item_id"] in ("t0", "t1"):  # 2 of 20 groups with a pass
            r["reward"] = 3
    assert met(rows)["2"] is False


def test_top_choice_shares_ties():
    g = [row("x", "a", 2, fp=0), row("x", "a", 2, fp=2), row("x", "a", 0, fp=4)]
    assert rc.top_minus_mean(g, lambda r: r["fp"]) == pytest.approx(1 - 2)


@pytest.mark.parametrize("clears,want", [({0.7: True, 0.9: True}, 0.9), ({0.7: True, 0.9: False}, 0.7), ({0.7: False, 0.9: False}, None)])
def test_decision_order(clears, want):
    assert rc.decide(clears) == want


def test_fresh_items_exclude_used_and_refuse_other_splits(tmp_path):
    p = tmp_path / "train.jsonl"
    p.write_text("".join(json.dumps({"id": f"i{k}", "split": "train"}) + "\n" for k in range(10)))
    got = rc.fresh_items({"train": p}, used={"i0", "i1"}, n=8)
    assert {r["id"] for r in got} == {f"i{k}" for k in range(2, 10)}
    with pytest.raises(SystemExit):
        rc.fresh_items({"train_hardneg": p}, used=set(), n=2)


def rollouts(steps, **kw):
    base = dict(tp=1, fp=1, n_violations=1, parse_ok=True, passed=False)
    return [dict(base, step=s, **kw) for s in range(1, steps + 1) for _ in range(4)]


@pytest.mark.parametrize("kw,reason", [({"fp": 3}, "too many flags"), ({"tp": 0, "fp": 1}, "too few violations caught"), ({"parse_ok": False}, "too many unparsed")])
def test_watch_hits_each_limit(kw, reason):
    (m,) = wr.blocks([{**r, **kw} for r in rollouts(20)])
    assert m["hit"] == [reason]


def test_watch_ok_waits_for_full_block_and_survives_partial_line(tmp_path):
    assert list(wr.blocks(rollouts(19))) == []
    p = tmp_path / "r.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rollouts(25)) + '{"step": 26, "tp"')
    assert wr.main(p) == 0


def test_family_interval():
    a, b = {"F1": (1, 10), "F2": (2, 10)}, {"F1": (3, 10), "F2": (4, 10)}
    r = fi.interval(a, b, resamples=200)
    assert r["net_points"] == pytest.approx(20) and r["ci95"] == pytest.approx((20, 20)) and r["up"] == 2
    with pytest.raises(ValueError):
        fi.interval(a, {"F1": (3, 10)}, resamples=10)
