---
name: ledger-rules
description: Correctness rules for the Episode Runner attempt ledger. Use whenever writing, reviewing, or debugging the ledger, worker pool, retry logic, scoring writes, or the exporter in the episode pipeline project.
---

# Ledger rules

The ledger is the single source of truth for what ran and what it scored. Every other component is disposable; the ledger is not.

## Identity

- An episode spec is hashed (task ID, container image digest, seed, input bundle hash, model ID and revision, time budget, attempt policy). The hash is the episode's identity in every table, log line, and export.
- Every attempt gets its own attempt ID and its own row. A retry creates a new row under the same episode. A retry never overwrites, updates, or deletes the failed attempt's row.

## Attempt states

- Terminal states: completed, agent failure, timeout, crash, out of memory, unscored (grader failure).
- Infrastructure states (timeout, crash, out of memory) are recorded as infrastructure failures, never as agent results, and are reported as their own rate.
- An attempt that produced no output still gets a row with its state and cause. A missing row is a defect, not a cleanup.

## Scoring writes

- Scoring is idempotent: writing a score for the same attempt and the same grader version twice results in one score row. The second write returns the recorded score.
- A new grader version writes a new score row for the attempt. Scores from different grader versions coexist so they can be compared. Never update a score in place.
- Every score row records: attempt ID, score, grader version, grader hash, model ID and revision, container image digest, seed, spec hash, timestamp.

## Export

- The exporter reads the ledger only. It never scans output folders, worker directories, or logs to reconstruct results.
- Crashed and timed-out episodes appear in exports and reports as failures with their cause. They are never excluded from a denominator silently; if a report shows a cleaned figure, it shows the uncleaned figure beside it.

## Tests that must exist before the pool scales

- Double-write test: the same score written twice yields one row.
- Interrupted-write test: a write killed halfway leaves no partial row.
- Retry test: a failed attempt retried to success shows both rows, one failure and one success, counted once in episode-level results.
- Rescore test: a second grader version produces a comparison, not an overwrite.
