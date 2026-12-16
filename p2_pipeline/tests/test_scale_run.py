"""scale_run (Stage 6 scripts) with fakes: no Docker, no server, no model, no GPU.

Covers resumability, the server-name check, engine detection, the harness-agreement comparison, the
repriced second grader, the dry run, and the bench and scale flows end to end against a fake pool.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
P2 = HERE.parent
sys.path.insert(0, str(P2))
sys.path.insert(0, str(HERE))
import grader_service as GS  # noqa: E402
import ledger as L  # noqa: E402
import p1_episodes as P1E  # noqa: E402
import p1_repriced as RP  # noqa: E402
import scale_run as S  # noqa: E402
import worker as W  # noqa: E402
from test_export import TRUTH, Clock, Rig  # noqa: E402,F401

GOOD = '<answer>{"governing_revision": "Rev 07", "clause": "6.3", "flags": ["Viability"]}</answer>'
BAD = '<answer>{"governing_revision": "Rev 07", "clause": "6.3", "flags": ["Viability", "Fill volume"]}</answer>'
DIGEST = "sha256:" + "d" * 64
ADAPTER_SHA = "5" * 64
BASE = "Qwen/Qwen2.5-3B-Instruct"


# ------------------------------------------------------------------ engine detection

def test_docker_desktop_uses_bridge_and_host_docker_internal():
    e = S.detect_engine({"OperatingSystem": "Docker Desktop", "Name": "docker-desktop"}, port=8000)
    assert e["engine"] == "docker-desktop" and e["network_mode"] == "bridge"
    assert e["container_model_url"] == "http://host.docker.internal:8000"


def test_native_engine_uses_host_networking_and_loopback():
    e = S.detect_engine({"OperatingSystem": "Ubuntu 24.04.1 LTS", "Name": "box"}, port=8123)
    assert e["engine"] == "native" and e["network_mode"] == "host"
    assert e["container_model_url"] == "http://127.0.0.1:8123"


def test_engine_detection_also_recognises_the_desktop_name_alone():
    assert S.detect_engine({"OperatingSystem": "", "Name": "docker-desktop"})["engine"] == "docker-desktop"
    assert S.detect_engine({})["engine"] == "native"


# ------------------------------------------------------------------ server-name check

def models(*entries):
    return {"object": "list", "data": [dict({"id": i, "object": "model"}, **extra) for i, extra in entries]}


GOOD_PAYLOAD = models((BASE, {"parent": None, "root": BASE}), ("sft", {"parent": BASE, "root": "/ad/sft_3b"}))


def test_server_check_accepts_the_expected_names():
    got = S.check_server(GOOD_PAYLOAD, base_name=BASE, sft_name="sft", adapter_dir="/ad/sft_3b", need_base=True,
                         need_sft=True)
    assert got == [BASE, "sft"]


def test_server_check_names_what_is_missing_and_what_is_served():
    with pytest.raises(S.ServerCheckError, match="sft") as e:
        S.check_server(models((BASE, {})), base_name=BASE, sft_name="sft", adapter_dir=None, need_base=True,
                       need_sft=True)
    assert BASE in str(e.value)
    with pytest.raises(S.ServerCheckError, match="Qwen"):
        S.check_server(models(("sft", {})), base_name=BASE, sft_name="sft", adapter_dir=None, need_base=True,
                       need_sft=True)


def test_server_check_bench_needs_only_the_sft_name():
    S.check_server(models(("sft", {"parent": BASE})), base_name=BASE, sft_name="sft", adapter_dir=None,
                   need_base=False, need_sft=True)


def test_server_check_refuses_an_adapter_on_the_wrong_base_or_from_another_path():
    with pytest.raises(S.ServerCheckError, match="parent"):
        S.check_server(models((BASE, {}), ("sft", {"parent": "Qwen/Other-7B"})), base_name=BASE, sft_name="sft",
                       adapter_dir=None, need_base=True, need_sft=True)
    with pytest.raises(S.ServerCheckError, match="adapter"):
        S.check_server(GOOD_PAYLOAD, base_name=BASE, sft_name="sft", adapter_dir="/other/place", need_base=True,
                       need_sft=True)
    S.check_server(GOOD_PAYLOAD, base_name=BASE, sft_name="sft", adapter_dir="/other/place", need_base=True,
                   need_sft=True, check_adapter_path=False)


def test_server_check_refuses_a_malformed_payload():
    with pytest.raises(S.ServerCheckError, match="malformed"):
        S.check_server({"nothing": 1}, base_name=BASE, sft_name="sft", adapter_dir=None, need_base=True, need_sft=True)


def test_fetch_models_turns_connection_errors_into_server_check_errors():
    with pytest.raises(S.ServerCheckError, match="did not answer"):
        S.fetch_models("http://127.0.0.1:9", timeout=1)


# ------------------------------------------------------------------ peak sampler and server process helpers

def test_peak_sampler_keeps_the_maximum_of_every_key_and_survives_a_failing_probe():
    seq = iter([{"a": 1, "b": 5}, {"a": 7, "b": None}, {"a": 3, "b": 9}])

    def probe():
        v = next(seq, None)
        if v is None:
            raise RuntimeError("probe failed")
        return v
    s = S.PeakSampler(probe, interval_s=60)
    for _ in range(4):
        s.sample_once()
    assert s.peaks() == {"a": 7, "b": 9, "_samples": 3, "_probe_errors": 1}


def test_peak_sampler_thread_starts_and_stops():
    n = {"c": 0}

    def probe():
        n["c"] += 1
        return {"x": n["c"]}
    s = S.PeakSampler(probe, interval_s=0.01)
    s.start()
    import time
    time.sleep(0.1)
    out = s.stop()
    assert out["x"] >= 2 and out["_samples"] >= 2


def test_listener_pid_parsing_and_descendant_walk():
    text = ('LISTEN 0 2048 127.0.0.1:8000 0.0.0.0:* users:(("vllm",pid=4242,fd=7))\n'
            'LISTEN 0 5 0.0.0.0:9000 0.0.0.0:* users:(("other",pid=11,fd=3))\n')
    assert S.parse_ss_pids(text, 8000) == [4242]
    assert S.parse_ss_pids(text, 1234) == []
    ppid = {4242: 1, 4300: 4242, 4301: 4300, 99: 1}
    assert S.descendants([4242], ppid) == {4242, 4300, 4301}


# ------------------------------------------------------------------ repriced grader

def p1_item(i, split="dev"):
    return {"id": f"p1-{split}-{i:06d}", "split": split, "family_id": f"F{i % 3:03d}", "case_type": "normal_new",
            "prompt": [{"role": "system", "content": "sys"}, {"role": "user", "content": f"question {i}"}],
            "truth": TRUTH}


def test_second_p1_grader_has_its_own_version_and_hash_and_the_first_is_unchanged(tmp_path):
    g2, r = GS._load_p1()
    g1 = GS.P1Grader(tmp_path)
    assert g1.version == f"{g2.GRADER_VERSION}+reward-{r.REWARD_VERSION}"
    assert g1.hash == hashlib.sha256((g2.GRADER_HASH + r.REWARD_HASH).encode()).hexdigest()
    rp = RP.P1PricedGrader(tmp_path, "v1")
    assert rp.version == f"{g2.GRADER_VERSION}+reward-v1+repriced" and rp.version != g1.version
    assert rp.hash != g1.hash and len(rp.hash) == 64
    assert rp.hash == RP.P1PricedGrader(tmp_path, "v1").hash          # stable
    assert g1.version == f"{g2.GRADER_VERSION}+reward-{r.REWARD_VERSION}"     # constructing rp changed nothing
    with pytest.raises(ValueError, match="already"):
        RP.P1PricedGrader(tmp_path, r.REWARD_VERSION)               # the current version is P1Grader's job
    with pytest.raises(ValueError):
        RP.P1PricedGrader(tmp_path, "v99")


def test_repricing_changes_the_price_and_never_pass_or_fail(tmp_path):
    rig = Rig(tmp_path)
    for i, ans in enumerate([GOOD, BAD, "no answer tag at all"]):
        h = rig.episode(f"t{i}", split="dev")
        att = rig.attempt(h, completion=ans)
        assert att
    b = rig.batch()
    g1, g2 = GS.P1Grader(rig.bundles), RP.P1PricedGrader(rig.bundles, "v1")
    assert GS.grade_pending(rig.led, g1, b)["scored"] == 3
    assert GS.grade_pending(rig.led, g2, b)["scored"] == 3
    cmp = rig.led.compare_graders(g1.version, g2.version, b)
    assert cmp["n_paired"] == 3 and cmp["flips"]["to_pass"] == cmp["flips"]["to_fail"] == 0
    by = {r["attempt_id"][-2:]: r for r in cmp["rows"]}
    rows = {o["task_id"]: o for o in rig.led.episode_outcomes(g1.version, b)}
    rows2 = {o["task_id"]: o for o in rig.led.episode_outcomes(g2.version, b)}
    assert (rows["t0"]["passed"], rows["t1"]["passed"], rows["t2"]["passed"]) == (True, False, False)
    assert [rows2[t]["passed"] for t in ("t0", "t1", "t2")] == [True, False, False]
    assert rows["t1"]["score"] == 1.0 and rows2["t1"]["score"] == 2.0     # v2 charges the false flag, v1 does not
    assert rows["t2"]["score"] == -7.0 and rows2["t2"]["score"] == 0.0    # parse failure price differs too
    stored = {r[0]: r[1] for r in rig.led.conn.execute("SELECT grader_version, grader_hash FROM graders")}
    assert stored == {g1.version: g1.hash, g2.version: g2.hash}


# ------------------------------------------------------------------ harness agreement

def harness_row(item, passed, completion="c", decode="greedy", pred=(3, "5.3", ["a"])):
    return {"item_id": item, "decode": decode, "passed": passed, "completion": completion,
            "pred_revision": pred[0], "pred_clause": pred[1], "pred_flags": pred[2]}


def pipe(task, outcome, passed, completion="c", pred=(3, "5.3", ["a"])):
    return {"task_id": task, "outcome": outcome, "passed": passed, "completion": completion,
            "details": {"pred_revision": pred[0], "pred_clause": pred[1], "pred_flags": pred[2]}}


def test_harness_comparison_lists_every_disagreement_and_the_flips_both_ways():
    harness = {r["item_id"]: r for r in [
        harness_row("a", True), harness_row("b", True), harness_row("c", False), harness_row("d", False),
        harness_row("e", True)]}
    eps = [pipe("a", "pass", True), pipe("b", "agent_failure", False, completion="other", pred=(2, "5.3", [])),
           pipe("c", "pass", True, completion="other"), pipe("d", "agent_failure", False),
           pipe("e", "infra_failure", None), pipe("zz", "pass", True)]
    r = S.compare_with_harness(eps, harness)
    assert r["n_episodes"] == 6 and r["n_compared"] == 4 and r["n_agree"] == 2
    assert r["flips"] == {"harness_pass_pipeline_fail": 1, "harness_fail_pipeline_pass": 1,
                          "both_pass": 1, "both_fail": 1}
    assert [d["task_id"] for d in r["disagreements"]] == ["b", "c"]
    assert r["disagreements"][0]["pipeline_passed"] is False and r["disagreements"][0]["harness_passed"] is True
    assert r["disagreements"][0]["pipeline_pred"] == [2, "5.3", []] and r["disagreements"][0]["harness_pred"] == [3, "5.3", ["a"]]
    assert r["not_compared"] == {"not_graded_pass_or_fail": 1, "not_in_harness_run": 1}
    assert r["identical_text"] == {"n": 2, "of": 4}       # a and d identical, b and c differ


def test_harness_loader_keeps_only_greedy_rows(tmp_path):
    p = tmp_path / "scored.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in [harness_row("a", True), harness_row("a", False, decode="sampled")]))
    assert S.load_harness_greedy(p) == {"a": harness_row("a", True)}
    p.write_text("".join(json.dumps(r) + "\n" for r in [harness_row("a", True), harness_row("a", False)]))
    with pytest.raises(S.ScaleRunError, match="duplicate"):
        S.load_harness_greedy(p)


# ------------------------------------------------------------------ the flows, with a fake pool

class FakeRunner:
    """Stands in for pool.run_batch: claims claimable episodes, writes a completion, records the result."""

    def __init__(self, answer_for=None, limit=None):
        self.calls, self.limit = [], limit
        self.answer_for = answer_for or (lambda spec: GOOD)

    def __call__(self, ledger, batch_id, *, outputs_root, bundles_root, concurrency, model_url, network_mode,
                 pool_id, report_grader_version, **kw):
        todo = [o for o in ledger.episode_outcomes(report_grader_version, batch_id)
                if o["outcome"] in ("not_started", "retry_pending")]
        if self.limit is not None:
            todo = todo[: max(0, self.limit - sum(c["ran"] for c in self.calls))]
        ran = 0
        for o in todo:
            att = ledger.claim_attempt(o["spec_hash"], pool_id)
            out = Path(outputs_root) / att.attempt_id / "completion.json"
            out.parent.mkdir(parents=True)
            out.write_text(json.dumps({"completion": self.answer_for(att.spec)}))
            ledger.clock.advance(1.0) if hasattr(ledger.clock, "advance") else None
            ledger.record_result(att.attempt_id, "completed", exit_code=0, output_path=str(out),
                                 output_sha256=W.sha256_file(out))
            ran += 1
        self.calls.append({"concurrency": concurrency, "batch": batch_id, "model_url": model_url,
                           "network_mode": network_mode, "pool_id": pool_id, "ran": ran, "bundles_root": str(bundles_root)})
        rep = ledger.report(report_grader_version, batch_id)
        rep["pool"] = {"pool_id": pool_id, "concurrency": concurrency, "wall_s": 1.5 * max(ran, 1),
                       "attempts_run": ran, "max_in_flight": min(concurrency, ran), "interrupted": False}
        return rep


class Probe:
    def __init__(self):
        self.started = 0

    def make(self, client, pool_id, port):
        probe = self

        class P(S.PeakSampler):
            def start(self_):
                probe.started += 1
                self_.sample_once()
        return P(lambda: {"containers_total_bytes": 300, "container_max_bytes": 120, "server_rss_bytes": 9000}, 60)


def make_deps(tmp_path, *, runner=None, items=None, fetch=None, info=None, image=DIGEST):
    n_calls = {"fetch": 0}
    probe = Probe()
    items = items if items is not None else {s: [p1_item(i, s) for i in range(6)] for s in ("train", "dev")}

    def fetch_models(url, timeout=10):
        n_calls["fetch"] += 1
        if fetch is not None:
            return fetch(url)
        return {"data": [{"id": BASE, "parent": None}, {"id": "sft", "parent": BASE, "root": str(S.DEFAULT_ADAPTER_DIR)}]}
    deps = S.Deps(load_items=lambda split, n: items[split][:n], docker_client=lambda: None,
                  docker_info=lambda: info or {"OperatingSystem": "Docker Desktop", "Name": "docker-desktop"},
                  image_id=lambda tag: image, model_revision=lambda m: "rev-base", adapter_sha=lambda d: ADAPTER_SHA,
                  fetch_models=fetch_models, run_batch=runner or FakeRunner(), make_sampler=probe.make,
                  now_utc=lambda: "2026-12-16T00:00:00Z", clock=time.time)
    deps.clock = Clock()
    deps.n_calls, deps.probe = n_calls, probe
    return deps


def write_harness(runs_dir, tasks_passed: dict, model="base"):
    d = Path(runs_dir) / ("dev_3b_base" if model == "base" else "dev_3b_sft")
    d.mkdir(parents=True)
    rows = [harness_row(t, p, completion=GOOD if p else BAD) for t, p in tasks_passed.items()]
    rows.append(harness_row(next(iter(tasks_passed)), True, decode="sampled"))
    (d / "scored.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    prov = {"model_revision": {"revision": "rev-base"},
            "adapter": None if model == "base" else {"weights_sha256": ADAPTER_SHA}}
    (d / "provenance.json").write_text(json.dumps(prov))


def harness_ok(tmp_path):
    for m in ("base", "sft"):
        write_harness(tmp_path / "hruns", {f"p1-dev-00000{i}": True for i in range(3)}, m)


def argv(cmd, tmp_path, *extra):
    return [cmd, "--workdir", str(tmp_path / "work"), "--harness-runs", str(tmp_path / "hruns"),
            "--bench-n", "4", "--scale-n", "3", *extra]


def led_of(tmp_path, *parts):
    return L.Ledger(tmp_path / "work" / Path(*parts))


def n_rows(led, table):
    return led.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_spec_constants_match_the_spec():
    assert S.BENCH_N == 40 and S.SCALE_N == 100 and S.BENCH_CONCURRENCIES == (1, 4)
    assert S.BASE_MODEL == BASE and S.DEFAULT_PARAMS == P1E.DEFAULT_PARAMS and S.DEFAULT_PARAMS["temperature"] == 0.0


# -- dry run

@pytest.mark.parametrize("cmd,episodes", [("bench", 4 * 2), ("scale", 3 * 2)])
def test_dry_run_builds_specs_and_prints_counts_without_claiming(tmp_path, capsys, cmd, episodes):
    deps = make_deps(tmp_path)
    rc = S.main(argv(cmd, tmp_path, "--dry-run"), deps)
    out = capsys.readouterr().out
    assert rc == 0 and "DRY RUN" in out
    plan = json.loads(out[out.index("{"):])
    assert plan["claims"] == 0 and plan["ledger_written"] is False
    assert not (tmp_path / "work").exists() or not list((tmp_path / "work").rglob("ledger.db"))
    assert deps.run_batch.calls == [] and deps.n_calls["fetch"] == 0
    if cmd == "bench":
        assert plan["items"] == 4 and plan["phases"][0]["episodes"] == 4 and plan["concurrencies"] == [1, 4]
        assert plan["variants"] == ["sft"]
    else:
        assert plan["items"] == 3 and plan["phases"][0]["episodes"] == 6 and plan["variants"] == ["base", "sft"]
        assert plan["phases"][0]["distinct_spec_hashes"] == 6 and plan["concurrencies"] == [4]
    assert plan["image_digest_is_placeholder"] is False


def test_dry_run_survives_missing_docker_and_says_which_values_are_placeholders(tmp_path, capsys):
    deps = make_deps(tmp_path)
    deps.image_id = lambda tag: (_ for _ in ()).throw(RuntimeError("no docker"))
    deps.model_revision = lambda m: (_ for _ in ()).throw(FileNotFoundError("no cache"))
    assert S.main(argv("scale", tmp_path, "--dry-run"), deps) == 0
    out = capsys.readouterr().out
    plan = json.loads(out[out.index("{"):])
    assert plan["image_digest_is_placeholder"] is True and plan["model_revision_is_placeholder"] is True


def test_dry_run_reports_what_an_existing_ledger_already_holds_and_changes_nothing(tmp_path, capsys):
    deps = make_deps(tmp_path, runner=FakeRunner(limit=2))
    harness_ok(tmp_path)
    assert S.main(argv("scale", tmp_path), deps) == 3            # interrupted: 2 of 6 episodes ran
    led = led_of(tmp_path, "scale", "ledger.db")
    before = {t: n_rows(led, t) for t in L._TABLES}
    capsys.readouterr()
    assert S.main(argv("scale", tmp_path, "--dry-run"), deps) == 0
    plan = json.loads((o := capsys.readouterr().out)[o.index("{"):])
    r = plan["phases"][0]["existing_ledger"]
    assert r == {"registered": 6, "batch_found": True, "by_outcome": {"pass": 2, "not_started": 4},
                 "still_to_run": 4}
    assert {t: n_rows(led, t) for t in L._TABLES} == before


# -- server and engine gates

def test_a_server_that_does_not_serve_the_names_stops_everything_before_any_claim(tmp_path):
    deps = make_deps(tmp_path, fetch=lambda url: {"data": [{"id": BASE}]})
    assert S.main(argv("scale", tmp_path), deps) == 2
    assert deps.run_batch.calls == [] and not (tmp_path / "work").exists()


def test_an_unreachable_server_stops_everything_before_any_claim(tmp_path):
    def down(url):
        raise S.ServerCheckError("server at x did not answer")
    deps = make_deps(tmp_path, fetch=down)
    assert S.main(argv("bench", tmp_path), deps) == 2
    assert deps.run_batch.calls == [] and not (tmp_path / "work").exists()


def test_engine_decides_network_and_url_and_is_recorded(tmp_path):
    deps = make_deps(tmp_path)
    S.main(argv("bench", tmp_path), deps)
    for c in deps.run_batch.calls:
        assert c["network_mode"] == "bridge" and c["model_url"] == "http://host.docker.internal:8000"
    rep = json.loads((tmp_path / "work" / "bench" / "bench_report.json").read_text())
    assert rep["engine"]["engine"] == "docker-desktop" and rep["engine"]["network_mode"] == "bridge"
    deps2 = make_deps(tmp_path / "n", info={"OperatingSystem": "Ubuntu"})
    S.main(argv("bench", tmp_path / "n"), deps2)
    assert {c["network_mode"] for c in deps2.run_batch.calls} == {"host"}
    assert {c["model_url"] for c in deps2.run_batch.calls} == {"http://127.0.0.1:8000"}


# -- bench

def test_bench_runs_the_same_items_at_concurrency_1_then_4_in_two_ledgers_and_exports_c4(tmp_path):
    deps = make_deps(tmp_path)
    assert S.main(argv("bench", tmp_path), deps) == 0
    assert [c["concurrency"] for c in deps.run_batch.calls] == [1, 4]
    a, b = led_of(tmp_path, "bench", "c1", "ledger.db"), led_of(tmp_path, "bench", "c4", "ledger.db")
    ha = sorted(r[0] for r in a.conn.execute("SELECT spec_hash FROM episodes"))
    hb = sorted(r[0] for r in b.conn.execute("SELECT spec_hash FROM episodes"))
    assert len(ha) == 4 and ha == hb                                  # same items, same specs, two ledgers
    assert all(L.Ledger.episode_spec(a, h)["adapter_sha256"] == ADAPTER_SHA for h in ha)   # SFT only
    assert all(L.Ledger.episode_spec(a, h)["input_bundle_hash"] for h in ha)
    assert a.path != b.path
    rep = json.loads((tmp_path / "work" / "bench" / "bench_report.json").read_text())
    c1, c4 = rep["runs"]["1"], rep["runs"]["4"]
    for r in (c1, c4):
        assert r["episodes"] == 4 and r["outcomes"]["pass"] == 4
        assert r["attempt_duration_s"]["median"] == 1.0 and r["attempt_duration_s"]["p95"] == 1.0
        assert r["wall_s"] == pytest.approx(4.0) and r["throughput_episodes_per_min"] == pytest.approx(60.0)
        assert r["peak_memory"]["containers_total_bytes"] == 300 and r["peak_memory"]["server_rss_bytes"] == 9000
        assert r["invocations"] == 1 and r["timing_valid"] is True
    assert rep["same_items"] is True and rep["n_items"] == 4 and rep["split"] == "train"
    assert (tmp_path / "work" / "bench" / "bench_report.md").exists()
    ex = tmp_path / "work" / "bench" / "export_c4"
    m = json.loads((ex / "manifest.json").read_text())
    assert m["split"] == "train" and m["counts"]["exported"] == 4 and m["finished"] is True
    assert rep["export"]["dir"] == str(ex) and rep["export"]["episodes_sha256"] == m["files"]["episodes.jsonl"]


def test_bench_resumes_without_rerunning_anything_that_is_done(tmp_path):
    runner = FakeRunner(limit=1)
    deps = make_deps(tmp_path, runner=runner)
    assert S.main(argv("bench", tmp_path), deps) == 3                 # c1 interrupted after 1 of 4 episodes
    assert [c["concurrency"] for c in runner.calls] == [1]
    assert not (tmp_path / "work" / "bench" / "c4").exists()          # c4 must not start before c1 is done
    runner.limit = None
    assert S.main(argv("bench", tmp_path), deps) == 0
    assert sum(c["ran"] for c in runner.calls if c["concurrency"] == 1) == 4      # 1 + 3, never 4 + 4
    assert sum(c["ran"] for c in runner.calls if c["concurrency"] == 4) == 4
    a = led_of(tmp_path, "bench", "c1", "ledger.db")
    assert n_rows(a, "attempts") == 4 and n_rows(a, "results") == 4 and n_rows(a, "scores") == 4
    before = [dict(c) for c in runner.calls]
    rep1 = (tmp_path / "work" / "bench" / "bench_report.json").read_text()
    assert S.main(argv("bench", tmp_path), deps) == 0                  # nothing left: the pool is not called again
    assert runner.calls == before
    assert n_rows(a, "attempts") == 4 and n_rows(a, "scores") == 4
    rep2 = json.loads((tmp_path / "work" / "bench" / "bench_report.json").read_text())
    assert rep2["runs"]["1"]["invocations"] == 2 and rep2["runs"]["1"]["timing_valid"] is False
    assert rep2["runs"]["4"]["timing_valid"] is True
    assert rep2["same_items"] is True and json.loads(rep1)["runs"]["4"]["episodes"] == 4


def test_a_changed_plan_in_an_existing_workdir_is_refused_and_registers_nothing(tmp_path):
    deps = make_deps(tmp_path, runner=FakeRunner(limit=1))
    harness_ok(tmp_path)
    assert S.main(argv("scale", tmp_path), deps) == 3
    led = led_of(tmp_path, "scale", "ledger.db")
    n_eps = n_rows(led, "episodes")
    deps2 = make_deps(tmp_path, image="sha256:" + "e" * 64)          # image rebuilt between calls
    assert S.main(argv("scale", tmp_path), deps2) == 5
    assert n_rows(led, "episodes") == n_eps and deps2.run_batch.calls == []


# -- scale

def alternating(spec):
    """Base fails odd items, SFT passes all."""
    n = int(spec["task_id"].split("-")[-1])
    return GOOD if (spec["adapter_sha256"] or n % 2 == 0) else BAD


def test_scale_runs_both_models_in_one_ledger_and_batch_regrades_and_compares(tmp_path):
    runner = FakeRunner(answer_for=alternating)
    deps = make_deps(tmp_path, runner=runner)
    write_harness(tmp_path / "hruns", {"p1-dev-000000": True, "p1-dev-000001": True, "p1-dev-000002": True}, "base")
    write_harness(tmp_path / "hruns", {"p1-dev-000000": True, "p1-dev-000001": True, "p1-dev-000002": False}, "sft")
    assert S.main(argv("scale", tmp_path), deps) == 0
    assert [c["concurrency"] for c in runner.calls] == [4]
    led = led_of(tmp_path, "scale", "ledger.db")
    assert n_rows(led, "episodes") == 6 and n_rows(led, "batches") == 1 and n_rows(led, "attempts") == 6
    assert n_rows(led, "scores") == 12                                 # six attempts, two grader versions
    versions = {r[0] for r in led.conn.execute("SELECT grader_version FROM graders")}
    assert len(versions) == 2 and any(v.endswith("+repriced") for v in versions)
    rep = json.loads((tmp_path / "work" / "scale" / "scale_report.json").read_text())
    assert rep["n_items"] == 3 and rep["n_episodes"] == 6 and rep["split"] == "dev"
    assert rep["graders"]["primary"]["version"] != rep["graders"]["repriced"]["version"]
    cmp = rep["grader_comparison"]
    assert cmp["n_paired"] == 6 and cmp["flips"]["to_pass"] == 0 and cmp["flips"]["to_fail"] == 0
    assert cmp["agree_on_every_attempt"] is True
    t = {(r["model"], r["grader"]): r for r in rep["table"]}
    assert t[("base", "primary")]["n"] == 3 and t[("base", "primary")]["passed"] == 2
    assert t[("sft", "primary")]["passed"] == 3 and t[("sft", "repriced")]["passed"] == 3
    # base item 1 gives a false flag: v1 charges nothing for it, v2 charges one
    assert t[("base", "repriced")]["mean_reward"] > t[("base", "primary")]["mean_reward"]
    h = rep["harness_comparison"]
    assert h["base"]["n_compared"] == 3 and h["base"]["n_agree"] == 2
    assert [d["task_id"] for d in h["base"]["disagreements"]] == ["p1-dev-000001"]
    assert [d["task_id"] for d in h["sft"]["disagreements"]] == ["p1-dev-000002"]
    assert h["sft"]["flips"]["harness_fail_pipeline_pass"] == 1
    assert h["base"]["provenance"]["model_revision_matches"] is True
    assert h["sft"]["provenance"]["adapter_sha256_matches"] is True
    assert rep["engine"]["engine"] == "docker-desktop" and rep["denominator"]["episodes"] == 6
    ex = json.loads((tmp_path / "work" / "scale" / "export_dev" / "manifest.json").read_text())
    assert ex["split"] == "dev" and ex["counts"]["denominator"] == 6


def test_scale_resumes_and_a_finished_scale_run_does_nothing_more(tmp_path):
    runner = FakeRunner(answer_for=alternating, limit=4)
    deps = make_deps(tmp_path, runner=runner)
    write_harness(tmp_path / "hruns", {"p1-dev-000000": True, "p1-dev-000001": True, "p1-dev-000002": True}, "base")
    write_harness(tmp_path / "hruns", {"p1-dev-000000": True, "p1-dev-000001": True, "p1-dev-000002": True}, "sft")
    assert S.main(argv("scale", tmp_path), deps) == 3
    led = led_of(tmp_path, "scale", "ledger.db")
    assert n_rows(led, "attempts") == 4 and n_rows(led, "scores") == 4        # graded the 4 that finished; no rescore yet
    assert not (tmp_path / "work" / "scale" / "scale_report.json").exists()
    runner.limit = None
    assert S.main(argv("scale", tmp_path), deps) == 0
    assert [c["ran"] for c in runner.calls] == [4, 2]
    assert n_rows(led, "attempts") == 6 and n_rows(led, "scores") == 12
    scores_before = n_rows(led, "scores")
    assert S.main(argv("scale", tmp_path), deps) == 0
    assert len(runner.calls) == 2 and n_rows(led, "scores") == scores_before and n_rows(led, "attempts") == 6


def test_scale_picks_the_first_items_and_pairs_them_across_models(tmp_path):
    deps = make_deps(tmp_path)
    write_harness(tmp_path / "hruns", {"p1-dev-000000": True}, "base")
    write_harness(tmp_path / "hruns", {"p1-dev-000000": True}, "sft")
    S.main(argv("scale", tmp_path), deps)
    led = led_of(tmp_path, "scale", "ledger.db")
    specs = [json.loads(r[0]) for r in led.conn.execute("SELECT spec_json FROM episodes ORDER BY rowid")]
    assert [s["task_id"] for s in specs] == ["p1-dev-000000"] * 2 + ["p1-dev-000001"] * 2 + ["p1-dev-000002"] * 2
    assert [s["adapter_sha256"] is None for s in specs] == [True, False] * 3          # base then sft, item by item
    assert {s["params"]["temperature"] for s in specs} == {0.0}
    assert {json.loads(open(W.bundle_path_for(tmp_path / "work" / "scale" / "bundles", s)).read())["model"]
            for s in specs} == {BASE, "sft"}


def test_scale_exits_4_and_keeps_the_report_when_the_two_grader_versions_disagree(tmp_path, monkeypatch):
    class Flipping(RP.P1PricedGrader):
        def grade(self, output_path, spec):
            s, p, d = super().grade(output_path, spec)
            return s, (not p), d
    monkeypatch.setattr(S, "P1PricedGrader", Flipping)
    deps = make_deps(tmp_path)
    write_harness(tmp_path / "hruns", {"p1-dev-000000": True}, "base")
    write_harness(tmp_path / "hruns", {"p1-dev-000000": True}, "sft")
    assert S.main(argv("scale", tmp_path), deps) == 4
    rep = json.loads((tmp_path / "work" / "scale" / "scale_report.json").read_text())
    assert rep["grader_comparison"]["agree_on_every_attempt"] is False
    assert rep["grader_comparison"]["flips"]["to_fail"] == 6
