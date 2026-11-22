# HANDOFF: Two-project package, Qwen RL project + Episode Pipeline project

Issued 2026-11-21. Owner: Kalif Shear. Status: plans, ready to execute. Nothing in this package is a record of completed work; each project becomes real when it is built and run, and its own run report is the proof.

## What this package is

Two projects that plug into each other, built on Kalif's PC, closing two experience gaps with one body of work:

- **Project 1, the Qwen RL project** (01-qwen-rl-project-brief.md): one end-to-end post-training run. SFT on self-written demonstrations, then GRPO with a verifiable reward, failure inspection, a reward fix, and a paired held-out re-measurement. Closes the gap: no single story tying model, RL method, inspection-driven change, and held-out improvement together.
- **Project 2, the Episode Pipeline project** (02-episode-pipeline-brief.md): an episode runner with an attempt ledger. Parallel container workers, retries that never double count, provenance on every score, offline grading, and a trainer-ready exporter. Closes the gap named as the biggest one: designing and scaling episode pipelines and multi-component training processes.

## How they connect (read this first)

1. Project 1's evaluations are episodes. Every checkpoint scoring run is a batch of single attempts, and Project 2 is the system that runs those batches in parallel and keeps their records straight.
2. Project 1's headline comparison (run 1 versus run 2, paired flips on the same held-out items) reads from Project 2's ledger, where every score carries its model revision and grader version.
3. Project 2's exporter feeds scored attempts back into Project 1's training as data. That loop, generator to workers to grader to ledger to trainer, is the multi-component training process the two projects demonstrate together.

## Execution order

1. **Environment first** (Project 1 brief, Part 4): NVIDIA driver, WSL2 with Ubuntu 24.04, Python stack with PyTorch from the CUDA 12.8 index, GPU verification command passing. Add Docker inside WSL2 for Project 2 at the same sitting.
2. **Project 1, Stages 0 to 2:** data generator and splits, baseline scoring, SFT. Run these evaluations by hand; the friction of doing it manually is what specifies Project 2 properly.
3. **Project 2, Stages 1 to 3:** ledger, single worker, worker pool. From this point, Project 1 evaluations run through the pipeline.
4. **Project 1, Stages 3 to 6, through the pipeline:** GRPO run 1, inspection, the fix, GRPO run 2, final comparison report read from the ledger.
5. **Project 2, Stages 4 to 6:** retries and failure injection, the exporter, the 200-episode scale run, with the exporter feeding one short training job to prove the loop closes.

## Hardware and sizing rules

- Everything in both projects runs on the PC: Alienware Aurora, RTX 5060 Ti 16GB, 32GB DDR5, Windows with WSL2 Ubuntu. No stage runs on the Mac. The Mac's only role is holding copies of these documents.
- Machine: Alienware Aurora, RTX 5060 Ti 16GB, 32GB DDR5, WSL2 Ubuntu.
- 7B work is SFT only, via QLoRA. The GRPO loop runs at 3B locally; the reward behavior under study does not depend on model size. A rented A100 for final 7B RL numbers is optional and is the only possible spend in the package.
- PyTorch must come from the cu128 index or the Blackwell card will not be seen. Verify the GPU before anything else and stop if the check fails.

## Rules that govern both projects

- Held-out data is touched only by the frozen evaluation harness. Splits are by document family, never by item.
- Grading is offline, after the attempt's container or process has exited. No live grading while an agent or policy runs.
- Every score carries provenance: model ID and revision, container digest where applicable, seed, grader version and hash.
- Infrastructure failures are counted and reported as their own rate. They are never dropped from a denominator and never recorded as agent results.
- The mock narrative (03-mock-rl-narrative.md) is rehearsal material. Its numbers are invented. The moment a real run produces real numbers, the real numbers replace them everywhere, and the mock is retired.
- No claim from either project goes on a resume or into an interview as completed work until its run report exists.

## Deliverables that close the package

Project 1:
- [ ] Generator, three family-disjoint splits, 620 SFT demonstrations
- [ ] Reward function, versioned between run 1 and run 2
- [ ] Final comparison report: pass rate, flag precision, pass^4, paired flips, regression check

Project 2:
- [ ] Ledger with attempt states, idempotent scoring, provenance fields
- [ ] Failure-injection test results matching the taxonomy
- [ ] 200-episode scale run report: throughput, agent failure rate, infrastructure failure rate
- [ ] Exporter output consumed by one real training job without hand-editing

Joint:
- [ ] One-page summary tying the two together: the loop, what each component does, and the honest scale boundary (single machine, hundreds of episodes, cluster correctness rules).

## Stop conditions

- Stop and fix setup if the GPU verification command fails; do not work around it.
- Stop Project 1 at Stage 4 if inspection shows the grader, not the model, is the dominant failure source; fix the grader and restart the run count.
- Stop Project 2 scale work if the failure-injection tests show any double counting or any lost attempt; the ledger's correctness is the project, and scale on top of a wrong ledger is worth nothing.

## Skills for the executing sessions

Do not copy the Mac Claude setup to the PC. The Mac's ~/.claude loads the Kepler always-on skills at every session start; those cover Frontier Bench work, their scripts and paths do not exist on the PC, and they would only produce errors and noise. Start the PC with a clean Claude Code install and add only the following (per Kalif's review, 2026-11-21, which supersedes any earlier skills list for this package).

Install or copy to the PC:
- superpowers plugin (systematic-debugging, test-driven-development, verification-before-completion, writing-plans, executing-plans), from the official marketplace. TDD fits the Project 2 ledger tests; debugging fits the CUDA, WSL, and vLLM problems.
- experiment-harness: run manifests, pass rates across trials, minimum sample size before conclusions. Fits the run 1 versus run 2 comparison. Self-contained; copy the folder.
- evidence-ledger: links every claim to the file that proves it. Fits the rule that no claim is used until its run report exists. Self-contained; copy the folder.
- stateful-sequence-testing: tests the ledger under kills, retries, and out-of-order completions (Project 2 failure injection). Pointer skill: also copy ~/.codex/skills/stateful-sequence-testing/.
- frontier-independent-correctness: checks the grader against known-answer fixtures and a second implementation (Project 1 Stage 4: grader or model?). Pointer: also copy ~/.codex/skills/frontier-independent-correctness/.
- ai-writing-rules, resume-verify, experience-fact-capture: the final reports, the one-page summary, and turning finished runs into honest resume lines. Reinstall as plugins on the PC.
- hardening-harbor-verifiers: reference only. Its offline-grading and verifier-isolation rules fit Project 2's grader service, but it is written in harbor terms; do not install it as an active skill.

Skip: host-capacity-budget (its budget file is measured for the Mac), detached-harbor-run, harbor-difficulty-gate, bolster, kepler, titan-spec-check, and the rest of the Frontier set. Small pointer skills (failure-postmortem, deterministic-planner, impasse-detector) point into ~/.gemini/antigravity/ and are not worth copying for this work.

Project-specific skills, in 05-claude-skills/, written for these two projects:
- ledger-rules, reward-and-grader-discipline, run-inspection. Copy into `.claude/skills/` on the PC.
- 06-CLAUDE.md in this package is the project rules file: place it as CLAUDE.md in the project folder on the PC so every session follows the standing rules without being told.

Known gaps no installed skill covers:
- TRL / GRPO training: nothing installed covers SFTTrainer, GRPOTrainer, QLoRA, or vLLM colocate mode. Hugging Face publishes Claude skills for LLM training; check for them on the PC before Project 1 Stage 2, because a wrong TRL config is the most likely time sink.
- WSL2 + CUDA + Docker setup: no skill covers it. Section J of 04-complete-setup-and-materials.md lists the verification gates; run them in order and stop at the first failure.

## Source documents in this package

- 01-qwen-rl-project-brief.md: full Project 1 brief (what, why, objectives, installs, run plan, mock narrative, troubleshooting).
- 02-episode-pipeline-brief.md: full Project 2 brief (gap mapping, components, build order, success criteria).
- 03-mock-rl-narrative.md: the standalone mock RL story for rehearsal.
- 04-complete-setup-and-materials.md: the exhaustive list: every install (Windows side, WSL2 config, Ubuntu packages, Docker, the full Python stack), every account, every download with sizes and a disk budget, every file to author, verification gates, and the time and money budget.
- 05-claude-skills/: the three project-specific skills (ledger-rules, reward-and-grader-discipline, run-inspection).
- 06-CLAUDE.md: the project rules file, to be placed as CLAUDE.md in the project folder on the PC.
