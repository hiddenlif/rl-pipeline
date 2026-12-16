# Paired comparison: B = heldout_3b_grpo2 vs A = heldout_3b_grpo1

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `9876cf0b19aacca11769506ed66486b2280c0e88a0e48eb717108abc04aba4fe`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `b96c81370118430a11ad4dcc0503e828b0167c2ce9ea7d2d6538830805b2a26e`
- Split heldout sha256 `4b02c02614ec9375...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 300 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 91
- Flips to fail (A pass, B fail): 1
- Both pass: 0; both fail: 208
- Net change: +90 items = +30.00 points of 300
- McNemar exact two-sided p (discordant pairs b=91, c=1): 0.000000

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 0.3% | 30.3% | +30.00 points | [+25.00, +35.33] points |
| flag_precision | 28.5% | 87.1% | +58.61 points | [+55.27, +61.93] points |
| pass_pow_k | 0.0% | 29.7% | +29.67 points | [+24.67, +35.00] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run heldout_3b_grpo1)

Among 1 items the reference passed on greedy, B fails 1.

| item_id | family_id | case_type |
|---|---|---|
| p1-heldout-000285 | F021 | scope_excluded |
