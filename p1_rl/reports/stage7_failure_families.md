# The failure we fixed and the one to attack next

Project 1, one page. Full evidence: `stage4_grpo1.md` and `stage6_grpo2.md`.

## The task

The model reads a batch record and two revisions of an SOP. It decides which revision governs, then flags every measured value that breaks that revision's limits. An answer passes only if everything is right. All data is synthetic.

## Fixed: flagging everything

**What happened.** After RL run 1, the model flagged nearly every parameter: 1,834 flags on 300 held-out records that had 525 violations. It passed 1 of 300. SFT had passed 71.

**Why.** Reward v1 paid +1 for each correct flag and charged nothing for a false one. Flagging everything earned the most. The grader was checked first. It agreed with an independent derivation on all 14,400 training answers.

**The change.** Reward v2 charges 1 for each false flag and pays nothing for flags once an answer raises more than four. Training also gained 240 hard items.

**The result on the same 300 held-out records.**

| | SFT | run 1 | run 2 |
|---|---|---|---|
| passed | 71 | 1 | 91 |
| correct flags | 349/557 | 523/1,834 | 325/373 |
| violations caught | 349/525 | 523/525 | 325/525 |

The recovery from run 1 is clear: +30.0 points, 95% interval +25.3 to +34.7. The gain over SFT is +6.7 points, with an interval of 0.0 to +13.3. The rule set in advance needed that interval above zero, so the gain over SFT is inconclusive.

## Next: comparisons the model states but does not do

**What happens.** Run 2 picks the newer SOP revision almost every time the dates are close. On dev it is right on 40 of 40 date traps and 0 of 20 pending cases, the mirror image. In every one of those 60 answers it claims the record was executed after a date that was still in the future. It also misses 41 of 65 violations that sit within 5% of the limit, usually with no comparison written.

**Why.** The SFT demonstrations show a comparison only for values that break a limit. The model learned to state conclusions. RL then rewarded whichever guess paid more often.

**The change.** Write new demonstrations that carry out every comparison, dates first, then each value. Keep reward v2.

**What would prove it wrong.** On dev, near-limit misses stay around half, or pending cases still fall below SFT's 14 of 20 after RL.

**What else the next run needs.** A stop limit on the right revision for each case type. Run 2's limits did not watch it.
