# Project 2 run report: 200 attempts, speed test and export check

Author: Claude Opus. Figures come from the ledgers under `p2_pipeline/runs/stage6/` through the exporter. Batch `batch-bccc26ebb03a42ed`, image `sha256:108af16a4922`, graders `1.0.0+reward-v2` and `1.0.0+reward-v1+repriced`.

## Scale run

100 dev items, each answered by the untouched 3B model and by the SFT model. Four containers at a time, one greedy answer each.

| | untouched model | SFT | total |
|---|---|---|---|
| episodes | 100 | 100 | 200 |
| passed | 14 | 25 | 39 |
| failed on the task | 86 | 75 | 161 |
| infrastructure failures | 0 | 0 | 0 |
| unscored | 0 | 0 | 0 |

- 200 attempts claimed, 200 ended, 0 lost, 0 retried. No episode is excluded from a denominator.
- Total time 374 s, or 1,924 episodes per hour. An attempt took 6.6 s at the median and 12.0 s at the 95th percentile.
- The two grader versions agree on pass or fail for 200 of 200 attempts.
- Three scored attempts picked at random were traced back to model, image, seed, grader, prompt and answer. All hashes matched.

No infrastructure failure happened here, so this run does not test recovery. `tests/test_failure_injection.py` does.

## Agreement with the frozen harness

Same items, greedy, pass or fail:

| | agree | harness pass, pipeline fail | harness fail, pipeline pass | identical text |
|---|---|---|---|---|
| untouched model | 91/100 | 4 | 5 | 13/100 |
| SFT | 99/100 | 0 | 1 | 91/100 |

The low text match for the untouched model needed an explanation. I sent 40 of the same prompts straight to the model server, without the pipeline:

| untouched model, 40 prompts | identical text |
|---|---|
| one at a time, twice | 40/40 |
| four at a time, twice | 17/40 |
| direct against the harness | 7/40 |
| pipeline against the harness | 8/40 |

The pipeline matches the harness as well as a direct request does. The differences come from how the server groups requests: greedy answers change slightly with the batch. The untouched model writes about 1,560 characters per answer against 490 for SFT, so one changed word has more room to spread. In the direct four-at-a-time test, 10 of 40 final answers changed.

So a single greedy pass on the untouched model is not exactly repeatable on this server. Pass counts barely move (13 harness, 14 pipeline), but item-level comparisons should use one scoring path. Project 1 does: every comparison there uses the frozen harness.

## Speed test

40 train items, SFT model, prompt cache off. The test ran twice.

| | one at a time | four at a time | gain |
|---|---|---|---|
| first | 179.7 s | 112.3 s | 1.6x |
| repeat | 177.3 s | 49.6 s | 3.6x |

- One attempt in the first four-at-a-time run took 72.8 s. The other 39 were done in 55.6 s. The server showed no running request for most of that minute, so the stall came between the container's start and the request reaching the server. I did not find the exact cause. The container went through Docker Desktop's network.
- Kalif's other containers kept the 16-core PC at a load of 10 to 14 throughout, so these speeds are rough.
- Memory was not a limit. The model server held about 4.9 GB of PC memory. Sampled container memory peaked at 16 MiB each; the sampler runs about once a second and can miss short peaks.

## The export trains

`train_on_export.py` read the 40-episode train export with no hand editing. It kept the 11 passing answers and ran 5 training steps from the SFT model, exit 0. The export and the SFT model had the same hashes before and after. Losses were 0.001 to 0.024, low because the model was training on its own answers. The result is scratch only.

## Limits

- One machine, one model size, short jobs. This is no evidence about a cluster.
- The run used Docker Desktop, not the native engine the early stages used.
