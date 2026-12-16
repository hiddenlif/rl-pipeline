# Paired comparison: B = heldout_7b_sft_nf4 vs A = heldout_7b_base_nf4

- A: `Qwen/Qwen2.5-7B-Instruct` rev `a09a35458c702b33eeacc393d103063234e8bc28` adapter `None`
- B: `Qwen/Qwen2.5-7B-Instruct` rev `a09a35458c702b33eeacc393d103063234e8bc28` adapter `07572fdb39f387a46e03b2aff8684170fade3a02061aa65bcede278dbef334cb`
- Split heldout sha256 `4b02c02614ec9375...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 300 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 132
- Flips to fail (A pass, B fail): 6
- Both pass: 13; both fail: 149
- Net change: +126 items = +42.00 points of 300
- McNemar exact two-sided p (discordant pairs b=132, c=6): 0.000000

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 6.3% | 48.3% | +42.00 points | [+36.00, +48.00] points |
| flag_precision | 47.6% | 80.1% | +32.44 points | [+28.62, +36.34] points |
| pass_pow_k | 2.0% | 41.7% | +39.67 points | [+34.00, +45.33] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run heldout_7b_base_nf4)

Among 19 items the reference passed on greedy, B fails 6.

| item_id | family_id | case_type |
|---|---|---|
| p1-heldout-000102 | F027 | date_trap |
| p1-heldout-000222 | F005 | date_trap |
| p1-heldout-000229 | F005 | date_trap |
| p1-heldout-000255 | F033 | date_trap |
| p1-heldout-000280 | F052 | normal_new |
| p1-heldout-000296 | F021 | by_date_old |
