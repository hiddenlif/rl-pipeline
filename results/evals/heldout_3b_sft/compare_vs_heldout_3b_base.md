# Paired comparison: B = heldout_3b_sft vs A = heldout_3b_base

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `None`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- Split heldout sha256 `4b02c02614ec9375...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 300 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 59
- Flips to fail (A pass, B fail): 24
- Both pass: 12; both fail: 205
- Net change: +35 items = +11.67 points of 300
- McNemar exact two-sided p (discordant pairs b=59, c=24): 0.000155

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 12.0% | 23.7% | +11.67 points | [+5.67, +17.33] points |
| flag_precision | 52.1% | 62.7% | +10.54 points | [+4.66, +16.32] points |
| pass_pow_k | 1.3% | 15.0% | +13.67 points | [+9.67, +18.00] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run heldout_3b_base)

Among 36 items the reference passed on greedy, B fails 24.

| item_id | family_id | case_type |
|---|---|---|
| p1-heldout-000029 | F023 | pending_old |
| p1-heldout-000033 | F031 | normal_new |
| p1-heldout-000041 | F021 | date_trap |
| p1-heldout-000062 | F014 | normal_new |
| p1-heldout-000063 | F036 | normal_new |
| p1-heldout-000074 | F006 | normal_new |
| p1-heldout-000102 | F027 | date_trap |
| p1-heldout-000105 | F036 | date_trap |
| p1-heldout-000131 | F006 | normal_new |
| p1-heldout-000133 | F026 | normal_new |
| p1-heldout-000141 | F036 | normal_new |
| p1-heldout-000153 | F023 | by_date_old |
| p1-heldout-000157 | F036 | normal_new |
| p1-heldout-000159 | F026 | normal_new |
| p1-heldout-000164 | F031 | normal_new |
| p1-heldout-000178 | F015 | normal_new |
| p1-heldout-000184 | F031 | normal_new |
| p1-heldout-000215 | F027 | normal_new |
| p1-heldout-000226 | F006 | normal_new |
| p1-heldout-000244 | F006 | normal_new |
| p1-heldout-000278 | F036 | date_trap |
| p1-heldout-000280 | F052 | normal_new |
| p1-heldout-000284 | F005 | normal_new |
| p1-heldout-000296 | F021 | by_date_old |
