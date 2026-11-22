---
name: reward-and-grader-discipline
description: Rules for the verifiable reward and grader in the Qwen RL project and the episode pipeline. Use whenever writing or changing reward code, grader code, evaluation scoring, or interpreting a training reward curve.
---

# Reward and grader discipline

## Separation

- Grading is offline. The reward or grader runs after the attempt's process or container has exited. Nothing scores an attempt while it is still running.
- The reward function and the evaluation grader are the same code, versioned. A change to either is a version change: bump the version, record the hash, and note it in the project log.
- Held-out data is scored by the frozen evaluation harness only. Training reward code never reads the held-out split.

## Fixtures before blame

- The grader carries fixtures: prepared outputs with known correct scores, including outputs it must pass and outputs it must fail.
- Before any failure is attributed to the model or policy, run the fixtures. A grader that fails its own fixtures is the first suspect, and fixing it restarts the run count.
- Keep every convincing wrong output the grader wrongly passed as a permanent fixture it must fail from then on.

## Pricing a reward

- Every way to earn reward has a priced opposite. If a correct flag pays, a false flag charges. Unpriced partial credit is a shortcut waiting to be farmed.
- If a behavior can be repeated for more credit (more flags, longer output, more tool calls), it needs a ceiling or a cost.
- When a trained policy games the reward, the fix is repricing or new training data, not a sterner prompt. Prompts do not out-argue arithmetic.
- Change one reward component at a time between runs, and keep the model, starting checkpoint, harness, and held-out set fixed, or the comparison cannot be read.

## Reading a reward curve

- Training reward rising while held-out performance is flat means the policy is fitting the reward, not the task. Stop and read traces before running longer.
- Report reward beside held-out pass rate, flag precision, and pass^k. A reward number alone supports no claim.
