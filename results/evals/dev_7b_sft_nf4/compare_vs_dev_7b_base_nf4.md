# Paired comparison: B = dev_7b_sft_nf4 vs A = dev_7b_base_nf4

- A: `Qwen/Qwen2.5-7B-Instruct` rev `a09a35458c702b33eeacc393d103063234e8bc28` adapter `None`
- B: `Qwen/Qwen2.5-7B-Instruct` rev `a09a35458c702b33eeacc393d103063234e8bc28` adapter `07572fdb39f387a46e03b2aff8684170fade3a02061aa65bcede278dbef334cb`
- Split dev sha256 `fc50c114513ffc1b...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 200 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 101
- Flips to fail (A pass, B fail): 2
- Both pass: 13; both fail: 84
- Net change: +99 items = +49.50 points of 200
- McNemar exact two-sided p (discordant pairs b=101, c=2): 0.000000

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 7.5% | 57.0% | +49.50 points | [+42.00, +56.50] points |
| flag_precision | 47.2% | 86.5% | +39.24 points | [+34.37, +44.06] points |
| pass_pow_k | 1.5% | 50.0% | +48.50 points | [+41.50, +55.50] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run dev_7b_base_nf4)

Among 15 items the reference passed on greedy, B fails 2.

| item_id | family_id | case_type |
|---|---|---|
| p1-dev-000017 | F060 | normal_new |
| p1-dev-000019 | F063 | normal_new |
