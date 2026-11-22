"""Tests for eval_harness.py. No GPU, no model, no real split files: every test builds a
temporary repo root (p1_dir) with synthetic items, so the real FROZEN.json is never touched.

Expected numbers are hand-computed literals (see the comments by each synthetic item).
"""
import json
import shutil
import sys
from pathlib import Path

import pytest

P1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P1))

import eval_harness as eh  # noqa: E402

PARAMS = ["Viability", "Cell count", "Volume", "Humidity"]


def ans(rev, clause, flags):
    body = json.dumps({"governing_revision": rev, "clause": clause, "flags": flags})
    return f"Reasoning sentence.\n<answer>\n{body}\n</answer>"


def make_item(iid, fam, case, rev, clause, viol):
    return {"id": iid, "split": "dev", "family_id": fam, "case_type": case,
            "prompt": [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}],
            "truth": {"governing_revision": rev, "clause": clause, "violations": viol,
                      "record_parameters": PARAMS, "disagreement_parameters": []}}


# id, family, case, rev, clause, violations
ITEMS = [
    make_item("i1", "F1", "normal_new", "Rev 07", "6.3", ["Viability", "Volume"]),
    make_item("i2", "F1", "normal_new", "Rev 07", "6.3", []),
    make_item("i3", "F2", "normal_new", "Rev 07", "6.3", ["Cell count"]),
    make_item("i4", "F2", "normal_new", "Rev 07", "6.3", ["Viability"]),
    make_item("i5", "F3", "by_date_old", "Rev 06", "6.2", ["Volume"]),
    make_item("i6", "F3", "by_date_old", "Rev 06", "6.2", ["Viability", "Cell count", "Volume"]),
    make_item("i7", "F4", "date_trap", "Rev 07", "6.3", ["Cell count"]),
    make_item("i8", "F5", "pending_old", "Rev 06", "6.2", []),
]
BY_ID = {it["id"]: it for it in ITEMS}
GARBAGE = "I believe the governing revision is the newer one."

# Perfect answer per item
PERFECT = {it["id"]: ans(it["truth"]["governing_revision"], it["truth"]["clause"], it["truth"]["violations"])
           for it in ITEMS}

# Run A greedy decodes:
#  i1 pass | i2 pass | i3 over-flag Humidity (tp1 fp1) | i4 invented flag (tp1 fp1, invented 1)
#  i5 wrong revision+clause (tp1) | i6 unparseable (fn3) | i7 pass | i8 pass
GREEDY_A = dict(PERFECT)
GREEDY_A["i3"] = ans("Rev 07", "6.3", ["Cell count", "Humidity"])
GREEDY_A["i4"] = ans("Rev 07", "6.3", ["Viability", "Bogus Param"])
GREEDY_A["i5"] = ans("Rev 07", "6.3", ["Volume"])
GREEDY_A["i6"] = GARBAGE

# Run A sampled (k=4) number of passing samples: i1 4, i2 4, i3 0, i4 2, i5 0, i6 1, i7 3, i8 4
SAMPLED_A = {
    "i1": [PERFECT["i1"]] * 4,
    "i2": [PERFECT["i2"]] * 4,
    "i3": [GREEDY_A["i3"]] * 4,
    "i4": [PERFECT["i4"], GREEDY_A["i4"], PERFECT["i4"], GREEDY_A["i4"]],
    "i5": [GREEDY_A["i5"]] * 4,
    "i6": [GARBAGE, PERFECT["i6"], GARBAGE, GARBAGE],
    "i7": [PERFECT["i7"], PERFECT["i7"], ans("Rev 07", "6.3", []), PERFECT["i7"]],
    "i8": [PERFECT["i8"]] * 4,
}


def fake_source(greedy, sampled):
    def fn(item, decode, sample_idx, seed):
        return greedy[item["id"]] if decode == "greedy" else sampled[item["id"]][sample_idx]
    return fn


@pytest.fixture
def p1(tmp_path):
    d = tmp_path / "p1"
    (d / "splits").mkdir(parents=True)
    eh.write_jsonl(d / "splits" / "dev.jsonl", ITEMS)
    eh.write_jsonl(d / "splits" / "heldout.jsonl", [{**it, "split": "heldout"} for it in ITEMS])
    (d / "eval_harness.py").write_text("# stand-in harness\n")
    (d / "reward.py").write_text("# stand-in reward\n")
    (d / "grader.py").write_text("# stand-in grader\n")
    return d


def gen(p1, name, greedy, sampled, split="dev", **kw):
    out = p1.parent / "runs" / name
    eh.run_generate(model="fake-model", split=split, out=out, backend="fake",
                    fake_source=fake_source(greedy, sampled), p1_dir=p1, **kw)
    return out


def full_run(p1, name, greedy, sampled, **kw):
    out = gen(p1, name, greedy, sampled, **kw)
    eh.run_grade(out, p1)
    eh.run_summary(out)
    return out


@pytest.fixture
def run_a(p1):
    return full_run(p1, "A", GREEDY_A, SAMPLED_A)


@pytest.fixture
def run_b(p1):
    perfect4 = {k: [v] * 4 for k, v in PERFECT.items()}
    return full_run(p1, "B", PERFECT, perfect4)


# ---------------------------------------------------------------- generate

def test_generate_writes_attempts_and_does_not_grade(p1):
    out = gen(p1, "A", GREEDY_A, SAMPLED_A, seed=99)
    rows = eh.read_jsonl(out / "completions.jsonl")
    assert len(rows) == 8 * 5  # 1 greedy + 4 sampled per item
    assert not (out / "scored.jsonl").exists()
    assert not any("passed" in r or "reward" in r for r in rows)
    greedy = [r for r in rows if r["decode"] == "greedy"]
    assert len(greedy) == 8 and all(r["temperature"] == 0.0 and r["sample_idx"] == 0 for r in greedy)
    sampled = [r for r in rows if r["decode"] == "sampled"]
    assert sorted({r["sample_idx"] for r in sampled}) == [0, 1, 2, 3]
    assert all(r["temperature"] == 0.2 for r in sampled)
    assert len({r["attempt_id"] for r in rows}) == 40
    assert len({r["seed"] for r in rows}) > 30  # per-(item, sample) seeds
    # stable ids and seeds across an identical rerun under the same run name
    out2 = p1.parent / "again" / "A"
    eh.run_generate(model="fake-model", split="dev", out=out2, backend="fake", seed=99,
                    fake_source=fake_source(GREEDY_A, SAMPLED_A), p1_dir=p1)
    rows2 = eh.read_jsonl(out2 / "completions.jsonl")
    assert [(r["attempt_id"], r["seed"]) for r in rows] == [(r["attempt_id"], r["seed"]) for r in rows2]


def test_provenance_fields(p1):
    out = gen(p1, "A", GREEDY_A, SAMPLED_A, limit=5)
    prov = json.loads((out / "provenance.json").read_text())
    assert prov["model"] == "fake-model"
    assert prov["split"]["name"] == "dev" and prov["split"]["n_items"] == 5
    assert prov["split"]["sha256"] == eh.sha256_file(p1 / "splits" / "dev.jsonl")
    assert prov["harness"]["version"] == eh.HARNESS_VERSION
    assert prov["quantization"] is None  # recorded even when unused
    assert prov["harness"]["sha256"] == eh.sha256_file(Path(eh.__file__))
    assert prov["grader"]["version"] == eh.reward.GRADER_VERSION
    assert prov["grader"]["hash"] == eh.reward.GRADER_HASH
    assert prov["k"] == 4 and prov["seed"] == 1234 and "model_revision" in prov and "libraries" in prov
    assert prov["generated_at_utc"].endswith("Z")


def test_cli_fake_backend_jsonl_map(p1, tmp_path):
    mp = tmp_path / "map.jsonl"
    eh.write_jsonl(mp, [{"item_id": i, "completion": PERFECT[i]} for i in BY_ID])
    out = tmp_path / "runs" / "cli"
    rc = eh.main(["--p1-dir", str(p1), "generate", "--model", "fake", "--split", "dev", "--out", str(out),
                  "--backend", "fake", "--fake-completions", str(mp), "--k", "2", "--limit", "3"])
    assert rc == 0
    assert len(eh.read_jsonl(out / "completions.jsonl")) == 3 * 3
    assert eh.main(["--p1-dir", str(p1), "grade", str(out)]) == 0
    assert eh.main(["--p1-dir", str(p1), "summary", str(out)]) == 0
    assert json.loads((out / "summary.json").read_text())["greedy"]["pass"]["rate"] == 1.0


# ---------------------------------------------------------------- grade + summary, hand-computed

def test_summary_matches_hand_computed(run_a):
    s = json.loads((run_a / "summary.json").read_text())
    g = s["greedy"]
    assert g["n_items"] == 8
    assert (g["pass"]["count"], g["pass"]["denominator"], g["pass"]["rate"]) == (4, 8, 0.5)
    lo, hi = g["pass"]["wilson95"]
    assert lo == pytest.approx(0.2152, abs=1e-3) and hi == pytest.approx(0.7848, abs=1e-3)
    assert (g["flag_precision"]["tp"], g["flag_precision"]["tp_plus_fp"], g["flag_precision"]["value"]) == (6, 8, 0.75)
    assert (g["flag_recall"]["tp"], g["flag_recall"]["tp_plus_fn"]) == (6, 9)
    assert g["flag_recall"]["value"] == pytest.approx(6 / 9)
    assert g["mean_flags_raised_per_record"]["value"] == 1.0 and g["mean_flags_raised_per_record"]["flags"] == 8
    assert g["mean_true_violations_per_record"]["value"] == 1.125
    assert (g["revision_accuracy"]["correct"], g["revision_accuracy"]["denominator"]) == (6, 8)
    assert (g["clause_accuracy"]["correct"], g["clause_accuracy"]["denominator"]) == (6, 8)
    assert (g["parse_failure_rate"]["failures"], g["parse_failure_rate"]["denominator"],
            g["parse_failure_rate"]["rate"]) == (1, 8, 0.125)
    assert g["invented_flags"]["count"] == 1

    sm = s["sampled"]
    assert (sm["mean_pass"]["count"], sm["mean_pass"]["denominator"], sm["mean_pass"]["rate"]) == (18, 32, 0.5625)
    assert (sm["pass_at_k"]["items_with_any_pass"], sm["pass_at_k"]["denominator"], sm["pass_at_k"]["rate"]) == (6, 8, 0.75)
    assert (sm["pass_pow_k"]["items_with_all_pass"], sm["pass_pow_k"]["denominator"], sm["pass_pow_k"]["rate"]) == (3, 8, 0.375)
    assert (sm["parse_failure_rate"]["failures"], sm["parse_failure_rate"]["denominator"]) == (3, 32)

    nt = s["by_case_type"]["normal_new"]  # i1..i4: pass 2/4, tp 2+0+1+1=4, tp+fp = 2+0+2+2 = 6
    assert nt["pass"]["count"] == 2 and nt["pass"]["denominator"] == 4
    assert (nt["flag_precision"]["tp"], nt["flag_precision"]["tp_plus_fp"]) == (4, 6)
    assert s["by_case_type"]["by_date_old"]["pass"]["count"] == 0
    assert s["by_case_type"]["by_date_old"]["parse_failure_rate"]["failures"] == 1
    assert s["by_case_type"]["date_trap"]["pass"]["rate"] == 1.0
    assert s["by_family_id"]["F3"]["pass"]["count"] == 0 and s["by_family_id"]["F3"]["n_items"] == 2
    assert s["by_family_id"]["F1"]["pass"]["rate"] == 1.0
    assert sorted(s["by_family_id"]) == ["F1", "F2", "F3", "F4", "F5"]

    md = (run_a / "summary.md").read_text()
    assert "4/8 = 50.0%" in md and "6/8 = 75.0%" in md and "1/8 = 12.5%" in md


def test_scored_rows_carry_provenance(run_a):
    row = eh.read_jsonl(run_a / "scored.jsonl")[0]
    assert row["grader_version"] == eh.reward.GRADER_VERSION
    assert row["grader_hash"] == eh.reward.GRADER_HASH
    assert row["reward_version"] == "v1" and "attempt_id" in row and "completion" in row


def test_grade_idempotent(p1, run_a):
    before = {n: (run_a / n).read_bytes() for n in ("scored.jsonl", "summary.json", "summary.md")}
    eh.run_grade(run_a, p1)
    eh.run_summary(run_a)
    after = {n: (run_a / n).read_bytes() for n in before}
    assert before == after


def test_grade_detects_lost_attempt_and_changed_split(p1, run_a):
    rows = eh.read_jsonl(run_a / "completions.jsonl")
    eh.write_jsonl(run_a / "completions.jsonl", rows[:-1])
    with pytest.raises(eh.HarnessError, match="missing"):
        eh.run_grade(run_a, p1)
    eh.write_jsonl(run_a / "completions.jsonl", rows)
    with (p1 / "splits" / "dev.jsonl").open("a") as f:
        f.write("\n")
    with pytest.raises(eh.HarnessError, match="changed since generation"):
        eh.run_grade(run_a, p1)


# ---------------------------------------------------------------- statistics

def test_mcnemar_exact_literal():
    # n = 12 discordant pairs; two-sided p = 2 * (1 + 12 + 66) / 4096 = 158/4096
    assert eh.mcnemar_exact(10, 2) == 0.03857421875
    assert eh.mcnemar_exact(2, 10) == 0.03857421875
    assert eh.mcnemar_exact(0, 0) == 1.0
    assert eh.mcnemar_exact(5, 5) == 1.0
    assert eh.mcnemar_exact(4, 0) == 0.125  # 2 * 1 / 16


def test_bootstrap_deterministic_and_contains_point_estimate():
    pa = [0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0, 0]
    pb = [1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 0, 1]
    pa = [x + 0.013 * i for i, x in enumerate(pa)]  # continuous values so seeds give different CIs
    arrays = {"pa": pa, "pb": pb}
    fn = {"d": lambda idx, a: (sum(a["pb"][i] for i in idx) - sum(a["pa"][i] for i in idx)) / len(idx)}
    r1 = eh.paired_bootstrap(arrays, fn, 12, resamples=2000, seed=7)
    r2 = eh.paired_bootstrap(arrays, fn, 12, resamples=2000, seed=7)
    r3 = eh.paired_bootstrap(arrays, fn, 12, resamples=2000, seed=8)
    assert r1 == r2 and r1 != r3
    point = (sum(pb) - sum(pa)) / 12
    lo, hi = r1["d"]["ci95"]
    assert lo <= point <= hi and lo < hi


# ---------------------------------------------------------------- compare

def test_compare_paired_numbers(run_a, run_b, tmp_path):
    out = tmp_path / "cmp.md"
    r = eh.run_compare(run_a, run_b, out=out)
    g = r["greedy_pass_paired"]
    # A fails i3,i4,i5,i6 and B passes everything
    assert (g["flips_to_pass"], g["flips_to_fail"]) == (4, 0)
    assert g["flips_to_pass_ids"] == ["i3", "i4", "i5", "i6"]
    assert g["net_change_points"] == 50.0 and g["net_change_items"] == 4
    assert g["mcnemar_exact_p_two_sided"] == 0.125
    m = r["paired_bootstrap"]["metrics"]
    assert m["greedy_pass"]["diff"] == 0.5 and m["greedy_pass"]["A"] == 0.5 and m["greedy_pass"]["B"] == 1.0
    assert m["flag_precision"]["A"] == 0.75 and m["flag_precision"]["B"] == 1.0 and m["flag_precision"]["diff"] == 0.25
    assert m["pass_pow_k"]["A"] == 0.375 and m["pass_pow_k"]["B"] == 1.0 and m["pass_pow_k"]["diff"] == 0.625
    for name in ("greedy_pass", "flag_precision", "pass_pow_k"):
        lo, hi = m[name]["ci95"]
        assert lo <= m[name]["diff"] <= hi
    assert r["regression_check"]["denominator_items_ref_passed"] == 4  # default ref = A, passes i1,i2,i7,i8
    assert r["regression_check"]["count_B_fails"] == 0
    assert out.exists() and json.loads(out.with_suffix(".json").read_text())["n_items"] == 8
    again = eh.run_compare(run_a, run_b, out=tmp_path / "cmp2.md")
    assert again["paired_bootstrap"] == r["paired_bootstrap"]  # deterministic


def test_compare_regression_ref(run_a, run_b, tmp_path):
    # B -> A direction: A is worse. Reference = B passed all 8; A fails i3,i4,i5,i6
    r = eh.run_compare(run_b, run_a, regression_ref=run_b, out=tmp_path / "rev.md")
    assert r["greedy_pass_paired"]["flips_to_fail"] == 4 and r["greedy_pass_paired"]["flips_to_pass"] == 0
    rc = r["regression_check"]
    assert (rc["count_B_fails"], rc["denominator_items_ref_passed"]) == (4, 8)
    assert [(x["item_id"], x["family_id"], x["case_type"]) for x in rc["items"]] == [
        ("i3", "F2", "normal_new"), ("i4", "F2", "normal_new"),
        ("i5", "F3", "by_date_old"), ("i6", "F3", "by_date_old")]
    assert "i6" in (tmp_path / "rev.md").read_text()


def test_compare_refuses_mismatched_item_sets(p1, run_a, tmp_path):
    short = full_run(p1, "short", PERFECT, {k: [v] * 4 for k, v in PERFECT.items()}, limit=6)
    with pytest.raises(eh.HarnessError, match="item sets differ"):
        eh.run_compare(run_a, short, out=tmp_path / "x.md")
    assert eh.main(["compare", str(run_a), str(short), "--out", str(tmp_path / "x.md")]) == 2


def test_compare_refuses_mismatched_grader_hash(run_a, run_b, tmp_path):
    bad = tmp_path / "runs" / "B_badgrader"
    shutil.copytree(run_b, bad)
    rows = eh.read_jsonl(bad / "scored.jsonl")
    for r in rows:
        r["grader_hash"] = "0" * 64
    eh.write_jsonl(bad / "scored.jsonl", rows)
    with pytest.raises(eh.HarnessError, match="GRADER_VERSION/GRADER_HASH differ"):
        eh.run_compare(run_a, bad, out=tmp_path / "x.md")


def test_compare_refuses_mismatched_split_sha(run_a, run_b, tmp_path):
    bad = tmp_path / "runs" / "B_badsplit"
    shutil.copytree(run_b, bad)
    prov = json.loads((bad / "provenance.json").read_text())
    prov["split"]["sha256"] = "f" * 64
    (bad / "provenance.json").write_text(json.dumps(prov))
    with pytest.raises(eh.HarnessError, match="split file sha256 differs"):
        eh.run_compare(run_a, bad, out=tmp_path / "x.md")


# ---------------------------------------------------------------- held-out guard

PERFECT4 = {k: [v] * 4 for k, v in PERFECT.items()}


def test_heldout_refused_without_frozen(p1):
    with pytest.raises(eh.HarnessError, match="freeze"):
        gen(p1, "H", PERFECT, PERFECT4, split="heldout")
    assert not (p1.parent / "runs" / "H").exists()
    assert not (p1 / "FROZEN.json").exists()


def test_heldout_allowed_when_hashes_match_and_refused_on_mismatch(p1):
    eh.freeze(p1)
    frozen = json.loads((p1 / "FROZEN.json").read_text())
    assert frozen["heldout_sha256"] == eh.sha256_file(p1 / "splits" / "heldout.jsonl")
    assert frozen["eval_harness_sha256"] == eh.sha256_file(p1 / "eval_harness.py")
    assert frozen["grader_sha256"] == eh.sha256_file(p1 / "grader.py")
    assert "reward_sha256" not in frozen  # pricing is not frozen
    out = gen(p1, "H1", PERFECT, PERFECT4, split="heldout")
    assert (out / "completions.jsonl").exists()
    eh.run_grade(out, p1)  # grading a frozen heldout run works

    for fname, rel in (("heldout split", "splits/heldout.jsonl"), ("harness", "eval_harness.py"),
                       ("grader", "grader.py")):
        path = p1 / rel
        orig = path.read_bytes()
        path.write_bytes(orig + b"\n# tampered\n")
        with pytest.raises(eh.HarnessError, match="does not match FROZEN.json"):
            gen(p1, "H_" + fname.replace(" ", "_"), PERFECT, PERFECT4, split="heldout")
        path.write_bytes(orig)
    gen(p1, "H2", PERFECT, PERFECT4, split="heldout")  # restored: allowed again

    # Changing the pricing (reward.py) between runs must NOT trip the held-out guard.
    (p1 / "reward.py").write_text("# stand-in reward, now with v2 pricing\n")
    gen(p1, "H3", PERFECT, PERFECT4, split="heldout")


def test_dev_split_not_guarded(p1):
    assert not (p1 / "FROZEN.json").exists()
    gen(p1, "D", PERFECT, PERFECT4, split="dev")


def test_freeze_refuses_to_overwrite(p1):
    eh.freeze(p1)
    first = (p1 / "FROZEN.json").read_bytes()
    with pytest.raises(eh.HarnessError, match="already exists"):
        eh.freeze(p1)
    assert eh.main(["--p1-dir", str(p1), "freeze"]) == 2
    assert (p1 / "FROZEN.json").read_bytes() == first
