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

Not done (resume here):
- Stage 2 is done. The log update and `run_stage2_heldout.sh` are not committed yet (`run_stage2_sft.sh` went in with `438bc1e`).
- Next, in handoff order: P2 Stages 1–3 (the ledger, Opus, test-first; the worker and pool, Sonnet), then P1 Stage 3 (the GRPO run 1 scaffold, Sonnet; reward v1 already exists).
