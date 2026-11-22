# Mock project: end-to-end fine-tune and RL run, told as one story

Built 2026-11-21. This is a MOCK project: a realistic example assembled for practice, not a record of work Kalif did. Every number in it is invented. Say "for example" when you use it aloud, and do not put it on a resume or present it as a completed engagement.

## The one-paragraph version (90-second answer shape)

"For example: I took Qwen2.5-7B-Instruct, an open model, and trained it to work a document-triage task: given a batch record and two SOP revisions, decide which revision governs and flag any value in the record that breaks the governing limit. I started with supervised fine-tuning on expert demonstrations, then ran GRPO with a verifiable reward, because the answer can be checked by a program: right revision, right flags, no invented values. The first RL run raised the training score while held-out performance barely moved, and reading the failures showed the policy had learned to flag almost everything, which farmed partial credit from the reward. I changed the reward so a false flag cost as much as a missed one, added hard negatives to training, and reran. On held-out tasks the fine-tuned model went from 54 percent to 71 percent passing, and pass^4, solving every one of four attempts, went from 31 to 52 percent, with no new failures on the cases the base model already passed."

## Setup

- **Model:** Qwen2.5-7B-Instruct, open weights, small enough to train and rerun on one node so the experiment loop stays fast.
- **Task:** document triage for cell therapy batch records. Each item gives the agent a batch record, the current SOP revision, and a superseded revision. It must name the governing revision, cite the clause, and flag record values that break the limits in that clause.
- **Why this task:** correctness is checkable by a program against a generated ground truth, which is what makes a verifiable reward possible. Judgment-only tasks would need a reward model, and then you spend half the project validating the judge.
- **Data:** 1,800 training items generated from seeded templates with known answers, split by document family so no family appears on both sides. 300 held-out items from families the training never saw. 200 development items for tuning between runs.
- **SFT stage:** 620 expert-style demonstrations with short reasoning traces ending in the structured answer. Purpose: teach the output format and the citation habit before RL starts, so RL spends its budget on decisions, not formatting.

## Run 1: SFT, then GRPO with verifiable rewards

- **Method:** GRPO (group relative policy optimization). For each item the policy samples a group of 8 answers; the reward is programmatic: +1 for the correct governing revision, +1 per correctly flagged value, and the group-relative advantage pushes the policy toward the better answers in its own group. No reward model, no human in the loop during the run.
- **Settings held fixed:** temperature 0.9 for sampling during training, 0.2 for evaluation; same harness, same grader, same held-out set for every checkpoint comparison.
- **Result:** SFT alone took held-out pass rate from 41 percent (base model) to 54 percent. GRPO run 1 pushed the training reward up steadily, but held-out passes only reached 57 percent, and the interval on 300 items is wide enough that the gain over SFT was not settled.

## Inspection: what the failures said

Reading 40 failed and 40 passed held-out traces showed three things:

1. **Reward hacking.** The policy flagged a median of 9 values per record against a true average of 2. The reward paid for each correct flag and charged nothing for false ones, so over-flagging was free partial credit. Training reward rose while real precision collapsed: of all flags raised, only about 1 in 5 was a real violation.
2. **First consequential error pattern.** On most genuine failures the run died at the first step: the agent picked the superseded revision because the record's internal date sat closer to the old revision's effective date. Everything after that was fallout, correctly reasoned from the wrong document.
3. **A grader gap, not a model gap.** A handful of "failures" were answers that cited the right clause in a different accepted format. Fixtures with known scores confirmed the grader was rejecting valid citations, so the grader got fixed before the model got blamed.

## The changes (one theme: make the reward charge for the shortcut)

- **Reward:** false flags now cost the same as a missed flag gains, and a run that flags more than a stated ceiling scores zero on the flag component. The over-flagging route stopped paying the day this landed.
- **Data:** added hard negatives built around the date trap: records whose dates sit near the superseded revision but whose product code binds them to the current one. 240 of these went into training, none into held-out.
- **Policy setting:** sampling temperature during training dropped from 0.9 to 0.7. At 0.9 the group of 8 samples spread so wide that most groups were all-wrong on hard items, which gives GRPO no relative signal to learn from.
- **Not changed:** the base model, the SFT checkpoint the RL started from, the harness, and the held-out set. Changing any of those would have made the before-and-after comparison unreadable.

## Run 2: results on held-out tasks

- Pass rate: 54 percent after SFT, 57 percent after GRPO run 1, **71 percent after GRPO run 2** (invented figures, for rehearsal).
- Precision on flags recovered from about 20 percent to 78 percent, which is the number that shows the reward fix, not the extra training, did the work.
- pass^4 rose from 31 to 52 percent: the model did not just get luckier once, it got more dependable across attempts.
- Paired check against run 1 on the same 300 items: 61 tasks flipped to pass, 10 flipped to fail, net +17 points with a bootstrap interval that stays clear of zero.
- Regression check: on the 120 held-out items the SFT checkpoint already passed, run 2 kept 116. The 4 losses all sat in one family, which became the next investigation rather than a footnote.
- Cost: run 2 took about 1.4 times the compute of run 1 per item because of the added hard negatives. Reported beside the gain, because a gain that doubles cost per success is a different decision.

## What I would do next, and what would change my mind

- Next: build a second hard-negative family around unit conversions (limits stated in different units across revisions), since the date trap is now handled and the failure reading shows unit slips rising as a share of what is left.
- Change my mind: if the precision gain did not survive on a fresh held-out set drawn from new document families, I would treat run 2 as fitted to my own hard negatives and go back to the data, not tune the reward further.

## Follow-ups this story is built to survive

- "Why GRPO and not a reward model?" Because the task has a programmatic check. RLVR removes the judge-validation problem entirely; you spend your validation budget on the grader instead.
- "How did you know the fine-tune helped?" Same held-out items, paired comparison, discordant tasks counted, plus a regression set of old passes. Not two independent percentages from different runs.
- "What was the reward hacking, exactly?" Over-flagging for free partial credit, and the fix was pricing the false flag, not exhorting the model in the prompt.
- "Why that model size?" Iteration speed. The research question was about reward design, and a 7B model lets you run the full loop, inspect, change, and rerun inside a day.
