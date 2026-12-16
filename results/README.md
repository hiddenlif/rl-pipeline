# Results

Every number and figure on the front page comes from these files. `p1_rl/tools/publish_results.py` copies them from the recorded runs.

| Path | Contents |
|:--|:--|
| [`evals/`](evals/) | One folder per scored model: summary, provenance and paired comparisons |
| [`paired_comparisons.json`](paired_comparisons.json) | Gained, lost and family-level intervals on the held-out set |
| [`training_curves.json`](training_curves.json) | Training answers averaged over blocks of steps |

Folder names read as split, model size, then model. `heldout_3b_grpo2` is RL run 2 on the held-out set. `dev_3b_grpo2_s400` is its step 400 checkpoint on the development set.

Raw answers are not here. They include held-out answers, which nothing may inspect or tune against.
