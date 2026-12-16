"""Stage 5 exporter tests: one or more per invariant in EXPORT_SPEC.md section 2.

No Docker, no model, no GPU. Ledger states are built through the public Ledger API with a fake clock and
files on disk (the same pattern as manual_completed_attempt in test_worker_pool.py).
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import pytest

P2 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(P2))
import export as X  # noqa: E402
import ledger as L  # noqa: E402
import p1_episodes as P1E  # noqa: E402
import worker as W  # noqa: E402

DIGEST = "sha256:" + "a" * 64
GV, GH = "g-1", "9" * 64
ADAPTER = "c" * 64
NO_RETRY = {"max_attempts": 1, "retry_on": []}
TRUTH = {"governing_revision": "Rev 07", "clause": "6.3", "violations": ["Viability"],
         "record_parameters": ["Viability"], "disagreement_parameters": []}
ROW_KEYS = {"prompt", "completion", "reward", "passed", "task_id", "spec_hash", "attempt_id", "attempt_number",
            "n_attempts", "final_state", "model_id", "model_revision", "adapter_sha256", "seed", "image_digest",
            "scaffold_version", "grader_version", "grader_hash", "output_sha256", "input_bundle_hash", "tags"}


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, dt):
        self.t += dt


class Rig:
    """Builds ledger states. Every episode gets a real bundle dir (build_episode) and real output files."""

    def __init__(self, tmp):
        self.tmp = Path(tmp)
        self.tmp.mkdir(parents=True, exist_ok=True)
        self.clock = Clock()
        self.led = L.Ledger(self.tmp / "ledger.db", clock=self.clock)
        self.bundles, self.outputs = self.tmp / "bundles", self.tmp / "outputs"
        self.hashes: dict[str, str] = {}   # task -> latest spec_hash
        self.all_hashes: list[str] = []    # every registered episode, in order (a task may have several specs)

    def item(self, task, split="train", family="F001", case="normal_new"):
        return {"id": task, "split": split, "family_id": family, "case_type": case, "truth": TRUTH,
                "prompt": [{"role": "system", "content": "sys"}, {"role": "user", "content": f"question {task}"}]}

    def episode(self, task, *, split="train", family="F001", case="normal_new", model="m", adapter=None,
                params=None, policy=None, seed=1234):
        spec = P1E.build_episode(self.item(task, split, family, case), bundles_root=self.bundles,
                                 image_digest=DIGEST, model_id=model, model_revision="rev-" + model,
                                 adapter_sha=adapter, seed=seed, params=params, time_budget_s=30,
                                 attempt_policy=policy)
        h = self.led.register_episode(spec)
        self.hashes[task] = h
        self.all_hashes.append(h)
        return h

    def attempt(self, h, state="completed", completion="ok", dur=2.0, cause=None):
        att = self.led.claim_attempt(h, "w")
        assert att is not None
        self.clock.advance(dur)
        if state in L.SCORABLE_STATES:
            out = self.outputs / att.attempt_id / "completion.json"
            out.parent.mkdir(parents=True)
            out.write_text(json.dumps({"completion": completion}))
            self.led.record_result(att.attempt_id, state, exit_code=0, output_path=str(out),
                                   output_sha256=W.sha256_file(out))
        else:
            self.led.record_result(att.attempt_id, state, cause=cause or f"{state} for the test")
        return att

    def score(self, att, passed=True, score=None, version=GV, status="scored"):
        if status == "grader_error":
            return self.led.record_score(att.attempt_id, version, GH, status, details={"error": "boom"})
        return self.led.record_score(att.attempt_id, version, GH, "scored",
                                     score=float(passed) if score is None else score, passed=passed, details={})

    def done(self, task, passed=True, completion=None, **kw):
        """An episode that ran once and was scored."""
        h = self.episode(task, **kw)
        att = self.attempt(h, completion=completion or f"answer {task}")
        self.score(att, passed)
        return h, att

    def batch(self, label="b", tasks=None):
        hs = list(dict.fromkeys(self.all_hashes)) if tasks is None else [self.hashes[t] for t in tasks]
        return self.led.create_batch(label, hs)

    def export(self, batch, out=None, split="train", **kw):
        out = self.tmp / "export" if out is None else out
        X.export_batch(self.led, batch, GV, out, self.bundles, split, **kw)
        return Path(out)


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def lines(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines()]


def mixed_scenario(rig, ungraded=True):
    """pass, agent_failure, infra_failure, unscored, [ungraded], and a retried-then-passed episode."""
    rig.done("t-pass", True)
    rig.done("t-fail", False)
    h = rig.episode("t-infra", policy=NO_RETRY)
    rig.attempt(h, "timeout")
    h = rig.episode("t-unscored")
    rig.score(rig.attempt(h), status="grader_error")
    h = rig.episode("t-retried")
    rig.attempt(h, "crash")
    att2 = rig.attempt(h, completion="second try")
    rig.score(att2, True)
    if ungraded:
        rig.attempt(rig.episode("t-ungraded"))
    return rig.batch()


def table_counts(led):
    return {t: led.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in L._TABLES}


def dir_files(d):
    d = Path(d)
    return sorted(p.name for p in d.iterdir()) if d.exists() else []


# ------------------------------------------------------------------ helpers work (passes before export exists)

def test_rig_builds_the_states_the_tests_rely_on(rig):
    b = mixed_scenario(rig)
    got = {o["task_id"]: o["outcome"] for o in rig.led.episode_outcomes(GV, b)}
    assert got == {"t-pass": "pass", "t-fail": "agent_failure", "t-infra": "infra_failure",
                   "t-unscored": "unscored", "t-retried": "pass", "t-ungraded": "ungraded"}


# ------------------------------------------------------------------ invariant: partition of the denominator

def test_exported_plus_not_exported_equals_the_denominator_and_no_episode_is_in_both(rig):
    b = mixed_scenario(rig)
    out = rig.export(b)
    ex, nex = lines(out / "episodes.jsonl"), lines(out / "not_exported.jsonl")
    assert len(ex) + len(nex) == 6 == rig.led.report(GV, b)["episodes"]["denominator"]
    assert {r["task_id"] for r in ex} == {"t-pass", "t-fail", "t-retried"}
    assert {r["task_id"]: r["outcome"] for r in nex} == {"t-infra": "infra_failure", "t-unscored": "unscored",
                                                         "t-ungraded": "ungraded"}
    assert not {r["spec_hash"] for r in ex} & {r["spec_hash"] for r in nex}
    m = json.loads((out / "manifest.json").read_text())
    assert m["counts"]["denominator"] == 6 and m["counts"]["exported"] == 3 and m["counts"]["not_exported"] == 3


def test_not_exported_is_written_even_when_empty(rig):
    rig.done("a")
    out = rig.export(rig.batch())
    assert (out / "not_exported.jsonl").read_bytes() == b""
    assert lines(out / "episodes.jsonl")[0]["task_id"] == "a"


def test_not_exported_rows_carry_outcome_state_cause_attempts_and_ids(rig):
    b = mixed_scenario(rig)
    nex = {r["task_id"]: r for r in lines(rig.export(b) / "not_exported.jsonl")}
    infra = nex["t-infra"]
    assert infra["final_state"] == "timeout" and "timeout for the test" in infra["cause"]
    assert infra["n_attempts"] == 1 and infra["spec_hash"] == rig.hashes["t-infra"]
    assert infra["attempt_id"] == f"att-{rig.hashes['t-infra'][:16]}-01"
    assert "boom" in nex["t-unscored"]["cause"]           # the grader's own error, from the score row
    assert nex["t-ungraded"]["final_state"] == "completed" and nex["t-ungraded"]["cause"] is None


def test_agent_error_placeholder_is_exported_as_an_agent_failure(rig):
    h = rig.episode("t-ae")
    att = rig.attempt(h, "agent_error", completion="")
    rig.score(att, False)
    (row,) = lines(rig.export(rig.batch()) / "episodes.jsonl")
    assert row["final_state"] == "agent_error" and row["passed"] is False
    assert row["completion"] == [{"role": "assistant", "content": ""}]


# ------------------------------------------------------------------ invariant: retried episode exported once

def test_retried_episode_is_exported_once_from_its_final_attempt(rig):
    h = rig.episode("t-retried")
    first = rig.attempt(h, "crash")
    second = rig.attempt(h, "timeout")
    third = rig.attempt(h, completion="the third attempt")
    rig.score(third, True)
    out = rig.export(rig.batch())
    (row,) = lines(out / "episodes.jsonl")
    assert row["attempt_id"] == third.attempt_id and row["attempt_number"] == 3 and row["n_attempts"] == 3
    assert row["completion"] == [{"role": "assistant", "content": "the third attempt"}]
    assert row["output_sha256"] == rig.led.get_result(third.attempt_id)["output_sha256"]
    assert first.attempt_id not in (out / "episodes.jsonl").read_text()
    assert second.attempt_id not in (out / "episodes.jsonl").read_text()
    assert lines(out / "not_exported.jsonl") == []


# ------------------------------------------------------------------ invariant: byte-identical output

def test_same_ledger_and_arguments_give_byte_identical_jsonl_and_manifest(rig):
    b = mixed_scenario(rig)
    a, c = rig.export(b, rig.tmp / "e1"), rig.export(b, rig.tmp / "e2")
    for name in ("episodes.jsonl", "not_exported.jsonl", "manifest.json", "report.json", "report.md"):
        assert (a / name).read_bytes() == (c / name).read_bytes(), name


def test_stray_files_and_folders_have_no_effect(rig):
    b = mixed_scenario(rig)
    before = rig.export(b, rig.tmp / "e1")
    (rig.bundles / ("f" * 64)).mkdir()
    (rig.bundles / ("f" * 64) / "bundle.json").write_text("stray")
    (rig.bundles / "notes.txt").write_text("stray")
    (rig.outputs / "att-stray-01").mkdir()
    (rig.outputs / "att-stray-01" / "completion.json").write_text('{"completion": "stray"}')
    some = next(rig.bundles.glob("*/truth.json")).parent
    (some / "extra.json").write_text("stray")
    after = rig.export(b, rig.tmp / "e2")
    for name in ("episodes.jsonl", "not_exported.jsonl", "manifest.json"):
        assert (before / name).read_bytes() == (after / name).read_bytes()


def test_rows_are_ordered_by_task_id_then_spec_hash(rig):
    for t in ("t-c", "t-a", "t-b"):
        rig.done(t)
    h1 = rig.episode("t-a", seed=1)      # same task, other spec: ordered by spec_hash within the task
    rig.score(rig.attempt(h1), True)
    rows = lines(rig.export(rig.batch()) / "episodes.jsonl")
    keys = [(r["task_id"], r["spec_hash"]) for r in rows]
    assert keys == sorted(keys) and [r["task_id"] for r in rows] == ["t-a", "t-a", "t-b", "t-c"]


# ------------------------------------------------------------------ what a row holds

def test_row_content_comes_from_ledger_bundle_and_output(rig):
    h, att = rig.done("t-1", True, completion="<answer>x</answer>", family="F042", case="by_date_old",
                      model="m", adapter=ADAPTER, seed=77)
    (row,) = lines(rig.export(rig.batch()) / "episodes.jsonl")
    assert set(row) == ROW_KEYS
    assert row["prompt"] == [{"role": "system", "content": "sys"}, {"role": "user", "content": "question t-1"}]
    assert row["completion"] == [{"role": "assistant", "content": "<answer>x</answer>"}]
    assert (row["reward"], row["passed"]) == (1.0, True)
    assert (row["task_id"], row["spec_hash"], row["attempt_id"]) == ("t-1", h, att.attempt_id)
    assert (row["attempt_number"], row["n_attempts"], row["final_state"]) == (1, 1, "completed")
    assert (row["model_id"], row["model_revision"], row["adapter_sha256"], row["seed"]) == ("m", "rev-m", ADAPTER, 77)
    assert (row["image_digest"], row["scaffold_version"]) == (DIGEST, P1E.SCAFFOLD_VERSION)
    assert (row["grader_version"], row["grader_hash"]) == (GV, GH)
    assert row["input_bundle_hash"] == rig.led.episode_spec(h)["input_bundle_hash"]
    assert row["tags"] == {"split": "train", "family_id": "F042", "case_type": "by_date_old"}


def test_reward_is_the_ledger_score_not_recomputed(rig):
    h = rig.episode("t-1")
    rig.score(rig.attempt(h), True, score=2.5)
    (row,) = lines(rig.export(rig.batch()) / "episodes.jsonl")
    assert row["reward"] == 2.5


def test_only_the_requested_grader_version_decides(rig):
    h = rig.episode("t-1")
    att = rig.attempt(h)
    rig.score(att, True, version="g-1")
    rig.led.record_score(att.attempt_id, "g-2", "8" * 64, "scored", score=0.0, passed=False, details={})
    b = rig.batch()
    out1 = rig.export(b, rig.tmp / "e1")
    X.export_batch(rig.led, b, "g-2", rig.tmp / "e2", rig.bundles, "train")
    assert lines(out1 / "episodes.jsonl")[0]["passed"] is True
    r2 = lines(rig.tmp / "e2" / "episodes.jsonl")[0]
    assert r2["passed"] is False and r2["grader_version"] == "g-2" and r2["grader_hash"] == "8" * 64


# ------------------------------------------------------------------ invariant: split

@pytest.mark.parametrize("split", ["dev", "train_hardneg"])
def test_other_loadable_splits_export_when_every_episode_carries_them(rig, split):
    rig.done("a", split=split)
    (row,) = lines(rig.export(rig.batch(), split=split) / "episodes.jsonl")
    assert row["tags"]["split"] == split


def test_an_episode_of_another_split_aborts_and_leaves_no_file(rig):
    rig.done("a", split="train")
    rig.done("b", split="dev")
    out = rig.tmp / "export"
    with pytest.raises(X.SplitMismatch, match="b"):
        rig.export(rig.batch(), out)
    assert dir_files(out) == []


def test_an_episode_that_is_not_exported_must_carry_the_split_too(rig):
    rig.done("a", split="train")
    h = rig.episode("b", split="dev", policy=NO_RETRY)
    rig.attempt(h, "crash")                      # infra failure: would never be a row, still must be in split
    with pytest.raises(X.SplitMismatch):
        rig.export(rig.batch())


def test_heldout_is_refused_before_anything_is_read(rig, tmp_path):
    class Untouchable:
        def __getattr__(self, name):
            raise AssertionError(f"the ledger was touched ({name}) before the heldout refusal")
    with pytest.raises(X.ExportError, match="frozen"):
        X.export_batch(Untouchable(), "batch-x", GV, tmp_path / "o", tmp_path / "nope", "heldout")
    assert dir_files(tmp_path / "o") == []


def test_heldout_tagged_episode_aborts_even_in_a_train_export(rig):
    rig.done("a", split="train")
    rig.done("h", split="heldout")
    with pytest.raises(X.SplitMismatch, match="heldout"):
        rig.export(rig.batch())


def test_unknown_split_is_refused(rig):
    rig.done("a")
    with pytest.raises(X.ExportError):
        rig.export(rig.batch(), split="test")


def test_truth_without_tags_aborts(rig):
    h, att = rig.done("a")
    truth = W.bundle_dir(rig.bundles, rig.led.episode_spec(h)["input_bundle_hash"]) / "truth.json"
    t = json.loads(truth.read_text())
    del t["tags"]
    truth.write_text(json.dumps(t))
    with pytest.raises(X.ExportError, match="tags"):
        rig.export(rig.batch())


# ------------------------------------------------------------------ pointers: missing or wrong hash aborts

def _break_output_missing(rig, h, att):
    Path(rig.led.get_result(att.attempt_id)["output_path"]).unlink()


def _break_output_tampered(rig, h, att):
    Path(rig.led.get_result(att.attempt_id)["output_path"]).write_text('{"completion": "edited later"}')


def _break_bundle_missing(rig, h, att):
    W.bundle_path_for(rig.bundles, rig.led.episode_spec(h)).unlink()


def _break_bundle_tampered(rig, h, att):
    W.bundle_path_for(rig.bundles, rig.led.episode_spec(h)).write_text('{"messages": []}')


@pytest.mark.parametrize("breaker", [_break_output_missing, _break_output_tampered, _break_bundle_missing,
                                     _break_bundle_tampered])
def test_a_missing_or_mismatching_pointer_aborts_with_the_attempt_id_and_leaves_no_partial_file(rig, breaker):
    rig.done("ok-1")
    h, att = rig.done("bad")
    rig.done("ok-2")
    breaker(rig, h, att)
    out = rig.tmp / "export"
    with pytest.raises(X.ExportError, match=att.attempt_id) as ei:
        rig.export(rig.batch(), out)
    assert getattr(ei.value, "attempt_id", None) == att.attempt_id
    assert dir_files(out) == []                       # not even a temporary name


def test_a_failed_export_does_not_touch_an_earlier_export_in_the_same_directory(rig):
    h, att = rig.done("a")
    b = rig.batch()
    out = rig.export(b)
    before = {n: (out / n).read_bytes() for n in dir_files(out)}
    _break_output_tampered(rig, h, att)
    with pytest.raises(X.ExportError):
        rig.export(b)
    assert {n: (out / n).read_bytes() for n in dir_files(out)} == before


def test_nothing_is_written_except_the_files_the_spec_names(rig):
    out = rig.export(mixed_scenario(rig))
    assert dir_files(out) == ["episodes.jsonl", "manifest.json", "not_exported.jsonl", "report.json", "report.md"]


# ------------------------------------------------------------------ invariant: unfinished batches

@pytest.mark.parametrize("make,outcome", [
    (lambda r: r.attempt(r.episode("u")), "ungraded"),
    (lambda r: r.led.claim_attempt(r.episode("u"), "w"), "in_flight"),
    (lambda r: r.episode("u"), "not_started"),
    (lambda r: r.attempt(r.episode("u"), "crash"), "retry_pending"),
])
def test_an_unfinished_episode_makes_the_batch_unfinished_but_the_export_still_writes(rig, make, outcome):
    rig.done("a")
    make(rig)
    b = rig.batch()
    assert [o["outcome"] for o in rig.led.episode_outcomes(GV, b) if o["task_id"] == "u"] == [outcome]
    out = rig.export(b)
    m = json.loads((out / "manifest.json").read_text())
    rep = json.loads((out / "report.json").read_text())
    assert m["finished"] is False and m["unfinished"] == {outcome: 1}
    assert rep["finished"] is False and rep["unfinished"] == {outcome: 1}
    assert "finished: false" in (out / "report.md").read_text().lower()
    assert [r["task_id"] for r in lines(out / "episodes.jsonl")] == ["a"]
    assert [r["outcome"] for r in lines(out / "not_exported.jsonl")] == [outcome]


def test_a_batch_with_only_terminal_outcomes_is_finished(rig):
    b = mixed_scenario(rig, ungraded=False)
    m = json.loads((rig.export(b) / "manifest.json").read_text())
    assert m["finished"] is True and m["unfinished"] == {}


# ------------------------------------------------------------------ invariant: no ledger writes

def test_the_exporter_adds_no_row_to_the_ledger(rig):
    b = mixed_scenario(rig)
    before_rows, before_changes = table_counts(rig.led), rig.led.conn.total_changes
    rig.export(b)
    assert table_counts(rig.led) == before_rows
    assert rig.led.conn.total_changes == before_changes
    # and the same through a second, independent connection after the export
    other = L.Ledger(rig.tmp / "ledger.db", clock=rig.clock)
    assert table_counts(other) == before_rows


# ------------------------------------------------------------------ manifest

def test_manifest_holds_hashes_counts_and_every_distinct_model_adapter_image_scaffold(rig):
    rig.done("a", model="base-model")
    rig.done("b", model="base-model", adapter=ADAPTER)
    rig.done("c", model="other-model")
    out = rig.export(rig.batch("my label"))
    m = json.loads((out / "manifest.json").read_text())
    assert m["label"] == "my label" and m["batch_id"].startswith("batch-")
    assert m["split"] == "train"
    assert m["ledger_version"] == L.LEDGER_VERSION
    assert (m["grader_version"], m["grader_hash"]) == (GV, GH)
    assert m["files"] == {n: hashlib.sha256((out / n).read_bytes()).hexdigest()
                          for n in ("episodes.jsonl", "not_exported.jsonl")}
    assert m["counts"]["by_outcome"]["pass"] == 3
    assert sorted(x["model_id"] for x in m["models"]) == ["base-model", "other-model"]
    assert sorted(a for a in m["adapters"] if a) == [ADAPTER] and None in m["adapters"]
    assert m["images"] == [DIGEST] and m["scaffolds"] == [P1E.SCAFFOLD_VERSION]


# ------------------------------------------------------------------ run report

def test_report_states_every_denominator(rig):
    b = mixed_scenario(rig)
    rep = json.loads((rig.export(b) / "report.json").read_text())
    assert rep["denominator"] == 6
    assert rep["episodes_by_outcome"]["pass"] == 2 and rep["episodes_by_outcome"]["agent_failure"] == 1
    assert sum(rep["episodes_by_outcome"].values()) == 6
    assert rep["pass_rate_all"] == {"n": 2, "of": 6, "rate": 2 / 6}
    # graded = scored attempts that reached a verdict: pass + agent_failure (unscored and ungraded left out)
    assert rep["pass_rate_graded"]["n"] == 2 and rep["pass_rate_graded"]["of"] == 3
    assert rep["pass_rate_graded"]["rate"] == pytest.approx(2 / 3)
    md = (rig.tmp / "export" / "report.md").read_text()
    assert "2 of 6" in md and "2 of 3" in md


def test_report_splits_by_model(rig):
    rig.done("a", True, model="m")
    rig.done("b", False, model="m")
    rig.done("a", True, model="m", adapter=ADAPTER)
    rig.done("b", True, model="m", adapter=ADAPTER)
    rep = json.loads((rig.export(rig.batch()) / "report.json").read_text())
    by = {x["label"]: x for x in rep["by_model"]}
    assert set(by) == {"base", f"adapter:{ADAPTER[:12]}"}
    assert by["base"]["pass_rate_all"] == {"n": 1, "of": 2, "rate": 0.5}
    assert by[f"adapter:{ADAPTER[:12]}"]["pass_rate_all"] == {"n": 2, "of": 2, "rate": 1.0}
    assert by["base"]["episodes"] == 2


def test_report_infrastructure_and_grader_error_rates_and_attempt_counts(rig):
    b = mixed_scenario(rig)                     # attempts: pass1 fail1 infra1(timeout) unscored1 retried2(crash+ok) ungraded1
    rep = json.loads((rig.export(b) / "report.json").read_text())
    assert rep["attempts"] == {"claimed": 7, "ended": 7, "retries": 1, "lost": []}
    inf = rep["infrastructure"]
    assert inf["ended_attempts"] == 7 and inf["infra_failures"] == 2
    assert inf["rate"] == {"n": 2, "of": 7, "rate": 2 / 7}
    assert inf["by_state"] == {"timeout": {"n": 1, "of": 7, "rate": 1 / 7}, "crash": {"n": 1, "of": 7, "rate": 1 / 7},
                               "oom": {"n": 0, "of": 7, "rate": 0.0}}
    assert sum(inf["by_cause"].values()) == 2 and "timeout for the test" in inf["by_cause"]
    assert rep["grading"] == {"graded_attempts": 4, "grader_errors": 1,
                              "grader_error_rate": {"n": 1, "of": 4, "rate": 0.25}}


def test_report_lists_lost_attempts(rig):
    rig.done("a")
    lost = rig.led.claim_attempt(rig.episode("b"), "w")
    rig.clock.advance(10_000)                    # far past deadline + grace, nobody reconciled it
    rep = json.loads((rig.export(rig.batch()) / "report.json").read_text())
    assert rep["attempts"]["lost"] == [lost.attempt_id] and rep["attempts"]["claimed"] == 2
    assert rep["attempts"]["ended"] == 1


def test_report_timing_uses_first_claim_to_last_result_and_nearest_rank_percentile(rig):
    for i, d in enumerate([1, 2, 3, 4, 100]):
        h = rig.episode(f"t{i}")
        rig.score(rig.attempt(h, dur=float(d)), True)
    t0 = 1000.0
    rep = json.loads((rig.export(rig.batch()) / "report.json").read_text())
    tm = rep["timing"]
    assert (tm["first_claim_at"], tm["last_result_at"], tm["wall_s"]) == (t0, t0 + 110.0, 110.0)
    assert tm["episodes_per_hour"] == pytest.approx(5 / (110 / 3600))
    assert tm["episodes_per_hour_of"] == 5
    d = tm["attempt_duration_s"]
    assert d["n"] == 5 and d["median"] == 3.0 and d["p95"] == 100.0
    assert d["p95_method"] == "nearest rank"


def test_percentile_is_nearest_rank():
    xs = list(range(1, 21))
    assert X.percentile(xs, 0.95) == 19 and X.percentile(xs, 0.5) == 10 and X.percentile([7], 0.95) == 7
    assert X.percentile([], 0.95) is None


def test_report_counts_real_generation_separately_from_test_jobs(rig):
    rig.done("a", params={"mode": "chat", "temperature": 0.0, "max_tokens": 8})
    rig.done("b", params={"mode": "echo", "completion": "ok"})
    rig.done("c", params={"mode": "echo", "completion": "ok"})
    rep = json.loads((rig.export(rig.batch()) / "report.json").read_text())
    g = rep["generation"]
    assert g["by_mode"] == {"chat": 1, "echo": 2}
    assert g["real_generation_episodes"] == 1 and g["test_job_episodes"] == 2 and g["all_real"] is False
    assert "test job" in (rig.tmp / "export" / "report.md").read_text().lower()


def test_provenance_spot_check_picks_three_with_a_recorded_seed_and_reverifies(rig):
    for i in range(6):
        rig.done(f"t{i}", seed=100 + i, adapter=ADAPTER if i % 2 else None)
    b = rig.batch()
    a = json.loads((rig.export(b, rig.tmp / "e1", spot_check_seed=7) / "report.json").read_text())
    again = json.loads((rig.export(b, rig.tmp / "e2", spot_check_seed=7) / "report.json").read_text())
    sc = a["provenance_spot_check"]
    assert sc["seed"] == 7 and len(sc["picked"]) == 3
    assert sc == again["provenance_spot_check"]                   # deterministic given the recorded seed
    for p in sc["picked"]:
        assert p["verified"] is True and p["problems"] == []
        assert set(p) >= {"attempt_id", "task_id", "spec_hash", "model_id", "model_revision", "adapter_sha256",
                          "image_digest", "seed", "grader_version", "grader_hash", "prompt_sha256",
                          "answer_sha256", "verified", "problems"}
        assert p["prompt_sha256"] == rig.led.episode_spec(p["spec_hash"])["input_bundle_hash"].removeprefix("sha256:")
        assert p["answer_sha256"] == rig.led.get_result(p["attempt_id"])["output_sha256"]
        assert p["grader_version"] == GV and p["grader_hash"] == GH


def test_provenance_trace_reports_problems_instead_of_raising(rig):
    h, att = rig.done("a")
    o = next(x for x in rig.led.episode_outcomes(GV) if x["spec_hash"] == h)
    ok = X.trace_attempt(rig.led, o, rig.bundles)
    assert ok["verified"] is True
    Path(rig.led.get_result(att.attempt_id)["output_path"]).write_text('{"completion": "x"}')
    bad = X.trace_attempt(rig.led, o, rig.bundles)
    assert bad["verified"] is False and any("answer" in p for p in bad["problems"])


def test_report_md_is_one_short_page_with_labelled_figures(rig):
    md = (rig.export(mixed_scenario(rig)) / "report.md").read_text()
    assert len(md.splitlines()) <= 90
    for needle in ("all episodes", "graded episodes only", "ended attempts", "graded attempts", "episodes per hour",
                   "95th percentile", "spot check"):
        assert needle in md.lower(), needle


# ------------------------------------------------------------------ command line

def test_cli_exports_and_returns_zero(rig, capsys):
    b = mixed_scenario(rig)
    rc = X.main(["--ledger", str(rig.led.path), "--batch-id", b, "--grader-version", GV,
                 "--out", str(rig.tmp / "cli"), "--bundles-root", str(rig.bundles), "--split", "train"])
    assert rc == 0 and (rig.tmp / "cli" / "manifest.json").exists()
    assert "exported" in capsys.readouterr().out


def test_cli_returns_nonzero_on_abort_and_refuses_a_missing_ledger(rig, tmp_path, capsys):
    rig.done("a", split="dev")
    b = rig.batch()
    args = ["--ledger", str(rig.led.path), "--batch-id", b, "--grader-version", GV,
            "--out", str(tmp_path / "cli"), "--bundles-root", str(rig.bundles)]
    assert X.main(args + ["--split", "train"]) == 2
    assert X.main(["--ledger", str(tmp_path / "nothing.db")] + args[2:] + ["--split", "train"]) == 2
    assert not (tmp_path / "nothing.db").exists()                 # opening a missing ledger must not create one
    assert X.main(args + ["--split", "heldout"]) == 2
