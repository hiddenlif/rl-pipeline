# Paired comparison: B = dev_3b_grpo2_s510 vs A = dev_3b_sft

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `b96c81370118430a11ad4dcc0503e828b0167c2ce9ea7d2d6538830805b2a26e`
- Split dev sha256 `fc50c114513ffc1b...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 200 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 30
- Flips to fail (A pass, B fail): 24
- Both pass: 28; both fail: 118
- Net change: +6 items = +3.00 points of 200
- McNemar exact two-sided p (discordant pairs b=30, c=24): 0.496617

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 26.0% | 29.0% | +3.00 points | [-4.00, +10.50] points |
| flag_precision | 69.5% | 88.0% | +18.44 points | [+14.16, +22.76] points |
| pass_pow_k | 16.5% | 29.0% | +12.50 points | [+5.50, +19.50] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run dev_3b_sft)

Among 52 items the reference passed on greedy, B fails 24.

| item_id | family_id | case_type |
|---|---|---|
| p1-dev-000003 | F047 | by_date_old |
| p1-dev-000009 | F040 | pending_old |
| p1-dev-000018 | F046 | by_date_old |
| p1-dev-000036 | F029 | pending_old |
| p1-dev-000043 | F063 | by_date_old |
| p1-dev-000049 | F060 | normal_new |
| p1-dev-000067 | F047 | pending_old |
| p1-dev-000095 | F029 | by_date_old |
| p1-dev-000098 | F040 | by_date_old |
| p1-dev-000110 | F040 | pending_old |
| p1-dev-000120 | F038 | normal_new |
| p1-dev-000127 | F046 | by_date_old |
| p1-dev-000129 | F060 | pending_old |
| p1-dev-000136 | F029 | by_date_old |
| p1-dev-000140 | F063 | by_date_old |
| p1-dev-000158 | F038 | normal_new |
| p1-dev-000161 | F038 | normal_new |
| p1-dev-000168 | F029 | normal_new |
| p1-dev-000175 | F046 | by_date_old |
| p1-dev-000176 | F063 | pending_old |
| p1-dev-000180 | F038 | normal_new |
| p1-dev-000182 | F046 | normal_new |
| p1-dev-000196 | F060 | normal_new |
| p1-dev-000198 | F038 | by_date_old |
