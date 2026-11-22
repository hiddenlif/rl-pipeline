# CLAUDE.md — project rules for the two-project package (Qwen RL + Episode Pipeline)

Place this file as CLAUDE.md in the project folder on the PC. It holds the standing rules from the handoff (00-HANDOFF.md). The full briefs are 01-qwen-rl-project-brief.md and 02-episode-pipeline-brief.md in the package; read the relevant brief before starting a stage.

## Environment

- Everything runs on this PC: Windows with WSL2 Ubuntu. All Python, training, and Docker work happens inside WSL2.
- Python environment: ~/qwen-rl (activate before any Python work).
- PyTorch comes from the CUDA 12.8 index. If `torch.cuda.is_available()` is not True, stop and fix the driver or the build before doing anything else.
- Long runs (over ten minutes) run inside tmux, with wandb or tensorboard logging. Check GPU memory with nvtop before and during GRPO runs; the card has 16 GB.

## Data rules

- Held-out data is touched only by the frozen evaluation harness (eval_harness.py). Nothing tunes against it, trains on it, or reads it for any other purpose.
- Splits are by document family, never by item.
- All task data is generated locally by generate_data.py with recorded seeds. No external datasets.

## Grading rules

- Grading is offline: the reward or grader runs only after the attempt's process or container has exited.
- The reward function is versioned. Any change bumps the version, records the hash, and is noted in PROJECT-LOG.md the same day.
- Before blaming a model or policy for a failure, run the grader fixtures. A grader that fails its fixtures is fixed first, and the run count restarts.
- Every score carries provenance: model ID and revision, container image digest where applicable, seed, grader version and hash.

## Ledger rules (Project 2)

- The ledger is the source of truth. Exports read the ledger only, never output folders.
- A retry creates a new attempt row. Rows are never overwritten or deleted.
- Scoring is idempotent per attempt and grader version. A new grader version adds a score row; it never updates one.
- Infrastructure failures (timeout, crash, out of memory) are recorded and reported as their own rate, never as agent results and never dropped from a denominator.

## Comparisons

- Run comparisons are paired on the same items: report flips to pass, flips to fail, net change, and an interval. No claim rests on two independent percentages.
- Every figure states its denominator and what was excluded.

## Records

- Keep PROJECT-LOG.md current: date, stage, commands that mattered, decisions, artifact locations, and any rule exception with its reason. Update it in the same session the work happens.
- No result is described as done, passed, or improved until its run report or ledger record exists and is named.

## Stop conditions

- GPU check fails: stop, fix setup.
- Project 1 Stage 4 shows the grader as the dominant failure source: stop, fix the grader, restart the run count.
- Project 2 failure injection shows any double counting or lost attempt: stop scale work until the ledger is correct.
