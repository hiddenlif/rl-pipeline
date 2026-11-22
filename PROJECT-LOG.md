# PROJECT-LOG

## 2026-11-21 — Setup, session 1 (stopped early for a Windows update restart)

Plan: C:\Users\khshe\.claude\plans\memoized-greeting-breeze.md

Ways the PC differs from the brief:
- WSL runs Ubuntu 26.04.1 with system Python 3.14.4, not 24.04 with 3.12. The venv uses a uv-managed Python 3.12 (`uv venv --python 3.12 ~/qwen-rl`), because the vLLM and TRL wheels target 3.10–3.13.
- `.wslconfig` was already set: 24 GB memory, 16 processors, 8 GB swap. systemd was already on in /etc/wsl.conf.
- Docker: we chose native docker.io inside WSL, started by systemd. Docker Desktop's Ubuntu integration stays off.
- Logging: tensorboard. No wandb.
- Mac-only skills not installed here: experiment-harness, evidence-ledger, stateful-sequence-testing, frontier-independent-correctness. The three project skills cover their rules.

Done:
- Gate 1 passes: `nvidia-smi` inside WSL shows the RTX 5060 Ti on Windows driver 621.24.
- The repo exists at ~/rl-pipeline, with p1_rl/, p2_pipeline/, the package docs in docs/, and .gitignore. Nothing is committed yet.
- CLAUDE.md and the three project skills are installed in the Windows session folder (Excavator PC\Opus).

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

Not done (resume here):
- Then P1 Stage 3 (the GRPO run 1 scaffold, Sonnet; reward v1 already exists), after the held-out decision above.
