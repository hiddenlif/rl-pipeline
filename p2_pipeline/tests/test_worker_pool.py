"""Worker, grader service and pool tests (Stages 2-3). Real Docker with the agent's test modes, no GPU.

Needs: Docker, and python:3.12-slim locally (the session fixture builds episode-runner/agent:dev).
"""
from __future__ import annotations

import hashlib
import json
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import docker
import pytest

HERE = Path(__file__).resolve().parent
P2 = HERE.parent
sys.path.insert(0, str(P2))
import grader_service as GS  # noqa: E402
import ledger as L  # noqa: E402
import p1_episodes as P1E  # noqa: E402
import pool as POOL  # noqa: E402
import worker as W  # noqa: E402

IMAGE_TAG = "episode-runner/agent:dev"
MEM = "128m"


# ------------------------------------------------------------------ fixtures and helpers

@pytest.fixture(scope="session")
def client():
    return docker.from_env()


@pytest.fixture(scope="session")
def image_id(client):
    client.images.build(path=str(P2 / "agent"), tag=IMAGE_TAG, rm=True)
    return client.images.get(IMAGE_TAG).id


@pytest.fixture
def led(tmp_path):
    return L.Ledger(tmp_path / "ledger.db")


@pytest.fixture
def roots(tmp_path):
    return {"bundles": tmp_path / "bundles", "outputs": tmp_path / "outputs"}


class StubGrader:
    """passed iff the completion is exactly 'ok'."""
    version = "stub-1"
    hash = "s" * 64

    def grade(self, output_path, spec):
        c = json.loads(Path(output_path).read_text())["completion"]
        return (1.0 if c == "ok" else 0.0), c == "ok", {"completion": c}


def make_spec(roots, image_id, params, *, task="t0", budget=30, policy=None, seed=1234):
    bundle = {"messages": [], "params": params, "model": "test"}
    raw = json.dumps(bundle, sort_keys=True).encode()
    h = "sha256:" + hashlib.sha256(raw).hexdigest()
    d = W.bundle_dir(roots["bundles"], h)
    d.mkdir(parents=True, exist_ok=True)
    (d / "bundle.json").write_bytes(raw)
    return {"task_id": task, "input_bundle_hash": h, "image_digest": image_id, "model_id": "test-model",
            "model_revision": "r0", "adapter_sha256": None, "scaffold_version": "test-1", "seed": seed,
            "params": params, "time_budget_s": budget,
            "attempt_policy": policy or {"max_attempts": 3, "retry_on": ["timeout", "crash", "oom"]}}


def run_one(led, client, roots, spec, **kw):
    h = led.register_episode(spec)
    att = led.claim_attempt(h, "test-worker")
    kw.setdefault("mem_limit", MEM)
    kw.setdefault("model_url", "")
    row = W.run_attempt(led, att, bundle_path=W.bundle_path_for(roots["bundles"], spec),
                        outputs_root=roots["outputs"], docker_client=client, **kw)
    return h, att, row


def containers_for(client, attempt_id):
    return client.containers.list(all=True, filters={"label": f"{W.LABEL_ATTEMPT}={attempt_id}"})


def count(led, table, where="1=1", args=()):
    return led.conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}", args).fetchone()[0]


# ------------------------------------------------------------------ one worker, one episode

def test_echo_completed_hash_recorded_and_graded(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "echo", "completion": "ok"})
    h, att, row = run_one(led, client, roots, spec)
    assert row["state"] == "completed" and row["exit_code"] == 0 and row["cause"] is None
    out = Path(row["output_path"])
    assert out == roots["outputs"] / att.attempt_id / "completion.json"
    assert row["output_sha256"] == hashlib.sha256(out.read_bytes()).hexdigest()
    assert json.loads(out.read_text())["completion"] == "ok"
    assert (out.parent / "container.log").read_text().startswith("agent start mode=echo")
    assert out.stat().st_uid == __import__("os").getuid()          # owned by the WSL user, not root
    assert containers_for(client, att.attempt_id) == []

    summary = GS.grade_pending(led, StubGrader())
    assert summary["scored"] == 1
    assert count(led, "scores") == 1
    (o,) = led.episode_outcomes("stub-1")
    assert o["outcome"] == "pass" and o["score"] == 1.0
    sc = led.conn.execute("SELECT * FROM scores").fetchone()
    assert (sc["model_id"], sc["image_digest"], sc["seed"]) == ("test-model", image_id, 1234)  # provenance


def test_timeout_kills_container_and_records_cause(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "sleep", "seconds": 60}, budget=2)
    t0 = time.monotonic()
    h, att, row = run_one(led, client, roots, spec)
    assert time.monotonic() - t0 < 15
    assert row["state"] == "timeout" and "time_budget_s=2" in row["cause"]
    assert row["output_path"] is None
    assert containers_for(client, att.attempt_id) == []
    assert led.episode_outcomes("stub-1")[0]["outcome"] == "retry_pending"


def test_agent_exit_nonzero_is_agent_error_with_placeholder_that_grades_as_fail(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "exit", "code": 3})
    h, att, row = run_one(led, client, roots, spec)
    assert row["state"] == "agent_error" and row["exit_code"] == 3
    out = json.loads(Path(row["output_path"]).read_text())
    assert out["completion"] == "" and out["worker_note"] == "no output written by agent"
    assert row["output_sha256"] == hashlib.sha256(Path(row["output_path"]).read_bytes()).hexdigest()
    GS.grade_pending(led, StubGrader())
    assert led.episode_outcomes("stub-1")[0]["outcome"] == "agent_failure"


def test_exit_zero_without_output_is_agent_error_not_completed(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "crash_no_output"})
    h, att, row = run_one(led, client, roots, spec)
    assert row["state"] == "agent_error" and row["exit_code"] == 0
    assert "no output written by agent" in row["cause"]
    assert json.loads(Path(row["output_path"]).read_text())["worker_note"] == "no output written by agent"


def test_oom_is_detected(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "oom"})
    h, att, row = run_one(led, client, roots, spec, mem_limit="64m")
    assert row["state"] == "oom" and "64m" in row["cause"] and row["output_path"] is None
    assert containers_for(client, att.attempt_id) == []


def test_missing_image_is_crash_not_pull(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "echo"})
    spec["image_digest"] = "sha256:" + "0" * 64
    h, att, row = run_one(led, client, roots, spec)
    assert row["state"] == "crash" and row["cause"]


def test_model_endpoint_unreachable_is_crash_not_agent_error(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "chat", "temperature": 0.0, "max_tokens": 8})
    h, att, row = run_one(led, client, roots, spec, model_url="http://127.0.0.1:9", network_mode="none")
    assert row["state"] == "crash" and row["exit_code"] == 75 and "model endpoint" in row["cause"]


def test_container_killed_from_outside_is_crash(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "sleep", "seconds": 60}, budget=60)
    h = led.register_episode(spec)
    att = led.claim_attempt(h, "w")
    res = {}
    t = threading.Thread(target=lambda: res.update(row=W.run_attempt(
        led, att, bundle_path=W.bundle_path_for(roots["bundles"], spec), outputs_root=roots["outputs"],
        docker_client=client, model_url="", mem_limit=MEM)))
    t.start()
    for _ in range(100):
        cs = containers_for(client, att.attempt_id)
        if cs and cs[0].status == "running":
            break
        time.sleep(0.1)
    time.sleep(0.5)
    cs[0].kill()
    t.join(20)
    assert res["row"]["state"] == "crash" and "killed from outside" in res["row"]["cause"]


def test_output_dir_is_write_once(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "echo", "completion": "ok"})
    h = led.register_episode(spec)
    att = led.claim_attempt(h, "w")
    pre = roots["outputs"] / att.attempt_id
    pre.mkdir(parents=True)
    (pre / "keep.txt").write_text("precious")
    row = W.run_attempt(led, att, bundle_path=W.bundle_path_for(roots["bundles"], spec),
                        outputs_root=roots["outputs"], docker_client=client, model_url="", mem_limit=MEM)
    assert row["state"] == "crash" and "write-once" in row["cause"]
    assert [p.name for p in pre.iterdir()] == ["keep.txt"]


def test_bundle_hash_mismatch_is_crash(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "echo"})
    W.bundle_path_for(roots["bundles"], spec).write_text('{"tampered": true}')
    h, att, row = run_one(led, client, roots, spec)
    assert row["state"] == "crash" and "bundle hash mismatch" in row["cause"]
    assert containers_for(client, att.attempt_id) == []


# ------------------------------------------------------------------ truth isolation (P1 episodes)

SYNTH_TRUTH = {"governing_revision": "Rev 07", "clause": "6.3", "violations": ["Viability"],
               "record_parameters": ["Viability", "Fill volume", "Ambient humidity"],
               "disagreement_parameters": []}


def synth_item(i=0):
    return {"id": f"p1-dev-synth-{i}", "split": "dev",
            "prompt": [{"role": "system", "content": "sys"}, {"role": "user", "content": f"user {i}"}],
            "truth": SYNTH_TRUTH}


def test_container_sees_only_bundle_json_and_bundle_has_no_truth(led, client, image_id, roots):
    spec = P1E.build_episode(synth_item(), bundles_root=roots["bundles"], image_digest=image_id,
                             model_id="m", model_revision="r", params={"mode": "fs_probe"})
    bundle_bytes = W.bundle_path_for(roots["bundles"], spec).read_bytes()
    assert b"Viability" not in bundle_bytes and b"violations" not in bundle_bytes
    assert spec["input_bundle_hash"] == "sha256:" + hashlib.sha256(bundle_bytes).hexdigest()
    assert (W.bundle_dir(roots["bundles"], spec["input_bundle_hash"]) / "truth.json").exists()
    h, att, row = run_one(led, client, roots, spec)
    assert row["state"] == "completed"
    assert json.loads(json.loads(Path(row["output_path"]).read_text())["completion"]) == ["bundle.json"]


def test_p1_loader_refuses_heldout():
    with pytest.raises(ValueError, match="frozen evaluation harness"):
        P1E.load_items("heldout")


def test_p1_grader_scores_through_service_and_versions_itself(led, roots):
    item = synth_item()
    spec = P1E.build_episode(item, bundles_root=roots["bundles"], image_digest="sha256:" + "a" * 64,
                             model_id="m", model_revision="r")
    h = led.register_episode(spec)
    att = led.claim_attempt(h, "w")
    out = roots["outputs"] / att.attempt_id / "completion.json"
    out.parent.mkdir(parents=True)
    good = '<answer>{"governing_revision": "Rev 07", "clause": "6.3", "flags": ["Viability"]}</answer>'
    out.write_text(json.dumps({"completion": good}))
    led.record_result(att.attempt_id, "completed", exit_code=0, output_path=str(out),
                      output_sha256=W.sha256_file(out))
    g = GS.P1Grader(roots["bundles"])
    assert g.version.startswith("1.0.0+reward-v") and len(g.hash) == 64
    GS.grade_pending(led, g)
    (o,) = led.episode_outcomes(g.version)
    assert o["outcome"] == "pass" and o["score"] == 2.0   # reward v1: +1 revision, +1 per true flag
    assert led.conn.execute("SELECT grader_hash FROM scores").fetchone()[0] == g.hash


# ------------------------------------------------------------------ grader service (no Docker)

def manual_completed_attempt(led, roots, task, completion="ok", image="sha256:" + "a" * 64):
    spec = {"task_id": task, "input_bundle_hash": "sha256:" + "b" * 64, "image_digest": image,
            "model_id": "m", "model_revision": "r", "adapter_sha256": None, "scaffold_version": "s",
            "seed": 1, "params": {}, "time_budget_s": 30,
            "attempt_policy": {"max_attempts": 1, "retry_on": []}}
    h = led.register_episode(spec)
    att = led.claim_attempt(h, "w")
    out = roots["outputs"] / att.attempt_id / "completion.json"
    out.parent.mkdir(parents=True)
    out.write_text(json.dumps({"completion": completion}))
    led.record_result(att.attempt_id, "completed", exit_code=0, output_path=str(out), output_sha256=W.sha256_file(out))
    return att, out


def test_grader_service_sha_mismatch_grader_exception_and_idempotence(led, roots):
    a_ok, _ = manual_completed_attempt(led, roots, "ok", "ok")
    a_tamper, out_t = manual_completed_attempt(led, roots, "tamper", "ok")
    out_t.write_text(json.dumps({"completion": "changed after the result was recorded"}))
    a_gone, out_g = manual_completed_attempt(led, roots, "gone", "ok")
    out_g.unlink()

    class Boom(StubGrader):
        def grade(self, output_path, spec):
            if spec["task_id"] == "ok":
                return super().grade(output_path, spec)
            raise RuntimeError("grader blew up")

    # sha mismatch and missing file never reach the grader
    s = GS.grade_pending(led, Boom())
    assert s["scored"] == 1 and s["grader_errors"] == 2
    rows = {r["attempt_id"]: r for r in led.conn.execute("SELECT * FROM scores")}
    assert rows[a_ok.attempt_id]["status"] == "scored"
    for a in (a_tamper, a_gone):
        assert rows[a.attempt_id]["status"] == "grader_error"
        assert rows[a.attempt_id]["score"] is None and rows[a.attempt_id]["passed"] is None
    assert "sha256 mismatch" in json.loads(rows[a_tamper.attempt_id]["details_json"])["error"]
    assert "unreadable" in json.loads(rows[a_gone.attempt_id]["details_json"])["error"]
    assert {o["outcome"] for o in led.episode_outcomes("stub-1")} == {"pass", "unscored"}

    # a grader that raises on an intact output -> grader_error with repr(e) (new version, same attempts)
    class AlwaysBoom(StubGrader):
        version = "stub-2"
        hash = "t" * 64

        def grade(self, output_path, spec):
            raise RuntimeError("grader blew up")
    s2 = GS.grade_pending(led, AlwaysBoom())
    assert s2["grader_errors"] == 3
    err = led.conn.execute("SELECT details_json FROM scores WHERE grader_version='stub-2' AND attempt_id=?",
                           (a_ok.attempt_id,)).fetchone()[0]
    assert json.loads(err)["error"] == "RuntimeError('grader blew up')"

    # re-running writes nothing new
    before = count(led, "scores")
    assert GS.grade_pending(led, Boom())["scored"] == 0 and GS.grade_pending(led, AlwaysBoom())["grader_errors"] == 0
    assert count(led, "scores") == before == 6


# ------------------------------------------------------------------ retry through the pool

def test_retry_after_timeout_gives_two_attempts_one_outcome(led, client, image_id, roots):
    # 'flaky' hangs while ATTEMPT_NUMBER <= fail_first (the worker passes ATTEMPT_NUMBER in the container env),
    # so attempt 1 hangs past its 2 s budget and attempt 2 completes. The spec stays fixed; nothing on the
    # host is mutated between attempts.
    spec = make_spec(roots, image_id, {"mode": "flaky", "fail_first": 1, "seconds": 60, "completion": "ok"},
                     budget=2)
    h = led.register_episode(spec)
    batch = led.create_batch("retry", [h])
    rep = POOL.run_batch(led, batch, outputs_root=roots["outputs"], bundles_root=roots["bundles"],
                         docker_client=client, concurrency=2, mem_limit=MEM, report_grader_version="stub-1")
    assert count(led, "attempts", "spec_hash=?", (h,)) == 2 and count(led, "results") == 2
    states = [r[0] for r in led.conn.execute(
        "SELECT r.state FROM attempts a JOIN results r USING (attempt_id) ORDER BY a.attempt_number")]
    assert states == ["timeout", "completed"]
    assert rep["episodes"]["denominator"] == 1 and rep["episodes"]["by_outcome"]["ungraded"] == 1
    assert rep["attempts"]["by_state"]["timeout"] == 1 and rep["attempts"]["infra_failure_rate"] == 0.5
    GS.grade_pending(led, StubGrader(), batch)
    assert led.report("stub-1", batch)["episodes"]["by_outcome"]["pass"] == 1
    assert rep["lost_attempts"] == []


def test_retries_stop_at_max_attempts(led, client, image_id, roots):
    spec = make_spec(roots, image_id, {"mode": "sleep", "seconds": 60}, budget=1,
                     policy={"max_attempts": 2, "retry_on": ["timeout"]})
    h = led.register_episode(spec)
    batch = led.create_batch("exhaust", [h])
    rep = POOL.run_batch(led, batch, outputs_root=roots["outputs"], bundles_root=roots["bundles"],
                         docker_client=client, mem_limit=MEM)
    assert rep["episodes"]["by_outcome"]["infra_failure"] == 1
    assert rep["attempts"]["by_state"]["timeout"] == 2 and rep["attempts"]["claimed"] == 2


# ------------------------------------------------------------------ Stage 3 acceptance

def test_stage3_20_episodes_concurrency_4(led, client, image_id, roots):
    specs = []
    for i in range(20):
        if i % 2 == 0:
            p = {"mode": "echo", "completion": "ok"}
        else:
            p = {"mode": "sleep", "seconds": 1, "completion": "ok"}
        specs.append(make_spec(roots, image_id, p, task=f"acc-{i:02d}"))
    hashes = [led.register_episode(s) for s in specs]
    batch = led.create_batch("stage3", hashes)
    pid = "pool-acceptance"

    seen = {"max": 0, "stop": False}

    def sampler():
        while not seen["stop"]:
            n = len(client.containers.list(filters={"label": f"{W.LABEL_POOL}={pid}"}))
            seen["max"] = max(seen["max"], n)
            time.sleep(0.05)
    th = threading.Thread(target=sampler)
    th.start()
    try:
        rep = POOL.run_batch(led, batch, outputs_root=roots["outputs"], bundles_root=roots["bundles"],
                             docker_client=client, concurrency=4, mem_limit=MEM, pool_id=pid,
                             report_grader_version="stub-1")
    finally:
        seen["stop"] = True
        th.join()
    GS.grade_pending(led, StubGrader(), batch)
    rep = led.report("stub-1", batch) | {"pool": rep["pool"]}

    n_attempts, n_results = count(led, "attempts"), count(led, "results")
    print(f"\nstage3: wall={rep['pool']['wall_s']}s max_in_flight(pool counter)={rep['pool']['max_in_flight']} "
          f"max_containers(docker ps sampler)={seen['max']} attempts={n_attempts} results={n_results} "
          f"outcomes={ {k: v for k, v in rep['episodes']['by_outcome'].items() if v} }")
    assert rep["episodes"]["denominator"] == 20
    assert rep["episodes"]["by_outcome"]["pass"] == 20
    assert rep["lost_attempts"] == []
    assert n_attempts == n_results == 20
    assert rep["pool"]["max_in_flight"] <= 4 and 1 <= seen["max"] <= 4
    assert client.containers.list(all=True, filters={"label": W.LABEL_POOL}) == []
    assert len({o["final_attempt_id"] for o in led.episode_outcomes("stub-1", batch)}) == 20


def test_pool_ctrl_c_kills_containers_and_records_crash(led, client, image_id, roots, tmp_path):
    specs = [make_spec(roots, image_id, {"mode": "sleep", "seconds": 120}, task=f"int-{i}", budget=300)
             for i in range(4)]
    hashes = [led.register_episode(s) for s in specs]
    batch = led.create_batch("interrupt", hashes)
    proc = subprocess.Popen(
        [sys.executable, str(P2 / "pool.py"), "--ledger", str(led.path), "--batch-id", batch,
         "--bundles-root", str(roots["bundles"]), "--outputs-root", str(roots["outputs"]),
         "--concurrency", "2", "--network-mode", "none", "--mem-limit", MEM],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        for _ in range(150):
            if len(client.containers.list(filters={"label": W.LABEL_POOL})) == 2:
                break
            time.sleep(0.2)
        else:
            pytest.fail("pool never reached 2 running containers")
        time.sleep(0.5)
        proc.send_signal(signal.SIGINT)
        out, err = proc.communicate(timeout=30)
    finally:
        if proc.poll() is None:
            proc.kill()
    assert proc.returncode == 130, err[-2000:]
    rows = led.conn.execute("SELECT r.state, r.cause FROM attempts a JOIN results r USING (attempt_id)").fetchall()
    assert len(rows) == 2 and all(r["state"] == "crash" and r["cause"] == "pool interrupted" for r in rows)
    assert count(led, "attempts") == 2
    assert client.containers.list(all=True, filters={"label": W.LABEL_POOL}) == []
    rep = led.report("x", batch)
    assert rep["lost_attempts"] == [] and rep["episodes"]["denominator"] == 4
    assert rep["episodes"]["by_outcome"]["retry_pending"] == 2 and rep["episodes"]["by_outcome"]["not_started"] == 2
