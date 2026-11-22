"""Grader service: scores finished attempts offline, after their containers have exited.

grade_pending(ledger, grader, batch_id) finds the episodes whose outcome is `ungraded` for this grader
version (final attempt is scorable and has no score row), and for each one:
  1. reads the attempt's result row (output_path, output_sha256),
  2. checks the output file still hashes to the recorded sha256 (mismatch or unreadable -> grader_error),
  3. runs grader.grade(output_path, spec) and records the score (any exception -> grader_error).

It reads only through the ledger's public API: episode_outcomes (which attempts are ungraded), get_result,
episode_spec. A scorable attempt is always the final attempt of its episode (the ledger never retries
past a non-retryable result), so `ungraded` episodes are exactly the attempts that still need a score.
No raw SQL. Re-running writes nothing new, because a graded episode is no longer `ungraded`.

P1Grader wraps p1_rl.reward.score. Where the truth lives: each episode's input bundle directory on the host
is <bundles_root>/<bundle hash>/, holding bundle.json (the only file mounted into the container) and
truth.json (host only). P1Grader finds truth.json from the spec's input_bundle_hash, so the container never
sees it and the grader needs nothing beyond (output_path, spec).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from worker import bundle_dir, sha256_file  # noqa: E402

P1_DIR = _HERE.parent / "p1_rl"


def _load_p1():
    """Import p1_rl's grader and reward as top-level modules (reward.py does `from grader import ...`)."""
    if str(P1_DIR) not in sys.path:
        sys.path.append(str(P1_DIR))
    import grader as p1_grader  # noqa: E402
    import reward as p1_reward  # noqa: E402
    return p1_grader, p1_reward


class P1Grader:
    """Project 1 triage grader plus reward pricing, as one versioned grader for the ledger."""

    def __init__(self, bundles_root: str | Path):
        g, r = _load_p1()
        self._reward = r
        self.bundles_root = Path(bundles_root)
        self.version = f"{g.GRADER_VERSION}+reward-{r.REWARD_VERSION}"
        self.hash = hashlib.sha256((g.GRADER_HASH + r.REWARD_HASH).encode()).hexdigest()

    def truth_for(self, spec: dict) -> dict:
        t = json.loads((bundle_dir(self.bundles_root, spec["input_bundle_hash"]) / "truth.json").read_text())
        if t.get("item_id") != spec["task_id"]:
            raise ValueError(f"truth.json is for {t.get('item_id')!r}, spec task_id is {spec['task_id']!r}")
        return t["truth"]

    def grade(self, output_path: str, spec: dict) -> tuple[float, bool, dict]:
        out = json.loads(Path(output_path).read_text())
        completion = out["completion"]
        rec = self._reward.score(completion, self.truth_for(spec))
        details = dict(rec)
        if "worker_note" in out:
            details["worker_note"] = out["worker_note"]
        return float(rec["reward"]), bool(rec["passed"]), details


def _grade_one(grader, result: dict, spec: dict) -> dict:
    """kwargs for ledger.record_score. Never raises for grader or file problems."""
    path = result["output_path"]
    try:
        actual = sha256_file(Path(path))
    except OSError as e:
        return {"status": "grader_error", "details": {"error": f"output unreadable: {path}: {e!r}"}}
    if actual != result["output_sha256"]:
        return {"status": "grader_error",
                "details": {"error": f"output sha256 mismatch: recorded {result['output_sha256']}, found {actual}"}}
    try:
        score, passed, details = grader.grade(path, spec)
        json.dumps(details)  # fail here, as a grader error, rather than inside the ledger write
        return {"status": "scored", "score": float(score), "passed": bool(passed), "details": details}
    except Exception as e:  # noqa: BLE001  a grader bug must become an unscored row, not a lost batch
        return {"status": "grader_error", "details": {"error": repr(e)}}


def grade_pending(ledger, grader, batch_id: str | None = None) -> dict:
    """Score every ungraded attempt for grader.version. Returns counts."""
    n = {"examined": 0, "scored": 0, "grader_errors": 0, "already_scored_or_not_scorable": 0}
    for o in ledger.episode_outcomes(grader.version, batch_id):
        n["examined"] += 1
        if o["outcome"] != "ungraded":
            n["already_scored_or_not_scorable"] += 1
            continue
        attempt_id = o["final_attempt_id"]
        result = ledger.get_result(attempt_id)
        spec = ledger.episode_spec(o["spec_hash"])
        kwargs = _grade_one(grader, result, spec)
        written, _ = ledger.record_score(attempt_id, grader.version, grader.hash, **kwargs)
        if written:
            n["scored" if kwargs["status"] == "scored" else "grader_errors"] += 1
    return n
