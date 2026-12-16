# Paired comparison: B = heldout_3b_grpo2 vs A = heldout_3b_sft

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `b96c81370118430a11ad4dcc0503e828b0167c2ce9ea7d2d6538830805b2a26e`
- Split heldout sha256 `4b02c02614ec9375...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 300 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 52
- Flips to fail (A pass, B fail): 32
- Both pass: 39; both fail: 177
- Net change: +20 items = +6.67 points of 300
- McNemar exact two-sided p (discordant pairs b=52, c=32): 0.037530

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 23.7% | 30.3% | +6.67 points | [+0.67, +12.67] points |
| flag_precision | 62.7% | 87.1% | +24.47 points | [+20.56, +28.41] points |
| pass_pow_k | 15.0% | 29.7% | +14.67 points | [+9.00, +20.33] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run heldout_3b_sft)

Among 71 items the reference passed on greedy, B fails 32.

| item_id | family_id | case_type |
|---|---|---|
| p1-heldout-000003 | F023 | pending_old |
| p1-heldout-000010 | F027 | by_date_old |
| p1-heldout-000011 | F014 | by_date_old |
| p1-heldout-000012 | F033 | by_date_old |
| p1-heldout-000021 | F006 | pending_old |
| p1-heldout-000034 | F027 | by_date_old |
| p1-heldout-000045 | F027 | by_date_old |
| p1-heldout-000046 | F006 | by_date_old |
| p1-heldout-000052 | F052 | pending_old |
| p1-heldout-000059 | F006 | normal_new |
| p1-heldout-000076 | F033 | by_date_old |
| p1-heldout-000078 | F014 | normal_new |
| p1-heldout-000079 | F005 | by_date_old |
| p1-heldout-000093 | F014 | pending_old |
| p1-heldout-000111 | F021 | by_date_old |
| p1-heldout-000121 | F015 | by_date_old |
| p1-heldout-000138 | F033 | normal_new |
| p1-heldout-000142 | F021 | by_date_old |
| p1-heldout-000143 | F006 | by_date_old |
| p1-heldout-000148 | F036 | normal_new |
| p1-heldout-000171 | F006 | normal_new |
| p1-heldout-000173 | F026 | pending_old |
| p1-heldout-000177 | F027 | pending_old |
| p1-heldout-000187 | F021 | date_trap |
| p1-heldout-000212 | F021 | scope_excluded |
| p1-heldout-000218 | F027 | by_date_old |
| p1-heldout-000219 | F026 | by_date_old |
| p1-heldout-000231 | F015 | pending_old |
| p1-heldout-000243 | F014 | by_date_old |
| p1-heldout-000255 | F033 | date_trap |
| p1-heldout-000276 | F027 | normal_new |
| p1-heldout-000281 | F023 | normal_new |
