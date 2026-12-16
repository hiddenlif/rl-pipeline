# Commit map: original IDs to current IDs

On 2026-12-16 the author email in every commit was replaced with GitHub's no-reply address before the first push. That changed every commit ID. Files, dates, names and messages are identical on all 10 commits.

Records written before this date use the original IDs: PROJECT-LOG.md, HANDOFF-2026-12-08.md, commit messages and the `train_manifest.json` files in `checkpoints/`. Those records were not edited. Look the ID up here.

The original history is kept on Kalif's PC only: `refs/backup/original-main` in the local repo, and `~/rl-pipeline-original-history-2026-12-16.bundle`. Do not push either one; they contain the private email.

| original | current | commit |
|---|---|---|
| `ac32ac83329228c80fc8bfec499d61d84bf978e9` | `bbf66cbe410f3051aecf0384d39dfb98e0afc06d` | P1 Stages 0-1: environment, data, frozen grader and harness, baselines |
| `438bc1e9ae892788eb237b8bd8984a7200340c59` | `039141f5273e0eae7f3eef9f56bc21378267466b` | P1 Stage 2: SFT scaffold (train_sft.py, 3B bf16 LoRA and 7B QLoRA configs, tests) |
| `2a7d5d4523bc70b17e6028f15ed8dde4cf770381` | `60a95e7710cb7f8d94c9c7f712d4810699cdf1ff` | P1 Stage 2: SFT results (3B and 7B, dev and held-out) and held-out run script |
| `201e287bd5f5b3da431fdadb2bf771516596c8d6` | `976665fee09de952c55b153620eb6b4bfa857355` | P2 Stages 1-3: append-only ledger, Docker worker, pool, grader service |
| `794c148c6de2cb0a9f8b7dc4e88c916f597e231b` | `c4b1671abfac45ba7f20c3f5d21d91517dbd0767` | P1 Stage 3: GRPO run 1 scaffold (continues the 3B SFT adapter, reward v1, vLLM colocate) |
| `1b30f19c95bb46a7c686c837117fe3961a41a411` | `34b449682d8d74d6af8909a6b9479f266a8d852e` | P1 Stage 3: GRPO run 1 launch script |
| `42af048766bf70cab95e715441ae52521dc3324e` | `18bafc7fedd7afaf9d4daabfaa20704925aeb223` | P1 Stages 3-4: GRPO run 1 evaluation scripts and inspection |
| `16e36b70877b0319f55726d5765acdd65527fb6d` | `5a3938280b262553872cfefed6bce5403f899019` | P1 Stage 5: reward v2, 240 hard negatives, run-2 plumbing; handoff brief |
| `db8e2721fbd17922dc96b3228cad91a78d77c7fe` | `d74e8fe7c9d725d9d41da3da7bb738aa2548876f` | Handoff: record the Stage 3-5 commits in the brief and the log |
| `b6b36dfd805713746b0404b1cc9719d927fac866` | `188174c0eb9c22bf142d88883dd38967206094a2` | Correct the Stage 5 probe reading; add the status report |
