"""Append-only attempt ledger for the Episode Runner. Contract: LEDGER_SPEC.md.

Every fact is one inserted row. Triggers make UPDATE and DELETE fail on every table, so a retry
can only add an attempt, a result can only be written once, and a new grader version can only add
a score. "Running" is the absence of a result row. Episode outcomes and rates are derived by query.

Stdlib sqlite3 (not SQLAlchemy): the correctness here rests on explicit BEGIN IMMEDIATE
transactions, triggers and constraints, which are clearer written as SQL than through an ORM.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

LEDGER_VERSION = "1.0.0"

SCORABLE_STATES = ("completed", "agent_error")
INFRA_STATES = ("timeout", "crash", "oom")
RESULT_STATES = SCORABLE_STATES + INFRA_STATES
SCORE_STATUSES = ("scored", "grader_error")
OUTCOMES = ("not_started", "in_flight", "retry_pending", "infra_failure", "ungraded", "unscored",
            "pass", "agent_failure")
DEFAULT_GRACE_S = 30.0

SPEC_KEYS = frozenset({"task_id", "input_bundle_hash", "image_digest", "model_id", "model_revision",
                       "adapter_sha256", "scaffold_version", "seed", "params", "time_budget_s",
                       "attempt_policy"})
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


class LedgerError(RuntimeError):
    pass


class SpecError(LedgerError):
    pass


class ResultConflict(LedgerError):
    pass


class ScoreConflict(LedgerError):
    pass


class GraderVersionError(LedgerError):
    pass


class NotScorable(LedgerError):
    pass


def default_attempt_policy() -> dict:
    return {"max_attempts": 3, "retry_on": list(INFRA_STATES)}


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def spec_hash(spec: dict) -> str:
    return hashlib.sha256(canonical_json(spec).encode("utf-8")).hexdigest()


def _nonempty_str(v) -> bool:
    return isinstance(v, str) and v != ""


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def validate_spec(spec: dict) -> None:
    if not isinstance(spec, dict):
        raise SpecError("spec must be an object")
    keys = set(spec)
    if keys != SPEC_KEYS:
        raise SpecError(f"spec keys: missing {sorted(SPEC_KEYS - keys)}, unknown {sorted(keys - SPEC_KEYS)}")
    for k in ("task_id", "model_id", "model_revision", "scaffold_version"):
        if not _nonempty_str(spec[k]):
            raise SpecError(f"{k} must be a non-empty string")
    for k in ("input_bundle_hash", "image_digest"):
        if not (isinstance(spec[k], str) and _DIGEST.match(spec[k])):
            raise SpecError(f"{k} must be 'sha256:<64 hex>', got {spec[k]!r}")
    a = spec["adapter_sha256"]
    if a is not None and not (isinstance(a, str) and _HEX64.match(a)):
        raise SpecError("adapter_sha256 must be null or 64 hex characters")
    if not _is_int(spec["seed"]):
        raise SpecError("seed must be an integer")
    if not isinstance(spec["params"], dict):
        raise SpecError("params must be an object")
    tb = spec["time_budget_s"]
    if isinstance(tb, bool) or not isinstance(tb, (int, float)) or not tb > 0:
        raise SpecError("time_budget_s must be a number > 0")
    pol = spec["attempt_policy"]
    if not isinstance(pol, dict) or set(pol) != {"max_attempts", "retry_on"}:
        raise SpecError("attempt_policy must have exactly max_attempts and retry_on")
    if not _is_int(pol["max_attempts"]) or pol["max_attempts"] < 1:
        raise SpecError("attempt_policy.max_attempts must be an integer >= 1")
    ro = pol["retry_on"]
    if not isinstance(ro, list) or len(set(ro)) != len(ro) or not set(ro) <= set(INFRA_STATES):
        raise SpecError(f"attempt_policy.retry_on must be distinct infrastructure states {INFRA_STATES}")


_TABLES = ("episodes", "batches", "batch_members", "attempts", "results", "graders", "scores")

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS episodes (
    spec_hash TEXT PRIMARY KEY,
    spec_json TEXT NOT NULL,
    task_id TEXT NOT NULL,
    input_bundle_hash TEXT NOT NULL,
    image_digest TEXT NOT NULL,
    model_id TEXT NOT NULL,
    model_revision TEXT NOT NULL,
    adapter_sha256 TEXT,
    scaffold_version TEXT NOT NULL,
    seed INTEGER NOT NULL,
    time_budget_s REAL NOT NULL,
    max_attempts INTEGER NOT NULL CHECK (max_attempts >= 1),
    retry_on TEXT NOT NULL,
    registered_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS batches (
    batch_id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS batch_members (
    batch_id TEXT NOT NULL REFERENCES batches(batch_id),
    spec_hash TEXT NOT NULL REFERENCES episodes(spec_hash),
    PRIMARY KEY (batch_id, spec_hash)
);
CREATE TABLE IF NOT EXISTS attempts (
    attempt_id TEXT PRIMARY KEY,
    spec_hash TEXT NOT NULL REFERENCES episodes(spec_hash),
    attempt_number INTEGER NOT NULL CHECK (attempt_number >= 1),
    worker_id TEXT NOT NULL,
    started_at REAL NOT NULL,
    deadline_at REAL NOT NULL,
    UNIQUE (spec_hash, attempt_number)
);
CREATE TABLE IF NOT EXISTS results (
    attempt_id TEXT PRIMARY KEY REFERENCES attempts(attempt_id),
    state TEXT NOT NULL CHECK (state IN ({",".join(repr(s) for s in RESULT_STATES)})),
    exit_code INTEGER,
    cause TEXT,
    output_path TEXT,
    output_sha256 TEXT,
    ended_at REAL NOT NULL,
    recorded_by TEXT NOT NULL CHECK (recorded_by IN ('worker', 'reconciler')),
    CHECK (state NOT IN ({",".join(repr(s) for s in SCORABLE_STATES)})
           OR (output_path IS NOT NULL AND output_sha256 IS NOT NULL)),
    CHECK (state NOT IN ({",".join(repr(s) for s in INFRA_STATES)}) OR cause IS NOT NULL)
);
CREATE TABLE IF NOT EXISTS graders (
    grader_version TEXT PRIMARY KEY,
    grader_hash TEXT NOT NULL,
    first_seen_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS scores (
    score_id INTEGER PRIMARY KEY,
    attempt_id TEXT NOT NULL REFERENCES results(attempt_id),
    grader_version TEXT NOT NULL REFERENCES graders(grader_version),
    grader_hash TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('scored', 'grader_error')),
    score REAL,
    passed INTEGER CHECK (passed IN (0, 1)),
    details_json TEXT NOT NULL,
    spec_hash TEXT NOT NULL REFERENCES episodes(spec_hash),
    model_id TEXT NOT NULL,
    model_revision TEXT NOT NULL,
    adapter_sha256 TEXT,
    image_digest TEXT NOT NULL,
    seed INTEGER NOT NULL,
    scaffold_version TEXT NOT NULL,
    scored_at REAL NOT NULL,
    UNIQUE (attempt_id, grader_version),
    CHECK ((status = 'scored' AND score IS NOT NULL AND passed IS NOT NULL)
           OR (status = 'grader_error' AND score IS NULL AND passed IS NULL))
);
CREATE INDEX IF NOT EXISTS attempts_by_spec ON attempts(spec_hash, attempt_number);
CREATE INDEX IF NOT EXISTS scores_by_version ON scores(grader_version);
""" + "".join(
    f"""
CREATE TRIGGER IF NOT EXISTS {t}_no_update BEFORE UPDATE ON {t}
BEGIN SELECT RAISE(ABORT, 'append-only: UPDATE on {t} is not allowed'); END;
CREATE TRIGGER IF NOT EXISTS {t}_no_delete BEFORE DELETE ON {t}
BEGIN SELECT RAISE(ABORT, 'append-only: DELETE on {t} is not allowed'); END;
""" for t in _TABLES)


@dataclass(frozen=True)
class Attempt:
    attempt_id: str
    spec_hash: str
    attempt_number: int
    worker_id: str
    started_at: float
    deadline_at: float
    spec: dict


def _row(r: sqlite3.Row | None) -> dict | None:
    return None if r is None else dict(r)


def _score_row(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["passed"] = None if d["passed"] is None else bool(d["passed"])
    d["details"] = json.loads(d.pop("details_json"))
    return d


class Ledger:
    def __init__(self, path: str | Path, clock: Callable[[], float] = time.time,
                 fault_hook: Callable[[str], None] | None = None):
        self.path = Path(path)
        self.clock = clock
        self._fault = fault_hook or (lambda stage: None)
        self.conn = sqlite3.connect(str(self.path), isolation_level=None, timeout=30.0,
                                    check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        for pragma in ("journal_mode=WAL", "synchronous=FULL", "foreign_keys=ON",
                       "recursive_triggers=ON",   # so INSERT OR REPLACE also hits the delete trigger
                       "busy_timeout=30000"):
            self.conn.execute(f"PRAGMA {pragma}")
        with self._tx():
            for stmt in _split_sql(_SCHEMA):
                self.conn.execute(stmt)
            self.conn.execute("INSERT OR IGNORE INTO meta VALUES ('ledger_version', ?)", (LEDGER_VERSION,))

    def close(self) -> None:
        self.conn.close()

    @contextmanager
    def _tx(self):
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        else:
            self.conn.execute("COMMIT")

    # ------------------------------------------------------------ episodes and batches

    def register_episode(self, spec: dict) -> str:
        validate_spec(spec)
        h = spec_hash(spec)
        sj = canonical_json(spec)
        with self._tx():
            got = self.conn.execute("SELECT spec_json FROM episodes WHERE spec_hash=?", (h,)).fetchone()
            if got is not None:
                if got["spec_json"] != sj:
                    raise SpecError(f"spec_hash collision on {h}")
                return h
            pol = spec["attempt_policy"]
            self.conn.execute(
                "INSERT INTO episodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (h, sj, spec["task_id"], spec["input_bundle_hash"], spec["image_digest"], spec["model_id"],
                 spec["model_revision"], spec["adapter_sha256"], spec["scaffold_version"], spec["seed"],
                 float(spec["time_budget_s"]), pol["max_attempts"], canonical_json(pol["retry_on"]),
                 self.clock()))
        return h

    def create_batch(self, label: str, spec_hashes: list[str]) -> str:
        if not _nonempty_str(label):
            raise LedgerError("batch label must be a non-empty string")
        batch_id = "batch-" + uuid.uuid4().hex[:16]
        with self._tx():
            self.conn.execute("INSERT INTO batches VALUES (?,?,?)", (batch_id, label, self.clock()))
            for h in dict.fromkeys(spec_hashes):
                if self.conn.execute("SELECT 1 FROM episodes WHERE spec_hash=?", (h,)).fetchone() is None:
                    raise LedgerError(f"unknown episode {h}")
                self.conn.execute("INSERT INTO batch_members VALUES (?,?)", (batch_id, h))
        return batch_id

    def episode_spec(self, h: str) -> dict:
        r = self.conn.execute("SELECT spec_json FROM episodes WHERE spec_hash=?", (h,)).fetchone()
        if r is None:
            raise LedgerError(f"unknown episode {h}")
        return json.loads(r["spec_json"])

    # ------------------------------------------------------------ attempts and results

    def _attempt_history(self, h: str) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT a.attempt_id, a.attempt_number, r.state FROM attempts a "
            "LEFT JOIN results r USING (attempt_id) WHERE a.spec_hash=? ORDER BY a.attempt_number", (h,)
        ).fetchall()

    def claim_attempt(self, h: str, worker_id: str) -> Attempt | None:
        if not _nonempty_str(worker_id):
            raise LedgerError("worker_id must be a non-empty string")
        with self._tx():
            ep = self.conn.execute("SELECT spec_json, time_budget_s, max_attempts, retry_on FROM episodes "
                                   "WHERE spec_hash=?", (h,)).fetchone()
            if ep is None:
                raise LedgerError(f"unknown episode {h}")
            hist = self._attempt_history(h)
            if hist:
                if any(r["state"] is None for r in hist):
                    return None                                   # an attempt is in flight
                if hist[-1]["state"] not in json.loads(ep["retry_on"]):
                    return None                                   # final result is not retryable
                if len(hist) >= ep["max_attempts"]:
                    return None                                   # attempts exhausted
            n = len(hist) + 1
            attempt_id = f"att-{h[:16]}-{n:02d}"
            now = self.clock()
            deadline = now + ep["time_budget_s"]
            self.conn.execute("INSERT INTO attempts VALUES (?,?,?,?,?,?)",
                              (attempt_id, h, n, worker_id, now, deadline))
            self._fault("claim_attempt:after_insert")
        return Attempt(attempt_id, h, n, worker_id, now, deadline, json.loads(ep["spec_json"]))

    def get_result(self, attempt_id: str) -> dict | None:
        return _row(self.conn.execute("SELECT * FROM results WHERE attempt_id=?", (attempt_id,)).fetchone())

    def record_result(self, attempt_id: str, state: str, exit_code: int | None = None, cause: str | None = None,
                      output_path: str | None = None, output_sha256: str | None = None,
                      _recorded_by: str = "worker") -> tuple[bool, dict]:
        if state not in RESULT_STATES:
            raise LedgerError(f"unknown result state {state!r}; expected one of {RESULT_STATES}")
        if state in SCORABLE_STATES and not (output_path and output_sha256):
            raise LedgerError(f"state {state!r} needs output_path and output_sha256")
        if state in INFRA_STATES and not cause:
            raise LedgerError(f"infrastructure state {state!r} needs a cause")
        if exit_code is not None and not _is_int(exit_code):
            raise LedgerError("exit_code must be an integer or None")
        new = {"state": state, "exit_code": exit_code, "cause": cause, "output_path": output_path,
               "output_sha256": output_sha256}
        with self._tx():
            if self.conn.execute("SELECT 1 FROM attempts WHERE attempt_id=?", (attempt_id,)).fetchone() is None:
                raise LedgerError(f"unknown attempt {attempt_id}")
            got = self.get_result(attempt_id)
            if got is not None:
                if {k: got[k] for k in new} == new:
                    return False, got
                raise ResultConflict(f"{attempt_id} already has result {got['state']!r} "
                                     f"(recorded by {got['recorded_by']}); refusing {state!r}")
            self.conn.execute("INSERT INTO results VALUES (?,?,?,?,?,?,?,?)",
                              (attempt_id, state, exit_code, cause, output_path, output_sha256,
                               self.clock(), _recorded_by))
            self._fault("record_result:after_insert")
        return True, self.get_result(attempt_id)

    def _orphans(self, grace_s: float, batch_id: str | None = None) -> list[str]:
        q = ("SELECT a.attempt_id FROM attempts a LEFT JOIN results r USING (attempt_id) "
             "WHERE r.attempt_id IS NULL AND a.deadline_at + ? < ?")
        args: list = [grace_s, self.clock()]
        if batch_id is not None:
            q += " AND a.spec_hash IN (SELECT spec_hash FROM batch_members WHERE batch_id=?)"
            args.append(batch_id)
        return [r[0] for r in self.conn.execute(q + " ORDER BY a.attempt_id", args)]

    def reconcile_orphans(self, grace_s: float = DEFAULT_GRACE_S) -> list[str]:
        """Write a crash result for every claim with no result past deadline + grace."""
        done = []
        with self._tx():
            for attempt_id in self._orphans(grace_s):
                self.conn.execute(
                    "INSERT INTO results VALUES (?,?,?,?,?,?,?,?)",
                    (attempt_id, "crash", None, f"orphaned: no result by deadline+grace ({grace_s:g}s)",
                     None, None, self.clock(), "reconciler"))
                done.append(attempt_id)
            self._fault("reconcile_orphans:after_insert")
        return done

    # ------------------------------------------------------------ scores

    def record_score(self, attempt_id: str, grader_version: str, grader_hash: str, status: str,
                     score: float | None = None, passed: bool | None = None,
                     details: dict | None = None) -> tuple[bool, dict]:
        if not _nonempty_str(grader_version) or not _nonempty_str(grader_hash):
            raise LedgerError("grader_version and grader_hash must be non-empty strings")
        details = {} if details is None else details
        if not isinstance(details, dict):
            raise LedgerError("details must be an object")
        if status == "scored":
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not isinstance(passed, bool):
                raise LedgerError("status 'scored' needs a numeric score and a bool passed")
            score = float(score)
        elif status == "grader_error":
            if score is not None or passed is not None:
                raise LedgerError("status 'grader_error' must have score=None and passed=None")
            if not _nonempty_str(details.get("error")):
                raise LedgerError("status 'grader_error' needs details['error']")
        else:
            raise LedgerError(f"unknown score status {status!r}; expected one of {SCORE_STATUSES}")
        dj = canonical_json(details)

        with self._tx():
            g = self.conn.execute("SELECT grader_hash FROM graders WHERE grader_version=?",
                                  (grader_version,)).fetchone()
            if g is not None and g["grader_hash"] != grader_hash:
                raise GraderVersionError(
                    f"grader version {grader_version!r} is registered with hash {g['grader_hash'][:12]}..., "
                    f"got {grader_hash[:12]}...; a changed grader needs a new version")
            got = self.conn.execute("SELECT * FROM scores WHERE attempt_id=? AND grader_version=?",
                                    (attempt_id, grader_version)).fetchone()
            if got is not None:
                same = (got["status"], got["score"], got["passed"], got["details_json"]) == \
                       (status, score, None if passed is None else int(passed), dj)
                if same:
                    return False, _score_row(got)
                raise ScoreConflict(f"{attempt_id} already scored by {grader_version!r} with different "
                                    "content: the grader is non-deterministic or changed without a version bump")
            res = self.conn.execute("SELECT r.state, a.spec_hash FROM attempts a LEFT JOIN results r "
                                    "USING (attempt_id) WHERE a.attempt_id=?", (attempt_id,)).fetchone()
            if res is None:
                raise LedgerError(f"unknown attempt {attempt_id}")
            if res["state"] is None:
                raise NotScorable(f"{attempt_id} has no result yet; grading is offline, after the attempt exits")
            if res["state"] not in SCORABLE_STATES:
                raise NotScorable(f"{attempt_id} ended in infrastructure state {res['state']!r}; nothing to grade")
            if g is None:
                self.conn.execute("INSERT INTO graders VALUES (?,?,?)", (grader_version, grader_hash, self.clock()))
            self.conn.execute(
                "INSERT INTO scores (attempt_id, grader_version, grader_hash, status, score, passed, details_json, "
                "spec_hash, model_id, model_revision, adapter_sha256, image_digest, seed, scaffold_version, scored_at) "
                "SELECT ?, ?, ?, ?, ?, ?, ?, e.spec_hash, e.model_id, e.model_revision, e.adapter_sha256, "
                "e.image_digest, e.seed, e.scaffold_version, ? FROM episodes e WHERE e.spec_hash=?",
                (attempt_id, grader_version, grader_hash, status, score,
                 None if passed is None else int(passed), dj, self.clock(), res["spec_hash"]))
            self._fault("record_score:after_insert")
            row = self.conn.execute("SELECT * FROM scores WHERE attempt_id=? AND grader_version=?",
                                    (attempt_id, grader_version)).fetchone()
        return True, _score_row(row)

    # ------------------------------------------------------------ derived views

    def _episodes(self, batch_id: str | None) -> list[sqlite3.Row]:
        if batch_id is None:
            return self.conn.execute("SELECT * FROM episodes ORDER BY rowid").fetchall()
        if self.conn.execute("SELECT 1 FROM batches WHERE batch_id=?", (batch_id,)).fetchone() is None:
            raise LedgerError(f"unknown batch {batch_id}")
        return self.conn.execute("SELECT e.* FROM episodes e JOIN batch_members m USING (spec_hash) "
                                 "WHERE m.batch_id=? ORDER BY e.rowid", (batch_id,)).fetchall()

    def episode_outcomes(self, grader_version: str, batch_id: str | None = None) -> list[dict]:
        out = []
        for ep in self._episodes(batch_id):
            hist = self._attempt_history(ep["spec_hash"])
            o = {"spec_hash": ep["spec_hash"], "task_id": ep["task_id"], "model_id": ep["model_id"],
                 "model_revision": ep["model_revision"], "adapter_sha256": ep["adapter_sha256"],
                 "seed": ep["seed"], "n_attempts": len(hist),
                 "n_infra_attempts": sum(1 for r in hist if r["state"] in INFRA_STATES),
                 "final_attempt_id": hist[-1]["attempt_id"] if hist else None,
                 "final_state": hist[-1]["state"] if hist else None,
                 "grader_version": grader_version, "grader_hash": None, "score": None, "passed": None}
            if not hist:
                o["outcome"] = "not_started"
            elif any(r["state"] is None for r in hist):
                o["outcome"] = "in_flight"
            elif o["final_state"] in INFRA_STATES:
                retryable = o["final_state"] in json.loads(ep["retry_on"]) and len(hist) < ep["max_attempts"]
                o["outcome"] = "retry_pending" if retryable else "infra_failure"
            else:
                s = self.conn.execute("SELECT * FROM scores WHERE attempt_id=? AND grader_version=?",
                                      (o["final_attempt_id"], grader_version)).fetchone()
                if s is None:
                    o["outcome"] = "ungraded"
                else:
                    o["grader_hash"] = s["grader_hash"]
                    if s["status"] == "grader_error":
                        o["outcome"] = "unscored"
                    else:
                        o["score"], o["passed"] = s["score"], bool(s["passed"])
                        o["outcome"] = "pass" if s["passed"] else "agent_failure"
            out.append(o)
        return out

    def report(self, grader_version: str, batch_id: str | None = None,
               grace_s: float = DEFAULT_GRACE_S) -> dict:
        outs = self.episode_outcomes(grader_version, batch_id)
        by_outcome = {k: 0 for k in OUTCOMES}
        for o in outs:
            by_outcome[o["outcome"]] += 1
        hashes = [o["spec_hash"] for o in outs]
        marks = ",".join("?" * len(hashes)) or "NULL"
        att = self.conn.execute(
            f"SELECT a.attempt_id, r.state FROM attempts a LEFT JOIN results r USING (attempt_id) "
            f"WHERE a.spec_hash IN ({marks})", hashes).fetchall()
        by_state = {s: 0 for s in RESULT_STATES}
        for r in att:
            if r["state"] is not None:
                by_state[r["state"]] += 1
        terminal = sum(by_state.values())
        infra = sum(by_state[s] for s in INFRA_STATES)
        sc = self.conn.execute(
            f"SELECT s.status FROM scores s JOIN attempts a USING (attempt_id) "
            f"WHERE s.grader_version=? AND a.spec_hash IN ({marks})", [grader_version, *hashes]).fetchall()
        graded = len(sc)
        gerr = sum(1 for r in sc if r["status"] == "grader_error")
        return {
            "ledger_version": LEDGER_VERSION, "grader_version": grader_version, "batch_id": batch_id,
            "episodes": {"denominator": len(outs), "by_outcome": by_outcome},
            "attempts": {"claimed": len(att), "terminal": terminal, "by_state": by_state,
                         "infra_failures": infra, "infra_failure_rate": infra / terminal if terminal else None},
            "grading": {"graded_attempts": graded, "grader_errors": gerr,
                        "grader_error_rate": gerr / graded if graded else None},
            "lost_attempts": self._orphans(grace_s, batch_id),
        }

    def compare_graders(self, version_a: str, version_b: str, batch_id: str | None = None) -> dict:
        hashes = [e["spec_hash"] for e in self._episodes(batch_id)]
        marks = ",".join("?" * len(hashes)) or "NULL"
        rows = self.conn.execute(
            f"SELECT a.attempt_id, a.spec_hash, sa.status AS status_a, sa.score AS score_a, sa.passed AS passed_a, "
            f"sb.status AS status_b, sb.score AS score_b, sb.passed AS passed_b "
            f"FROM attempts a JOIN scores sa ON sa.attempt_id=a.attempt_id AND sa.grader_version=? "
            f"JOIN scores sb ON sb.attempt_id=a.attempt_id AND sb.grader_version=? "
            f"WHERE a.spec_hash IN ({marks}) ORDER BY a.attempt_id", [version_a, version_b, *hashes]).fetchall()
        flips = {"to_pass": 0, "to_fail": 0, "both_pass": 0, "both_fail": 0}
        out, unscored = [], 0
        for r in rows:
            d = dict(r)
            for k in ("passed_a", "passed_b"):
                d[k] = None if d[k] is None else bool(d[k])
            out.append(d)
            if d["status_a"] != "scored" or d["status_b"] != "scored":
                unscored += 1
                continue
            key = {(False, True): "to_pass", (True, False): "to_fail",
                   (True, True): "both_pass", (False, False): "both_fail"}[(d["passed_a"], d["passed_b"])]
            flips[key] += 1
        return {"version_a": version_a, "version_b": version_b, "batch_id": batch_id,
                "n_paired": len(out) - unscored, "n_unscored_pairs": unscored, "flips": flips, "rows": out}


def _split_sql(script: str) -> list[str]:
    """Split the schema into statements, keeping trigger bodies (BEGIN ... END;) whole."""
    stmts, buf, in_trigger = [], [], False
    for line in script.splitlines():
        if not line.strip():
            continue
        buf.append(line)
        up = line.strip().upper()
        if up.startswith("CREATE TRIGGER"):
            in_trigger = True
        if (in_trigger and up.endswith("END;")) or (not in_trigger and up.endswith(";")):
            stmts.append("\n".join(buf))
            buf, in_trigger = [], False
    if buf:
        raise LedgerError("unterminated statement in schema")
    return stmts
