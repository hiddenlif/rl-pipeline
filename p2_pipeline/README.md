# Project 2: episode pipeline

Runs model attempts in containers, grades them after they exit and records every one. Results are in the [run report](reports/stage6_scale_run.md).

| File | What it does |
|:--|:--|
| [`LEDGER_SPEC.md`](LEDGER_SPEC.md), [`ledger.py`](ledger.py) | The record of what ran and what it scored. Rows are added, never changed |
| [`worker.py`](worker.py), [`pool.py`](pool.py) | One container per attempt, run in parallel, with retries as new rows |
| [`grader_service.py`](grader_service.py) | Scores finished attempts. Scoring twice gives one row |
| [`EXPORT_SPEC.md`](EXPORT_SPEC.md), [`export.py`](export.py) | Training data and reports, written from the ledger alone |
| [`scale_run.py`](scale_run.py) | Speed test and the 200-attempt run |
| [`tests/test_failure_injection.py`](tests/test_failure_injection.py) | Kills pools, graders and containers, then checks the count |

Crashes, timeouts and memory failures stay in every denominator under their own name.
