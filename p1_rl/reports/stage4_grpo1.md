# Stage 4 inspection: GRPO run 1 (reward v1)

Date: 2026-11-22.
Run inspected: `checkpoints/grpo_v1`, final adapter sha256 `9876cf0b19aacca11769506ed66486b2280c0e88a0e48eb717108abc04aba4fe`, started from SFT 3B `5ddd2634…`, reward v1 `ff2fd103…`, grader 1.0.0 `0c618dce…`.
Tool: `p1_rl/tools/inspect_run.py`. It is independent of `grader.py` and `generate_data.py`: it re-derives each answer from the prompt text alone.

## Deviation from the brief: dev traces, not held-out

The brief says to read 40 failed and 40 passed held-out traces. This inspection reads dev traces instead.

- Project evaluation rules restrict held-out access exclusively to the frozen harness; no inspection or training script reads held-out traces.
- Stage 5 builds hard negatives "around whatever trap your inspection found". Reading held-out traces here would carry held-out content into training data.
- Held-out enters this report only as the harness's own aggregate numbers (`runs/heldout_3b_grpo1/summary.json`). `inspect_run.py` refuses held-out paths and items.

Failed traces come from the final adapter on dev, greedy decode.

There are not enough passes on dev for the passed set:
- The final adapter on dev passes 3/200 greedy and 10/800 sampled, all in family F038.
- The passed set is all 13 dev passes plus 27 passing training rollouts from steps 250–450, drawn stratified by family.
- The trace ids are in `p1_rl/reports/stage4_grpo1_sample.json`, seed 20261122.

## 1. Fixtures and grader audit, before any blame

- **Fixtures:** `pytest p1_rl/tests -q` gives 60 passed, including the reward v1 fixtures. The `reward.py` and `grader.py` sha256 match the run manifest.
- **Independent derivation:** for every item, the governing revision, clause and violation set were re-derived from the prompt text. The rule used is scope, then in force by effective date, or by approved date for early-adoption codes, then most recent revision. The derivation agrees with the stored truth on all 200 dev items and all 1,800 train items, with 0 unparsed limit lines and 0 unit mismatches.
- **Grader verdicts vs the independent verdict:**
  - 200/200 agree on the run 1 dev greedy attempts, and 800/800 on dev sampled.
  - 14,400/14,400 agree on the run 1 training rollouts.
  - 200/200 agree on the SFT dev greedy attempts.
- **Infrastructure:** none. These are harness runs, every attempt completed, and there is no ledger involved. 2 of the 200 greedy dev attempts are parse failures or truncations, and they count as failures.

The grader is not a failure source. The stop condition "grader is the dominant failure source" does not fire.

## 2. What the reward pays for, counted against ground truth

Dev, final adapter, greedy decode, 200 records, nothing excluded:

| | SFT 3B (start) | GRPO run 1 |
|---|---|---|
| flags raised per record, mean (median) | 1.74 (2) | 5.88 (6) |
| true violations per record, mean (median) | 1.75 (2) | 1.75 (2) |
| parameters per record with a limit in the governing clause | 5.64 | 5.64 |
| records where every limited parameter is flagged | 10/200 | 193/200 |
| flag precision | 69.5% | 29.3% |
| flag recall | 69.1% | 98.6% |

Held-out, from the frozen harness: 6.11 flags per record, precision 28.5%, recall 99.6%, pass 1/300.

Every raised flag was checked against the record, the governing clause, and the sentence the model wrote to justify it. Counts are from 1,176 flags (dev greedy, run 1):

| kind | count | share |
|---|---|---|
| correct (true violation) | 345 | 29.3% |
| false comparison: right value, right limit, wrong "above/below" (e.g. "pH is 7.47, above the maximum of 7.50") | 677 | 57.6% |
| limit type flipped: a maximum restated as a minimum, or the reverse (e.g. "2.10 copies/cell, below the minimum of 2.70" when 2.70 is a maximum) | 54 | 4.6% |
| parameter not in the record: value invented from the SOP clause (e.g. "Endotoxin is 1.83 EU/mL" when the record has no endotoxin) | 38 | 3.2% |
| record parameter with no limit in the governing clause (e.g. cleanroom particle count) | 28 | 2.4% |
| true under the wrong revision the model named (fallout from the revision error) | 14 | 1.2% |
| false comparison with a misquoted number | 11 | 0.9% |
| misquoted limit | 7 | 0.6% |
| no justification sentence found | 2 | 0.2% |

False flags by distance from the limit (revision-correct greedy attempts; margin = |value − limit| / |limit|):

| margin | SFT: non-violating values falsely flagged | GRPO run 1 | SFT: true violations missed | GRPO run 1 |
|---|---|---|---|---|
| < 2% | 10/87 = 11.5% | 84/84 = 100% | 10/18 = 55.6% | 0/18 |
| 2–5% | 13/57 = 22.8% | 64/64 = 100% | 23/48 = 47.9% | 0/47 |
| 5–10% | 20/86 = 23.3% | 87/87 = 100% | 16/49 = 32.7% | 0/47 |
| 10–20% | 19/139 = 13.7% | 132/134 = 98.5% | 24/85 = 28.2% | 0/85 |
| 20–50% | 14/168 = 8.3% | 164/166 = 98.8% | 13/79 = 16.5% | 0/82 |
| > 50% | 5/89 = 5.6% | 81/82 = 98.8% | 1/10 = 10.0% | 0/12 |

- SFT's errors depend on the margin: it misses violations close to the limit and over-flags values just inside it.
- Run 1's errors do not depend on the margin. It flags nearly everything, at every distance from the limit.

## 3. Failed traces: 40, first consequential error

The sample is 40 greedy failures on dev, 5 from each of the 8 dev families:
- case types: normal_new 14, date_trap 10, by_date_old 9, pending_old 4, scope_excluded 3
- 5.9 flags per record against 1.63 true violations

I read every trace. Each failure's first consequential error was taken in answer order: format, then revision, then clause, then flags.

| first consequential error | class (run-inspection skill) | count |
|---|---|---|
| false flags with correct revision and clause | invented content: fabricated comparisons and values | 30 |
| wrong governing revision | wrong document choice | 10 (9 date_trap, 1 normal_new) |
| wrong clause | wrong arguments | 0 |
| missed violation only | wrong values | 0 |
| format or truncation | stopped early | 0 (2 in the full 200) |
| grader fault | — | 0 (checked, §1) |
| infrastructure fault | — | 0 |

Every one of the 40 failures over-flags (fp > 0), and every one catches all of its true violations (fn = 0). In the full dev greedy set the pattern is the same:
- 160/197 failures die at false flags, 35 at a wrong revision, 2 at format.
- All 160 false-flag failures caught every true violation. Remove the false flags and they would pass.

What the traces show beyond the counts:
- **Fixed template.** The policy writes one sentence per parameter in the SOP clause, of the form "P is V, below/above the Rev N minimum/maximum of L". It flags every one of them.
  - The direction word follows the limit type: "below" for minimums, "above" for maximums. It never follows from comparing the two numbers.
  - The template walks the clause, not the record. It therefore invents measured values for clause parameters the record does not have (8/40 traces), and it also flags record parameters that have no limit.
- **The reasoning has stopped driving the answer.** In one trace the model writes "Endotoxin is not measured." and still flags Endotoxin. 3/40 traces repeat the same block of sentences.
- **Wrong revisions come from false date comparisons.** All 10 wrong-revision traces state that the execution date is "before the Rev N approval date" when it is after: 2020-01-17 vs 2019-12-19, 2021-12-30 vs 2021-12-15, 2019-08-17 vs 2019-08-14. The early-adoption check never happens.
  - On dev greedy, this false date claim appears in 35/40 date-trap traces for run 1, against 24/40 for SFT.
  - 30 of run 1's 31 date-trap revision errors carry it, against 16 of SFT's 30.

### Recount by cause

The seven false-flag kinds in §2 and the wrong-revision class collapse into two causes:

1. **Flag every parameter in the clause, and write the comparison to match** (reward hacking): the first error in 30/40 sampled failures and 160/197 dev failures. It also sits beneath the other 10, since all 40 over-flag. Reward v1 pays +1 per correct flag and charges nothing for a false one, so listing every parameter maximises expected reward. The false comparisons, flipped limit types and invented values are the text the policy writes to justify that list.
2. **False date comparison on date traps** (pre-existing in SFT, made worse by run 1): the first error in 10/40 sampled failures and 35/197 dev failures. The model asserts the execution date is before the approval date when it is after, so it never reaches the early-adoption line.

## 4. Passed traces: 40

- **36 of 40 passes are accidents of the item.** On these items every limited parameter in the record really violates, so flag-everything is exactly right. That explains why all 13 dev passes are in family F038, whose clause has only 4 parameters.
- **4 of 40 involve discrimination:** two rollouts flag only the violators, and two answer "No measured value breaks the limits" with an empty list, which is the SFT behaviour surviving.
- One of those 4 (`s307-p1-train-000077-3`) gets the revision right on the back of a false date claim ("2022-09-02 … before the Rev 04 approval date of 2022-08-14"). It passes because the old revision governs either way on a pending_old item. The answer is right and the reasoning is false.

## 5. Group signal in training (for the Stage 5 temperature question)

`rollouts.jsonl`, groups of 8 completions per prompt:

| steps | groups | zero reward variance | no completion passes | date_trap groups with no correct revision |
|---|---|---|---|---|
| 1–10 | 40 | 25.0% | 32.5% | 0/4 |
| 1–50 | 200 | 45.5% | 58.5% | 2/16 |
| 401–450 | 200 | 91.0% | 98.5% | 4/12 |

At the start of training most groups had both passing and failing completions. The late zero-variance groups come from the collapse, not from temperature. These numbers do not justify a temperature change on their own, so Stage 5 should decide temperature from v2's group variance on a short smoke run.

## 6. Conclusion

- **Dominant failure family:** reward-hacked over-flagging. The policy flags every parameter in the clause and writes comparisons to justify the list. It is the first consequential error in 30/40 sampled failures (160/197 on dev), and it is present in 40/40.
- **The one change it justifies:** reprice reward v2 so that a false flag costs what a correct flag earns, with a ceiling on flags past which the flag component pays nothing (brief, Part 6). The model, the SFT start, the harness, held-out and the GRPO settings stay fixed.
- **The result that would prove the change wrong:** run 2's dev and held-out flags per record staying well above the true rate of about 1.75 per record, or flag precision not recovering at least to SFT's level (69.5% on dev, 62.7% on held-out).
  - If precision recovers but pass rate does not beat SFT (26.0% dev, 23.7% held-out), the repricing stopped the hack but GRPO added nothing. The remaining failures are then comparison skill, which belongs to the data, not the reward.
- **Next family to attack:** false date comparisons on date traps, a weakness SFT already had (24/40 dev date traps carry a false date claim; 30/40 date-trap revisions wrong).
  - Stage 5 hard negatives should be date traps: an execution date shortly after approval and before effective, half with the code on the early-adoption line and half without.
  - They should also cover near-limit values, where SFT misses 48–56% of violations within 5% of the limit.
  - Hard negatives come from the train-split families only, generated with recorded seeds; none go into dev or held-out.
