# Paired comparison: B = dev_3b_grpo2_s400 vs A = dev_3b_sft

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `aa0d3e44be5f7ec98f0605270f90a21b95ce7e15c88eb5db10c2312e297714de`
- Split dev sha256 `fc50c114513ffc1b...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 200 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 39
- Flips to fail (A pass, B fail): 17
- Both pass: 35; both fail: 109
- Net change: +22 items = +11.00 points of 200
- McNemar exact two-sided p (discordant pairs b=39, c=17): 0.004562

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 26.0% | 37.0% | +11.00 points | [+4.00, +18.00] points |
| flag_precision | 69.5% | 89.7% | +20.20 points | [+16.01, +24.38] points |
| pass_pow_k | 16.5% | 37.0% | +20.50 points | [+13.50, +27.50] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run dev_3b_sft)

Among 52 items the reference passed on greedy, B fails 17.

| item_id | family_id | case_type |
|---|---|---|
| p1-dev-000009 | F040 | pending_old |
| p1-dev-000036 | F029 | pending_old |
| p1-dev-000043 | F063 | by_date_old |
| p1-dev-000067 | F047 | pending_old |
| p1-dev-000098 | F040 | by_date_old |
| p1-dev-000110 | F040 | pending_old |
| p1-dev-000120 | F038 | normal_new |
| p1-dev-000129 | F060 | pending_old |
| p1-dev-000140 | F063 | by_date_old |
| p1-dev-000158 | F038 | normal_new |
| p1-dev-000161 | F038 | normal_new |
| p1-dev-000168 | F029 | normal_new |
| p1-dev-000175 | F046 | by_date_old |
| p1-dev-000176 | F063 | pending_old |
| p1-dev-000180 | F038 | normal_new |
| p1-dev-000196 | F060 | normal_new |
| p1-dev-000198 | F038 | by_date_old |
