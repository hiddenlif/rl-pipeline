# Episode pipeline project: design and build brief

Built 2026-11-21 for Kalif Shear. A buildable project aimed at one named gap: designing and scaling episode pipelines and multi-component training processes. This is a plan, not a record of finished work. It becomes experience when you build and run it, and the run report at the end is the artifact that proves it.

---

## 1. The gap, in the JD's own terms

An episode is one agent attempt at one task. Your existing work already covers the inside of a single episode: a reproducible container, a fixed seed, held-out inputs, and a verifier that scores the result. What the gap names is the system around the episodes:

- Launching many attempts in parallel, not one queue run by hand.
- Retrying a failed worker without ever counting one attempt twice.
- Recording which model and which grader produced every score.
- Getting the scored results back to the trainer in a form training can consume.

The JD's "MCP" means multi-component training processes: the data generator, the episode workers, the graders, and the trainer are separate components, and the pipeline is the set of contracts between them. This project builds that pipeline at a scale one person can run on one PC, with the same correctness rules a large system would need.

## 2. What you build: an episode runner with a ledger

Working name: Episode Runner. One sentence: it takes a batch of episode specs, runs them in parallel containers, scores every finished attempt with a versioned grader, records full provenance for every score in a ledger, and exports trainer-ready results, with infrastructure failures counted and reported rather than dropped.

### Components

1. **Episode spec (the contract in).** A small record per episode: task ID, container image digest, seed, input bundle hash, model ID and revision, time budget, attempt policy (how many retries, what counts as retryable). The spec is hashed; the hash is the episode's identity everywhere downstream.
2. **Scheduler and worker pool.** Launches episodes into Docker containers with a fixed concurrency limit (start at 4, tune to the machine). Each worker gets a clean container, the spec, and a write-once output slot. Workers are disposable; the ledger is not.
3. **Attempt ledger (the heart of the project).** A SQLite database with one row per attempt: attempt ID, episode spec hash, attempt number, worker ID, start and end time, exit state (completed, agent failure, timeout, crash, out of memory), trace path, score, grader version, grader hash. Rules that make it correct:
   - An attempt is counted once because the ledger keys scores to attempt IDs, and the export step reads the ledger, never the output folders.
   - A retry creates a new attempt row under the same episode; it never overwrites the failed row. Failed attempts stay visible forever.
   - Scoring is idempotent: rescoring an attempt with the same grader version returns the recorded score instead of writing a second one. A new grader version writes a new score row, so two graders' scores on the same attempt can be compared directly.
4. **Grader service.** Runs the task's verifier against a finished attempt's output, offline, after the worker container has exited. Records grader version and hash with every score. Same rule as your benchmark work: no live grading while the agent runs.
5. **Provenance record.** Every score can be traced to: model ID and revision, prompt or scaffold version, container image digest, seed, grader version and hash, and the spec hash. If two runs disagree, you can name exactly which component differed, which is the skill the JD is buying.
6. **Exporter (the contract out, back to the trainer).** Reads the ledger and writes trainer-ready files: a JSONL of scored episodes (prompt, completion, reward, task ID, slice tags) that a GRPO or SFT job can consume directly, plus a run report. Export rules: crashed and timed-out episodes appear in the report as failures with their cause; they are never silently excluded from the denominator.

### The failure taxonomy the ledger enforces

- **Agent failure:** the attempt ran and the verifier scored it below the bar. Counts as a failed episode.
- **Infrastructure failure:** container crash, timeout, out of memory, worker died. Counts as a failed attempt, is retried per policy, and is reported as its own rate, separate from agent failures. Mixing these two is how pipelines quietly inflate pass rates.
- **Grader failure:** the verifier itself errored. The attempt is marked unscored, never passed, and the grader failure rate is a release metric for the pipeline itself.

## 3. How it composes with the Qwen RL project

The RL project generates exactly what this pipeline operates on. GRPO rollouts are episodes: one sampled attempt, one verifiable reward. The composition:

- The episode runner executes the RL project's evaluation episodes (base, SFT, and RL checkpoints across the held-out set) in parallel, with the reward checker as its grader.
- The ledger is where the paired comparison reads from: same spec hash, different model revision, scores side by side, which is what makes the run 1 versus run 2 numbers defensible.
- The exporter feeds scored rollout episodes back into training as data, which is the "results back to the trainer" leg of the JD description, working in fact and not just in the diagram.

Built together, the two projects give you the full multi-component loop: generator, workers, grader, ledger, trainer, and the contracts between them, each one yours.

## 4. Where it runs and what to install

**Where:** your PC (Alienware Aurora, RTX 5060 Ti 16GB, 32GB DDR5), inside the same WSL2 Ubuntu environment as the RL project. The GPU serves the model inside episodes that need one; the pipeline itself is CPU and disk work.

**Installs, beyond the RL project's stack:**
- **Docker Engine inside WSL2** (or Docker Desktop with WSL2 backend): the worker containers. `sudo apt install -y docker.io` inside Ubuntu, or Docker Desktop on the Windows side with WSL integration turned on.
- **Python packages:** `pip install docker sqlalchemy` (docker SDK to launch and reap containers; SQLAlchemy over SQLite for the ledger). Everything else (pandas, numpy) is already in the RL stack.
- **No new accounts, no spend.** SQLite is a file, Docker is local, the models are already downloaded for the RL project.

## 5. Build order (each stage leaves something runnable)

1. **Ledger first.** Schema, attempt states, idempotent scoring write. Test: write the same score twice, confirm one row; kill a write halfway, confirm no partial row.
2. **One worker, one episode.** Launch a single container from a spec, collect its output slot, score it offline, record provenance. This is your current manual process, automated once.
3. **The pool.** Concurrency limit, worker lifecycle, timeout enforcement. Test: run 20 episodes at concurrency 4 and confirm the machine stays responsive and every episode terminates in a recorded state.
4. **Retries and failure injection.** Deliberately break things: kill workers mid-run, feed a task that times out, feed a grader that crashes. The ledger must show each one correctly classified, retries must not double count, and the run report must show the infrastructure failure rate as its own number.
5. **The exporter.** Trainer-ready JSONL plus the run report, read from the ledger only.
6. **The scale run.** 200 episodes across the RL project's task set, mixed models (base and SFT checkpoint), one grader. Report: throughput (episodes per hour at your concurrency), agent failure rate, infrastructure failure rate, and a provenance spot-check where you pick three scores at random and trace each to its full record.

## 6. Success criteria

- 200-episode run completes with every episode in a terminal recorded state; zero lost, zero double counted, provable from the ledger alone.
- Failure injection results match the taxonomy: nothing an infrastructure failure touched appears as an agent pass or vanishes from the denominator.
- Rescoring the whole run with a second grader version produces a comparison table, not an overwrite.
- The exported JSONL trains: a short GRPO or SFT job consumes it without hand-editing.
- The run report fits on one page and names its own pipeline failure rates beside the agent scores.

## 7. How this reads against the gap, once run

- "Launching many attempts in parallel": the worker pool and the 200-episode scale run, with a measured throughput number.
- "Retrying failed workers without counting an attempt twice": attempt IDs, new-row retries, idempotent scoring, and the failure-injection tests that prove it.
- "Recording which model and grader produced each score": the provenance record, demonstrated by the two-grader comparison.
- "Getting results back to the trainer": the exporter, demonstrated by a training job consuming its output.
- The honest boundary to state yourself: this is a single-machine pipeline at hundreds of episodes, built to the same correctness rules a cluster system needs, not a cluster system. Naming that boundary plainly is worth more than implying scale you did not run.
