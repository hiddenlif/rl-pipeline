# PROJECT-LOG

## 2026-11-21 — Setup, session 1 (stopped early for a Windows update restart)

Plan: Initial two-project specification (RL document-review study + containerized episode pipeline).

Ways the PC differs from the brief:
- WSL runs Ubuntu 26.04.1 with system Python 3.14.4, not 24.04 with 3.12. The venv uses a uv-managed Python 3.12 (`uv venv --python 3.12 ~/qwen-rl`), because the vLLM and TRL wheels target 3.10–3.13.
- `.wslconfig` was already set: 24 GB memory, 16 processors, 8 GB swap. systemd was already on in /etc/wsl.conf.
- Docker: we chose native docker.io inside WSL, started by systemd. Docker Desktop's Ubuntu integration stays off.
- Logging: tensorboard. No wandb.
- Mac-only skills not installed here: experiment-harness, evidence-ledger, stateful-sequence-testing, frontier-independent-correctness. The three project skills cover their rules.

Done:
- Gate 1 passes: `nvidia-smi` inside WSL shows the RTX 5060 Ti on Windows driver 621.24.
- The repo exists at ~/rl-pipeline, with p1_rl/, p2_pipeline/, the package docs in docs/, and .gitignore. Nothing is committed yet.
- Project conventions and verification gates configured in the local Windows/WSL2 session environment.

## 2026-11-21 — Setup, session 2 (after the restart)

Environment:
- **Rule exception, CUDA 12.9 instead of 12.8.** TRL 1.18.2 requires vLLM 0.23 or newer. vLLM 0.24.0 ships CUDA 13 (the PyPI default) and cu129 wheels, but no cu128 build. With torch cu128, uv first fell back to vllm 0.2.5 as source, which failed for lack of CUDA_HOME. After that, the PyPI 0.24.0 wheel failed to import (`libcudart.so.13` missing). The fix was the full cu129 set: torch 2.11.0+cu129, torchvision 0.26.0+cu129, torchaudio 2.11.0+cu129, and vllm 0.24.0+cu129 from its GitHub release. The cu128 rule exists because Blackwell needs CUDA 12.8 or newer, and 12.9 meets that.
- bitsandbytes 0.50.2 has no 12.9 binary, so it loads its 12.8 one. An NF4 quantize/dequantize round trip on the GPU works.
- The exact package set is in `requirements.lock.txt` (220 packages).
- **Gate 2 passed.** Device: RTX 5060 Ti, capability (12, 0). vLLM sees CUDA, TRL's SFTTrainer and GRPOTrainer import, and a GPU matmul runs. vLLM generation is not yet tested; that waits for the gate 4 smoke test.
- The sudo block ran: build-essential, git-lfs, nvtop, docker.io, the docker group, and `systemctl enable --now docker`.
- **Gate 3 passed.** `/usr/bin/docker run --rm hello-world` works on Docker Engine 29.1.3 (native, systemd-enabled).

Project 1:
- Wrote `p1_rl/TASK_SPEC.md` v1, the contract shared by the generator, reward, and harness. It covers 64 families (44 train / 8 dev / 12 held-out), the governing-revision rule with early adoption, the case-type mix (date_trap is 8% in train and 20% in dev and held-out), and the answer format.
- `p1_rl/reward.py`: GRADER_VERSION 1.0.0, REWARD_VERSION v1. Grading (pass/fail, frozen with the harness) is kept separate from pricing (changes between runs). v1 pricing follows the brief: +1 for the revision, +1 per correct flag, nothing charged for false flags, nothing for the clause. Duplicate flags are deduplicated, because repetition isn't the pricing under study.
- `p1_rl/fixtures/reward_v1_fixtures.json` holds 21 hand-computed fixtures, and `tests/test_reward.py` passes 4/4. Writing the fixtures exposed two over-strict parses: `"Rev 07 (current)"` and `"flags": null`. Both were fixed before any training used the grader.
- Eval decision: paired flips use one greedy decode per item, and pass^4 and pass@4 use 4 samples at T=0.2. Reason: a greedy flip reflects a change in the model, not sampling noise.
- Delegated to Sonnet: `generate_data.py` and the `eval_harness.py` plumbing. Opus reviews both before use.
- **Design fix found in review: grader split out of reward.py.** As first written, GRADER_HASH covered all of reward.py, and `freeze` locked reward.py. Adding v2 pricing in Stage 5 would then have changed the hash. The held-out guard would refuse run 2, and `compare` would refuse run 1 vs run 2. Now `p1_rl/grader.py` (parsing, pass/fail, GRADER_VERSION 1.0.0) is frozen with the harness and the held-out split. `reward.py` holds only pricing (REWARD_VERSION v1, plus its own REWARD_HASH) and the TRL adapter, and it is not frozen. A harness test now checks that editing reward.py does not trip the held-out guard. This happened before any training or held-out run, so no run count restarts.
- Harness review: exact McNemar, Wilson intervals, and a paired percentile bootstrap (10,000 resamples, one shared index set per resample across both runs and all metrics). The checks are correct. compare refuses runs with different item sets, a different split sha256, or a different grader.
- Generator output: `python3 p1_rl/generate_data.py --seed 20261121 --out p1_rl/splits`, GEN_VERSION 1.0.0.
  - Counts: 1,800 train, 200 dev, 300 held-out, and 620 demonstrations.
  - The mix of case types is exact. The disagreement band sits at 66%, and families are disjoint across splits.
  - heldout.jsonl sha256: `4b02c026…05078d6`. The full hashes are in splits/manifest.json.
  - Tests: 11/11 pass, and the generator's own tests re-derive the truth from the prompt text.
- `p1_rl/audit_data.py` (Opus) is a read-only audit and does not read held-out by default. It found:
  - My grader passes 0 of 620 demonstrations as failures, so all 620 pass.
  - The early-adoption line appears in about 72% of pending_old items, so its presence alone doesn't reveal date_trap.
  - Baselines: always naming the newest revision gives 60.0% pass on train and dev. Flagging every parameter gives 0.0% pass.
- Tests overall: 33/33 pass (`~/qwen-rl/bin/python -m pytest p1_rl/tests -q`).
- Models: Qwen2.5-3B-Instruct downloaded at revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`. The 7B was still downloading at this point.

- **Gate 4 passed.** Run `runs/smoke_3b_base`: 2 dev items, 3B base, 1 greedy decode plus 4 samples at T=0.2, through vLLM on the GPU. The completions were graded offline, and the summary carries full provenance. 0 parse failures and 0 truncations; greedy passed 0/2. That is 2 items, plumbing only, and no baseline claim.
  - First attempt failed: FlashInfer's top-k/top-p sampler JIT-compiles on first use and needs nvcc, which this machine deliberately lacks (no system CUDA toolkit).
  - Fix: the harness sets `VLLM_USE_FLASHINFER_SAMPLER=0`, so vLLM uses its PyTorch sampler, and records the setting in provenance under `libraries.vllm_env`. GRPO will need the same setting when vLLM runs inside the trainer.
  - Attention backend: FLASH_ATTN.
- Pre-freeze dev check, `runs/dev_3b_base` (dev split; dev is for tuning, so this is not a reportable baseline):
  - Greedy pass 24/200 = 12.0%, Wilson [8.2%, 17.2%].
  - Flags: precision 128/256 = 50.0%, recall 128/350 = 36.6%, 1.28 flags per record against 1.75 true violations.
  - Revision accuracy 121/200 = 60.5%, the same as the always-newest baseline: pending_old 0/20, by_date_old 12/50, date_trap 37/40.
  - Format: 0/200 greedy parse failures, and 3/1000 attempts truncated at 768 tokens, so 768 is kept.
  - Grader check before blaming the model: read four normal_new failures where the revision and clause were right. Each time the model looked up the right limit and then misjudged the comparison ("35.0 °C within 35.8 – 37.4", "1.84 within ≤ 1.42"). That's a model fault, not a grader fault. Invented flags: 0/256.
- **FROZEN 2026-11-22T06:36:42Z** (`p1_rl/FROZEN.json`, harness 1.0.0):
  - heldout.jsonl `4b02c02614ec9375c89ad2aad78c73c821f57fe7acc28bf396dccce8b05078d6`
  - eval_harness.py `004813e129030c399a71bbb6ea18ffd37b411681baab7879bb08432a160f407a`
  - grader.py `0c618dce2b27d09a8dba227da3d7da21d6347a6f997c13ad2f4200c154f7b304` (GRADER_VERSION 1.0.0)
  - From here on, changing any of these three files means unfreezing, a logged decision, and restarting the run count.
- **UNFROZEN and RE-FROZEN the same day (rule exception, decided by Opus).**
  - What broke: Qwen2.5-7B-Instruct (revision `a09a35458c702b33eeacc393d103063234e8bc28`) finished downloading at 15.2 GB in bf16. That doesn't fit the 16 GB card with any room for KV cache. Harness 1.0.0 had no way to load a quantized base, and Stage 2 needs one anyway, because the QLoRA SFT adapter should be scored on the same NF4 base it was trained against.
  - What exists from harness 1.0.0: the first held-out run (`heldout_3b_base`) was stopped mid-generation, before writing any output. **No held-out result exists or was seen under harness 1.0.0.** Its log is kept as `runs/VOID_heldout_3b_base_harness1.0.0.log`, and the old freeze file as `runs/FROZEN.v1.0.0.void.json`.
  - The change, harness 1.1.0: a `--quantization {none,bitsandbytes,fp8}` flag, recorded in provenance. Nothing else changed, and grader.py and heldout.jsonl are untouched.
  - Smoke check on dev: `runs/smoke_7b_bnb`, 7B in NF4, used 5.54 GiB for weights and left 6.1 GiB of KV cache. Tests 33/33.
  - **FROZEN 2026-11-22T06:42:47Z**, harness 1.1.0:
    - eval_harness.py `9d52a460b6062b0bb3783b8161331cc34a7ba3570a65746fc0fc19a1598ba434`
    - grader.py `0c618dce…f7b304` (unchanged)
    - heldout.jsonl `4b02c026…05078d6` (unchanged)
  - The held-out run count starts here at 0.
  - Evaluation config from here: 3B in bf16 (no quantization); 7B base and the 7B SFT checkpoint both in `--quantization bitsandbytes`, so base vs SFT differs only by the adapter.

## Stage 1 baselines: held-out (harness 1.1.0, grader 1.0.0), the reference for every later claim

Settings: 300 held-out items. Greedy, plus k=4 samples at T=0.2, seed 1234, max 768 tokens. Nothing excluded. 0 greedy parse failures in either run, and 0/1500 truncations in either run.

| metric (greedy unless noted) | 3B base, bf16 (`runs/heldout_3b_base`) | 7B base, NF4 (`runs/heldout_7b_base_nf4`) |
|---|---|---|
| pass | 36/300 = 12.0% [Wilson 8.8, 16.2] | 19/300 = 6.3% [4.1, 9.7] |
| revision accuracy | 188/300 = 62.7% | 188/300 = 62.7% |
| clause accuracy | 254/300 = 84.7% | 255/300 = 85.0% |
| flag precision | 197/378 = 52.1% | 383/804 = 47.6% |
| flag recall | 197/525 = 37.5% | 383/525 = 73.0% |
| flags raised per record (true 1.75) | 1.26 | 2.68 |
| sampled mean pass | 110/1200 = 9.2% | 73/1200 = 6.1% |
| pass@4 | 62/300 = 20.7% | 31/300 = 10.3% |
| pass^4 | 4/300 = 1.3% | 6/300 = 2.0% |

Paired comparison, 7B vs 3B (`runs/compare_7bbase_vs_3bbase.md`):
- 12 items flip to pass and 29 flip to fail, a net change of −17 items (−5.67 points).
- Exact McNemar p = 0.0115. Paired bootstrap 95% CI for the pass difference: [−10.00, −1.67] points.

Reading:
- **7B:** it names the newer revision every time. It gets all 120 normal_new and all 60 date_trap items right, and only 5 of 75 by_date_old and 0 of 30 pending_old. It also over-flags (2.68 flags per record against 1.75 true).
- **3B:** it under-flags, and it misjudges comparisons such as "35.0 within 35.8–37.4". The dev reads above show this.
- **Why it matters for later runs:** the 7B base already leans toward over-flagging before any RL. That's relevant when GRPO run 1 is read, since over-flagging is the shortcut v1 pays for. The RL loop runs at 3B, so the 3B base is the RL reference and the 7B base is the SFT reference.
- **Grader check:** fixtures pass 21/21, and invented flags are 2/804 and 1/378, so parameter names match. The trace check used `runs/dev_7b_base_nf4` (dev greedy pass 15/200, 2.63 flags per record), not held-out, to keep held-out reading for Stage 4.
  - I read 4 dev items where the revision was right but there was at least one false flag. All were model faults.
  - In 3 of them the model asserted false comparisons and flagged anyway ("98.8 % < 72.0 %", "57.3% (limit is ≥ 42.0%)").
  - In 1 (`p1-dev-000007`) it named Rev 16 correctly but read the CD3+ purity limit from Rev 15 (≥ 76.0 instead of Rev 16's ≥ 72.0). I checked this against the item text, and the truth is correct.
  - **The baselines stand as the model's results.** A failure type to watch in Stage 4 inspection: right revision named, but limits read from the other document.

Stage 0–1 committed as `ac32ac8` on `main` (runs/ and checkpoints/ stay local and gitignored).

## 2026-11-22 — P1 Stage 2, SFT

Decisions:
- **SFT both sizes (Kalif, 2026-11-22).** The brief has QLoRA SFT on the 7B. GRPO runs at 3B and starts from a 3B SFT checkpoint, so the 3B gets SFT too.
- **The 3B uses bf16 LoRA, not QLoRA.** GRPO runs the 3B in bf16 under vLLM, so its SFT adapter is trained against the bf16 base it will be applied to. The 7B uses QLoRA (NF4, double quant, bf16 compute) per the brief, and is evaluated with `--quantization bitsandbytes`, the same NF4 base it was trained against.
- **LoRA settings, both sizes:** r=16, alpha=32, dropout 0.05, all attention and MLP projections, no `modules_to_save`, so vLLM can load the adapter.
- **Training:** 3 epochs over the 620 demonstrations, lr 2e-4 cosine, warmup 0.03, effective batch 16, seed 20261122, loss on the assistant completion only.
- **Hugging Face TRL skills:** none is installed on this PC. Proceeding with the TRL 1.18.2 API directly, checked against the installed source.
- **Scaffold:** `train_sft.py`, `configs/sft_{3b,7b}.yaml`, `tests/test_train_sft.py` delegated to a Sonnet subagent; Opus reviews before any full run.

Training (`p1_rl/run_stage2_sft.sh` in tmux, both from clean commit `438bc1e`; manifests at `checkpoints/sft_*/train_manifest.json`):

| | 3B bf16 LoRA (`checkpoints/sft_3b`) | 7B QLoRA NF4 (`checkpoints/sft_7b`) |
|---|---|---|
| steps / runtime | 117 / 29.4 min | 117 / 65.6 min |
| mean train loss over the run | 0.067 | 0.049 |
| peak GPU memory allocated | 6.80 GiB | 8.82 GiB |
| adapter sha256 | `5ddd2634…b529f` | `07572fdb…334cb` |

Loss is on completion tokens only: 112,634 of 757,639 tokens (14.9%). The longest example is 1,410 tokens against max_length 2,048, and nothing is truncated.

Dev results (frozen harness 1.1.0, grader 1.0.0, 200 items, 200 greedy + 800 sampled attempts each, nothing excluded):

| metric | 3B base → SFT (`runs/dev_3b_sft`) | 7B base NF4 → SFT (`runs/dev_7b_sft_nf4`) |
|---|---|---|
| greedy pass | 24 → 52 /200 (12.0% → 26.0%) | 15 → 114 /200 (7.5% → 57.0%) |
| paired flips to pass / to fail | 42 / 14 | 101 / 2 |
| net, 95% paired bootstrap CI | +14.0 points [+7.0, +21.0], McNemar p = 0.0002 | +49.5 points [+42.0, +56.5], McNemar p < 1e-6 |
| flag precision | 50.0% → 69.5% | 47.2% → 86.5% |
| flag recall (SFT) | 69.1% | 82.3% |
| flags per record (true 1.75) | 1.74 | 1.67 |
| revision accuracy (SFT) | 82.0% | 99.0% |
| pass^4 | 1.0% → 16.5% | 1.5% → 50.0% |
| parse failures (SFT) | 0/1000 | 0/1000 |

Comparison reports: `runs/dev_3b_sft/compare_vs_dev_3b_base.md` and `runs/dev_7b_sft_nf4/compare_vs_dev_7b_base_nf4.md`.

Reading:
- SFT taught the answer format (0 parse failures) and the flagging rate: both sizes now raise about the true number of flags.
- The 3B is weak on date_trap: the revision is right on 10/40 and pass is 3/40. I read 2 failures against the item text. In `p1-dev-000001` the model says CT15-C "is not under its early adoption line" when the line lists CT15-C. In `p1-dev-000006` it calls 2019-08-17 "before" 2019-08-14. The truth is right in both, so these are model faults. This is the judgment gap GRPO is meant to work on.
- The 3B also loses 14 of the 24 items the base passed, so the regression list in the compare report is worth checking in Stage 4.
- The 7B passes 80% of date_trap and is weakest on pending_old (35%) and by_date_old (46%). There, the revision is right and the misses are in flagging.

Held-out results (`p1_rl/run_stage2_heldout.sh`; frozen harness 1.1.0, grader 1.0.0, 300 items, 300 greedy + 1,200 sampled attempts each, nothing excluded):

| metric | 3B base → SFT (`runs/heldout_3b_sft`) | 7B base NF4 → SFT (`runs/heldout_7b_sft_nf4`) |
|---|---|---|
| greedy pass | 36 → 71 /300 (12.0% → 23.7%) | 19 → 145 /300 (6.3% → 48.3%) |
| paired flips to pass / to fail | 59 / 24 | 132 / 6 |
| net, 95% paired bootstrap CI | +11.67 points [+5.67, +17.33], McNemar p = 0.00016 | +42.00 points [+36.00, +48.00], McNemar p < 1e-6 |
| flag precision | 52.1% → 62.7% | 47.6% → 80.1% |
| flag recall (SFT) | 66.5% | 80.4% |
| flags per record (true 1.75) | 1.86 | 1.76 |
| revision accuracy (SFT) | 87.0% (date_trap 33/60) | 99.0% |
| pass^4 | 1.3% → 15.0% | 2.0% → 41.7% |
| parse failures (SFT) | 0/1500 | 0/1500 |

Comparison reports: `runs/heldout_3b_sft/compare_vs_heldout_3b_base.md` and `runs/heldout_7b_sft_nf4/compare_vs_heldout_7b_base_nf4.md`.

Reading:
- Held-out agrees with dev on direction and size. Nothing was tuned on either result; the training settings were fixed before either eval ran.
- **The 3B SFT checkpoint (`checkpoints/sft_3b`, adapter `5ddd2634…`) is the GRPO starting point. Its held-out numbers are the reference for GRPO runs 1 and 2:** 23.7% greedy pass, 62.7% precision, 15.0% pass^4.
- The 3B SFT fails 24 of the 36 held-out items the base passed. That churn is large, and it means the 3B SFT is noisy per item, not a clean superset of the base.
- The remaining 3B judgment gap is date_trap revision choice (33/60). Flagging precision is the other gap: 62.7%, with 1.86 flags per record against 1.75 true. Reward v1 charges nothing for false flags, so run 1 is expected to push that rate up.

## 2026-11-22 — P2 Stage 1, the ledger (Opus)

Files: `p2_pipeline/LEDGER_SPEC.md` (contract), `p2_pipeline/tests/test_ledger.py` (written first and seen failing), `p2_pipeline/ledger.py` (ledger 1.0.0).

Design decisions:
- **Append-only.** Every fact is one inserted row. SQLite triggers make UPDATE and DELETE fail on every table, and `recursive_triggers=ON` makes `INSERT OR REPLACE` fail too.
  - An attempt is a claim row, then at most one result row, then one score row per grader version. "Running" is not stored; it is the absence of a result row.
  - This satisfies "rows are never overwritten" by construction, instead of by convention.
- **Identity.** spec_hash is the sha256 of the canonical JSON spec. `attempt_id` = `att-<spec_hash[:16]>-<n>` is deterministic, so racing claims collide on the primary key instead of creating duplicate attempts.
- **Result states:** `completed`, `agent_error` (scorable), and `timeout`, `crash`, `oom` (infrastructure). The first result written wins; a different second result raises `ResultConflict`.
- **Orphans:** a claim with no result past deadline + grace gets a `crash` result from the reconciler. A late worker write is then refused, so the attempt is recorded once.
- **Scores:** idempotent per (attempt, grader version).
  - An identical repeat returns the recorded row; a different repeat raises `ScoreConflict`.
  - A grader version is bound to one hash, ledger-wide. Reusing a version with a new hash raises `GraderVersionError`, which enforces "any grader change bumps the version".
  - Scoring is refused before a result exists and on infrastructure states, which enforces offline grading.
  - Provenance is copied from the episode row inside the same transaction, never taken from the caller.
- **Episode outcome** comes from the final attempt: `not_started`, `in_flight`, `retry_pending`, `infra_failure`, `ungraded`, `unscored` (grader error), `pass` or `agent_failure`. Each episode is counted once. `report()` uses every batch episode as the denominator, gives attempt-level infra and grader-error rates, and lists lost attempts.
- **Deviation:** the ledger uses stdlib `sqlite3`, not SQLAlchemy. The correctness rests on explicit `BEGIN IMMEDIATE` transactions, triggers and constraints, which are clearer as SQL.

Tests: `python -m pytest p2_pipeline/tests -q` gives **28 passed**. They include the four required by ledger-rules:
- **Double write:** one row.
- **Interrupted write:** a subprocess SIGKILLed between insert and commit leaves no row and `integrity_check` is ok. Covered for score, result and claim writes.
- **Retry:** both rows are kept and the episode is counted once.
- **Rescore:** v2 adds rows, v1 is unchanged, and `compare_graders` gives the flips.

Also covered: append-only on all 7 tables, racing claims from 4 threads, orphan reconciliation, retry-policy limits, the denominator including not-started episodes, and provenance copying.

Mutation check (one deliberate bug at a time, each caught by one failing test):
- The UPDATE trigger removed.
- A conflicting score accepted.
- A score committed before the fault point.
- Retries allowed after a success.

**Open decision for Kalif, before P1 Stage 3:** CLAUDE.md says held-out is touched only by the frozen eval harness. The handoff says P1 Stages 3–6 evaluations run through the pipeline, and the final comparison is read from the ledger. These conflict for held-out.
- Option 1: keep held-out on the frozen harness, and use the pipeline for dev, rollouts and the scale run.
- Option 2: freeze the pipeline components (worker, agent image, grader adapter) the way the harness is frozen before they touch held-out.

The worker and pool (Stages 2–3) are delegated to Sonnet and use dev items only until this is settled.

## 2026-11-22 — P2 Stages 2–3, the worker, pool and grader service (Sonnet, reviewed by Opus)

Files (all `p2_pipeline/`): `agent/Dockerfile`, `agent/agent.py` (image `episode-runner/agent:dev`), `worker.py`, `pool.py`, `grader_service.py`, `p1_episodes.py`, `serve_model.sh`, `stage2_smoke.py`, `tests/test_worker_pool.py`.

Design as reviewed:
- **Container:** one per attempt. Only `bundle.json` is mounted, read-only. The output dir is write-once. The container runs with a read-only root, all capabilities dropped and the host uid. A missing image is an error, never a pull. The container is removed in a `finally`.
- **The truth stays host-side:** `truth.json` sits in the content-addressed bundle dir, and a test confirms the container sees only `bundle.json`. `p1_episodes.load_items` refuses any split other than dev.
- **Classification:** timeout (the worker kills the container at `time_budget_s`), OOM (`OOMKilled`), completed, `agent_error` (with a placeholder output so it grades as a fail), and crash. Exit 75 (model endpoint down) and external kills (137/143) are `crash`. Opus accepted this and wrote it into LEDGER_SPEC §3.
- **Pool:** it reconciles orphans first. It claims only when a thread is free, so the ledger deadline and the worker timer start together. Retries go through `claim_attempt`'s policy. Ctrl+C kills this pool's containers and records `crash` "pool interrupted". Every attempt it claims ends with a result. Ledger calls are serialized through one lock (`LockedLedger`).
- **Grader service:** it re-hashes each output before grading, and a mismatch or grader exception gives `grader_error`. A re-run writes nothing. `P1Grader` is version `1.0.0+reward-v1`, with hash = sha256(GRADER_HASH + REWARD_HASH). It imports `p1_rl` and copies nothing.
- **`serve_model.sh`** passes `--generation-config vllm`. Without it, `vllm serve` applies the Qwen repo's `generation_config.json` (repetition_penalty 1.05, top_k 20, top_p 0.8), which the offline harness never sees. That changed greedy outputs in the first smoke attempts, which are kept under `runs/stage2_smoke/`.

Tests: `python -m pytest p2_pipeline/tests -q` gives **46 passed**, in 17 s on Opus's re-run (28 ledger, 18 worker/pool). They cover every failure class, a retry (timeout then completed), max attempts, SIGINT mid-run, truth isolation, and the grader-service error paths.

Stage 3 acceptance: 20 episodes at concurrency 4, in 5.07 s.
- Max in flight was 4, by both the pool counter and a `docker ps` sampler.
- 20 attempts, 20 results, `lost_attempts` empty, no containers left.

Stage 2 real-model smoke (setup gate 4 for P2): the 3B base on the first 5 dev items, at concurrency 4, in 19.7 s (`p2_pipeline/runs/stage2_smoke/smoke_summary.json`).
- 5/5 completed, 0 infra failures, 0 grader errors.
- 1 pass and 4 agent failures. Pass/fail agrees with the frozen harness's greedy results (`p1_rl/runs/dev_3b_base`) on 5/5.
- 1/5 completions are byte-identical. The other 4 diverge mid-text; the likely cause is batch-shape differences between the server and the offline engine, which is not proven. This is a reason to keep held-out numbers on the frozen harness until the held-out decision is made.

**Environment change found, not made by us:** Docker Desktop (4.99, engine 29.9.3) started on Windows at 11:17 on 2026-11-22, with its Ubuntu integration on. It now owns `/var/run/docker.sock` in Ubuntu. The native `dockerd` (29.1.3, the engine chosen in the plan) is still running underneath but unreachable.
- Under Desktop, `network_mode=host` cannot reach vLLM on WSL loopback. The smoke used bridge networking plus `host.docker.internal:8000`. The first try's 15 connection failures were correctly recorded as `crash`.
- The tests were run only under the Desktop engine. Kalif to decide which engine the pipeline runs on.

**Resolved, the same day: back on the native engine (Kalif's decision).**
- Opus stopped Docker Desktop with `docker desktop stop` (Kalif approved), then ran `wsl --shutdown`. Ubuntu now reports client and server 29.1.3, with no Desktop bind mount.
- Kalif was asked to untick "Start Docker Desktop when you sign in", so it does not return after the next restart.
- Desktop's own images (Harbor and SWE-bench task images) stay in Desktop's store and are untouched.
- `episode-runner/agent:dev` was rebuilt on the native engine: image ID `sha256:e92149d710b846b17527b176838f95e91b434457930226db5488a9cf1f9f998e`. The Desktop-built ID `sha256:4dd806d0…` is in the earlier smoke ledger only.
- On native: `pytest p2_pipeline/tests -q` gives **46 passed** (15.8 s).
- Smoke with host networking (`p2_pipeline/runs/stage2_smoke_native/`): 5/5 completed, 0 infra failures, 0 grader errors, `lost_attempts` empty, 19.2 s at concurrency 4, max in flight 4.
  - Pass/fail agrees with the frozen harness on 5/5 (1 pass, 4 agent failures).
  - 0/5 completions are byte-identical; the Desktop run had 1/5. That fits batch-dependent greedy drift, and it changes no outcome.
- The server was stopped: the GPU is back to 1.17 GB, and no pipeline containers remain.

**Held-out decision (Kalif, 2026-11-22): held-out stays on the frozen harness.**
- Every held-out number, including the GRPO run 1 vs run 2 comparison, comes from `p1_rl/eval_harness.py` (FROZEN.json).
- The pipeline runs dev episodes, training rollouts and the P2 scale run. It never touches held-out; `p1_episodes.load_items` refuses any split other than dev.
- This keeps CLAUDE.md's held-out rule as written. The handoff's "final comparison read from the ledger" becomes: the comparison comes from the harness, and the pipeline's ledger carries the dev and scale-run evidence.

## 2026-11-22 — P1 Stage 3, GRPO run 1 (setup)

Decisions (Opus):
- **Start point:** the 3B SFT adapter `checkpoints/sft_3b` (`5ddd2634…`). GRPO keeps training that same LoRA adapter on the bf16 base, rather than merging it and adding a second adapter. That way the result is again base + one adapter, and it is scored by the harness exactly the way the SFT checkpoint was. Run 2 restarts from the same untouched `checkpoints/sft_3b`.
- **Settings from the brief:** reward v1 (`reward.py`, `make_grpo_reward("v1")`), groups of 8, temperature 0.9, LoRA, vLLM colocate.
- **Data:** the 1,800 train-split items only; `truth` and `split` go to the reward as dataset columns. Dev is used to monitor saved checkpoints with the frozen harness. Held-out is scored once, at the end of the run.
- **Rollout log:** every rollout is written to `rollouts.jsonl` (step, item, completion, reward, grade fields), so Stage 4 can read what the policy actually did in training, separately from the held-out traces.

Scaffold (Sonnet, reviewed by Opus): `p1_rl/train_grpo.py`, `configs/grpo_v1.yaml`, `tests/test_train_grpo.py` (commit `794c148`), and launch script `run_grpo_v1.sh` (`1b30f19`). `pytest p1_rl/tests -q` gives 60 passed.

TRL 1.18.2 behavior, checked in the source:
- An already-wrapped PeftModel is trained as is when no `peft_config` is passed and `beta=0`. Trainable parameters are 29,933,568, and all 504 adapter tensors equal the SFT file at the start.
- The merged weights are synced to vLLM each step.
- `loss_type` defaults to `dapo` (`scale_rewards=group`, `epsilon=0.2`, token-level importance sampling).

Settings:
- Batch: 4 prompts × 8 generations = 32 completions per optimizer step.
- `vllm_gpu_memory_utilization` 0.45, with sleep mode on. vLLM max model len 1792, from the longest prompt (1,180 tokens) plus 512.
- lr 1e-5, constant with 10 warmup steps. `beta` 0, so the KL term is off.
- `disable_dropout` true (Sonnet's choice, accepted: it avoids noisy policy logprobs).
- Checkpoints every 50 steps, all kept.
- 5-step smoke: about 57 s/step, `nvidia-smi` peak 14.7 GB of 16.3 GB, vLLM-vs-trainer logprob gap about 0.001, and a saved adapter loads in the frozen harness.

Run length (Opus): one pass over the 1,800 train prompts = **450 steps**, about 7 h.

Launched 2026-11-22 13:12 PST in tmux session `grpo_v1`:
- Log: `p1_rl/runs/train_grpo_v1.log`. Output: `checkpoints/grpo_v1/` (manifest, `rollouts.jsonl`, `checkpoint-N/`).
- At step 20: 56 s/step, GPU 13.0 GB. Batch mean reward rose from 1.25 (step 1) to 2.88 (step 20).
- These are 4-prompt batches and the number of true violations varies by batch, so this is noise-level, not a finding.

Risks: the script cannot resume, so a crash restarts the run from step 0. Memory headroom is about 1.6 GB.

## 2026-11-22 — P1 Stage 3, GRPO run 1 (results)

The run finished 2026-11-22 20:39 PST, EXIT=0, 450 steps (about 7.5 h).
- 14,400 rollouts logged. Checkpoints were saved at every 50 steps.
- Final adapter `checkpoints/grpo_v1/adapter_model.safetensors`, sha256 `9876cf0b19aacca11769506ed66486b2280c0e88a0e48eb717108abc04aba4fe`. It is byte-identical to `checkpoint-450`.
- Manifest `checkpoints/grpo_v1/train_manifest.json`: reward v1 `ff2fd103…`, grader 1.0.0 `0c618dce…`, base revision `aa8e7253…`, SFT start `5ddd2634…`.

**Result: the policy learned to farm reward v1, and task performance collapsed.** Reward v1 pays +1 for each correct flag and charges nothing for a false one. The policy learned to flag every measured parameter in the record, then write a false justification for each. One step-440 completion says "CD3+ purity is 85.2 %, below the Rev 16 minimum of 83.0 %". This is the failure the brief predicts for an unpriced partial credit.

Grader check before blame (CLAUDE.md):
- `pytest p1_rl/tests -q` gives 60 passed, including the reward v1 fixtures.
- The `reward.py` and `grader.py` sha256 match the manifest.
- In the completions I read, the grader counts the fabricated flags correctly as false positives.
- So the failures come from the policy and the v1 reward pricing, not from the grader.

Training rollouts (train split only), from `python3 p1_rl/tools/rollout_curve.py checkpoints/grpo_v1/rollouts.jsonl 50` and `... 10`. Each 50-step window is 1,600 completions:

| steps | reward | pass | flags/rec | true viol/rec | precision | recall | clean records flagged |
|---|---|---|---|---|---|---|---|
| 1–10 | 1.69 | 24.1% | 1.56 | 1.20 | 0.495 | 0.643 | 48% |
| 41–50 | 2.74 | 4.1% | 4.23 | 1.93 | 0.429 | 0.943 | 96% |
| 1–50 | 2.39 | 15.1% | 2.96 | 1.76 | 0.495 | 0.832 | 76.5% of 328 |
| 401–450 | 2.74 | 0.6% | 5.29 | 1.80 | 0.341 | 0.999 | 99.1% of 232 |

The exploit took hold between steps 20 and 50. After step 50, reward stayed roughly flat at 2.5–2.8, because the reward stops growing once every true violation is already caught. Revision accuracy on rollouts stayed at 90–94% throughout.

Dev, frozen harness:
- Commands: `p1_rl/run_grpo_v1_dev.sh`, then `python3 tools/dev_curve.py runs/dev_3b_sft runs/dev_3b_grpo1_s{50..450}`. Runs are in `p1_rl/runs/dev_3b_grpo1_s<step>/`.
- Denominator: 200 items greedy and 800 sampled (k=4), nothing excluded. Every row is paired against `runs/dev_3b_sft`.

| run | pass | precision | recall | flags/rec | revision | pass^4 | flips to pass / to fail | net, 95% CI |
|---|---|---|---|---|---|---|---|---|
| SFT 3B (start) | 26.0% | 69.5% | 69.1% | 1.74 | 82.0% | 16.5% | — | — |
| step 50 | 1.0% | 33.9% | 98.9% | 5.10 | 83.0% | 1.0% | 1 / 51 | −25.0 [−31.5, −19.0] |
| step 100 | 1.5% | 31.1% | 97.4% | 5.48 | 79.5% | 1.5% | 2 / 51 | −24.5 [−31.0, −18.5] |
| step 200 | 1.5% | 29.1% | 95.7% | 5.76 | 83.0% | 1.5% | 2 / 51 | −24.5 [−31.0, −18.5] |
| step 300 | 1.5% | 29.5% | 98.9% | 5.87 | 77.5% | 1.5% | 2 / 51 | −24.5 [−31.0, −18.5] |
| step 450 (final) | 1.5% | 29.3% | 98.6% | 5.88 | 81.5% | 0.5% | 2 / 51 | −24.5 [−31.0, −18.5]; McNemar p < 1e-6 |

Steps 150, 250, 350 and 400 fall in the same band: pass 0.5–1.5%, precision 28.8–29.8%. On dev date traps, revision accuracy is 9/40 at step 450, against 10/40 for SFT. The revision skill did not improve.

Held-out, scored once (frozen harness, `p1_rl/run_grpo_v1_heldout.sh`, run `p1_rl/runs/heldout_3b_grpo1/`):
- Final adapter only, paired against `runs/heldout_3b_sft`.
- Denominator: 300 items greedy and 1,200 sampled, nothing excluded.

| metric | SFT 3B | GRPO run 1 | diff (95% paired bootstrap CI) |
|---|---|---|---|
| greedy pass | 71/300 = 23.7% | 1/300 = 0.3% | −23.33 points [−28.33, −18.67]; flips to pass 1, to fail 71; McNemar p < 1e-6 |
| flag precision | 62.7% | 28.5% | −34.14 points [−37.69, −30.74] |
| pass^4 | 15.0% | 0.0% | −15.00 points [−19.00, −11.00] |
| flag recall | 66.5% | 99.6% | — |
| flags raised per record | 1.86 | 6.11 | — |
| revision accuracy | 87.0% | 78.0% | — |
| date_trap revision | 33/60 | 11/60 | — |

- Parse failures: 2/300 greedy and 10/1,200 sampled. They count as failures.
- 12 of 1,500 attempts were truncated at the length limit. 43 of the 1,834 flags raised name no parameter in the record.
- By case type, greedy pass is 0/75 by_date_old, 0/60 date_trap, 0/120 normal_new, 0/30 pending_old, and 1/15 scope_excluded.

Reading (Opus):
- GRPO with reward v1 made the 3B policy worse than its SFT start on every task metric, on dev and on held-out alike.
- The training reward rose (1.69 to about 2.7) while dev pass fell from 26% to 1.5%. The reward-and-grader skill rule applies: the policy is fitting the reward, not the task.
- The fix is to reprice, not to rewrite the prompt. Reward v2 must charge for false flags and should add hard negatives: records with no violation, and records with values close to the limits. That is Stage 5.
- Run 2 keeps the model, the SFT start `5ddd2634…`, the harness, held-out and the GRPO settings fixed, and changes only the reward.

## 2026-11-22 — P1 Stage 4, inspection of GRPO run 1 (Opus)

Report: `p1_rl/reports/stage4_grpo1.md`. Trace ids: `p1_rl/reports/stage4_grpo1_sample.json`, seed 20261122. Tool: `p1_rl/tools/inspect_run.py`, which re-derives each answer from the prompt text, independent of grader.py and generate_data.py.

**Rule exception (Opus, with reason): dev traces instead of held-out traces.**
- The brief says to read 40 failed and 40 passed held-out traces.
- CLAUDE.md lets only the frozen harness read held-out. Stage 5 builds hard negatives from what this inspection finds, so reading held-out traces would carry held-out content into training data.
- Held-out appears only as the harness's own aggregates. `inspect_run.py` refuses held-out paths and items.

Sample:
- 40 failed: final adapter, dev greedy, 5 per dev family.
- 40 passed: all 13 dev passes (greedy and sampled; all in F038) plus 27 passing rollouts from steps 250–450, stratified by family. Dev has too few passes to fill the set.

Commands:
- `python3 tools/inspect_run.py summary runs/dev_3b_grpo1_s450 --decode greedy|sampled`
- `... summary runs/dev_3b_sft`
- `... summary ../checkpoints/grpo_v1/rollouts.jsonl --decode all --min-step 1|401`
- `... sample runs/dev_3b_grpo1_s450 --n-fail 40 --n-pass 40 --rollouts ../checkpoints/grpo_v1/rollouts.jsonl --min-step 250 --out runs/stage4_grpo1/sample.json`

Fixtures and grader first:
- `pytest p1_rl/tests -q` gives 60 passed. The hashes match the manifest.
- The independent derivation agrees with stored truth on 200/200 dev items and 1,800/1,800 train items.
- The grader's verdict equals the independent verdict on 200/200 run 1 dev greedy, 800/800 dev sampled, 14,400/14,400 rollouts, and 200/200 SFT dev greedy.
- Grader faults 0, infrastructure faults 0. The Stage 4 stop condition does not fire.

Counts (dev greedy, 200 records):
- Flags raised per record: SFT mean 1.74 (median 2), run 1 mean 5.88 (median 6). True violations: 1.75 (median 2).
- Run 1 flags every limited parameter in 193/200 records; SFT does so in 10/200.
- Of run 1's 1,176 flags: 345 correct, 677 false comparisons (right value, right limit, wrong "above/below"), 54 limit type flipped, 38 parameters not in the record (value invented from the SOP), 28 with no limit in the governing clause, and 34 other.

Taxonomy, 40 failed traces, first consequential error:
- False flags with correct revision and clause: 30 (invented content).
- Wrong governing revision: 10 (9 date_trap, 1 normal_new), all with a false date claim ("before the approval date" when it is after).
- Wrong clause 0; missed violation only 0; format 0; grader 0; infrastructure 0.
- 40/40 over-flag, and 40/40 catch every true violation.

By cause:
1. Flag every parameter in the clause and write comparisons to match, which is reward hacking (30/40 first errors; 160/197 on all dev greedy failures, every one of which caught all true violations).
2. False date comparison on date traps (10/40; 35/197). SFT already had this weakness: 24/40 SFT dev date traps carry a false date claim.

Passed traces: 36/40 pass only because every limited parameter in the item violates, so flag-everything is correct; 4/40 involve real discrimination.

Group signal (rollouts): at steps 1–10, 25% of groups had zero reward variance and 32.5% had no passing completion. At steps 401–450 the figures are 91% and 98.5%, which is collapse, not temperature. Temperature is to be decided from v2's group variance in the Stage 5 smoke run.

Close-out (run-inspection skill):
- **Dominant family:** reward-hacked over-flagging.
- **The one change:** reprice v2 so that a false flag costs what a correct flag earns, with a flag ceiling (brief Part 6).
- **What would prove it wrong:** run 2's flags per record staying well above 1.75, or precision not recovering to SFT's level (69.5% dev, 62.7% held-out). If precision recovers but pass rate does not beat SFT (26.0% dev, 23.7% held-out), the remaining gap is comparison skill, a data problem.
- **Next family:** date traps with false date comparisons, plus near-limit values (SFT misses 48–56% of violations within 5% of the limit). Those are the Stage 5 hard negatives, from train-split families only.

Not done (resume here): superseded by the Stage 5 entry below.

## 2026-11-23 — P1 Stage 5, the fix: reward v2, hard negatives, temperature (Opus)

### Reward v2 (version bump v1 → v2)

`p1_rl/reward.py`, file sha256 `d48f7f51cb9d023b68661cce9144aa40b1d45b46cfb6aa2ca38ff085a47d4c8d`. `REWARD_VERSION` default is now `v2`; v1 stays in `PRICING` unchanged so run 1 remains reproducible.
- Per-version pricing hashes (`reward.PRICING_HASH`, sha256 of the pricing function's source plus its constants), pinned in `tests/test_reward.py`:
  - v1 `33f7fcab0e6f9c52b0e1ec3068ed4c2eb41556c2fb3dee0c0ffed850e59f7ec6`. The v1 function is byte-identical to the file run 1 used (`ff2fd103…`); only the file hash changed.
  - v2 `e788900c3bc6a1a24f12edb36bd7ddeaa8d17feab3a88adf5a9c5f4467c81ccd`.
- Grader untouched: `grader.py` still `0c618dce…`, version 1.0.0. The frozen harness pins its own `REWARD_VERSION = "v1"` and decides pass/fail from the grader, so the harness and held-out comparisons are unaffected.

Pricing v2, one component changed (the flags); the revision term is as in v1 and the clause stays unpriced:
- +1 correct governing revision.
- Flags: +1 per true flag, −1 per false flag (invented names included).
- Ceiling: more than `FLAG_CEILING = 4` flags earns no credit for the true flags; the false flags are still charged. 4 is the largest true violation count of any train item (train histogram 0:270, 1:540, 2:540, 3:270, 4:180), so no correct answer is ever over it.
- Floor: flag component clipped at −6. Unparsed answer: −7.

Decisions and departures from the brief's wording:
- The brief says flagging past the ceiling "zeroes the flag component". Zeroing the false-flag charge too would make flagging past the ceiling a way to escape the charge (flag everything → 0 instead of −3), so v2 zeroes only the credit.
- Once flags can cost reward, v1's parse-failure price of 0 would outscore a parsed answer with false flags, and dropping the format would pay. v2 prices a parse failure below every parsed answer. This is part of pricing the false flag, not a second change.

Fixtures (`p1_rl/fixtures/reward_v1_fixtures.json`, sha256 `00ed1bf2…`, name kept so earlier manifests still resolve):
- Every one of the 21 existing fixtures now carries a hand-computed `reward_v2` beside `reward_v1`. 7 new fixtures, and a truth C with 4 violations, cover the ceiling boundary (4 true flags = 5.0; 4 true + 1 false = 0.0), flag-all on a clean record (−3.0), and the floor (12 flags, 10 invented = −5.0). 28 fixtures in all.
- `python3 p1_rl/tests/test_reward.py`: 13/13 passed. This includes exhaustive property tests over every subset of record parameters plus two invented names, with the revision right or wrong, for truths A, B and C:
  - the exact answer is the unique v2 maximum;
  - removing a false flag never lowers v2;
  - removing all false flags strictly raises it;
  - adding a true flag within the ceiling adds exactly 1;
  - a parse failure is below every parsed answer;
  - v1's flag-all still ties perfect (the documented flaw).

Offline repricing of finished attempts (`p1_rl/tools/reprice.py`; reads grade fields only; refuses held-out):

| | v1 mean | v2 mean |
|---|---|---|
| dev base 3B, greedy (200) | +1.245 | +0.580 |
| dev SFT 3B, greedy (200) | +2.030 | +1.315 |
| dev run 1 s50, greedy (200) | +2.560 | −2.065 |
| dev run 1 s450, greedy (200) | +2.540 | −3.060 |

- v1 ranks run 1 above SFT, and v2 reverses that.

Run 1's training rollouts, repriced (14,400 completions, groups of 8):

| steps | flags/rec | v1 mean | v1 zero-variance groups | v2 mean | v2 zero-variance groups |
|---|---|---|---|---|---|
| 1–10 | 1.56 | +1.688 | 10/40 = 25.0% | +0.878 | 2/40 = 5.0% |
| 1–50 | 2.96 | +2.394 | 91/200 = 45.5% | +0.444 | 15/200 = 7.5% |
| 401–450 | 5.29 | +2.743 | 182/200 = 91.0% | −2.241 | 88/200 = 44.0% |

- Under v2, run 1's training reward would have fallen as it drifted into flag-everything.
- Near the SFT start at temperature 0.9, v2 leaves only 5% of groups without signal. Temperature is decided by the probe below.

### Hard negatives (HN v1; generator by Sonnet subagent to an Opus spec, reviewed by Opus)

- Command: `python3 p1_rl/generate_data.py --seed 20261121 --out p1_rl/splits --hard-negatives 240 --hn-seed 20261123`.
- Writes `p1_rl/splits/train_hardneg.jsonl` (sha256 `4ff21aa5b0d73a014be8f3fae46b0a4511617ccc7ebbf5de22e032ed59060b46`) and `p1_rl/splits/hardneg_manifest.json`. `HN_VERSION 1.0.0`; `GEN_VERSION` stays 1.0.0.
- Train families only: 33 of the 44 train families, 7–8 items each. Every hard-negative family needs a non-empty early-adoption line. No dev or held-out family; none of these items goes to dev or held-out.
- The default splits are byte-identical after the change. A regeneration into a temp dir matches every sha256 in `splits/manifest.json`, plus demonstrations.jsonl, and a test asserts it.

Design, from the Stage 4 finding that the policy misstates which side of the approval date the execution falls on. Every item is executed within 10 days of the new revision's approval date:

| kind | case_type | n | code on early-adoption line | execution vs new approval | governs |
|---|---|---|---|---|---|
| early_after_approval | date_trap | 120 | yes | 0 to +10 days | new |
| pending_after_approval | pending_old | 60 | no | 0 to +10 days | old |
| early_before_approval | by_date_old | 60 | yes | −10 to −1 days | old |

- Getting these right needs both the date comparison and the early-adoption line. The two old-governs kinds stop "near approval, so new" from becoming a shortcut.
- Half of each kind is near_limit: non-band parameters sit 1–5% of the parameter range outside (fail) or inside (pass) a governing edge. The no-value-within-1%-of-any-edge rule still holds.
- Violation mix follows VIOL_MIX (histogram 0–4 violations: 36/72/72/36/24). Disagreement rate 0.658.

Checks:
- `pytest p1_rl/tests -q`: 86 passed.
- Opus's independent check (`p1_rl/tools/check_hardneg.py`, which parses the prompt text with inspect_run's parser):
  - The derived answer agrees with stored truth on 240/240.
  - The date windows are exactly as in the table.
  - Early-line membership matches the kind for every item, and every execution is before the new revision's effective date.
- Share of clause parameters within 5% of their limit (Stage 4's |v − limit|/|limit| measure): train 18.4%, hard-negative normal half 20.3%, hard-negative near_limit half 56.3% (19.8% under 2%).

Run 2 plumbing (Sonnet, reviewed):
- `train_grpo.py` takes `extra_train_data`, whose only allowed entry is the hard-negative file.
  - It checks the sha256 against hardneg_manifest.json, the split `train_hardneg`, the id prefix and train families, and refuses id collisions.
  - It records every data file in train_manifest.json.
- Configs `p1_rl/configs/grpo_v2.yaml` and `grpo_v2_smoke.yaml` (20 steps, no saves). Each differs from grpo_v1 only in name, output_dir, reward_version v2 and extra_train_data. One pass over 2,040 prompts = 510 steps.

### Temperature rule, written before the probe ran

- Probe: `p1_rl/tools/temp_probe.py`. SFT 3B adapter (the run 2 start), 8 completions per prompt at temperatures 0.7 and 0.9, on 64 train prompts and 64 hard-negative prompts (seed 20261123). Generate first, then grade offline under v2.
- Keep 0.9, as in run 1, unless at 0.9 either:
  - more than 25% of groups have zero v2 reward variance on either source, or
  - more than 50% of hard-negative groups have no passing completion.
- In that case use 0.7, if 0.7 is below both thresholds. If neither temperature passes, stop and report: the data is too hard for this start, and a temperature change will not fix it.
- Keeping 0.9 when the rule allows it holds one more setting fixed between run 1 and run 2.

### Temperature probe result (2026-11-23)

- Command: `python tools/temp_probe.py generate|grade --out runs/stage5_temp_probe` (run dir gitignored). Provenance is in `provenance.json` (adapter sha256, item ids, source hashes).
- 2,048 completions: 128 prompts × 8 × 2 temperatures. Parse failures 0, length stops 0, nothing excluded. Reward v2, pricing hash `e788900c…`, grader `0c618dce…`.

| temp | source | groups | zero v2 variance | no passing completion | ≥1 right revision | right and wrong revision mixed | mean v2 | revision acc | pass |
|---|---|---|---|---|---|---|---|---|---|
| 0.7 | train | 64 | 12.5% | 32.8% | 100% | 12.5% | +1.459 | 94.9% | 34.0% |
| 0.9 | train | 64 | 9.4% | 26.6% | 100% | 15.6% | +1.410 | 95.1% | 31.8% |
| 0.7 | hard neg | 64 | 1.6% | 71.9% | 93.8% | 70.3% | +0.869 | 61.1% | 9.0% |
| 0.9 | hard neg | 64 | 3.1% | 76.6% | 92.2% | 71.9% | +0.820 | 59.4% | 7.2% |

- Revision accuracy on the early_after_approval hard negatives is about 42% at either temperature. The SFT start mostly picks the old revision on these traps, as Stage 4 found.
- Pass needs the near-limit flags right as well, and that is what keeps passes rare. **[Wrong. Corrected 2026-12-16, see that entry.]**

**The rule fires its stop branch.** At 0.9, hard-negative no-pass is 76.6%, over the 50% threshold. 0.7 does not clear it either (71.9%). Both temperatures are well under the 25% zero-variance threshold on both sources.

Reading (Opus):
- Temperature barely moves any figure, so this is not a temperature problem. That is the case the rule sends back for a decision instead of a setting change.
- The no-pass threshold was the brief's proxy for "GRPO has no relative signal". Under v1 that proxy fit, because v1 is nearly flat across failing answers.
- Under v2 the reward is graded. 97% of hard-negative groups have reward variance, and 72% split on the revision itself, which is the trap the hard negatives target.
- Decision pending from Kalif: keep 0.9 and record a rule exception, or ease the hard negatives and re-probe.

## 2026-12-08 — Handoff to ChatGPT Sol 6.2 (Kalif's decision)

- Kalif asked for the work to be handed off in its current state to ChatGPT Sol 6.2 (high effort). Claude Opus wrote `HANDOFF-2026-12-08.md` at the repo root: rules, status, uncommitted files, the open temperature decision and the next steps.
- Repo state at handoff: unchanged since 2026-11-23 until Kalif asked for a commit. Commits `42af048` (P1 Stages 3–4) and `16e36b7` (P1 Stage 5, log, handoff) were made after both test suites passed (p1_rl 86, p2_pipeline 46). No GRPO run 2, no smoke run.
- The temperature decision (§5 of the handoff) was still open at handoff.

## 2026-12-16 — Correction to the Stage 5 probe reading, status report (Opus)

**Correction.** The 2026-11-23 probe reading said near-limit flags keep hard-negative passes rare. The probe's own data does not support that. Both temperatures pooled, SFT 3B, nothing excluded:

| slice | attempts | pass | right revision | pass given right revision |
|---|---|---|---|---|
| hard negatives, near_limit | 576 | 56 = 9.7% | 58.0% | 16.8% |
| hard negatives, normal values | 448 | 27 = 6.0% | 63.2% | 9.5% |
| all hard negatives | 1,024 | 83 = 8.1% | 617 = 60.3% | 83/617 = 13.5% |
| train | 1,024 | 337 = 32.9% | 973 = 95.0% | 337/973 = 34.6% |

- The near_limit items pass slightly more often than the normal ones. This is 36 and 28 items, so the difference itself is not a finding.
- Passes are rare for two reasons: the revision is wrong more often, and the flags are wrong more often even when the revision is right. The clause is right on every attempt with the right revision. Why the flags fail more often than on train is not known.
- Consequence for the open decision: dropping the near_limit half is unlikely to clear the no-pass threshold. The recommendation to keep 0.9 stands on the reward variance (62/64 hard-negative groups at 0.9), not on the near-limit explanation.
- Source: `p1_rl/runs/stage5_temp_probe/completions.jsonl`, re-graded with grader 1.0.0.

**Decision status.** Kalif has not chosen a temperature (answered "Not yet" on 2026-12-16). No smoke run and no GRPO run 2. The repo shows no work by Sol since the handoff.

**Status report.** `docs/STATUS-REPORT-2026-12-16.pdf`, 5 pages, covers both projects: what, why, status and remaining steps. Its result tables were checked against the run summaries.

**GitHub copy (Kalif's request, 2026-12-16).** Private repository `hiddenlif/rl-pipeline`.
- GitHub blocked the first push because the commits carried Kalif's private email. Kalif chose to hide it, so all 10 commits were rewritten with GitHub's no-reply address. Files, dates, names and messages were verified identical.
- Every commit ID changed. Entries above and the checkpoint manifests use the original IDs; `docs/COMMIT-MAP.md` maps them. The original history is kept on this PC only.
- `runs/` and `checkpoints/` are gitignored, so the trained adapters and raw outputs are not on GitHub. Held-out items are in the repo, which is one reason it must stay private.

**Backup (2026-12-16).** `rl-pipeline-backup-2026-12-16.zip`, 298 MB, sha256 `851932ba5c4d861a483030d54c3b469d7531b8ff7eb4f8a367d2514f7a3959c7`. Built in the Windows Downloads folder for Kalif to move to Google Drive.
- Holds the three final adapters (sft_3b, sft_7b, grpo_v1) with their records, all of `p1_rl/runs/` and `p2_pipeline/runs/`, a bundle of `main`, SHA256SUMS and restore steps in README.txt.
- Leaves out grpo_v1's in-between checkpoints with their optimizer states, and the `sft_start` weights (same sha256 prefix as sft_3b, `5ddd2634`). The base models can be downloaded again.
- Restore test from a fresh unpack: 291/291 checksums match, files identical to the originals, the three adapters open, `pytest p1_rl/tests -q` gives 86 passed in the restored copy.
- Make a new one after GRPO run 2.

## 2026-12-16 — Outside review (Astra), new run 2 rule, temperature decided (Opus)

Kalif had the status report reviewed by another model (Astra 6.3). It saw the report only, no code or data. Kalif approved acting on it, then asked for both projects to be carried to completion.

**Main point of the review:** hold run 2 until reward v2 is shown to rank answers well within each group of eight. Checked first on the old probe's saved answers, then on fresh prompts under a rule fixed in advance.

Saved probe answers, both temperatures:
- In the 123 groups with a passing answer, v2 puts a pass alone on top in 123. v1 does so in 41 and ties it with a wrong answer in 82.
- Errors with the right revision, hard negatives (617 attempts): 83 pass, 192 false flags only, 137 missed only, 205 both. No wrong clause and no parse failure. Train has the same error types at lower rates.

**Rule:** `p1_rl/RUN2_PLAN.md`, sha256 `4254ef0161328217609d00929bf7608b91849fbc8a2079a48e7f9155a7f49c6d`, written before the fresh answers were generated. It replaces the 2026-11-23 temperature rule, whose stop stands as recorded. It also fixes run 2's held-out targets and live stop limits.

**Fresh check:** `p1_rl/tools/ranking_check.py generate|grade`, output `p1_rl/runs/stage5_ranking_check/`. 64 train and 64 hard-negative prompts, none from the first probe, 2,048 answers, 0 unparsed, 0 at the length limit. Intervals resample SOP families.

| condition | 0.7 | 0.9 |
|---|---|---|
| 1. groups with a spread of rewards, train / hard | 60/64, 64/64 | 62/64, 64/64 |
| 2. a pass alone on top, where one exists | 69/69 | 64/64 |
| 3. hard groups with no pass: top pick minus group average, false flags | -0.44 [-0.59, -0.31] | -0.57 [-0.73, -0.42] |
| 3. missed violations | -0.16 [-0.27, -0.04] | -0.29 [-0.43, -0.15] |
| 3. right revision | +0.22 [+0.11, +0.33] | +0.21 [+0.13, +0.31] |
| 4. right revision favoured in mixed hard groups | 42/46 | 44/47 |
| 5. flags correct on hard answers with the right revision | 379/633 | 340/578 |
| no passing answer, hard (reported, not a gate) | 37/64 | 40/64 |

Both temperatures clear, so the rule picks **0.9**, equal to run 1. Both v2 configs already held 0.9; only the comment changed.

**Corrections from the review:**
- The success threshold "62.7% precision" was rounded up past SFT's own 62.657%. Targets now use 349/557.
- Earlier intervals resampled items. `p1_rl/tools/family_interval.py` resamples the 12 SOP families, from the harness's own per-family counts: SFT vs base +11.7 points [+4.7, +18.3]; run 1 vs SFT -23.3 [-30.0, -17.0]. Both conclusions hold.
- Paired counts, both pass / gained / lost / both fail: SFT vs base 12/59/24/205; run 1 vs SFT 0/1/71/228.
- P2's 20-attempt concurrency test used echo and sleep jobs, not the model. Only the 5-attempt smoke used real generation.
- The answer key has been checked by `inspect_run.py`, which sees only the prompt text and shares no code with the generator. The same author (Claude) wrote both, so a shared misreading of the task would not show.

**New risk to watch:** on hard answers with the right revision, 59% of flags are correct at 0.9 here and 55% in the first probe. Under 50%, v2 would reward silence. The stop limits include violations caught for that reason.

Not adopted now: paired one-feature variants of the hard items, and a continued-SFT control. A third run with v2 and no hard negatives is to be decided after run 2.

Tools: `ranking_check.py`, `watch_run.py` (stop limits; on run 1's rollouts it stops at step 40), `family_interval.py`. Tests: `pytest p1_rl/tests -q` gives 103 passed.

## 2026-12-16 — P2 Stage 4, failure injection (Opus)

Tests: `p2_pipeline/tests/test_failure_injection.py`, written before any fix. Real containers running the agent's test modes; no model.

| injected | what the ledger shows |
|---|---|
| pool SIGKILLed with 2 attempts running, then resumed | both recorded as `crash`, rerun, each episode counted once; infra rate 2/7 |
| killed after the result row was inserted, before the commit | no row left; attempt closed as `crash` and rerun |
| killed just after the commit | result kept; not rerun |
| two pools on one batch at the same time | 8 episodes, 8 attempts, both pools did work |
| Docker refuses the first 2 containers | 2 `crash`, retried, all 3 pass |
| grader SIGKILLed while writing score 3 of 4 | 2 scores kept unchanged, the other 2 written on rerun |
| 24 mixed episodes (wrong answers, bad exits, no output, hangs, out of memory, grader bugs) | pass 11, agent failure 6, infra failure 4, unscored 3 = 24; infra rate 11/31 attempts, grader error rate 3/20 |
| rescored with a second grader version | scores added, none changed; 17 paired, 0 flips, 3 unscored pairs |

**Defect found and fixed.** Counting was right in every case. But a pool that died left its containers behind for good, still running if their job was. `pool.sweep_stale_containers` now runs at the start of every batch. It removes a container only if this ledger already holds a result for its attempt, so another pool's live work and other ledgers' containers are left alone (tested).

`pytest p2_pipeline/tests -q`: 54 passed, 0 pipeline containers left. The stop condition (double count or lost attempt) does not fire.

**Engine note.** Docker Desktop (29.10.1) started itself after the PC's restart on 2026-12-15 and owns the socket again. It is running other work of Kalif's, and switching back needs `wsl --shutdown`, which would kill training. These tests therefore ran on Desktop. The scale run will record which engine it uses.

## 2026-12-16 — P1 Stage 6, GRPO run 2 (launch)

- **Trial run:** `run_grpo_v2.sh grpo_v2_smoke`, 20 steps, exit 0, 18.6 minutes. Started from SFT `5ddd2634…`, 2,040 rows (1,800 + 240, both hashes checked), reward v2 on all 640 answers, 0 unparsed, 0 at the length limit, GPU peak 14,977 of 16,311 MiB. 1.69 flags per record, 58% of violations caught, 6 of 80 groups without a reward spread. Within all stop limits.
- **Run 2:** `tmux` session `grpo2`, `bash p1_rl/run_grpo_v2.sh`, config `grpo_v2.yaml`, 510 steps. `guard_grpo_v2.sh` runs beside it and interrupts training if a limit in RUN2_PLAN.md section 3 is hit.
- Other work of Kalif's shares the PC during this run (CPU and memory, not the GPU), so it may run slower than run 1.

## 2026-12-16 — P2 Stage 5, the exporter, and the Stage 6 scripts (Sonnet, reviewed by Opus)

Contract: `p2_pipeline/EXPORT_SPEC.md` (Opus). Files: `export.py`, `train_on_export.py`, `scale_run.py`, `p1_repriced.py`, and tests.

- **Reads the ledger only.** The exporter follows two pointers per episode, the answer and the prompt, and checks each against the ledger's hash. A bad pointer aborts the export and leaves no file. It never lists a directory.
- **Nothing disappears.** `episodes.jsonl` plus `not_exported.jsonl` always equals the batch. Infrastructure failures and unscored episodes are listed with their cause. The report puts the rate over all episodes beside the rate over graded ones.
- **Splits.** `p1_episodes.load_items` now also loads `train` and `train_hardneg`; held-out is still refused before any file is opened. `train_on_export.py` refuses anything but a `train` export, so nothing trains on dev.
- `bundle.json` bytes are unchanged (a test pins one hash), so episode identity is unchanged. `truth.json`, which the container never sees, gained the slice tags.

Review (Opus):
- Read every script. Ran the full suite: `pytest p2_pipeline/tests -q` gives 148 passed, 0 containers left.
- Nine deliberate bugs, one at a time, each caught by a test: answer hash, prompt hash or split not checked; agent failures dropped; failures hidden from the denominator; a grader error's cause lost; test jobs reported as real; training on an edited export; a changed plan resuming an old batch.
- Fixed: six files had Windows line endings.
- Fixed: the speed comparison ran the same items twice against one server, so vLLM's prompt cache would have sped up the second run (concurrency 4). `serve_model.sh --no-prefix-cache` turns the cache off for it.
- Not yet run: the export-trains job, the speed comparison and the 200-episode run. They need the GPU, after run 2.

## 2026-12-16 — P1 Stage 6, run 2 training finished (written before any dev or held-out score existed)

- **Training:** 510 steps, exit 0, 7.3 hours, GPU peak 15,325 of 16,311 MiB. 16,320 answers, all scored with reward v2. Final adapter sha256 `b96c8137…`. No stop limit was hit in any of the 25 complete blocks.
- **False flags fell.** Training answers, steps 1-50 to steps 451-510: false flags per record 0.43 to 0.27, correct flags 1,775/2,463 to 2,315/2,839, violations caught 1,775/3,016 to 2,315/3,272. Run 1 rose above 3 false flags per record by step 100.
- **A new failure appeared: "the newer revision always governs".** Right revision on training answers, by case type:

| case type (revision that governs) | steps 1-50 | 201-250 | 351-400 | 401-450 | 451-510 |
|---|---|---|---|---|---|
| date trap (new, by early adoption) | 80/176 | 134/192 | 217/240 | 157/160 | 232/232 |
| pending (old) | 112/152 | 50/152 | 38/144 | 0/120 | 0/168 |
| old by date (old) | 461/464 | 454/456 | 369/424 | 309/392 | 338/624 |

  The answers state false date comparisons to fit, such as "executed on 2021-01-18 ... after the Rev 04 effective date of 2022-02-22".
- **The stop limits did not cover this.** They watch flags, violations caught and parsing, not the revision.
- **Answers stopped varying.** Groups of 8 with identical text: 11/200 in steps 1-50, 151/240 in steps 451-510. A group with one reward value teaches GRPO nothing, so a wrong rule that fills a group is no longer corrected.
- **Prediction:** on dev, date traps improve, pending items fail on the revision, old-by-date items get worse late in training, and the last checkpoints score below the best earlier one.
- **No change of plan:** RUN2_PLAN.md section 4 scores the final adapter on held-out, once. An earlier checkpoint is not swapped in.

## 2026-12-16 — P1 Stage 6, run 2 scored: inconclusive against SFT (Opus)

- **Scoring:** 11 dev checkpoints, then held-out once on the final adapter. `grpo2_eval.exit` 0.
- **Held-out:** 91/300 against SFT's 71/300. Paired: 39 both pass, 52 gained, 32 lost, 177 both fail. Family interval 0.0 to +13.3 points. Correct flags 325/373, violations caught 325/525, pass^4 89/300.
- **Outcome under RUN2_PLAN.md section 4:** inconclusive. Three of four conditions met. The interval's lower bound is exactly 0.0 (2.73% of all family resamples are at or below zero; the cutoff is 2.5%).
- **Against run 1:** +90 items, family interval +25.3 to +34.7. Over-flagging is fixed.
- **Prediction check:** all parts held on dev. Date traps 40/40 on the right revision, pending 0/20, old by date 20/50. The final adapter passes 58/200; step 400 passes 74/200.
- **Not done on purpose:** step 400 was not scored on held-out.
- **Inspection:** 40 failed and 40 passed dev answers read. First errors over all 142 dev failures: missed violation 74, wrong revision 50, false flag 18. The grader agrees with the independent derivation on 200/200 dev and 16,320/16,320 training answers.
- `inspect_run.py` now also loads `train_hardneg`, so it can audit run 2's training answers.
- **Reports:** `p1_rl/reports/stage6_grpo2.md`, `stage7_failure_families.md` (the brief's one-page write-up), `stage6_grpo2_sample.json`.
- **Next change, if Project 1 continues:** SFT demonstrations that write out every comparison, reward v2 unchanged, with a stop limit on the right revision per case type.

## 2026-12-16 — P2 Stage 6, scale run, speed test and export check (Opus)

- **Commands:** `serve_model.sh Qwen/Qwen2.5-3B-Instruct --lora sft=... --no-prefix-cache`; `scale_run.py bench` twice (second with `--workdir p2_pipeline/runs/stage6/repeat`); `scale_run.py scale`; `train_on_export.py p2_pipeline/runs/stage6/bench/export_c4 --steps 5`. All exit 0.
- **Scale:** 200 episodes, 200 attempts, 0 lost, 0 infrastructure failures, 374 s at concurrency 4. Untouched model 14/100, SFT 25/100. The two grader versions agree on 200/200.
- **Against the frozen harness:** pass or fail agrees on 91/100 and 99/100. Direct requests to the server differ from the harness as much as the pipeline does, so the cause is request batching on the server.
- **Speed:** 179.7 s to 112.3 s, then 177.3 s to 49.6 s. One 72.8 s stall explains the first. Other work loaded the PC throughout.
- **Export trains:** 11 passing rows of 40, 5 steps, inputs unchanged by hash.
- **Report:** `p2_pipeline/reports/stage6_scale_run.md`.
- Engine: Docker Desktop, left running because Kalif's other work uses it.
- Both projects' planned stages are complete.

## 2026-12-16 — Status report replaced, handoff closed

- `docs/STATUS-REPORT-2026-12-16.pdf` now covers both finished projects. It corrects the earlier version: the success threshold is 349/557, intervals resample SOP families, the 20 pool attempts were test jobs without the model, the generator and the answer-key check share one author, and the temperature rule change is stated.
- Tests: `pytest p1_rl/tests -q` 103 passed, `pytest p2_pipeline/tests -q` 148 passed, 0 pipeline containers left.
- Backup: `rl-pipeline-backup-2026-12-16-final.zip` in the Windows Downloads folder. It adds grpo_v2 (final and step 400) and the Stage 6 ledgers.

## 2026-12-16 — Repository presentation

- Kalif asked for everything on GitHub, presented like a lab's published study. Added a front page, seven figures in light and dark plus a banner, section guides, a model card and a citation file.
- `results/` holds run summaries, paired comparisons and training curves, copied by `p1_rl/tools/publish_results.py`. `p1_rl/tools/make_figures.py` draws every figure from those files.
- `weights/` holds the four final adapters through Git LFS, with Qwen's license files and notice. The 3B license is non-commercial.
- Raw answers stay out of Git, because they include held-out answers. They are in the backup zip.
- The new SFT demonstrations are on hold at Kalif's request. Nothing for them has been written.

## 2026-12-16 — Badges and automatic tests

- Kalif asked for tools that improve how the repository looks. Added Shields.io badges to the front page and model card, in the figure colors.
- Added `.github/workflows/tests.yml`, which feeds the test status badge. It runs both test folders on GitHub's machines after each code push, with the packages in `requirements-ci.txt`. It does not download the model weights.
- Rejected: profile stats cards (they would show 0 stars and 0 forks), Figma, Chromatic and Vercel or Netlify (the repository has no app or design file).
- First run on GitHub failed: Docker Hub refused the base image (too many requests from a shared address). The Project 1 tests passed, 125 of 148 Project 2 tests passed and the 23 that need the image did not run. The workflow now pulls the same image from a mirror.
- Second run on GitHub, commit `50c7b24`: 103 passed in Project 1 and 148 passed in Project 2, none skipped. Run 49900451556. Both pages checked on GitHub and every badge loads.
