# Attempt ledger: specification

Owner: Opus. Implementation: `p2_pipeline/ledger.py`. Tests: `p2_pipeline/tests/test_ledger.py`.
Rules this enforces: `docs/02-episode-pipeline-brief.md` §2, the `ledger-rules` skill, and CLAUDE.md "Ledger rules".

## 1. Design in one paragraph

The ledger is a SQLite file that is append-only. Every fact is one inserted row and no row is ever updated or deleted; triggers make UPDATE and DELETE on every table fail. An attempt's life is therefore not a row whose `state` column changes, it is a sequence of inserts: a **claim** row when a worker takes the attempt, then at most one **result** row when the attempt ends, then one **score** row per grader version. "Running" is not stored; it is the absence of a result row. The first result written for an attempt wins; a second one is refused. Everything the exporter and reports need (episode outcomes, rates, denominators) is derived by query from these rows.

## 2. Identity

- **Episode spec** (the contract in), a JSON object with exactly these keys:
  - `task_id` (str), `input_bundle_hash` (str, `sha256:<64 hex>`)
  - `image_digest` (str, `sha256:<64 hex>`): the worker container image
  - `model_id` (str), `model_revision` (str), `adapter_sha256` (str or null), `scaffold_version` (str)
  - `seed` (int), `params` (object: decode settings or other task parameters; may be `{}`)
  - `time_budget_s` (number > 0)
  - `attempt_policy`: `{"max_attempts": int >= 1, "retry_on": [states]}`, where `retry_on` is a subset of the infrastructure states (§3). Default policy: `{"max_attempts": 3, "retry_on": ["timeout", "crash", "oom"]}`.
- **spec_hash** = `sha256` of the canonical JSON (`sort_keys=True`, separators `(",", ":")`, `ensure_ascii=False`) of the spec. It is the episode's identity everywhere. Registering the same spec twice is a no-op that returns the same hash.
- **attempt_id** = `att-<spec_hash[:16]>-<attempt_number:02d>`. Deterministic, so two workers racing to claim the same attempt collide on the primary key instead of creating two attempts. `UNIQUE(spec_hash, attempt_number)` backs it.
- **Batches** group episodes for a run (`batches`, `batch_members`). An episode may belong to several batches; its attempts belong to the episode, not the batch.

## 3. States

Result states, written once by the worker or the reconciler:

| state | meaning | class | scorable |
|---|---|---|---|
| `completed` | container exited 0 inside the budget | ran | yes |
| `agent_error` | container exited non-zero inside the budget, not OOM-killed (the agent itself failed) | ran | yes (empty or bad output grades as a fail) |
| `timeout` | budget exceeded; worker killed the container | infrastructure | no |
| `oom` | container OOM-killed | infrastructure | no |
| `crash` | docker/worker error, worker died, or orphaned (no result by deadline + grace) | infrastructure | no |

Worker classification of non-zero exits (`p2_pipeline/worker.py`, accepted by Opus 2026-11-22): a non-zero exit is `agent_error` except exit 75 (the agent reports its model endpoint unreachable or erroring) and exit 137/143 with no OOM and no kill by the worker (the container was killed from outside). Those are `crash`, because they are infrastructure events; counting them as agent failures would inflate the agent failure rate. An `agent_error` with no valid output gets a worker-written placeholder output (empty completion plus a note) so it is graded as a fail instead of vanishing.

Score status, written once per (attempt, grader version): `scored` (with `score` float and `passed` bool) or `grader_error` (the verifier itself failed; `score` and `passed` are null; `details.error` says why).

Derived **episode outcome** for a grader version, from the episode's final attempt (highest attempt number):

| outcome | condition |
|---|---|
| `not_started` | the episode has no attempt yet |
| `in_flight` | an attempt has a claim row and no result row |
| `retry_pending` | final result is in `retry_on` and attempts used < `max_attempts` |
| `infra_failure` | final result is an infrastructure state and no retry remains |
| `ungraded` | final result is scorable and has no score row for this grader version |
| `unscored` | final attempt's score row for this version is `grader_error` |
| `pass` | scored and `passed` |
| `agent_failure` | scored and not `passed` |

Each episode is counted exactly once, by its final attempt. Earlier failed attempts stay visible as attempts and count in attempt-level rates, never as extra episodes.

## 4. Operations and their guarantees

All writes run in `BEGIN IMMEDIATE` transactions. The database runs in WAL mode with foreign keys on.

- `register_episode(spec) -> spec_hash`: validates the spec strictly (unknown or missing keys, wrong types, bad digests, `retry_on` outside infrastructure states are errors).
- `create_batch(label, spec_hashes) -> batch_id`.
- `claim_attempt(spec_hash, worker_id) -> Attempt | None`. Returns None, writing nothing, when the episode has an attempt in flight, its final result is not retryable, or `max_attempts` are used. Otherwise inserts attempt `n+1` with `started_at` and `deadline_at = started_at + time_budget_s`.
- `record_result(attempt_id, state, exit_code=None, cause=None, output_path=None, output_sha256=None) -> (written, row)`. First write wins. A second call returns `(False, existing_row)` if it matches the recorded row, and raises `ResultConflict` if it differs. Scorable states require `output_path` and `output_sha256`. Infrastructure states require `cause`.
- `reconcile_orphans(grace_s) -> [attempt_id]`: for every claim with no result whose `deadline_at + grace_s` has passed, writes a `crash` result with cause `orphaned: no result by deadline+grace`. If the worker reports later, its write is refused, so the attempt is recorded once, as the crash.
- `record_score(attempt_id, grader_version, grader_hash, status, score=None, passed=None, details=None) -> (written, row)`:
  - Refuses (`NotScorable`) unless the attempt has a result row in a scorable state. This is the offline-grading rule: no score before the attempt's process has exited.
  - Idempotent per (attempt, grader version): a repeat with identical content returns `(False, recorded_row)`. A repeat with different content raises `ScoreConflict`, because the grader is non-deterministic, or was changed without a version bump.
  - Grader versions are registered in `graders(version, hash)` on first use. The same version with a different hash raises `GraderVersionError`, anywhere in the ledger.
  - A new grader version inserts a new row beside the old one; nothing is overwritten.
  - Provenance (`spec_hash`, `model_id`, `model_revision`, `adapter_sha256`, `image_digest`, `seed`, `scaffold_version`) is copied into the score row from the episode inside the same transaction, never taken from the caller.
- `episode_outcomes(grader_version, batch_id=None) -> [dict]` and `report(grader_version, batch_id=None) -> dict`:
  - The report counts episode outcomes with the full denominator: every episode in the batch, nothing dropped.
  - Attempt-level rates: infrastructure failures / terminal attempts, by state; grader errors / scored-or-errored attempts.
  - It lists lost attempts: claims with no result past deadline + grace.
- `compare_graders(version_a, version_b, batch_id=None)`: per attempt that has both scores, the two scores side by side, plus a pass/fail flip table.

## 5. Tests that must pass before the pool scales

From the ledger-rules skill, plus the guards that make them meaningful:

1. **Double write:** the same score written twice yields one row; the second call returns the recorded score.
2. **Interrupted write:** a process SIGKILLed inside a write transaction, after the insert and before the commit, leaves no row, and `PRAGMA integrity_check` is `ok`. Covered for a score write and a result write.
3. **Retry:** a `crash` then a `completed` attempt on one episode shows two attempt rows. The episode is counted once, with outcome from the second attempt, and the infrastructure rate counts the crash.
4. **Rescore:** grader v2 on scored attempts adds rows. v1 rows are unchanged, and `compare_graders` returns both.

Plus: UPDATE and DELETE fail on every table; racing claims yield distinct attempt numbers and no duplicates; an orphaned attempt gets exactly one result and a late worker write is refused; no retry after a success or past `max_attempts`; a score on an unfinished or infrastructure-failed attempt is refused; the same grader version with a different hash is refused; provenance is copied from the episode.

## 6. Out of scope here

The worker, pool, grader service, and exporter (Stages 2–5) call this API. They never write SQL against the ledger file themselves, and the exporter reads only through `episode_outcomes`, `report`, and plain SELECTs.
