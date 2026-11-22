"""Worker: runs one claimed attempt in one Docker container and records the result in the ledger.

Failure classification (every claimed attempt ends in exactly one recorded result):

  timeout      the container was still running when the spec's time_budget_s elapsed (measured from
               container start); the worker killed it.
  oom          Docker reports State.OOMKilled.
  completed    exit 0 and /output/completion.json is a JSON object with a string "completion".
  agent_error  exit 0 with no/invalid output, or a non-zero exit that is not OOM and not one of the
               infrastructure codes below. agent_error is scorable, and the ledger needs an output file
               for it, so the worker writes a placeholder completion.json (empty completion plus a
               worker_note) and hashes that. The attempt then grades as a fail instead of vanishing.
  crash        infrastructure, anything else: Docker API error, image missing, bundle missing or not
               matching the spec's input_bundle_hash, output dir already exists, a worker exception, the
               pool interrupting the attempt, the agent reporting its model endpoint is down (exit 75),
               or the container being killed from outside (exit 137/143 with no OOM and no kill by us).

DEVIATION to flag: the brief says "non-zero exit -> agent_error". Exit 75 and an external SIGKILL/SIGTERM are
recorded as `crash` instead, because they are infrastructure events (retryable per policy), and calling
them agent failures would inflate the agent failure rate, which the failure taxonomy forbids.

Grading never happens here. The worker only records the result row; grader_service runs afterwards.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import threading
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import docker  # noqa: E402
from docker.errors import APIError, DockerException, NotFound  # noqa: E402

from ledger import Attempt, ResultConflict  # noqa: E402

LABEL_ATTEMPT = "episode-runner.attempt_id"
LABEL_POOL = "episode-runner.pool_id"
EXIT_MODEL_UNAVAILABLE = 75
EXTERNAL_KILL_CODES = (137, 143)
OUTPUT_NAME = "completion.json"
LOG_NAME = "container.log"
LOG_TAIL_LINES = 5000


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def bundle_dir(bundles_root: str | Path, input_bundle_hash: str) -> Path:
    """Bundles are content-addressed: <bundles_root>/<64 hex of the bundle.json hash>/.
    The directory holds bundle.json (mounted into the container) and host-only files like truth.json."""
    return Path(bundles_root) / input_bundle_hash.removeprefix("sha256:")


def bundle_path_for(bundles_root: str | Path, spec: dict) -> Path:
    return bundle_dir(bundles_root, spec["input_bundle_hash"]) / "bundle.json"


def _valid_output(path: Path) -> str | None:
    """None if path holds a JSON object with a string 'completion', else the reason it is invalid."""
    try:
        obj = json.loads(path.read_bytes())
    except Exception as e:  # noqa: BLE001
        return f"not valid JSON ({e!r})"
    if not isinstance(obj, dict) or not isinstance(obj.get("completion"), str):
        return "JSON lacks a string 'completion'"
    return None


def _last_line(text: str) -> str:
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    return lines[-1][:300] if lines else ""


def _kill(container) -> None:
    try:
        container.kill()
    except APIError:
        pass  # already exited


def _wait_exited(container, timeout_s: float = 15.0) -> None:
    t_end = time.monotonic() + timeout_s
    while time.monotonic() < t_end:
        container.reload()
        if container.attrs["State"]["Status"] in ("exited", "dead"):
            return
        time.sleep(0.05)


def _placeholder(out_dir: Path, note: str, exit_code) -> Path:
    path = out_dir / OUTPUT_NAME
    if path.exists():  # keep the agent's bad file for inspection, never overwrite it
        path.rename(out_dir / "completion.invalid.json")
    path.write_text(json.dumps({"completion": "", "worker_note": note, "agent_exit_code": exit_code}))
    return path


def _execute(attempt: Attempt, *, bundle_path, out_dir: Path, docker_client, model_url, mem_limit, cpus,
             network_mode, pool_id, stop_event, poll_s, holder: dict) -> dict:
    """Run the container and return record_result kwargs. Raises only for unexpected errors; the caller
    turns those into a crash result. holder['container'] is set as soon as the container exists."""
    spec = attempt.spec
    bundle_path = Path(bundle_path)
    if stop_event is not None and stop_event.is_set():
        return {"state": "crash", "cause": "pool interrupted before the container started"}
    try:
        bundle_bytes = bundle_path.read_bytes()
    except OSError as e:
        return {"state": "crash", "cause": f"bundle unreadable: {bundle_path}: {e!r}"}
    got = "sha256:" + sha256_bytes(bundle_bytes)
    if got != spec["input_bundle_hash"]:
        return {"state": "crash",
                "cause": f"bundle hash mismatch: spec {spec['input_bundle_hash'][:19]}..., file {got[:19]}..."}
    try:
        out_dir.mkdir(parents=True, exist_ok=False)  # write-once: never reuse or clear an existing dir
    except FileExistsError:
        return {"state": "crash", "cause": f"output dir already exists, write-once refused: {out_dir}"}
    os.chmod(out_dir, 0o755)

    labels = {LABEL_ATTEMPT: attempt.attempt_id}
    if pool_id:
        labels[LABEL_POOL] = pool_id
    env = {"EPISODE_SEED": str(spec["seed"]), "MODEL_URL": model_url or "",
           "ATTEMPT_ID": attempt.attempt_id, "ATTEMPT_NUMBER": str(attempt.attempt_number)}
    # create + start (not containers.run) so a missing image is an error, never a pull. The spec's
    # image_digest is the local image ID, so the container runs exactly the image the spec pins.
    container = docker_client.containers.create(
        spec["image_digest"], detach=True, labels=labels, environment=env,
        volumes={str(bundle_path.resolve()): {"bind": "/input/bundle.json", "mode": "ro"},
                 str(out_dir.resolve()): {"bind": "/output", "mode": "rw"}},
        mem_limit=mem_limit, memswap_limit=mem_limit, nano_cpus=int(cpus * 1e9), pids_limit=256,
        network_mode=network_mode, user=f"{os.getuid()}:{os.getgid()}",
        read_only=True, tmpfs={"/tmp": "rw,size=16m"}, cap_drop=["ALL"],
        security_opt=["no-new-privileges"], restart_policy={"Name": "no"})
    holder["container"] = container
    container.start()
    t0 = time.monotonic()
    budget = float(spec["time_budget_s"])

    verdict = None  # None = exited by itself, else "timeout" | "interrupted"
    while True:
        container.reload()
        st = container.attrs["State"]
        if st["Status"] in ("exited", "dead"):
            break
        if stop_event is not None and stop_event.is_set():
            verdict = "interrupted"
        elif time.monotonic() - t0 > budget:
            verdict = "timeout"
        if verdict:
            _kill(container)
            _wait_exited(container)
            container.reload()
            break
        time.sleep(poll_s)
    elapsed = time.monotonic() - t0
    st = container.attrs["State"]
    exit_code, oom = st.get("ExitCode"), bool(st.get("OOMKilled"))

    log_text = container.logs(stdout=True, stderr=True, tail=LOG_TAIL_LINES).decode("utf-8", "replace")
    (out_dir / LOG_NAME).write_text(log_text)

    if verdict == "timeout":
        return {"state": "timeout", "exit_code": exit_code,
                "cause": f"exceeded time_budget_s={budget:g} (ran {elapsed:.1f}s); killed by worker"}
    if verdict == "interrupted":
        return {"state": "crash", "exit_code": exit_code, "cause": "pool interrupted"}
    if oom:
        return {"state": "oom", "exit_code": exit_code,
                "cause": f"container OOM-killed at mem_limit={mem_limit} (exit {exit_code})"}
    if exit_code == EXIT_MODEL_UNAVAILABLE:
        return {"state": "crash", "exit_code": exit_code,
                "cause": f"agent reported model endpoint unavailable: {_last_line(log_text)}"}
    if exit_code in EXTERNAL_KILL_CODES:
        return {"state": "crash", "exit_code": exit_code,
                "cause": f"container killed from outside (exit {exit_code}, not OOM, not by the worker)"}

    out_path = out_dir / OUTPUT_NAME
    bad = _valid_output(out_path) if out_path.exists() else "no output written by agent"
    if exit_code == 0 and bad is None:
        state, cause = "completed", None
    elif exit_code == 0:
        state, cause = "agent_error", f"exit 0 but {bad}"
    else:
        state, cause = "agent_error", f"agent exited {exit_code}: {_last_line(log_text)}"
    if bad is not None:
        # agent_error is scorable and needs an output file: write a placeholder so it grades as a fail
        _placeholder(out_dir, bad, exit_code)
    os.chmod(out_path, 0o444)
    return {"state": state, "exit_code": exit_code, "cause": cause, "output_path": str(out_path),
            "output_sha256": sha256_file(out_path)}


def run_attempt(ledger, attempt: Attempt, *, bundle_path, outputs_root, docker_client, model_url,
                mem_limit="2g", cpus=1.0, network_mode="none", pool_id: str | None = None,
                stop_event: threading.Event | None = None, poll_s: float = 0.2) -> dict:
    """Run one claimed attempt to a recorded result; returns the ledger's result row.

    Always records exactly one result for the attempt (unless the ledger itself fails). If a result already
    exists (the reconciler wrote `crash` because the deadline plus grace passed), the late write is refused by
    the ledger and the existing row is returned.
    """
    out_dir = Path(outputs_root) / attempt.attempt_id
    holder: dict = {}
    try:
        kwargs = _execute(attempt, bundle_path=bundle_path, out_dir=out_dir, docker_client=docker_client,
                          model_url=model_url, mem_limit=mem_limit, cpus=cpus, network_mode=network_mode,
                          pool_id=pool_id, stop_event=stop_event, poll_s=poll_s, holder=holder)
    except (DockerException, OSError) as e:
        kwargs = {"state": "crash", "cause": f"{type(e).__name__}: {e}"[:500]}
    except Exception as e:  # noqa: BLE001  any worker bug is still a recorded crash, not a lost attempt
        kwargs = {"state": "crash", "cause": f"worker exception: {e!r}"[:500]}
    finally:
        container = holder.get("container")
        if container is not None:
            try:
                container.remove(force=True)
            except NotFound:
                pass
            except DockerException:
                pass  # leaves a labelled container behind; the pool sweep removes it
    try:
        _, row = ledger.record_result(attempt.attempt_id, **kwargs)
    except ResultConflict:
        row = ledger.get_result(attempt.attempt_id)
    return row
