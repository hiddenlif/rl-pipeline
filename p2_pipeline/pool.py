"""Worker pool: runs a batch of episodes through run_attempt with bounded concurrency.

run_batch:
  1. reconcile_orphans (claims with no result past deadline + grace become `crash`, so their episodes
     become retryable and nothing stays lost), then remove containers left behind by a pool that died
     (sweep_stale_containers);
  2. queues every episode of the batch whose outcome is not_started or retry_pending;
  3. claims attempts (at most `concurrency` in flight) and runs each on a thread; when an attempt ends
     in a state its policy retries, the episode goes back to the queue, and claim_attempt decides whether
     a retry is allowed. It stops when nothing is queued and nothing is in flight.

Episodes that another process has in flight (a claim with no result, not yet an orphan) are not waited for;
they appear as `in_flight` in the returned report.

Ctrl+C: stop claiming, set the stop event (each worker thread kills its own container within one poll and
records `crash`, cause "pool interrupted"), then sweep any container still labelled with this pool's id
and record `crash` for any claimed attempt of this pool that still has no result.
(An interrupt landing between claim_attempt and the thread start would leave an unrecorded claim; the next
run's reconcile_orphans turns it into a crash after deadline + grace.)

The ledger's sqlite connection is shared across threads, and BEGIN IMMEDIATE transactions on one
connection must not interleave, so every ledger call from the pool goes through LockedLedger.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import threading
import time
import uuid
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import docker  # noqa: E402

from ledger import DEFAULT_GRACE_S, Ledger, ResultConflict  # noqa: E402
from worker import LABEL_ATTEMPT, LABEL_POOL, bundle_path_for, run_attempt  # noqa: E402

log = logging.getLogger("episode_runner.pool")


class LockedLedger:
    """Serializes every public ledger call behind one lock (shared sqlite connection)."""

    def __init__(self, ledger):
        object.__setattr__(self, "_ledger", ledger)
        object.__setattr__(self, "_lock", threading.RLock())

    def __getattr__(self, name):
        attr = getattr(self._ledger, name)
        if not callable(attr):
            return attr

        def locked(*a, **kw):
            with self._lock:
                return attr(*a, **kw)
        return locked


def _record_crash_if_open(led, attempt_id: str, cause: str) -> bool:
    if led.get_result(attempt_id) is not None:
        return False
    try:
        led.record_result(attempt_id, "crash", cause=cause)
        return True
    except ResultConflict:
        return False


def sweep_stale_containers(led, client) -> list[str]:
    """Remove containers whose attempt already has a result in this ledger. Returns their attempt ids.

    A worker removes its container before it records the result, so a container that outlives its result
    belongs to a worker that died (SIGKILL, reboot) and whose attempt the reconciler closed. Attempts with
    no result yet may be live in another pool and are left alone, as are attempts this ledger does not know."""
    swept = []
    for c in client.containers.list(all=True, filters={"label": LABEL_ATTEMPT}):
        aid = c.labels.get(LABEL_ATTEMPT)
        if aid and led.get_result(aid) is not None:
            try:
                c.remove(force=True)
                swept.append(aid)
            except docker.errors.DockerException as e:
                log.warning("could not remove stale container %s of %s: %r", c.id[:12], aid, e)
    return swept


def run_batch(ledger, batch_id: str, *, outputs_root, bundles_root=None, bundle_resolver=None,
              docker_client=None, concurrency: int = 4, model_url: str = "", mem_limit: str = "2g",
              cpus: float = 1.0, network_mode: str = "none", grace_s: float = DEFAULT_GRACE_S,
              pool_id: str | None = None, report_grader_version: str = "unspecified",
              stop_event: threading.Event | None = None, poll_s: float = 0.2) -> dict:
    """Run every claimable episode of the batch to a terminal outcome. Returns ledger.report(...) with a
    'pool' section (pool id, wall time, attempts run, max in flight, interrupted)."""
    if bundle_resolver is None:
        if bundles_root is None:
            raise ValueError("give bundles_root or bundle_resolver")
        bundle_resolver = lambda spec: bundle_path_for(bundles_root, spec)  # noqa: E731
    client = docker_client or docker.from_env()
    led = LockedLedger(ledger)
    pool_id = pool_id or "pool-" + uuid.uuid4().hex[:10]
    stop = stop_event or threading.Event()
    t_start = time.monotonic()

    reconciled = led.reconcile_orphans(grace_s)
    if reconciled:
        log.info("reconciled %d orphaned attempt(s) as crash: %s", len(reconciled), reconciled)

    try:
        swept = sweep_stale_containers(led, client)
    except docker.errors.DockerException as e:  # cleanup must not stop the run; attempts record their own errors
        swept = []
        log.warning("stale-container sweep failed: %r", e)
    if swept:
        log.info("removed %d container(s) left by a dead pool: %s", len(swept), swept)

    outcomes = led.episode_outcomes(report_grader_version, batch_id)
    queue = deque(o["spec_hash"] for o in outcomes if o["outcome"] in ("not_started", "retry_pending"))
    foreign = [o["spec_hash"] for o in outcomes if o["outcome"] == "in_flight"]
    if foreign:
        log.warning("%d episode(s) have an attempt in flight elsewhere; not waiting for them", len(foreign))

    lock = threading.Lock()
    state = {"in_flight": 0, "max_in_flight": 0, "attempts_run": 0}
    claimed: list[str] = []

    def task(attempt):
        with lock:
            state["in_flight"] += 1
            state["max_in_flight"] = max(state["max_in_flight"], state["in_flight"])
        try:
            return run_attempt(led, attempt, bundle_path=bundle_resolver(attempt.spec), outputs_root=outputs_root,
                               docker_client=client, model_url=model_url, mem_limit=mem_limit, cpus=cpus,
                               network_mode=network_mode, pool_id=pool_id, stop_event=stop, poll_s=poll_s)
        finally:
            with lock:
                state["in_flight"] -= 1
                state["attempts_run"] += 1

    futures: dict = {}
    interrupted = False
    with ThreadPoolExecutor(max_workers=concurrency, thread_name_prefix=pool_id) as ex:
        try:
            while (queue or futures) and not stop.is_set():
                while queue and len(futures) < concurrency and not stop.is_set():
                    h = queue.popleft()
                    att = led.claim_attempt(h, f"{pool_id}")
                    if att is None:
                        continue  # not claimable now (done, in flight, or attempts exhausted)
                    claimed.append(att.attempt_id)
                    futures[ex.submit(task, att)] = att
                if not futures:
                    break
                done, _ = wait(list(futures), timeout=0.5, return_when=FIRST_COMPLETED)
                for f in done:
                    att = futures.pop(f)
                    try:
                        row = f.result()
                    except Exception as e:  # noqa: BLE001  ledger failure inside a worker thread
                        log.error("attempt %s: worker thread raised %r; left for reconcile_orphans",
                                  att.attempt_id, e)
                        continue
                    log.info("attempt %s task=%s n=%d state=%s exit=%s cause=%s", att.attempt_id,
                             att.spec["task_id"], att.attempt_number, row["state"], row["exit_code"], row["cause"])
                    if row["state"] in att.spec["attempt_policy"]["retry_on"]:
                        queue.append(att.spec_hash)
        except KeyboardInterrupt:
            interrupted = True
            stop.set()
            log.warning("interrupt: stopping claims, killing running containers")
        if stop.is_set():
            interrupted = True
            for f, att in list(futures.items()):
                try:
                    row = f.result()
                    log.info("attempt %s task=%s n=%d state=%s exit=%s cause=%s", att.attempt_id,
                             att.spec["task_id"], att.attempt_number, row["state"], row["exit_code"], row["cause"])
                except Exception as e:  # noqa: BLE001
                    log.error("attempt %s: worker thread raised %r", att.attempt_id, e)
    # threads are finished here (executor exit waits for them)

    if interrupted:
        for c in client.containers.list(all=True, filters={"label": f"{LABEL_POOL}={pool_id}"}):
            aid = c.labels.get(LABEL_ATTEMPT)
            try:
                c.remove(force=True)
            except docker.errors.DockerException:
                pass
            if aid:
                _record_crash_if_open(led, aid, "pool interrupted")
    for aid in claimed:  # anything claimed by this pool must end the run with a result
        if _record_crash_if_open(led, aid, "pool exited without a result for this attempt"):
            log.error("attempt %s had no result at pool exit; recorded crash", aid)

    report = led.report(report_grader_version, batch_id, grace_s)
    report["pool"] = {"pool_id": pool_id, "concurrency": concurrency, "wall_s": round(time.monotonic() - t_start, 2),
                      "attempts_run": state["attempts_run"], "max_in_flight": state["max_in_flight"],
                      "interrupted": interrupted, "reconciled_orphans": reconciled,
                      "stale_containers_removed": swept,
                      "episodes_in_flight_elsewhere": len(foreign)}
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Run a batch of episodes from a ledger through the worker pool.")
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--batch-id", required=True)
    ap.add_argument("--bundles-root", required=True)
    ap.add_argument("--outputs-root", required=True)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--model-url", default="http://127.0.0.1:8000")
    ap.add_argument("--mem-limit", default="2g")
    ap.add_argument("--cpus", type=float, default=1.0)
    ap.add_argument("--network-mode", default="host")
    ap.add_argument("--grace-s", type=float, default=DEFAULT_GRACE_S)
    ap.add_argument("--grade-p1", action="store_true", help="after the run, grade with P1Grader")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ledger = Ledger(args.ledger)
    grader = None
    gver = "unspecified"
    if args.grade_p1:
        from grader_service import P1Grader
        grader = P1Grader(args.bundles_root)
        gver = grader.version
    report = run_batch(ledger, args.batch_id, outputs_root=args.outputs_root, bundles_root=args.bundles_root,
                       concurrency=args.concurrency, model_url=args.model_url, mem_limit=args.mem_limit,
                       cpus=args.cpus, network_mode=args.network_mode, grace_s=args.grace_s,
                       report_grader_version=gver)
    if grader is not None and not report["pool"]["interrupted"]:
        from grader_service import grade_pending
        log.info("grading: %s", grade_pending(ledger, grader, args.batch_id))
        report = ledger.report(grader.version, args.batch_id, args.grace_s) | {"pool": report["pool"]}
    print(json.dumps(report, indent=2))
    return 130 if report["pool"]["interrupted"] else 0


if __name__ == "__main__":
    sys.exit(main())
