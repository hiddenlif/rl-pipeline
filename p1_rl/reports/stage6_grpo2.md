# Stage 6: GRPO run 2 compared with SFT and run 1

Author: Claude Opus.
Run: `checkpoints/grpo_v2`, 510 steps, final adapter sha256 `b96c8137…`, started from SFT 3B `5ddd2634…`. Reward v2 `e788900c…`, grader 1.0.0 `0c618dce…`, frozen harness 1.1.0.
Rule: `p1_rl/RUN2_PLAN.md`, sha256 `4254ef01…`, fixed before training.
Sources: `runs/heldout_3b_grpo2/`, `runs/dev_3b_grpo2_s*/`, `checkpoints/grpo_v2/rollouts.jsonl`.

## 1. Outcome: inconclusive

Run 2 passes 91 of 300 held-out items. SFT passes 71. The plan required four things before calling that an improvement. Three were met.

| condition | needed | run 2 | met |
|---|---|---|---|
| passes | at least 86/300 | 91/300 | yes |
| 95% interval of the gain, resampled by SOP family | above zero | 0.0 to +13.3 points | **no** |
| correct flags | at least 349/557 (62.66%) | 325/373 (87.1%) | yes |
| violations caught | at least 315/525 | 325/525 | yes |

- The miss is as small as it can be. The lower bound is exactly zero. Across all possible resamples of the 12 families, 2.73% show no gain or a loss. The cutoff is 2.5%.
- Seven families went up, one was flat, four went down.
- Resampling items in place of families gives +0.7 to +12.7 points, with McNemar p = 0.038. The plan named the family interval because items in one family share an SOP, so that one decides.
- "Over-flagging not fixed", "went quiet" and "worse" do not apply.

Run 2 against run 1 is clear: +90 items, +30.0 points, family interval +25.3 to +34.7, all 12 families up.

## 2. Held-out results

300 items, one greedy answer each, nothing excluded. pass^4 counts items where all four sampled answers pass.

| | base 3B | SFT | run 1 | run 2 |
|---|---|---|---|---|
| items passed | 36/300 (12.0%) | 71/300 (23.7%) | 1/300 (0.3%) | 91/300 (30.3%) |
| flags that were correct | 197/378 (52.1%) | 349/557 (62.7%) | 523/1,834 (28.5%) | 325/373 (87.1%) |
| violations caught | 197/525 (37.5%) | 349/525 (66.5%) | 523/525 (99.6%) | 325/525 (61.9%) |
| false flags per record | 181/300 (0.60) | 208/300 (0.69) | 1,311/300 (4.37) | 48/300 (0.16) |
| right revision | 188/300 (62.7%) | 261/300 (87.0%) | 234/300 (78.0%) | 230/300 (76.7%) |
| pass^4 | 4/300 (1.3%) | 45/300 (15.0%) | 0/300 (0.0%) | 89/300 (29.7%) |

Paired on the same 300 items:

| | both pass | gained | lost | both fail | net |
|---|---|---|---|---|---|
| SFT vs base | 12 | 59 | 24 | 205 | +35 |
| run 1 vs SFT | 0 | 1 | 71 | 228 | -70 |
| run 2 vs run 1 | 0 | 91 | 1 | 208 | +90 |
| run 2 vs SFT | 39 | 52 | 32 | 177 | +20 |

pass^4 nearly doubled against SFT: +14.7 points, item interval +9.0 to +20.3. Part of that is lost variety. Run 2 gives almost the same answer every time, so an item it passes once it passes four times.

## 3. Where the 20 items came from

Items passed on held-out, by case type:

| case type | revision that governs | items | SFT | run 2 | net | right revision, SFT to run 2 |
|---|---|---|---|---|---|---|
| normal | new | 120 | 31 | 52 | +21 | 119 to 120 |
| date trap | new, by early adoption | 60 | 13 | 25 | +12 | 33 to 60 |
| old by date | old | 75 | 17 | 11 | -6 | 73 to 39 |
| pending | old | 30 | 7 | 0 | -7 | 22 to 0 |
| scope excluded | old | 15 | 3 | 3 | 0 | 14 to 11 |

- **The gain on normal items comes from better flags.** Both models already pick the right revision there. On dev answers with the right revision, wrong calls (false flags plus misses) fell from 168 of 915 values checked to 126 of 854.
- **The gain on date traps is a shortcut.** Run 2 picks the newer revision whenever the two are close. That is right on date traps and wrong on the mirror cases.
- Where the old revision governs, passes fell from 27 to 14 of 120 items.

## 4. The failure we set out to fix

False flags are fixed.

| | SFT | run 1 | run 2 |
|---|---|---|---|
| dev flags that were correct | 242/348 (69.5%) | 345/1,176 (29.3%) | 205/233 (88.0%) |
| dev records with a false flag | 83/200 | 195/200 | 28/200 |
| dev records with every limited parameter flagged | 10/200 | 193/200 | 2/200 |

Stage 4 named the result that would have proved the repricing wrong: flags per record well above 1.75, or precision below SFT. Neither happened. Run 2 raises 1.24 flags per held-out record.

The cost is missed violations. Run 2 caught 24 fewer than SFT on held-out. On dev it left the flag list empty on 32 records that had violations, against 22 for SFT.

## 5. The new failure: the newer revision always wins

Right revision on dev, final adapter: date traps 40/40, pending 0/20, old by date 20/50. SFT had 10/40, 14/20 and 50/50.

- **The reasoning is false even when the answer is right.** All 40 date-trap answers claim the record was executed after the new revision took effect. None was. All 18 date-trap passes rest on that claim.
- **The early-adoption rule is gone.** SFT mentioned it in 28 of 200 dev answers. Run 2 mentions it in none.
- **It grew in two steps during training.** Pending cases fell from 112/152 right in steps 1-50 to 29/136 in steps 51-100. Old-by-date cases stayed at 87% or better in every block until step 400, then fell to 338/624 in the last 60 steps.
- **The likely cause is the mix of cases.** In the window between approval and effective date, 264 training items follow the new revision and 186 follow the old one. SFT could not tell them apart, so always choosing the new one earns more. The hard items added for run 2 have the same tilt: 120 date traps to 60 pending. I have not tested this.
- **Loss of variety then locked it in.** In steps 451-510, all 8 answers were identical in 151 of 240 groups. Identical answers get identical rewards, so nothing pushes the model back.
- **My stop limits missed it.** They watched flags, violations caught and parsing. They did not watch the revision.

I logged this finding and a prediction in `PROJECT-LOG.md` before any score existed. Dev agrees with it: the final adapter passes 58/200, step 400 passes 74/200 and SFT passes 52/200.

Step 400 was not scored on held-out. The plan fixed the final adapter in advance, so choosing step 400 now would be picking the winner after seeing the results.

## 6. Dev checkpoints

200 items, greedy.

| step | passed | correct flags | violations caught (of 350) | right revision: date trap /40, pending /20, old by date /50 |
|---|---|---|---|---|
| SFT | 52 | 242/348 | 242 | 10, 14, 50 |
| 50 | 58 | 176/201 | 176 | 32, 2, 50 |
| 100 | 66 | 216/253 | 216 | 35, 3, 49 |
| 150 | 65 | 200/231 | 200 | 40, 1, 46 |
| 200 | 67 | 220/253 | 220 | 38, 1, 49 |
| 250 | 66 | 232/273 | 232 | 31, 2, 50 |
| 300 | 70 | 203/222 | 203 | 38, 0, 49 |
| 350 | 66 | 202/220 | 202 | 36, 1, 50 |
| 400 | 74 | 210/234 | 210 | 38, 0, 45 |
| 450 | 61 | 262/351 | 262 | 40, 0, 33 |
| 500 | 66 | 218/253 | 218 | 40, 0, 23 |
| 510 (final) | 58 | 205/233 | 205 | 40, 0, 20 |

## 7. Inspection

**Grader first.** Fixtures pass (103 tests). An independent derivation from the prompt text agrees with the grader on 200/200 dev answers and 16,320/16,320 training answers. The grader is not a failure source. There were no infrastructure failures.

**Sample.** I read 40 failed and 40 passed dev answers from the final adapter, 5 of each from all 8 dev families, seed 20261216. Ids are in `stage6_grpo2_sample.json`. The passed set includes sampled answers, so some items repeat. Held-out answers were not read.

First error that made success impossible, all dev failures:

| first error | SFT (148 failures) | run 2 (142 failures) |
|---|---|---|
| missed violation | 46 | 74 |
| wrong revision | 36 | 50 |
| false flag | 66 | 18 |

What the answers show:
- **Missed violations sit near the limit.** With the right revision, run 2 misses 41 of 65 violations within 5% of the limit and 13 of 88 beyond 20%. SFT misses 33 of 66 and 14 of 89.
- **The model never shows its checks.** It writes a sentence only for values it flags. Records with misses often end with "No measured value breaks the limits", with no comparison written.
- **11 of the 40 passing answers rest on a false date claim:** 10 date traps and 1 old-by-date item.

**By cause.** Missed violations, false flags and wrong revisions share one root. The model states a comparison between two numbers or two dates without doing it. Reward v2 changed which way it guesses on flags. It improved the comparison only a little, from 18% of calls wrong to 15%.

## 8. Regressions

Run 2 fails 32 of the 71 items SFT passed on held-out: 22 are old-by-date or pending. Ids as listed by the harness:

| case type | count | items (p1-heldout-), by family |
|---|---|---|
| old by date | 15 | F005 000079; F006 000046, 000143; F014 000011, 000243; F015 000121; F021 000111, 000142; F026 000219; F027 000010, 000034, 000045, 000218; F033 000012, 000076 |
| pending | 7 | F006 000021; F014 000093; F015 000231; F023 000003; F026 000173; F027 000177; F052 000052 |
| normal | 7 | F006 000059, 000171; F014 000078; F023 000281; F027 000276; F033 000138; F036 000148 |
| date trap | 2 | F021 000187; F033 000255 |
| scope excluded | 1 | F021 000212 |

## 9. What to change next

**One change: new SFT demonstrations that write out every comparison.** Each demonstration compares the record date with both revision dates, checks the early-adoption list, then states each measured value against its limit, including the ones that pass. Train SFT on those, then rerun GRPO with reward v2 unchanged.

This would prove the change wrong, measured on dev:
- misses within 5% of the limit stay near SFT's 33/66, or
- pending cases still fall below SFT's 14/20 on the right revision after RL.

Any next run also needs two guards set in advance: a stop limit on the right revision for each case type, plus a rule for picking the checkpoint on dev.

I do not recommend a third run with reward v2 and no hard items. It would separate the effect of the reward from the effect of the data, but both runs would still start from a model that states comparisons without doing them.

## 10. Limits

- One training seed. The result describes this run.
- Reward and data changed together, so their effects cannot be separated.
- The task, the answer key and the independent check were all written by Claude. A shared misreading of the task would not show.
- The held-out set has now been scored for base, SFT, run 1 and run 2 on the 3B model. Its value as unseen data drops with each new run compared against it.
