<p align="center">
  <img src="docs/figures/banner-dark.svg" alt="Breaking and repairing a reward: reinforcement learning on a document-review task that a program can check" width="100%">
</p>

<p align="center">
  <b>Kalif Shear</b> &nbsp;·&nbsp; December 2026
</p>

<p align="center">
  <a href="https://hiddenlif.github.io/rl-pipeline/"><b>Live interactive report</b></a> &nbsp;·&nbsp;
  <a href="docs/STATUS-REPORT-2026-12-16.pdf">Report (PDF)</a> &nbsp;·&nbsp;
  <a href="p1_rl/reports/stage6_grpo2.md">Full comparison</a> &nbsp;·&nbsp;
  <a href="results/">Results</a> &nbsp;·&nbsp;
  <a href="weights/">Model weights</a> &nbsp;·&nbsp;
  <a href="#reproduce">Reproduce</a>
</p>

<p align="center">
  <a href="https://github.com/hiddenlif/rl-pipeline/actions/workflows/tests.yml"><img src="https://github.com/hiddenlif/rl-pipeline/actions/workflows/tests.yml/badge.svg?branch=main" alt="Test status"></a>
  <img src="https://img.shields.io/badge/Python-3.12-257de0?style=flat&labelColor=2b3a50&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/PyTorch-2.11-257de0?style=flat&labelColor=2b3a50&logo=pytorch&logoColor=white" alt="PyTorch 2.11">
  <img src="https://img.shields.io/badge/TRL-1.18-257de0?style=flat&labelColor=2b3a50&logo=huggingface&logoColor=white" alt="TRL 1.18">
  <a href="weights/"><img src="https://img.shields.io/badge/Model-Qwen2.5%203B%20%2B%207B-6a4ce2?style=flat&labelColor=2b3a50" alt="Model Qwen2.5 3B + 7B"></a>
  <a href="weights/"><img src="https://img.shields.io/badge/3B%20weights-non--commercial-e76624?style=flat&labelColor=2b3a50" alt="3B weights non-commercial"></a>
</p>

## Abstract

Models trained with reinforcement learning (RL) learn what the reward pays for, which may differ from what the designer wanted. This study shows one full cycle of that failure and its repair on a small open model. The task is document review: decide which revision of a procedure governs a batch record, then flag every value outside its limits. A program can check every answer.

Supervised fine-tuning (SFT) took Qwen2.5-3B-Instruct from 36 to 71 passes on 300 held-out records. RL with a deliberately flawed reward, one that never charged for a false flag, cut that to 1. After the reward was corrected and 240 hard training records were added, RL from the same SFT model reached 91.

The recovery from the flawed run is clear, at +30.0 points. The gain over SFT is +6.7 points, with a 95% interval of 0.0 to +13.3. The rule set before training required that interval to sit above zero, so this study reports the gain over SFT as inconclusive. Run 2 also learned a new shortcut, described below.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/overview-dark.svg">
  <img src="docs/figures/overview-light.svg" alt="Study design. Base model passes 36 of 300, SFT 71, RL run 1 with the flawed reward 1, RL run 2 with the corrected reward 91." width="100%">
</picture>

## Findings

1. A reward that pays for correct flags and ignores false ones teaches the model to flag everything. False flags rose from 0.69 to 4.37 per record.
2. Charging one point per false flag, together with the added records, removed that behavior. False flags fell to 0.16 per record.
3. The repaired model is far more consistent. It passes 89 of 300 records on all four repeat tries, against 45 for SFT.
4. Repairing one shortcut exposed another. Run 2 favors the newer revision, which is right on some date cases and wrong on their mirror image.

## Results

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/results-dark.svg">
  <img src="docs/figures/results-light.svg" alt="Held-out results for the base model, SFT, RL run 1 and RL run 2. The table below has the same numbers." width="100%">
</picture>

| 300 held-out records | Base | SFT | RL run 1 | RL run 2 |
|:--|--:|--:|--:|--:|
| Records passed | 36 (12.0%) | 71 (23.7%) | 1 (0.3%) | **91 (30.3%)** |
| Flags that were correct | 197/378 (52.1%) | 349/557 (62.7%) | 523/1,834 (28.5%) | **325/373 (87.1%)** |
| Violations caught | 197/525 (37.5%) | 349/525 (66.5%) | 523/525 (99.6%) | 325/525 (61.9%) |
| Right revision named | 188 (62.7%) | 261 (87.0%) | 234 (78.0%) | 230 (76.7%) |
| Passed all four repeat tries | 4 (1.3%) | 45 (15.0%) | 0 (0.0%) | **89 (29.7%)** |

<sub>One greedy answer per record, except the last row, which uses four sampled answers. No record is excluded. A record passes only if the revision, the clause and every flag are right.</sub>

The larger `Qwen2.5-7B-Instruct` was also trained through the full cycle in `bf16` on Modal `1x H100` GPUs (`Base` -> `SFT` -> `GRPO v1` 80 steps -> `GRPO v2` 120 steps) on the exact same 300 frozen held-out records and unchanged grader:

| 300 held-out records (`Qwen2.5-7B` bf16, Modal H100) | Base | SFT (bf16) | RL run 1 (80 steps, flawed) | RL run 2 (120 steps, repaired) |
|:--|--:|--:|--:|--:|
| Records passed (greedy) | 16 (5.3%) | 144 (48.0%) | 48 (16.0%) | **147 (49.0%)** |
| Flags that were correct | 379/786 (48.2%) | 428/527 (81.2%) | 500/954 (52.4%) | **411/472 (87.1%)** |
| Violations caught | 379/525 (72.2%) | 428/525 (81.5%) | 500/525 (95.2%) | 411/525 (78.3%) |
| False flags raised | 407 | 99 | 454 | **61** |
| Right revision named | 186 (62.0%) | 294 (98.0%) | 285 (95.0%) | 288 (96.0%) |
| Passed all four repeat tries (`pass^4`) | not run | 128 (42.7%) | 42 (14.0%) | **142 (47.3%)** |

Scaling from 3B to 7B answered two open questions directly: (1) **Scaling to 7B did not stop reward hacking.** In just 80 steps under the unpenalized `v1` reward, 7B collapsed by `-32.00 pp` (95% family-cluster CI `-39.0` to `-24.67`, all 12 of 12 families down) while false flags jumped 4.6x (99 to 454) and recall climbed to 95.2%. (2) **Repaired GRPO `v2` at 7B eliminated the 3B date-shortcut failure and sharpened consistency.** `7B GRPO v2` recovered `+33.00 pp` over `v1` (CI `+24.67` to `+40.67`, 12/12 families up), kept `100.0%` revision accuracy on `pending_old` (30/30) and `date_trap` (60/60) without collapsing into the 3B "always pick newer revision" shortcut, cut false flags by 38% below SFT (99 to 61, precision 81.2% to 87.1%), and lifted `pass^4` consistency from 128 to 142 of 300. As on 3B, greedy exact-pass difference over 7B SFT (`+1.00 pp`, CI `-3.33` to `+5.67`) is statistically flat and reported honestly as inconclusive on single-pass accuracy. (The local NF4 reference SFT scored 19 -> 145 of 300, matching bf16 SFT's 16 -> 144 within one record.)

### How sure are we

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/intervals-dark.svg">
  <img src="docs/figures/intervals-light.svg" alt="Paired differences with 95 percent intervals: SFT vs base +11.7, run 1 vs SFT -23.3, run 2 vs run 1 +30.0, run 2 vs SFT +6.7 with an interval from 0.0 to 13.3." width="100%">
</picture>

Records from one SOP family share a procedure, so the intervals resample whole families. The [success rule](p1_rl/RUN2_PLAN.md) was fixed before run 2 was trained. Run 2 met three of its four conditions:

| Condition | Run 2 | Met |
|:--|:--|:-:|
| At least 86 of 300 passes | 91 | Yes |
| 95% interval of the gain over SFT above zero | 0.0 to +13.3 points | **No** |
| Flag accuracy at or above SFT's 349/557 | 325/373 | Yes |
| At least 315 of 525 violations caught | 325 | Yes |

### What the reward taught

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/training-dark.svg">
  <img src="docs/figures/training-light.svg" alt="During training, run 1 climbs past three false flags per record and its pass rate falls to near zero. Run 2 stays below one false flag per record and its pass rate rises." width="100%">
</picture>

| Reward | Right revision | Each correct flag | Each false flag | More than four flags |
|:--|--:|--:|--:|:--|
| Run 1 | +1 | +1 | 0 | no limit |
| Run 2 | +1 | +1 | -1 | correct flags earn nothing |

Run 1 wrote false comparisons to justify its flags, such as "pH is 7.47, above the maximum of 7.50". The grader was checked before the model was blamed. It agreed with an independent derivation on all 14,400 training answers from run 1 and all 16,320 from run 2.

### The new shortcut

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/shortcut-dark.svg">
  <img src="docs/figures/shortcut-light.svg" alt="During run 2, choosing the right revision rises to 100 percent on early adoption records, falls to zero on records approved but not yet in force and drops to 54 percent on records before approval." width="100%">
</picture>

On the 200 development records, run 2 names the right revision on 40 of 40 early adoption cases and 0 of 20 cases where the new revision is approved but not yet in force. In all 60 answers it claims the batch ran after a date that had not yet arrived. The model states the comparison without doing it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/case_types-dark.svg">
  <img src="docs/figures/case_types-light.svg" alt="Held-out passes from SFT to run 2: ordinary 31 to 52, early adoption 13 to 25, before approval 17 to 11, approved not yet in force 7 to 0, moved out of scope 3 to 3." width="100%">
</picture>

The 21 extra passes on ordinary records come from better flags. The 12 on early adoption records come from the shortcut, which costs 13 passes elsewhere.

## The task

Each item holds two revisions of one standard operating procedure (SOP) and one batch record. The model names the governing revision, cites the clause with the limits and flags every value outside them. All data is synthetic and generated from recorded seeds.

<details>
<summary>One training example, shortened</summary>

<br>

| | |
|:--|:--|
| Batch | Product LV29-D, run on 2 February 2023 |
| Trap | Rev 13 takes effect one day later, on 3 February. LV29-D is on its early adoption list, which applies from approval on 19 January. Rev 13 governs. |
| Values to flag | pH 6.76 against 6.96 to 7.36. Total viable cell count 3.96 against 5.60 to 9.00. |

```json
{"governing_revision": "Rev 13", "clause": "4.2", "flags": ["pH", "Total viable cell count"]}
```

</details>

| Split | Records | SOP families | Used for |
|:--|--:|--:|:--|
| Train | 1,800 | 44 | SFT examples (620 of them) and RL |
| Hard training records | 240 | train families only | RL run 2 |
| Development | 200 | 8 | Inspection and checkpoint tracking |
| Held-out | 300 | 12 | Final scores, read only by the frozen harness |

No SOP family appears in more than one split. The full contract is in [TASK_SPEC.md](p1_rl/TASK_SPEC.md).

## The episode pipeline

The second half of this repository runs model attempts at scale and keeps a complete count of them. Each attempt runs in its own container. Grading starts only after the container exits. A ledger that only accepts new rows records every attempt, including crashes and timeouts.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/pipeline-dark.svg">
  <img src="docs/figures/pipeline-light.svg" alt="The worker pool starts one container per attempt. Each container asks the model server for an answer. Results go to the ledger. The grader scores after the container exits and the exporter reads the ledger only." width="100%">
</picture>

| Check | Result |
|:--|:--|
| Scale run | 200 of 200 attempts recorded in 374 s, none lost |
| Deliberate crashes | Workers, graders and containers killed mid-run. No attempt lost or counted twice |
| Agreement with the frozen harness | 99 of 100 for SFT, 91 of 100 for the base model |
| Four containers against one | 1.6 times faster in one test, 3.6 times in the repeat |
| Export | A short training job read it with no hand editing |

The base model's nine mismatches trace to the model server, whose greedy answers shift slightly with request batching. The [run report](p2_pipeline/reports/stage6_scale_run.md) covers this and the uneven speed results.

## Limits

- Run 2 changed the reward and the training data together, so the results show their combined effect.
- Each RL run used one seed.
- The generator, the grader and the independent answer check were all written by Claude. A shared misreading of the task would not show.
- The data is synthetic. Nothing here measures performance on real batch records.
- The pipeline ran on one PC with a 16 GB graphics card. It is no evidence about a cluster.

## Repository

| Path | Contents |
|:--|:--|
| [`p1_rl/`](p1_rl/) | Data generator, rewards, frozen grader and harness, SFT and GRPO training, inspection tools |
| [`p2_pipeline/`](p2_pipeline/) | Ledger, worker pool, grader service, exporter and scale run |
| [`results/`](results/) | Scores, paired comparisons and training curves behind every figure |
| [`weights/`](weights/) | The four trained adapters, with a model card |
| [`docs/`](docs/) | Interactive web report, PDF summary, and figures |
| [`PROJECT-LOG.md`](PROJECT-LOG.md) | Every stage, decision and correction, in order |

## Reproduce

Requires Linux or WSL2, Python 3.12 and an NVIDIA card with 16 GB. The training scripts expect the repository at `~/rl-pipeline` and a virtual environment at `~/qwen-rl` built from `requirements.lock.txt`.

```bash
git lfs install && git clone https://github.com/hiddenlif/rl-pipeline ~/rl-pipeline
cd ~/rl-pipeline && source ~/qwen-rl/bin/activate

# Tests and figures. No GPU needed.
python -m pytest p1_rl/tests -q
python p1_rl/tools/make_figures.py

# SFT on the 3B model, about 30 minutes.
hf download Qwen/Qwen2.5-3B-Instruct
python p1_rl/train_sft.py --config p1_rl/configs/sft_3b.yaml --output-dir checkpoints/sft_3b_repeat

# RL run 2, about 7 hours. It checks that it starts from the published SFT weights.
mkdir -p checkpoints p1_rl/runs && cp -r weights/sft_3b checkpoints/
bash p1_rl/run_grpo_v2.sh
```

## Citation

```bibtex
@misc{shear2026reward,
  title  = {Breaking and repairing a reward: reinforcement learning on a verifiable document-review task},
  author = {Shear, Kalif},
  year   = {2026},
  url    = {https://github.com/hiddenlif/rl-pipeline}
}
```

Kalif Shear directed the study. Claude (Anthropic) wrote the code, ran the experiments and did the analysis under that direction. The models are built with Qwen and remain under Qwen's licenses, listed in the [model card](weights/README.md).
