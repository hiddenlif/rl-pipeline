"""Ledger tests (LEDGER_SPEC.md §5). Written before ledger.py; they define its contract."""
from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import textwrap
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ledger as L  # noqa: E402

DIGEST = "sha256:" + "a" * 64
BUNDLE = "sha256:" + "b" * 64
OUT_SHA = "c" * 64


class Clock:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def spec(task="p1-heldout-000001", seed=1234, **over):
    s = {
        "task_id": task, "input_bundle_hash": BUNDLE, "image_digest": DIGEST,
        "model_id": "Qwen/Qwen2.5-3B-Instruct", "model_revision": "aa8e7253", "adapter_sha256": None,
        "scaffold_version": "p1-prompt-1", "seed": seed, "params": {"temperature": 0.0},
        "time_budget_s": 60, "attempt_policy": {"max_attempts": 3, "retry_on": ["timeout", "crash", "oom"]},
    }
    s.update(over)
    return s


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def led(tmp_path, clock):
    return L.Ledger(tmp_path / "ledger.db", clock=clock)


def finish(led, att, state="completed", **kw):
    if state in L.SCORABLE_STATES:
        kw.setdefault("output_path", f"/out/{att.attempt_id}.json")
        kw.setdefault("output_sha256", OUT_SHA)
    else:
        kw.setdefault("cause", f"injected {state}")
    return led.record_result(att.attempt_id, state, **kw)


def count(led, table, where="1=1", args=()):
    return led.conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}", args).fetchone()[0]


# ------------------------------------------------------------ identity and validation

def test_spec_hash_is_canonical_and_registration_idempotent(led):
    s = spec()
    h1 = led.register_episode(s)
    reordered = json.loads(json.dumps(dict(reversed(list(s.items())))))
    assert led.register_episode(reordered) == h1 == L.spec_hash(s)
    assert count(led, "episodes") == 1
    assert led.register_episode(spec(seed=99)) != h1


@pytest.mark.parametrize("bad", [
    {"extra": 1},
    {"seed": "1234"},
    {"image_digest": "latest"},
    {"time_budget_s": 0},
    {"attempt_policy": {"max_attempts": 0, "retry_on": []}},
    {"attempt_policy": {"max_attempts": 2, "retry_on": ["completed"]}},
])
def test_spec_validation_rejects(led, bad):
    with pytest.raises(L.SpecError):
        led.register_episode(spec(**bad))


def test_spec_validation_rejects_missing_key(led):
    s = spec()
    del s["model_revision"]
    with pytest.raises(L.SpecError):
        led.register_episode(s)


# ------------------------------------------------------------ append-only enforcement

def test_update_and_delete_fail_on_every_table(led):
    h = led.register_episode(spec())
    led.create_batch("b", [h])
    a = led.claim_attempt(h, "w1")
    finish(led, a)
    led.record_score(a.attempt_id, "1.0.0", "g" * 64, "scored", score=1.0, passed=True)
    for table in ("episodes", "batches", "batch_members", "attempts", "results", "scores", "graders"):
        col = led.conn.execute(f"SELECT * FROM {table} LIMIT 1").description[0][0]
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            led.conn.execute(f"UPDATE {table} SET {col} = {col}")
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            led.conn.execute(f"DELETE FROM {table}")
        led.conn.rollback()
        assert count(led, table) >= 1


# ------------------------------------------------------------ required test 1: double write

def test_double_score_write_yields_one_row(led):
    h = led.register_episode(spec())
    a = led.claim_attempt(h, "w1")
    finish(led, a)
    w1, r1 = led.record_score(a.attempt_id, "1.0.0", "g" * 64, "scored", score=2.0, passed=True,
                              details={"tp": 1})
    w2, r2 = led.record_score(a.attempt_id, "1.0.0", "g" * 64, "scored", score=2.0, passed=True,
                              details={"tp": 1})
    assert (w1, w2) == (True, False)
    assert r1 == r2
    assert count(led, "scores") == 1


def test_same_version_different_content_is_a_conflict(led):
    h = led.register_episode(spec())
    a = led.claim_attempt(h, "w1")
    finish(led, a)
    led.record_score(a.attempt_id, "1.0.0", "g" * 64, "scored", score=2.0, passed=True)
    with pytest.raises(L.ScoreConflict):
        led.record_score(a.attempt_id, "1.0.0", "g" * 64, "scored", score=1.0, passed=False)
    assert count(led, "scores") == 1


def test_same_grader_version_with_new_hash_is_refused_everywhere(led):
    h1, h2 = led.register_episode(spec()), led.register_episode(spec(seed=2))
    a1, a2 = led.claim_attempt(h1, "w"), led.claim_attempt(h2, "w")
    finish(led, a1)
    finish(led, a2)
    led.record_score(a1.attempt_id, "1.0.0", "g" * 64, "scored", score=1.0, passed=True)
    with pytest.raises(L.GraderVersionError):
        led.record_score(a2.attempt_id, "1.0.0", "h" * 64, "scored", score=1.0, passed=True)
    assert count(led, "scores") == 1


def test_double_result_write_first_wins(led):
    h = led.register_episode(spec())
    a = led.claim_attempt(h, "w1")
    assert finish(led, a)[0] is True
    assert finish(led, a)[0] is False
    with pytest.raises(L.ResultConflict):
        finish(led, a, state="timeout")
    assert count(led, "results") == 1


# ------------------------------------------------------------ required test 2: interrupted write

KILL_SCRIPT = textwrap.dedent("""
    import os, signal, sys
    sys.path.insert(0, {pkg!r})
    import ledger as L
    stage = {stage!r}
    def hook(s):
        if s == stage:
            os.kill(os.getpid(), signal.SIGKILL)
    led = L.Ledger({db!r}, fault_hook=hook)
    {action}
    print("NOT KILLED")
""")


def run_killed(db, stage, action):
    pkg = str(Path(L.__file__).resolve().parent)
    code = KILL_SCRIPT.format(pkg=pkg, stage=stage, db=str(db), action=action)
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert p.returncode == -9, (p.returncode, p.stdout, p.stderr)
    assert "NOT KILLED" not in p.stdout


def test_killed_score_write_leaves_no_partial_row(tmp_path):
    db = tmp_path / "ledger.db"
    led = L.Ledger(db)
    h = led.register_episode(spec())
    a = led.claim_attempt(h, "w1")
    finish(led, a)
    led.close()
    run_killed(db, "record_score:after_insert",
               f"led.record_score({a.attempt_id!r}, '1.0.0', 'g'*64, 'scored', score=1.0, passed=True)")
    led = L.Ledger(db)
    assert led.conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert count(led, "scores") == 0
    assert count(led, "graders") == 0          # the grader registration was in the same transaction
    w, _ = led.record_score(a.attempt_id, "1.0.0", "g" * 64, "scored", score=1.0, passed=True)
    assert w is True and count(led, "scores") == 1


def test_killed_result_write_leaves_no_partial_row(tmp_path):
    db = tmp_path / "ledger.db"
    led = L.Ledger(db)
    h = led.register_episode(spec())
    a = led.claim_attempt(h, "w1")
    led.close()
    run_killed(db, "record_result:after_insert",
               f"led.record_result({a.attempt_id!r}, 'completed', output_path='/o', output_sha256={OUT_SHA!r})")
    led = L.Ledger(db)
    assert led.conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert count(led, "results") == 0
    assert [o["outcome"] for o in led.episode_outcomes("1.0.0")] == ["in_flight"]


def test_killed_claim_leaves_no_attempt(tmp_path):
    db = tmp_path / "ledger.db"
    led = L.Ledger(db)
    h = led.register_episode(spec())
    led.close()
    run_killed(db, "claim_attempt:after_insert", f"led.claim_attempt({h!r}, 'w1')")
    led = L.Ledger(db)
    assert count(led, "attempts") == 0
    assert led.claim_attempt(h, "w1").attempt_number == 1


# ------------------------------------------------------------ required test 3: retry

def test_retry_keeps_both_rows_and_counts_episode_once(led):
    h = led.register_episode(spec())
    b = led.create_batch("b", [h])
    a1 = led.claim_attempt(h, "w1")
    finish(led, a1, "crash")
    a2 = led.claim_attempt(h, "w2")
    assert a2.attempt_number == 2 and a2.attempt_id != a1.attempt_id
    finish(led, a2, "completed")
    led.record_score(a2.attempt_id, "1.0.0", "g" * 64, "scored", score=1.0, passed=True)

    rows = led.conn.execute("SELECT a.attempt_number, r.state FROM attempts a JOIN results r USING(attempt_id) "
                            "ORDER BY a.attempt_number").fetchall()
    assert [tuple(r) for r in rows] == [(1, "crash"), (2, "completed")]
    outs = led.episode_outcomes("1.0.0", batch_id=b)
    assert len(outs) == 1
    assert outs[0]["outcome"] == "pass" and outs[0]["final_attempt_id"] == a2.attempt_id
    assert outs[0]["n_attempts"] == 2 and outs[0]["n_infra_attempts"] == 1
    rep = led.report("1.0.0", batch_id=b)
    assert rep["episodes"]["denominator"] == 1
    assert rep["episodes"]["by_outcome"]["pass"] == 1
    assert rep["attempts"]["terminal"] == 2
    assert rep["attempts"]["infra_failures"] == 1
    assert rep["attempts"]["by_state"]["crash"] == 1


def test_no_claim_while_in_flight_after_success_or_past_max(led):
    h = led.register_episode(spec(attempt_policy={"max_attempts": 2, "retry_on": ["timeout"]}))
    a1 = led.claim_attempt(h, "w1")
    assert led.claim_attempt(h, "w2") is None              # in flight
    finish(led, a1, "timeout")
    a2 = led.claim_attempt(h, "w2")
    finish(led, a2, "timeout")
    assert led.claim_attempt(h, "w3") is None              # max_attempts used
    assert led.episode_outcomes("1.0.0")[0]["outcome"] == "infra_failure"


def test_no_claim_after_success_or_non_retryable_state(led):
    h = led.register_episode(spec())
    a = led.claim_attempt(h, "w1")
    finish(led, a, "completed")
    assert led.claim_attempt(h, "w1") is None
    h2 = led.register_episode(spec(seed=8))
    b = led.claim_attempt(h2, "w1")
    finish(led, b, "agent_error")
    assert led.claim_attempt(h2, "w1") is None             # agent failures are results, not retried
    h3 = led.register_episode(spec(seed=9, attempt_policy={"max_attempts": 3, "retry_on": ["timeout"]}))
    c = led.claim_attempt(h3, "w1")
    finish(led, c, "crash")
    assert led.claim_attempt(h3, "w1") is None             # crash not in this policy's retry_on
    assert led.episode_outcomes("1.0.0")[2]["outcome"] == "infra_failure"


def test_racing_claims_get_distinct_attempts(tmp_path):
    db = tmp_path / "ledger.db"
    h = L.Ledger(db).register_episode(spec(attempt_policy={"max_attempts": 50, "retry_on": ["crash"]}))
    got, errors = [], []

    def worker(i):
        try:
            led = L.Ledger(db)
            for _ in range(10):
                a = led.claim_attempt(h, f"w{i}")
                if a is not None:
                    got.append(a.attempt_number)
                    led.record_result(a.attempt_id, "crash", cause="race test")
            led.close()
        except Exception as e:  # pragma: no cover - surfaced below
            errors.append(e)

    ts = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errors
    assert sorted(got) == list(range(1, len(got) + 1))       # no duplicates, no gaps
    led = L.Ledger(db)
    assert count(led, "attempts") == len(got) == count(led, "results")


# ------------------------------------------------------------ required test 4: rescore

def test_rescore_with_new_grader_adds_rows_and_compares(led):
    hs = [led.register_episode(spec(seed=s)) for s in (1, 2, 3)]
    b = led.create_batch("b", hs)
    atts = []
    for h in hs:
        a = led.claim_attempt(h, "w")
        finish(led, a)
        atts.append(a)
    v1 = [(3.0, True), (3.0, False), (1.0, False)]
    v2 = [(1.0, True), (-1.0, False), (0.0, True)]
    for a, (s, p) in zip(atts, v1):
        led.record_score(a.attempt_id, "v1", "1" * 64, "scored", score=s, passed=p)
    before = [tuple(r) for r in led.conn.execute("SELECT * FROM scores ORDER BY score_id")]
    for a, (s, p) in zip(atts, v2):
        led.record_score(a.attempt_id, "v2", "2" * 64, "scored", score=s, passed=p)
    after_v1 = [tuple(r) for r in led.conn.execute("SELECT * FROM scores WHERE grader_version='v1' ORDER BY score_id")]
    assert before == after_v1
    assert count(led, "scores") == 6
    cmp = led.compare_graders("v1", "v2", batch_id=b)
    assert cmp["n_paired"] == 3
    assert cmp["flips"] == {"to_pass": 1, "to_fail": 0, "both_pass": 1, "both_fail": 1}
    assert {r["attempt_id"]: (r["score_a"], r["score_b"]) for r in cmp["rows"]}[atts[1].attempt_id] == (3.0, -1.0)
    assert [o["outcome"] for o in led.episode_outcomes("v1", b)] == ["pass", "agent_failure", "agent_failure"]
    assert [o["outcome"] for o in led.episode_outcomes("v2", b)] == ["pass", "agent_failure", "pass"]


# ------------------------------------------------------------ offline grading, provenance, orphans

def test_score_refused_before_result_and_on_infra_failure(led):
    h = led.register_episode(spec())
    a = led.claim_attempt(h, "w")
    with pytest.raises(L.NotScorable):
        led.record_score(a.attempt_id, "1.0.0", "g" * 64, "scored", score=1.0, passed=True)
    finish(led, a, "oom")
    with pytest.raises(L.NotScorable):
        led.record_score(a.attempt_id, "1.0.0", "g" * 64, "scored", score=1.0, passed=True)
    assert count(led, "scores") == 0


def test_result_field_requirements(led):
    h = led.register_episode(spec())
    a = led.claim_attempt(h, "w")
    with pytest.raises(L.LedgerError):
        led.record_result(a.attempt_id, "completed")                  # scorable needs output + sha
    with pytest.raises(L.LedgerError):
        led.record_result(a.attempt_id, "timeout")                    # infra needs a cause
    with pytest.raises(L.LedgerError):
        led.record_result(a.attempt_id, "passed", cause="x")          # unknown state
    assert count(led, "results") == 0


def test_score_status_requirements(led):
    h = led.register_episode(spec())
    a = led.claim_attempt(h, "w")
    finish(led, a)
    with pytest.raises(L.LedgerError):
        led.record_score(a.attempt_id, "1", "g" * 64, "scored", score=None, passed=True)
    with pytest.raises(L.LedgerError):
        led.record_score(a.attempt_id, "1", "g" * 64, "grader_error", score=0.0, passed=False)
    with pytest.raises(L.LedgerError):
        led.record_score(a.attempt_id, "1", "g" * 64, "grader_error")  # needs details.error
    assert count(led, "scores") == 0


def test_grader_error_is_unscored_never_passed(led):
    h = led.register_episode(spec())
    b = led.create_batch("b", [h])
    a = led.claim_attempt(h, "w")
    finish(led, a)
    led.record_score(a.attempt_id, "1.0.0", "g" * 64, "grader_error", details={"error": "ValueError: boom"})
    o = led.episode_outcomes("1.0.0", b)[0]
    assert o["outcome"] == "unscored" and o["passed"] is None
    rep = led.report("1.0.0", b)
    assert rep["episodes"]["by_outcome"]["unscored"] == 1 and rep["episodes"]["by_outcome"]["pass"] == 0
    assert rep["grading"]["grader_errors"] == 1 and rep["grading"]["graded_attempts"] == 1


def test_provenance_copied_from_episode(led):
    s = spec(adapter_sha256="d" * 64)
    h = led.register_episode(s)
    a = led.claim_attempt(h, "w")
    finish(led, a)
    _, row = led.record_score(a.attempt_id, "1.0.0", "g" * 64, "scored", score=1.0, passed=True)
    for k in ("model_id", "model_revision", "adapter_sha256", "image_digest", "seed", "scaffold_version"):
        assert row[k] == s[k], k
    assert row["spec_hash"] == h and row["grader_hash"] == "g" * 64 and row["scored_at"]


def test_orphan_reconciled_once_and_late_worker_refused(led, clock):
    h = led.register_episode(spec(time_budget_s=60))
    b = led.create_batch("b", [h])
    a = led.claim_attempt(h, "w-dead")
    clock.t += 60 + 10
    assert led.reconcile_orphans(grace_s=30) == []                 # inside grace
    assert led.report("1.0.0", b)["lost_attempts"] == []
    clock.t += 30
    assert led.report("1.0.0", b)["lost_attempts"] == [a.attempt_id]  # visible before reconcile
    assert led.reconcile_orphans(grace_s=30) == [a.attempt_id]
    assert led.reconcile_orphans(grace_s=30) == []
    row = led.conn.execute("SELECT state, cause FROM results WHERE attempt_id=?", (a.attempt_id,)).fetchone()
    assert row["state"] == "crash" and row["cause"].startswith("orphaned")
    with pytest.raises(L.ResultConflict):                          # the dead worker comes back
        finish(led, a, "completed")
    assert led.report("1.0.0", b)["lost_attempts"] == []
    assert led.episode_outcomes("1.0.0", b)[0]["outcome"] == "retry_pending"
    assert led.claim_attempt(h, "w2").attempt_number == 2


def test_report_denominator_includes_every_episode(led):
    hs = [led.register_episode(spec(seed=s, attempt_policy={"max_attempts": 1, "retry_on": []})) for s in range(5)]
    b = led.create_batch("b", hs)
    states = ["completed", "completed", "timeout", "oom", None]   # last one never claimed
    for h, st in zip(hs, states):
        if st is None:
            continue
        a = led.claim_attempt(h, "w")
        finish(led, a, st)
        if st == "completed":
            led.record_score(a.attempt_id, "1", "g" * 64, "scored", score=1.0, passed=(h == hs[0]))
    rep = led.report("1", b)
    assert rep["episodes"]["denominator"] == 5
    bo = rep["episodes"]["by_outcome"]
    assert (bo["pass"], bo["agent_failure"], bo["infra_failure"], bo["not_started"]) == (1, 1, 2, 1)
    assert sum(bo.values()) == 5
    assert rep["attempts"]["infra_failures"] == 2 and rep["attempts"]["terminal"] == 4
