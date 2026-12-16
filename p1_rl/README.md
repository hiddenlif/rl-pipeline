# Project 1: reinforcement learning with a checkable reward

Trains Qwen2.5 on the SOP review task: SFT, then GRPO twice from the same SFT model. Results are on the [front page](../README.md).

| File | What it does |
|:--|:--|
| [`TASK_SPEC.md`](TASK_SPEC.md) | The task contract that every other file follows |
| [`generate_data.py`](generate_data.py) | Builds all splits and worked examples from recorded seeds |
| [`grader.py`](grader.py), [`eval_harness.py`](eval_harness.py) | Pass or fail, scoring and paired comparisons. Frozen by hash in `FROZEN.json` |
| [`reward.py`](reward.py) | Reward v1 (flawed) and v2 (corrected), each pinned by hash |
| [`train_sft.py`](train_sft.py), [`train_grpo.py`](train_grpo.py) | Training, with settings in [`configs/`](configs/) |
| [`RUN2_PLAN.md`](RUN2_PLAN.md) | Success rule and stop limits, fixed before run 2 |
| [`tools/`](tools/) | Inspection, live stop limits, family-level intervals, figures |

Reports, in reading order:

1. [What run 1 learned](reports/stage4_grpo1.md)
2. [Run 2 against SFT and run 1](reports/stage6_grpo2.md)
3. [The failure we fixed and the next one](reports/stage7_failure_families.md)

Only the frozen harness reads the held-out split. Nothing trains on it, tunes against it or inspects its answers.
