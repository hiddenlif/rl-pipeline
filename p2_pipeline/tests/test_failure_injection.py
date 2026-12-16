"""Stage 4, failure injection: break the pipeline on purpose, then prove the ledger is still right.

Every test ends on the same questions: is each episode counted once, did any attempt vanish, and is every
failure filed under its own cause? Real Docker containers running the agent's test modes; no model, no GPU.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_worker_pool import (GS, L, MEM, P2, POOL, StubGrader, W, client, count, image_id, led,  # noqa: E402,F401
                              make_spec, roots)

OK = {"mode": "echo", "completion": "ok"}


def batch_of(led, roots, image_id, jobs, label="inject"):
    """jobs: [(task, params, make_spec kwargs)]. Returns (batch_id, {task: spec_hash})."""
    h = {t: led.register_episode(make_spec(roots, image_id, p, task=t, **kw)) for t, p, kw in jobs}
    return led.create_batch(label, list(h.values())), h


def run(led, client, roots, batch, **kw):
    kw = {"concurrency": 4, "mem_limit": MEM, "grace_s": 0.0, "report_grader_version": "stub-1", **kw}
    return POOL.run_batch(led, batch, outputs_root=roots["outputs"], bundles_root=roots["bundles"], docker_client=client, **kw)


def states(led, h):
    return [r["state"] for r in led._attempt_history(h)]


def assert_ledger_sound(led, batch, episodes):
    """True whatever was injected: every episode counted once, every claim ended, no duplicate rows."""
    rep = led.report("stub-1", batch, grace_s=0.0)
    assert rep["episodes"]["denominator"] == episodes == sum(rep["episodes"]["by_outcome"].values())
    assert rep["lost_attempts"] == []
    assert rep["attempts"]["claimed"] == rep["attempts"]["terminal"] == count(led, "results")
    assert led.conn.execute("SELECT COUNT(*) FROM (SELECT 1 FROM scores GROUP BY attempt_id, grader_version HAVING COUNT(*)>1)").fetchone()[0] == 0
    assert led.conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    return rep


def start_pool(led, roots, batch, *, kill_at=None, concurrency=2):
    """A pool in its own process. kill_at: (point, n) SIGKILLs that process at the n-th result write,
    'before_commit' (row inserted, transaction open) or 'after_commit' (row durable, worker not yet told)."""
    code = textwrap.dedent(f"""
        import os, signal, sys
        sys.path.insert(0, {str(P2)!r})
        import ledger as L, pool as P
        point, n = {kill_at!r} or (None, 0)
        seen = [0]
        def die(where):
            if where == point:
                seen[0] += 1
                if seen[0] == n:
                    os.kill(os.getpid(), signal.SIGKILL)
        led = L.Ledger({str(led.path)!r}, fault_hook=lambda s: die("before_commit") if s == "record_result:after_insert" else None)
        inner = led.record_result
        def record(*a, **k):
            out = inner(*a, **k); die("after_commit"); return out
        led.record_result = record
        P.run_batch(led, {batch!r}, outputs_root={str(roots["outputs"])!r}, bundles_root={str(roots["bundles"])!r},
                    concurrency={concurrency}, mem_limit={MEM!r}, grace_s=0.0)
    """)
    return subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def ours(client, led):
    """Containers belonging to attempts of this test's ledger."""
    ids = {r[0] for r in led.conn.execute("SELECT attempt_id FROM attempts")}
    return [c for c in client.containers.list(all=True, filters={"label": W.LABEL_ATTEMPT}) if c.labels[W.LABEL_ATTEMPT] in ids]


def wait_past_deadlines(led):
    last = led.conn.execute("SELECT MAX(deadline_at) FROM attempts").fetchone()[0]
    time.sleep(max(0.0, last - time.time()) + 0.1)


# ------------------------------------------------------------------ the pool process dies

def test_pool_sigkilled_mid_run_then_resumed(led, client, image_id, roots):
    batch, h = batch_of(led, roots, image_id, [(f"k{i}", {"mode": "sleep", "seconds": 2, "completion": "ok"}, {"budget": 8}) for i in range(5)])
    proc = start_pool(led, roots, batch)
    for _ in range(150):
        if sum(c.status == "running" for c in ours(client, led)) == 2:
            break
        time.sleep(0.1)
    else:
        pytest.fail("pool never had 2 containers running")
    proc.kill()
    proc.wait()
    killed = {r[0] for r in led.conn.execute("SELECT spec_hash FROM attempts WHERE attempt_id NOT IN (SELECT attempt_id FROM results)")}
    assert len(killed) == 2
    wait_past_deadlines(led)
    rep = run(led, client, roots, batch)
    assert len(rep["pool"]["reconciled_orphans"]) == 2
    GS.grade_pending(led, StubGrader(), batch)
    rep = assert_ledger_sound(led, batch, 5)
    assert rep["episodes"]["by_outcome"]["pass"] == 5
    for x in h.values():
        assert states(led, x) == (["crash", "completed"] if x in killed else ["completed"])
    assert rep["attempts"]["infra_failures"] == 2 and rep["attempts"]["infra_failure_rate"] == pytest.approx(2 / 7)
    assert ours(client, led) == [], "containers of the dead pool were left behind"


def test_resume_removes_a_dead_pools_running_container_but_not_a_live_attempts(led, client, image_id, roots):
    batch, h = batch_of(led, roots, image_id, [("stale", {"mode": "sleep", "seconds": 60}, {"budget": 1, "policy": {"max_attempts": 1, "retry_on": []}}),
                                               ("live", {"mode": "sleep", "seconds": 60}, {"budget": 120})])
    att = {t: led.claim_attempt(x, "other-pool") for t, x in h.items()}
    cs = {t: client.containers.run(image_id, detach=True, entrypoint=["sleep", "60"], labels={W.LABEL_ATTEMPT: a.attempt_id, W.LABEL_POOL: "dead"})
          for t, a in att.items()}
    unrelated = client.containers.run(image_id, detach=True, entrypoint=["sleep", "60"], labels={W.LABEL_ATTEMPT: "att-of-another-ledger"})
    try:
        time.sleep(1.2)
        run(led, client, roots, batch)
        left = {c.id for c in client.containers.list(all=True)}
        assert cs["stale"].id not in left
        assert cs["live"].id in left and unrelated.id in left
        assert states(led, h["stale"]) == ["crash"] and states(led, h["live"]) == [None]
    finally:
        for c in [*cs.values(), unrelated]:
            try:
                c.remove(force=True)
            except Exception:  # noqa: BLE001  already gone
                pass


@pytest.mark.parametrize("point,first,n_attempts", [("before_commit", "crash", 2), ("after_commit", "completed", 1)])
def test_killed_at_the_moment_a_result_is_saved(led, client, image_id, roots, point, first, n_attempts):
    """Before the commit the result is gone, so the attempt must be rerun. After it the result is durable,
    so it must not be."""
    batch, h = batch_of(led, roots, image_id, [("one", OK, {"budget": 5})])
    proc = start_pool(led, roots, batch, kill_at=(point, 1), concurrency=1)
    assert proc.wait(timeout=40) == -signal.SIGKILL, proc.stderr.read()[-1500:]
    assert count(led, "results") == (0 if point == "before_commit" else 1)
    wait_past_deadlines(led)
    run(led, client, roots, batch)
    GS.grade_pending(led, StubGrader(), batch)
    rep = assert_ledger_sound(led, batch, 1)
    assert states(led, h["one"])[0] == first and len(states(led, h["one"])) == n_attempts
    assert rep["episodes"]["by_outcome"]["pass"] == 1
    # the work itself happened both times; only the ledger decides what counts
    assert len(list(Path(roots["outputs"]).glob("*/completion.json"))) == n_attempts


def test_two_pools_on_one_batch_never_run_an_episode_twice(led, client, image_id, roots):
    batch, h = batch_of(led, roots, image_id, [(f"d{i}", {"mode": "sleep", "seconds": 0.5, "completion": "ok"}, {}) for i in range(8)])
    procs = [start_pool(led, roots, batch) for _ in range(2)]
    for p in procs:
        assert p.wait(timeout=90) == 0, p.stderr.read()[-1500:]
    GS.grade_pending(led, StubGrader(), batch)
    rep = assert_ledger_sound(led, batch, 8)
    assert rep["attempts"]["claimed"] == 8 and rep["episodes"]["by_outcome"]["pass"] == 8
    assert len({r[0] for r in led.conn.execute("SELECT DISTINCT worker_id FROM attempts")}) == 2, "only one pool did any work"


# ------------------------------------------------------------------ Docker and the grader fail

def test_docker_errors_are_crashes_and_are_retried(led, client, image_id, roots):
    class Flaky:
        """The Docker client, except that the first two container creations fail."""
        def __init__(self, real):
            self.real, self.left = real, 2
            self.containers = self

        def create(self, *a, **k):
            if self.left:
                self.left -= 1
                raise W.DockerException("injected: cannot connect to the Docker daemon")
            return self.real.containers.create(*a, **k)

        def list(self, *a, **k):
            return self.real.containers.list(*a, **k)

    batch, h = batch_of(led, roots, image_id, [(f"x{i}", OK, {}) for i in range(3)])
    run(led, Flaky(client), roots, batch, concurrency=1)
    GS.grade_pending(led, StubGrader(), batch)
    rep = assert_ledger_sound(led, batch, 3)
    assert rep["attempts"]["by_state"]["crash"] == 2 and rep["episodes"]["by_outcome"]["pass"] == 3
    assert all("injected" in r[0] for r in led.conn.execute("SELECT cause FROM results WHERE state='crash'"))


def test_grader_process_killed_part_way_then_rerun(led, client, image_id, roots):
    batch, h = batch_of(led, roots, image_id, [(f"g{i}", OK, {}) for i in range(4)])
    run(led, client, roots, batch)
    code = textwrap.dedent(f"""
        import os, signal, sys
        sys.path[:0] = [{str(P2)!r}, {str(P2 / 'tests')!r}]
        import ledger as L, grader_service as GS
        from test_worker_pool import StubGrader
        seen = [0]
        def hook(s):
            if s == "record_score:after_insert":
                seen[0] += 1
                if seen[0] == 3: os.kill(os.getpid(), signal.SIGKILL)
        GS.grade_pending(L.Ledger({str(led.path)!r}, fault_hook=hook), StubGrader(), {batch!r})
    """)
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, timeout=60).returncode == -signal.SIGKILL
    first = [tuple(r) for r in led.conn.execute("SELECT attempt_id, score, scored_at FROM scores ORDER BY score_id")]
    assert len(first) == 2, "the third score was open when the process died, so it must not exist"
    assert GS.grade_pending(led, StubGrader(), batch)["scored"] == 2
    after = [tuple(r) for r in led.conn.execute("SELECT attempt_id, score, scored_at FROM scores ORDER BY score_id")]
    assert after[:2] == first and len(after) == 4
    assert assert_ledger_sound(led, batch, 4)["episodes"]["by_outcome"]["pass"] == 4


# ------------------------------------------------------------------ everything at once

class FragileGrader(StubGrader):
    """StubGrader that breaks on one answer."""
    version, hash = "fragile-1", "f" * 64

    def grade(self, output_path, spec):
        if spec["task_id"].startswith("break-grader"):
            raise RuntimeError("injected grader bug")
        return super().grade(output_path, spec)


def test_mixed_failures_are_each_counted_under_their_own_cause(led, client, image_id, roots):
    once = {"max_attempts": 1, "retry_on": []}
    jobs = ([(f"ok-{i}", OK, {}) for i in range(8)]
            + [(f"wrong-{i}", {"mode": "echo", "completion": f"bad {i}"}, {}) for i in range(3)]
            + [(f"exit-{i}", {"mode": "exit", "code": 3}, {"seed": i}) for i in range(2)]
            + [(f"no-output-{i}", {"mode": "crash_no_output"}, {"seed": i}) for i in range(1)]
            + [(f"slow-once-{i}", {"mode": "flaky", "fail_first": 1, "seconds": 60, "completion": "ok"}, {"budget": 2}) for i in range(3)]
            + [(f"hang-{i}", {"mode": "sleep", "seconds": 60}, {"budget": 1, "policy": {"max_attempts": 2, "retry_on": ["timeout"]}}) for i in range(2)]
            + [(f"oom-{i}", {"mode": "oom"}, {"policy": {"max_attempts": 2, "retry_on": ["oom"]}}) for i in range(2)]
            + [(f"break-grader-{i}", OK, {"policy": once}) for i in range(3)])
    batch, h = batch_of(led, roots, image_id, jobs)
    assert len(h) == len(set(h.values())) == 24
    run(led, client, roots, batch)
    GS.grade_pending(led, FragileGrader(), batch)
    rep = led.report("fragile-1", batch, grace_s=0.0)
    print("\nmixed:", json.dumps({"episodes": rep["episodes"], "attempts": rep["attempts"], "grading": rep["grading"]}))
    want = {"pass": 8 + 3, "agent_failure": 3 + 2 + 1, "infra_failure": 2 + 2, "unscored": 3}
    assert {k: v for k, v in rep["episodes"]["by_outcome"].items() if v} == want
    assert rep["episodes"]["denominator"] == 24
    s = rep["attempts"]["by_state"]
    assert s == {"completed": 8 + 3 + 3 + 3, "agent_error": 3, "timeout": 3 + 4, "crash": 0, "oom": 4}
    assert rep["attempts"]["claimed"] == 31 and rep["attempts"]["infra_failure_rate"] == pytest.approx(11 / 31)
    assert rep["grading"]["grader_errors"] == 3 and rep["grading"]["grader_error_rate"] == pytest.approx(3 / 20)
    assert rep["lost_attempts"] == []
    # nothing an infrastructure failure ended is a pass, or graded at all
    bad = led.conn.execute("SELECT COUNT(*) FROM scores JOIN results USING (attempt_id) WHERE state IN ('timeout','crash','oom')").fetchone()[0]
    assert bad == 0

    # a fixed grader is a new version: it adds scores, changes none, and the two can be compared
    before = [tuple(r) for r in led.conn.execute("SELECT * FROM scores ORDER BY score_id")]
    GS.grade_pending(led, StubGrader(), batch)
    assert [tuple(r) for r in led.conn.execute("SELECT * FROM scores WHERE grader_version='fragile-1' ORDER BY score_id")] == before
    cmp = led.compare_graders("fragile-1", "stub-1", batch)
    assert cmp["n_paired"] == 17 and cmp["n_unscored_pairs"] == 3
    assert cmp["flips"] == {"to_pass": 0, "to_fail": 0, "both_pass": 11, "both_fail": 6}
    assert assert_ledger_sound(led, batch, 24)["episodes"]["by_outcome"]["pass"] == 14
