"""Stage 6 scale run: `bench` and `scale` (EXPORT_SPEC.md section 6). Both are resumable.

  python p2_pipeline/scale_run.py bench [--dry-run]
  python p2_pipeline/scale_run.py scale [--dry-run]

The caller starts the model server first (serve_model.sh, base model plus the 3B SFT adapter as LoRA
module `sft`):  serve_model.sh Qwen/Qwen2.5-3B-Instruct --lora sft=checkpoints/sft_3b
Before anything is registered or claimed these scripts check that the server answers on /v1/models and serves
the expected names (and that `sft` is the adapter at --adapter-dir, on the expected base), and detect the
Docker engine from `docker info` (native: host networking and 127.0.0.1; Docker Desktop: bridge networking and
host.docker.internal). The engine used is recorded in every report.

bench   40 `train` items, SFT 3B, greedy. Run twice in two separate ledgers, concurrency 1 then 4 (4 starts
        only when 1 is complete). Reports elapsed time, throughput, attempt duration median and 95th
        percentile, and the peak memory of the containers and of the server (sampled while the pool runs).
        The concurrency-4 ledger is exported (split train) for train_on_export.py.
scale   The first 100 `dev` items, each with the 3B base and with SFT 3B, greedy, concurrency 4, one ledger,
        one batch (200 episodes). Graded with P1Grader, then rescored with a second grader version (the same
        grader priced with reward v1, p1_repriced.P1PricedGrader). Pass or fail must agree on every attempt.
        Each episode's pass or fail is then compared with the frozen harness's greedy result on the same dev
        item (p1_rl/runs/dev_3b_base, dev_3b_sft) and every disagreement is listed. Byte-identical text is not
        expected. The batch is also exported (split dev) for the run report.

Resume: a second call registers nothing new (the plan must match the ledger's batch exactly or it stops),
claims only episodes that are not_started or retry_pending, grades only what is ungraded, and rewrites the
reports from the ledger. A phase that is already complete does not call the pool at all (the server and engine
checks still run first on every call).

Exit codes: 0 done; 2 server or engine check failed (nothing claimed); 3 unfinished, run again; 4 the two grader
versions disagree on pass or fail (report written); 5 plan, ledger or input problem.
`--dry-run` builds the specs in a temporary directory and prints counts. It claims nothing, creates no ledger
and starts no container.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import export as X  # noqa: E402
import grader_service as GS  # noqa: E402
import ledger as L  # noqa: E402
import p1_episodes as P1E  # noqa: E402
from p1_repriced import P1PricedGrader  # noqa: E402

log = logging.getLogger("episode_runner.scale_run")

REPO = _HERE.parent
BASE_MODEL = "Qwen/Qwen2.5-3B-Instruct"
SFT_NAME = "sft"
DEFAULT_ADAPTER_DIR = REPO / "checkpoints" / "sft_3b"
DEFAULT_WORKDIR = _HERE / "runs" / "stage6"
DEFAULT_HARNESS_RUNS = REPO / "p1_rl" / "runs"
HARNESS_DIRS = {"base": "dev_3b_base", "sft": "dev_3b_sft"}
BENCH_N, SCALE_N = 40, 100
BENCH_CONCURRENCIES, SCALE_CONCURRENCY = (1, 4), 4
DEFAULT_PARAMS = dict(P1E.DEFAULT_PARAMS)          # greedy: temperature 0.0
EXIT_OK, EXIT_SERVER, EXIT_UNFINISHED, EXIT_GRADERS, EXIT_PLAN = 0, 2, 3, 4, 5
PLACEHOLDER_DIGEST, PLACEHOLDER_REVISION = "sha256:" + "0" * 64, "unresolved-placeholder"


class ScaleRunError(RuntimeError):
    pass


class ServerCheckError(ScaleRunError):
    pass


# ------------------------------------------------------------------ engine and server

def detect_engine(info: dict, port: int = 8000) -> dict:
    """Docker Desktop: bridge networking and host.docker.internal. Native engine: host networking and loopback."""
    desktop = "docker desktop" in str(info.get("OperatingSystem", "")).lower() or \
        str(info.get("Name", "")).lower() == "docker-desktop"
    why = f"docker info: OperatingSystem={info.get('OperatingSystem')!r} Name={info.get('Name')!r}"
    if desktop:
        return {"engine": "docker-desktop", "network_mode": "bridge",
                "container_model_url": f"http://host.docker.internal:{port}", "reason": why}
    return {"engine": "native", "network_mode": "host", "container_model_url": f"http://127.0.0.1:{port}",
            "reason": why}


def fetch_models(url: str, timeout: float = 10) -> dict:
    target = url.rstrip("/") + "/v1/models"
    try:
        with urllib.request.urlopen(target, timeout=timeout) as r:
            return json.loads(r.read())
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise ServerCheckError(f"server at {target} did not answer: {e!r}") from e


def check_server(payload: dict, *, base_name: str, sft_name: str, adapter_dir, need_base: bool, need_sft: bool,
                 check_adapter_path: bool = True) -> list[str]:
    """Raise unless the /v1/models payload serves the names this run needs. Returns the required names found."""
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list) or not all(isinstance(m, dict) and "id" in m for m in data):
        raise ServerCheckError(f"malformed /v1/models answer: {str(payload)[:200]}")
    served = {m["id"]: m for m in data}
    need = ([base_name] if need_base else []) + ([sft_name] if need_sft else [])
    missing = [n for n in need if n not in served]
    if missing:
        raise ServerCheckError(f"server does not serve {missing}; it serves {sorted(served)}")
    if need_sft:
        m = served[sft_name]
        if m.get("parent") not in (None, base_name):
            raise ServerCheckError(f"adapter {sft_name!r} is on parent {m.get('parent')!r}, expected {base_name!r}")
        root = m.get("root")
        if check_adapter_path and adapter_dir is not None and isinstance(root, str) and os.path.isabs(root) \
                and os.path.realpath(root) != os.path.realpath(str(adapter_dir)):
            raise ServerCheckError(f"server's adapter {sft_name!r} is at {root}, expected {adapter_dir}; start the "
                                   "server with --lora sft=<that directory> (or pass --skip-adapter-path-check)")
    return need


# ------------------------------------------------------------------ memory sampling

class PeakSampler:
    """Polls probe() -> {name: number|None} and keeps the maximum of every name."""

    def __init__(self, probe: Callable[[], dict], interval_s: float = 1.0):
        self._probe, self._interval = probe, interval_s
        self._peaks: dict = {}
        self._samples = self._errors = 0
        self._halt = threading.Event()
        self._thread: threading.Thread | None = None

    def sample_once(self) -> None:
        try:
            values = self._probe()
        except Exception:  # noqa: BLE001  a failing probe must never stop the run it is measuring
            self._errors += 1
            return
        self._samples += 1
        for k, v in values.items():
            if v is not None and (k not in self._peaks or v > self._peaks[k]):
                self._peaks[k] = v

    def peaks(self) -> dict:
        return {**self._peaks, "_samples": self._samples, "_probe_errors": self._errors}

    def start(self) -> None:
        def loop():
            self.sample_once()
            while not self._halt.wait(self._interval):
                self.sample_once()
        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()

    def stop(self) -> dict:
        self._halt.set()
        if self._thread is not None:
            self._thread.join(timeout=30)
        return self.peaks()


def parse_ss_pids(text: str, port: int) -> list[int]:
    """Pids of the processes listening on `port`, from `ss -ltnpH` output."""
    pids = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[3].rsplit(":", 1)[-1] == str(port):
            pids += [int(p) for p in re.findall(r"pid=(\d+)", line)]
    return sorted(set(pids))


def descendants(pids, ppid_map: dict) -> set:
    out, frontier = set(pids), list(pids)
    while frontier:
        parent = frontier.pop()
        for pid, pp in ppid_map.items():
            if pp == parent and pid not in out:
                out.add(pid)
                frontier.append(pid)
    return out


def _ppid_map() -> dict:
    m = {}
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                m[int(d.name)] = int((d / "stat").read_text().rsplit(")", 1)[1].split()[1])
            except (OSError, ValueError, IndexError):
                pass
    return m


def _rss_bytes(pid: int) -> int:
    try:
        for line in (Path("/proc") / str(pid) / "status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) * 1024
    except OSError:
        pass
    return 0


def real_probe(client, pool_id: str, port: int) -> Callable[[], dict]:
    """Containers of this pool (docker stats, page cache excluded), the server process tree (host RSS), and the
    whole GPU card's used memory (every job on the card, so not the server alone)."""
    def probe() -> dict:
        from worker import LABEL_POOL
        total = biggest = 0
        for c in client.containers.list(filters={"label": f"{LABEL_POOL}={pool_id}"}):
            ms = c.stats(stream=False).get("memory_stats", {})
            cache = ms.get("stats", {}).get("inactive_file", ms.get("stats", {}).get("total_inactive_file", 0))
            used = ms.get("usage", 0) - cache
            total += used
            biggest = max(biggest, used)
        out: dict = {"containers_total_bytes": total, "container_max_bytes": biggest}
        try:
            ss = subprocess.run(["ss", "-ltnpH"], capture_output=True, text=True, timeout=10).stdout
            pids = descendants(parse_ss_pids(ss, port), _ppid_map())
            out["server_rss_bytes"] = sum(_rss_bytes(p) for p in pids) if pids else None
        except (OSError, subprocess.SubprocessError):
            out["server_rss_bytes"] = None
        try:
            q = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=10).stdout.split()
            out["gpu_card_used_mib_all_jobs"] = max(int(x) for x in q) if q else None
        except (OSError, subprocess.SubprocessError, ValueError):
            out["gpu_card_used_mib_all_jobs"] = None
        return out
    return probe


# ------------------------------------------------------------------ dependencies (real or fake)

def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Deps:
    load_items: Callable[[str, int], list]
    docker_client: Callable[[], Any]
    docker_info: Callable[[], dict]
    image_id: Callable[[str], str]
    model_revision: Callable[[str], str]
    adapter_sha: Callable[[Path], str]
    fetch_models: Callable[..., dict]
    run_batch: Callable[..., dict]
    make_sampler: Callable[[Any, str, int], PeakSampler]
    now_utc: Callable[[], str] = _utc_now
    clock: Callable[[], float] = time.time


def real_deps() -> Deps:
    import docker
    from pool import run_batch
    cache: dict = {}

    def client():
        if "c" not in cache:
            cache["c"] = docker.from_env()
        return cache["c"]
    return Deps(load_items=lambda split, n: P1E.load_items(split, limit=n), docker_client=client,
                docker_info=lambda: client().info(), image_id=lambda tag: P1E.local_image_id(client(), tag),
                model_revision=P1E.resolve_model_revision, adapter_sha=P1E.adapter_sha256,
                fetch_models=fetch_models, run_batch=run_batch,
                make_sampler=lambda c, pool_id, port: PeakSampler(real_probe(c, pool_id, port), 1.0))


# ------------------------------------------------------------------ plan: variants, specs, batches

@dataclass(frozen=True)
class Variant:
    key: str                 # "base" | "sft"
    served_model: str | None
    adapter_sha: str | None


@dataclass
class Context:
    image_digest: str
    model_revision: str
    adapter_sha: str | None
    placeholders: dict = field(default_factory=dict)


def resolve_context(args, deps: Deps, *, dry_run: bool) -> Context:
    ph = {}

    def get(name, fn, placeholder):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            if not dry_run:
                raise ScaleRunError(f"cannot resolve {name}: {e!r}") from e
            ph[name] = repr(e)
            return placeholder
    return Context(
        image_digest=get("image_digest", lambda: deps.image_id(args.image_tag), PLACEHOLDER_DIGEST),
        model_revision=get("model_revision", lambda: deps.model_revision(args.base_model), PLACEHOLDER_REVISION),
        adapter_sha=get("adapter_sha256", lambda: deps.adapter_sha(Path(args.adapter_dir)), "0" * 64),
        placeholders=ph)


def make_variants(keys, args, ctx: Context) -> list[Variant]:
    table = {"base": Variant("base", None, None), "sft": Variant("sft", args.sft_name, ctx.adapter_sha)}
    return [table[k] for k in keys]


def build_specs(items: list[dict], variants: list[Variant], ctx: Context, args, bundles_root) -> list[dict]:
    """Item-major: both models of an item are adjacent, so a partial run still has paired coverage."""
    return [P1E.build_episode(it, bundles_root=bundles_root, image_digest=ctx.image_digest, model_id=args.base_model,
                              model_revision=ctx.model_revision, served_model=v.served_model, adapter_sha=v.adapter_sha,
                              time_budget_s=args.time_budget_s, params=dict(DEFAULT_PARAMS))
            for it in items for v in variants]


def variant_of(spec: dict) -> str:
    return "base" if spec["adapter_sha256"] is None else "sft"


def find_batch(ledger, label: str) -> tuple[str | None, set]:
    rows = [r[0] for r in ledger.conn.execute("SELECT batch_id FROM batches WHERE label=? ORDER BY rowid", (label,))]
    if len(rows) > 1:
        raise ScaleRunError(f"ledger {ledger.path} holds {len(rows)} batches labelled {label!r}")
    if not rows:
        return None, set()
    members = {r[0] for r in ledger.conn.execute("SELECT spec_hash FROM batch_members WHERE batch_id=?", (rows[0],))}
    return rows[0], members


def ensure_batch(ledger, label: str, specs: list[dict]) -> tuple[str, list[str]]:
    """The batch of this plan: created on the first call, found on every later one. A plan that differs from the
    stored batch (other image, items, model revision) is refused before anything is registered."""
    hashes = [L.spec_hash(s) for s in specs]
    batch_id, members = find_batch(ledger, label)
    if batch_id is not None:
        if members != set(hashes):
            raise ScaleRunError(
                f"the ledger's batch {label!r} holds {len(members)} episodes that are not this plan's "
                f"{len(set(hashes))} (the image, the items or a revision changed since the first call); "
                "use a fresh --workdir for a new plan")
        return batch_id, hashes
    for s in specs:
        ledger.register_episode(s)
    return ledger.create_batch(label, hashes), hashes


def sha_of(hashes) -> str:
    return hashlib.sha256("\n".join(sorted(hashes)).encode()).hexdigest()


# ------------------------------------------------------------------ one phase = one ledger, one batch, one pool run

@dataclass
class Phase:
    name: str
    label: str
    dir: Path
    concurrency: int

    @property
    def ledger_path(self):
        return self.dir / "ledger.db"

    @property
    def outputs(self):
        return self.dir / "outputs"

    @property
    def invocations(self):
        return self.dir / "invocations.jsonl"


def read_invocations(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x] if path.exists() else []


def execute_phase(phase: Phase, specs, grader, bundles_root, deps: Deps, args, engine: dict, port: int) -> dict:
    """Run what is missing, grade what is ungraded. Calls the pool only if an episode is claimable."""
    phase.dir.mkdir(parents=True, exist_ok=True)
    ledger = L.Ledger(phase.ledger_path, clock=deps.clock)
    batch_id, hashes = ensure_batch(ledger, phase.label, specs)
    todo = [o for o in ledger.episode_outcomes(grader.version, batch_id)
            if o["outcome"] in ("not_started", "retry_pending", "in_flight")]
    interrupted, invoked = False, False
    if todo:
        invoked = True
        client = deps.docker_client()
        pool_id = f"stage6-{phase.name}"
        sampler = deps.make_sampler(client, pool_id, port)
        sampler.start()
        try:
            pool_report = deps.run_batch(
                ledger, batch_id, outputs_root=phase.outputs, bundles_root=bundles_root, docker_client=client,
                concurrency=phase.concurrency, model_url=engine["container_model_url"], mem_limit=args.mem_limit,
                cpus=args.cpus, network_mode=engine["network_mode"], pool_id=pool_id,
                report_grader_version=grader.version)
        finally:
            peaks = sampler.stop()
        pool = pool_report["pool"]
        interrupted = bool(pool.get("interrupted"))
        with open(phase.invocations, "a") as f:
            f.write(json.dumps({"utc": deps.now_utc(), "concurrency": phase.concurrency, "pool": pool,
                                "peaks": peaks, "to_claim_at_start": len(todo)}, sort_keys=True) + "\n")
    graded = None if interrupted else GS.grade_pending(ledger, grader, batch_id)
    counts = X._outcome_counts(ledger.episode_outcomes(grader.version, batch_id))
    unfinished = {k: counts[k] for k in X.UNFINISHED_OUTCOMES if counts[k]}
    return {"ledger": ledger, "batch_id": batch_id, "hashes": hashes, "invoked": invoked, "graded": graded,
            "outcomes": counts, "unfinished": unfinished, "complete": not unfinished and not interrupted,
            "interrupted": interrupted}


def merge_peaks(invocations: list[dict]) -> dict:
    out: dict = {}
    for inv in invocations:
        for k, v in inv.get("peaks", {}).items():
            if isinstance(v, (int, float)) and (k not in out or v > out[k]):
                out[k] = v
    return out


def phase_summary(res: dict, phase: Phase, grader) -> dict:
    ledger, batch = res["ledger"], res["batch_id"]
    outs = ledger.episode_outcomes(grader.version, batch)
    tm = X.batch_timing(ledger, batch)
    done = sum(1 for o in outs if o["outcome"] not in ("not_started", "in_flight", "retry_pending"))
    inv = read_invocations(phase.invocations)
    rep = ledger.report(grader.version, batch)
    note = None if len(inv) <= 1 else ("the run was resumed: wall time spans several pool calls and any gap between "
                                       "them; do not compare it across concurrencies")
    return {"concurrency": phase.concurrency, "ledger": str(phase.ledger_path), "batch_id": batch,
            "spec_set_sha256": sha_of(res["hashes"]), "episodes": len(outs), "outcomes": res["outcomes"],
            "episodes_with_a_final_result": done, "first_claim_at": tm["first_claim_at"],
            "last_result_at": tm["last_result_at"], "wall_s": tm["wall_s"],
            "throughput_episodes_per_min": (done / tm["wall_s"] * 60) if tm["wall_s"] else None,
            "attempt_duration_s": tm["attempt_duration_s"], "attempts": rep["attempts"]["claimed"],
            "infra_failure_rate": rep["attempts"]["infra_failure_rate"],
            "peak_memory": merge_peaks(inv), "invocations": len(inv),
            "pool_wall_s_sum": round(sum(i["pool"].get("wall_s", 0) for i in inv), 2),
            "timing_valid": len(inv) <= 1, "timing_note": note}


# ------------------------------------------------------------------ harness comparison

def load_harness_greedy(path) -> dict:
    rows = {}
    for line in open(path, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            if r.get("decode") == "greedy":
                if r["item_id"] in rows:
                    raise ScaleRunError(f"{path}: duplicate greedy row for {r['item_id']}")
                rows[r["item_id"]] = r
    return rows


def compare_with_harness(episodes: list[dict], harness: dict) -> dict:
    """episodes: [{task_id, outcome, passed, completion, details}] of one model. Compared on pass or fail only;
    the text is compared and counted but not required to match."""
    flips = {"harness_pass_pipeline_fail": 0, "harness_fail_pipeline_pass": 0, "both_pass": 0, "both_fail": 0}
    dis, same_text, compared, not_graded, not_in = [], 0, 0, 0, 0
    for e in episodes:
        if e["outcome"] not in ("pass", "agent_failure"):
            not_graded += 1
            continue
        h = harness.get(e["task_id"])
        if h is None:
            not_in += 1
            continue
        compared += 1
        p, hp = bool(e["passed"]), bool(h["passed"])
        same_text += int(e["completion"] is not None and e["completion"] == h["completion"])
        flips[{(True, True): "both_pass", (False, False): "both_fail", (False, True): "harness_pass_pipeline_fail",
               (True, False): "harness_fail_pipeline_pass"}[(p, hp)]] += 1
        if p != hp:
            d = e.get("details") or {}
            dis.append({"task_id": e["task_id"], "pipeline_passed": p, "harness_passed": hp,
                        "pipeline_pred": [d.get("pred_revision"), d.get("pred_clause"), d.get("pred_flags")],
                        "harness_pred": [h.get("pred_revision"), h.get("pred_clause"), h.get("pred_flags")],
                        "identical_text": e["completion"] == h["completion"]})
    return {"n_episodes": len(episodes), "n_compared": compared, "n_agree": compared - len(dis), "flips": flips,
            "disagreements": sorted(dis, key=lambda d: d["task_id"]),
            "not_compared": {"not_graded_pass_or_fail": not_graded, "not_in_harness_run": not_in},
            "identical_text": {"n": same_text, "of": compared}}


def _episode_rows(ledger, outs: list[dict], version: str) -> list[dict]:
    rows = []
    for o in outs:
        completion, details = None, None
        if o["outcome"] in ("pass", "agent_failure"):
            res = ledger.get_result(o["final_attempt_id"])
            try:
                completion = json.loads(Path(res["output_path"]).read_text())["completion"]
            except (OSError, ValueError, KeyError):
                completion = None
            s = ledger.conn.execute("SELECT details_json FROM scores WHERE attempt_id=? AND grader_version=?",
                                    (o["final_attempt_id"], version)).fetchone()
            details = json.loads(s["details_json"]) if s else None
        rows.append({"task_id": o["task_id"], "outcome": o["outcome"], "passed": o["passed"],
                     "completion": completion, "details": details})
    return rows


def harness_provenance(runs_dir: Path, key: str, ctx: Context, variant: Variant) -> dict:
    prov = json.loads((runs_dir / HARNESS_DIRS[key] / "provenance.json").read_text())
    h_rev = (prov.get("model_revision") or {}).get("revision")
    h_ad = (prov.get("adapter") or {}).get("weights_sha256")
    return {"run": HARNESS_DIRS[key], "harness_model_revision": h_rev, "pipeline_model_revision": ctx.model_revision,
            "model_revision_matches": h_rev == ctx.model_revision, "harness_adapter_sha256": h_ad,
            "pipeline_adapter_sha256": variant.adapter_sha, "adapter_sha256_matches": h_ad == variant.adapter_sha}


# ------------------------------------------------------------------ reports

def _write_json_md(directory: Path, stem: str, report: dict, md: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{stem}.json").write_bytes(X._json_pretty(report))
    (directory / f"{stem}.md").write_text(md)


def _fmt(x, nd=2):
    return "n/a" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def bench_markdown(r: dict) -> str:
    out = [f"# Stage 6 bench: {r['n_items']} {r['split']} items, SFT 3B, greedy", "",
           f"engine {r['engine']['engine']} ({r['engine']['network_mode']}, {r['engine']['container_model_url']}); "
           f"same items in both ledgers: {r['same_items']}", "",
           "| concurrency | episodes | outcomes | wall s | episodes/min | median s | p95 s | "
           "containers peak MiB (total / one) | server RSS peak MiB | invocations |",
           "|---|---|---|---|---|---|---|---|---|---|"]

    def mib(b):
        return None if b is None else b / 2**20
    for c, x in r["runs"].items():
        pm, d = x["peak_memory"], x["attempt_duration_s"]
        oc = ", ".join(f"{k} {v}" for k, v in x["outcomes"].items() if v)
        resumed = "" if x["timing_valid"] else " (resumed: timing not comparable)"
        out.append(f"| {c} | {x['episodes']} | {oc} | {_fmt(x['wall_s'], 1)} | {_fmt(x['throughput_episodes_per_min'], 1)} | "
                   f"{_fmt(d['median'])} | {_fmt(d['p95'])} | {_fmt(mib(pm.get('containers_total_bytes')), 0)} / "
                   f"{_fmt(mib(pm.get('container_max_bytes')), 0)} | {_fmt(mib(pm.get('server_rss_bytes')), 0)} | "
                   f"{x['invocations']}{resumed} |")
    out += ["", "Peaks are the maximum of samples taken about once a second while the pool ran, so a shorter spike "
                "can be missed. Container memory excludes page cache. Server memory is host RSS of the process tree "
                "listening on the port; the GPU figure is the whole card, every job on it.",
            "Throughput denominator: episodes with a final result. Duration percentile: nearest rank.",
            "", f"Export for train_on_export: `{r['export']['dir']}` (episodes.jsonl sha256 "
                f"`{r['export']['episodes_sha256']}`)"]
    return "\n".join(out) + "\n"


def scale_markdown(r: dict) -> str:
    gc = r["grader_comparison"]
    out = [f"# Stage 6 scale run: {r['n_items']} {r['split']} items x base and SFT = {r['n_episodes']} episodes", "",
           f"engine {r['engine']['engine']} ({r['engine']['network_mode']}); concurrency {r['concurrency']}; "
           f"batch `{r['batch_id']}`", "",
           f"Graders: primary `{r['graders']['primary']['version']}`, repriced `{r['graders']['repriced']['version']}`.",
           f"Pass or fail agrees on every attempt: **{gc['agree_on_every_attempt']}** "
           f"({gc['n_paired']} paired attempts, flips {gc['flips']}).", "",
           "| model | grader | episodes | graded | passed | pass rate (all episodes) | mean reward (graded) | "
           "infra failures |", "|---|---|---|---|---|---|---|---|"]
    for t in r["table"]:
        out.append(f"| {t['model']} | {t['grader']} | {t['n']} | {t['graded']} | {t['passed']} | "
                   f"{_fmt(t['pass_rate_all'], 3)} ({t['passed']} of {t['n']}) | {_fmt(t['mean_reward'], 3)} | "
                   f"{t['infra_failures']} |")
    out += ["", "## Against the frozen harness (greedy, same dev items; pass or fail only)", ""]
    for k, h in r["harness_comparison"].items():
        out.append(f"- **{k}**: compared {h['n_compared']} of {h['n_episodes']} episodes, agree {h['n_agree']}, "
                   f"flips {h['flips']}, identical text {h['identical_text']['n']} of {h['identical_text']['of']}, "
                   f"not compared {h['not_compared']}; provenance {h['provenance']}")
        for d in h["disagreements"]:
            out.append(f"  - {d['task_id']}: pipeline {d['pipeline_passed']} vs harness {d['harness_passed']}; "
                       f"pred {d['pipeline_pred']} vs {d['harness_pred']}")
    out += ["", f"Export for the run report: `{r['export']['dir']}`"]
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ commands

def _port(args) -> int:
    return urlparse(args.server_url).port or 8000


def server_gate(args, deps: Deps, *, need_base: bool) -> list[str]:
    payload = deps.fetch_models(args.server_url)
    return check_server(payload, base_name=args.base_model, sft_name=args.sft_name, adapter_dir=args.adapter_dir,
                        need_base=need_base, need_sft=True, check_adapter_path=not args.skip_adapter_path_check)


def engine_for(args, deps: Deps) -> dict:
    eng = detect_engine(deps.docker_info(), _port(args))
    if args.network_mode:
        eng = dict(eng, network_mode=args.network_mode, overridden=True)
    if args.model_url:
        eng = dict(eng, container_model_url=args.model_url, overridden=True)
    return eng


def _existing_tally(path: Path, label: str, hashes: list[str], deps: Deps, bundles_root) -> dict | None:
    if not path.is_file():
        return None
    led = L.Ledger(path, clock=deps.clock)       # existing file: opening it adds no row
    try:
        marks = ",".join("?" * len(hashes))
        registered = led.conn.execute(f"SELECT COUNT(*) FROM episodes WHERE spec_hash IN ({marks})",
                                      hashes).fetchone()[0]
        batch_id, _ = find_batch(led, label)
        by: dict = {}
        if batch_id:
            counts = X._outcome_counts(led.episode_outcomes(GS.P1Grader(bundles_root).version, batch_id))
            by = {k: v for k, v in counts.items() if v}
        still = sum(by.get(k, 0) for k in ("not_started", "retry_pending", "in_flight")) if batch_id else len(hashes)
        return {"registered": registered, "batch_found": batch_id is not None, "by_outcome": by, "still_to_run": still}
    finally:
        led.close()


def dry_run(kind: str, args, deps: Deps, items, keys, phases: list[Phase]) -> int:
    ctx = resolve_context(args, deps, dry_run=True)
    if args.check_server:
        server_gate(args, deps, need_base="base" in keys)
    with tempfile.TemporaryDirectory(prefix="scale_run_dry_") as td:
        variants = make_variants(keys, args, ctx)
        specs = build_specs(items, variants, ctx, args, td)
        hashes = [L.spec_hash(s) for s in specs]
        plan = {"command": kind, "dry_run": True, "claims": 0, "ledger_written": False, "containers_started": 0,
                "split": "train" if kind == "bench" else "dev", "items": len(items),
                "first_item": items[0]["id"] if items else None, "last_item": items[-1]["id"] if items else None,
                "variants": [v.key for v in variants], "episodes_per_phase": len(specs),
                "concurrencies": [p.concurrency for p in phases], "params": DEFAULT_PARAMS,
                "scaffold_version": P1E.SCAFFOLD_VERSION, "time_budget_s": args.time_budget_s,
                "image_digest": ctx.image_digest, "image_digest_is_placeholder": "image_digest" in ctx.placeholders,
                "model_revision": ctx.model_revision,
                "model_revision_is_placeholder": "model_revision" in ctx.placeholders,
                "adapter_sha256": ctx.adapter_sha, "adapter_sha256_is_placeholder": "adapter_sha256" in ctx.placeholders,
                "server_checked": bool(args.check_server),
                "phases": [{"name": p.name, "concurrency": p.concurrency, "ledger": str(p.ledger_path),
                            "episodes": len(specs), "distinct_spec_hashes": len(set(hashes)),
                            "distinct_bundles": len({s["input_bundle_hash"] for s in specs}),
                            "per_variant": {v.key: sum(1 for s in specs if variant_of(s) == v.key) for v in variants},
                            "existing_ledger": _existing_tally(p.ledger_path, p.label, hashes, deps, td)}
                           for p in phases]}
    print("DRY RUN: nothing claimed, no ledger written, no container started.")
    print(json.dumps(plan, indent=2, sort_keys=True))
    return EXIT_OK


def _fresh_export(res: dict, grader, directory: Path, bundles, split: str) -> dict:
    """Export unless this exact batch is already exported and finished."""
    mpath = directory / "manifest.json"
    if mpath.exists():
        m = json.loads(mpath.read_text())
        if m.get("batch_id") == res["batch_id"] and m.get("finished") and m.get("grader_version") == grader.version:
            return m
    X.export_batch(res["ledger"], res["batch_id"], grader.version, directory, bundles, split)
    return json.loads(mpath.read_text())


def cmd_bench(args, deps: Deps) -> int:
    items = deps.load_items("train", args.bench_n)
    if len(items) < args.bench_n:
        raise ScaleRunError(f"asked for {args.bench_n} train items, the split has {len(items)}")
    root = Path(args.workdir) / "bench"
    phases = [Phase(f"bench-c{c}", f"stage6-bench-c{c}", root / f"c{c}", c) for c in BENCH_CONCURRENCIES]
    if args.dry_run:
        return dry_run("bench", args, deps, items, ["sft"], phases)

    try:
        server_names = server_gate(args, deps, need_base=False)
    except ServerCheckError as e:
        print(f"server check failed, nothing claimed: {e}", file=sys.stderr)
        return EXIT_SERVER
    engine = engine_for(args, deps)
    ctx = resolve_context(args, deps, dry_run=False)
    bundles = root / "bundles"
    specs = build_specs(items, make_variants(["sft"], args, ctx), ctx, args, bundles)
    grader = GS.P1Grader(bundles)
    results = {}
    for ph in phases:
        res = execute_phase(ph, specs, grader, bundles, deps, args, engine, _port(args))
        results[ph.concurrency] = (ph, res)
        print(f"{ph.name}: complete={res['complete']} outcomes={ {k: v for k, v in res['outcomes'].items() if v} }")
        if not res["complete"]:
            print(f"{ph.name} is unfinished ({res['unfinished'] or 'interrupted'}); run the same command again.",
                  file=sys.stderr)
            return EXIT_UNFINISHED

    ph4, res4 = results[BENCH_CONCURRENCIES[-1]]
    ex_dir = root / "export_c4"
    em = _fresh_export(res4, grader, ex_dir, bundles, "train")
    runs = {str(c): phase_summary(res, ph, grader) for c, (ph, res) in results.items()}
    report = {"command": "bench", "split": "train", "n_items": len(items), "variants": ["sft"], "decode": DEFAULT_PARAMS,
              "engine": engine, "server": {"url": args.server_url, "names_checked": server_names},
              "context": {"image_digest": ctx.image_digest, "model_revision": ctx.model_revision,
                          "adapter_sha256": ctx.adapter_sha},
              "grader": {"version": grader.version, "hash": grader.hash},
              "same_items": len({r["spec_set_sha256"] for r in runs.values()}) == 1, "runs": runs,
              "export": {"dir": str(ex_dir), "episodes_sha256": em["files"]["episodes.jsonl"],
                         "manifest_sha256": hashlib.sha256((ex_dir / "manifest.json").read_bytes()).hexdigest(),
                         "counts": em["counts"], "split": em["split"], "from_concurrency": ph4.concurrency}}
    _write_json_md(root, "bench_report", report, bench_markdown(report))
    print(f"wrote {root / 'bench_report.json'}")
    return EXIT_OK


def cmd_scale(args, deps: Deps) -> int:
    items = deps.load_items("dev", args.scale_n)
    if len(items) < args.scale_n:
        raise ScaleRunError(f"asked for {args.scale_n} dev items, the split has {len(items)}")
    root = Path(args.workdir) / "scale"
    phase = Phase("scale", "stage6-scale", root, SCALE_CONCURRENCY)
    if args.dry_run:
        return dry_run("scale", args, deps, items, ["base", "sft"], [phase])

    try:
        server_names = server_gate(args, deps, need_base=True)
    except ServerCheckError as e:
        print(f"server check failed, nothing claimed: {e}", file=sys.stderr)
        return EXIT_SERVER
    engine = engine_for(args, deps)
    runs_dir = Path(args.harness_runs)
    for key in HARNESS_DIRS:
        for name in ("scored.jsonl", "provenance.json"):
            if not (runs_dir / HARNESS_DIRS[key] / name).is_file():
                raise ScaleRunError(f"frozen harness result missing: {runs_dir / HARNESS_DIRS[key] / name}")
    ctx = resolve_context(args, deps, dry_run=False)
    bundles = root / "bundles"
    variants = make_variants(["base", "sft"], args, ctx)
    specs = build_specs(items, variants, ctx, args, bundles)
    g1, g2 = GS.P1Grader(bundles), P1PricedGrader(bundles, "v1")
    res = execute_phase(phase, specs, g1, bundles, deps, args, engine, _port(args))
    print(f"scale: complete={res['complete']} outcomes={ {k: v for k, v in res['outcomes'].items() if v} }")
    if not res["complete"]:
        print(f"scale is unfinished ({res['unfinished'] or 'interrupted'}); run the same command again.",
              file=sys.stderr)
        return EXIT_UNFINISHED
    ledger, batch = res["ledger"], res["batch_id"]
    GS.grade_pending(ledger, g2, batch)                                  # rescore: adds rows, never changes one
    cmp = ledger.compare_graders(g1.version, g2.version, batch)
    agree = cmp["flips"]["to_pass"] == 0 and cmp["flips"]["to_fail"] == 0 and cmp["n_unscored_pairs"] == 0

    specs_by = {h: ledger.episode_spec(h) for h in res["hashes"]}
    table, harness_cmp = [], {}
    for g_key, g in (("primary", g1), ("repriced", g2)):
        outs = ledger.episode_outcomes(g.version, batch)
        for v in variants:
            mine = [o for o in outs if variant_of(specs_by[o["spec_hash"]]) == v.key]
            graded = [o for o in mine if o["outcome"] in ("pass", "agent_failure")]
            passed = sum(1 for o in graded if o["passed"])
            table.append({"model": v.key, "grader": g_key, "grader_version": g.version, "n": len(mine),
                          "graded": len(graded), "passed": passed,
                          "pass_rate_all": passed / len(mine) if mine else None,
                          "mean_reward": sum(o["score"] for o in graded) / len(graded) if graded else None,
                          "infra_failures": sum(1 for o in mine if o["outcome"] == "infra_failure"),
                          "unscored": sum(1 for o in mine if o["outcome"] == "unscored")})
    outs1 = ledger.episode_outcomes(g1.version, batch)
    for v in variants:
        mine = [o for o in outs1 if variant_of(specs_by[o["spec_hash"]]) == v.key]
        hc = compare_with_harness(_episode_rows(ledger, mine, g1.version),
                                  load_harness_greedy(runs_dir / HARNESS_DIRS[v.key] / "scored.jsonl"))
        hc["provenance"] = harness_provenance(runs_dir, v.key, ctx, v)
        harness_cmp[v.key] = hc

    ex_dir = root / "export_dev"
    em = _fresh_export(res, g1, ex_dir, bundles, "dev")
    rep = ledger.report(g1.version, batch)
    report = {"command": "scale", "split": "dev", "n_items": len(items), "n_episodes": len(specs),
              "denominator": {"episodes": len(specs), "note": "every episode of the batch, none excluded"},
              "concurrency": SCALE_CONCURRENCY, "decode": DEFAULT_PARAMS, "batch_id": batch,
              "engine": engine, "server": {"url": args.server_url, "names_checked": server_names},
              "context": {"image_digest": ctx.image_digest, "model_revision": ctx.model_revision,
                          "adapter_sha256": ctx.adapter_sha},
              "graders": {"primary": {"version": g1.version, "hash": g1.hash},
                          "repriced": {"version": g2.version, "hash": g2.hash}},
              "grader_comparison": {"n_paired": cmp["n_paired"], "n_unscored_pairs": cmp["n_unscored_pairs"],
                                    "flips": cmp["flips"], "agree_on_every_attempt": agree},
              "table": table, "harness_comparison": harness_cmp,
              "ledger_report": {"episodes": rep["episodes"], "attempts": rep["attempts"], "grading": rep["grading"],
                                "lost_attempts": rep["lost_attempts"]},
              "phase": phase_summary(res, phase, g1),
              "export": {"dir": str(ex_dir), "episodes_sha256": em["files"]["episodes.jsonl"], "split": em["split"],
                         "counts": em["counts"]}}
    _write_json_md(root, "scale_report", report, scale_markdown(report))
    print(f"wrote {root / 'scale_report.json'}")
    if not agree:
        print("STOP: pass or fail differs between the two grader versions on some attempt; pricing must never "
              "change it. See grader_comparison in the report.", file=sys.stderr)
        return EXIT_GRADERS
    return EXIT_OK


# ------------------------------------------------------------------ command line

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["bench", "scale"])
    ap.add_argument("--workdir", default=str(DEFAULT_WORKDIR))
    ap.add_argument("--dry-run", action="store_true", help="build specs, print counts, claim nothing")
    ap.add_argument("--check-server", action="store_true", help="with --dry-run, also check the server names")
    ap.add_argument("--server-url", default="http://127.0.0.1:8000", help="where this script reaches the server")
    ap.add_argument("--model-url", default=None, help="override the URL containers use (default by engine)")
    ap.add_argument("--network-mode", default=None, help="override the container network mode (default by engine)")
    ap.add_argument("--base-model", default=BASE_MODEL)
    ap.add_argument("--sft-name", default=SFT_NAME)
    ap.add_argument("--adapter-dir", default=str(DEFAULT_ADAPTER_DIR))
    ap.add_argument("--skip-adapter-path-check", action="store_true")
    ap.add_argument("--image-tag", default="episode-runner/agent:dev")
    ap.add_argument("--time-budget-s", type=float, default=300)
    ap.add_argument("--mem-limit", default="2g")
    ap.add_argument("--cpus", type=float, default=1.0)
    ap.add_argument("--harness-runs", default=str(DEFAULT_HARNESS_RUNS))
    ap.add_argument("--bench-n", type=int, default=BENCH_N)
    ap.add_argument("--scale-n", type=int, default=SCALE_N)
    return ap


def main(argv=None, deps: Deps | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        deps = deps or real_deps()
        return (cmd_bench if args.command == "bench" else cmd_scale)(args, deps)
    except ServerCheckError as e:
        print(f"server check failed, nothing claimed: {e}", file=sys.stderr)
        return EXIT_SERVER
    except (ScaleRunError, X.ExportError, L.LedgerError) as e:
        print(f"stopped: {e}", file=sys.stderr)
        return EXIT_PLAN


if __name__ == "__main__":
    sys.exit(main())
