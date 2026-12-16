# Paired comparison: B = dev_3b_sft vs A = dev_3b_base

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `None`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- Split dev sha256 `fc50c114513ffc1b...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 200 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 42
- Flips to fail (A pass, B fail): 14
- Both pass: 10; both fail: 134
- Net change: +28 items = +14.00 points of 200
- McNemar exact two-sided p (discordant pairs b=42, c=14): 0.000234

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 12.0% | 26.0% | +14.00 points | [+7.00, +21.00] points |
| flag_precision | 50.0% | 69.5% | +19.54 points | [+12.01, +26.91] points |
| pass_pow_k | 1.0% | 16.5% | +15.50 points | [+10.50, +21.00] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run dev_3b_base)

Among 24 items the reference passed on greedy, B fails 14.

| item_id | family_id | case_type |
|---|---|---|
| p1-dev-000020 | F038 | date_trap |
| p1-dev-000024 | F029 | by_date_old |
| p1-dev-000025 | F038 | date_trap |
| p1-dev-000035 | F047 | normal_new |
| p1-dev-000072 | F063 | normal_new |
| p1-dev-000084 | F029 | date_trap |
| p1-dev-000089 | F063 | normal_new |
| p1-dev-000115 | F046 | date_trap |
| p1-dev-000124 | F047 | normal_new |
| p1-dev-000138 | F046 | date_trap |
| p1-dev-000139 | F038 | by_date_old |
| p1-dev-000163 | F046 | normal_new |
| p1-dev-000185 | F058 | date_trap |
| p1-dev-000195 | F047 | scope_excluded |
