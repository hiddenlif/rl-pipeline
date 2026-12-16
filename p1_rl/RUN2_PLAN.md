# GRPO run 2: decision rule, targets and stop limits

Written 2026-12-16, before the fresh ranking check was generated and before run 2. Approved by Kalif as part of the response to the Astra review. `tools/ranking_check.py` stores this file's sha256 when it generates answers and refuses to grade if the file has changed since.

## 1. Why the old temperature rule is replaced

- The 2026-11-23 rule said: stop if more than 50% of hard-negative groups have no passing answer. It fired at both temperatures (46/64 at 0.7, 49/64 at 0.9). That stop is on record and stands as the outcome of that rule.
- GRPO learns from the reward differences inside a group, so the question that matters is whether reward v2 puts better answers above worse ones in the same group. The old rule did not measure that.
- This rule was written after looking at the first probe's answers, where v2 ranked well. It is therefore tested on prompts that probe did not use.

## 2. Go or no-go for training

Sample: 64 train and 64 hard-negative prompts, none used in the first probe, seed 20261216. The SFT 3B adapter answers each 8 times at 0.7 and 0.9. Both temperatures use the same prompts. Train families only; no dev or held-out item.

A temperature clears the check only if all five hold:

1. **Spread.** At least 75% of groups have more than one v2 reward value, on train and on hard negatives.
2. **Passes rank first.** In groups with a passing answer, no failing answer scores higher than a passing one. A failing answer ties a passing one in at most 5% of those groups.
3. **Better failures rank higher.** In hard-negative groups with no passing answer, compare the top-reward answer (ties shared equally) with the group average. It has fewer false flags, fewer missed violations and the right revision more often. Each 95% interval, resampled by SOP family, excludes zero.
4. **The right revision is favoured.** In at least 80% of hard-negative groups that mix right and wrong revisions, the answers with the right revision have the higher average reward.
5. **Flagging still pays.** On hard-negative answers with the right revision, more than 50% of flags are correct. Below that, v2 would reward silence.

Decision: use 0.9 if it clears, which keeps the setting equal to run 1. Otherwise use 0.7 if it clears. Otherwise stop and report.

The share of groups with no passing answer is still reported. It is no longer a gate.

## 3. Stop limits during run 2

Read from `rollouts.jsonl` with `tools/watch_run.py`, over each block of 20 steps (640 answers). Stop the run if any block shows:

- more than 3.0 flags per record (run 1 passed this by step 30; SFT raises about 1.8 to 1.95);
- fewer than 50% of true violations caught (SFT catches 75% on train, 59% on hard negatives);
- more than 5% of answers unparsed.

If a limit is hit: stop, read traces, do not score held-out.

Checkpoints are scored on dev only. The held-out set is scored once, on the final adapter. No checkpoint is chosen by its held-out score.

## 4. What counts as success on held-out

300 items, greedy, frozen harness, paired against the SFT 3B checkpoint (71/300 passed, 349/557 flags correct, 349/525 violations caught). Exact counts are used, because the rounded 62.7% would fail the SFT checkpoint itself (62.657%).

**Improved** needs all four:
- at least 86/300 passes (+5 points);
- the 95% interval for the paired pass difference, resampled by SOP family (`tools/family_interval.py`), is above zero;
- flag precision of at least 349/557;
- at least 315/525 violations caught (60%).

Other outcomes, each reported by name. More than one can apply:
- **Over-flagging not fixed:** precision below 349/557.
- **Went quiet:** fewer than 315/525 caught. An answer set with no flags at all has no precision and counts as this.
- **Worse:** the family-level interval is wholly below zero.
- **Inconclusive:** none of the above and not improved. One run without a shown gain leaves the wider effect of RL open.

Also reported: false flags per record, records with at least one false flag (dev), items both pass, gained, lost and both fail, and every item SFT passed that run 2 fails.

## 5. Limits on what run 2 can show

- Reward and data change together. Run 2 against SFT or run 1 shows their combined effect. A third run with reward v2 and no hard negatives would separate them; decide after run 2.
- One training seed. The result describes that run.
- The 240 hard negatives are added to the 1,800 train items (2,040 prompts, one pass, 11.8% hard). They replace nothing. The 620 SFT demonstrations are a subset of the 1,800.
- v2 does not price the clause. A wrong clause with the right revision and flags would tie a full pass. It did not occur in the first probe (1,590 answers with the right revision, all with the right clause). Condition 2 watches for it.
