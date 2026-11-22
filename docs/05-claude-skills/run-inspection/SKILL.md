---
name: run-inspection
description: Checklist for inspecting finished runs in the Qwen RL project and the episode pipeline. Use when reading traces after a training run or evaluation batch, classifying failures, or writing any comparison between two runs or checkpoints.
---

# Run inspection

## Sample

- Read at least 40 failed and 40 passed traces before drawing any conclusion about a run. Conclusions from a handful of traces are anecdotes.
- Mix the sample across task families and document families. A sample drawn from one family describes that family.

## Classify each failure

- Find the first consequential error: the earliest step after which success was no longer possible. Later errors are usually fallout; record the first one as the cause.
- Assign one class per failure: wrong tool or document choice, wrong arguments or values, invented content, stopped early, looped, grader fault, infrastructure fault.
- Grader fault and infrastructure fault are checked, not assumed: run the fixtures, and read the attempt's ledger state, before classifying.
- After classifying, recount the taxonomy by cause. Several symptom classes often collapse into one cause; report the cause counts.

## Count what the reward pays for

- For any scored behavior, count occurrences against ground truth (for example flags raised per record against true violations). Averages hide farming; per-item counts show it.
- Report precision beside recall for any flagging or detection behavior. One without the other supports no conclusion.

## Comparisons

- Two runs are compared on the same items, paired. Report flips to pass and flips to fail, the net change, and an interval. Two independent percentages from different item sets support no claim.
- Run a regression check on items the earlier version already passed. New failures there are reported by name and family, not folded into the net.
- State the denominator for every figure, and state what was excluded and why. Crashed and missing runs are counted and shown, per the ledger rules.

## Write-up

- Close every inspection with: the dominant failure family, the one change it justifies, the result that would prove the change wrong, and the next family you would attack after it.
- Record the inspection in the project log the same day, with the trace sample size and the taxonomy counts.
