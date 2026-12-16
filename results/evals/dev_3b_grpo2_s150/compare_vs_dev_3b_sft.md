# Paired comparison: B = dev_3b_grpo2_s150 vs A = dev_3b_sft

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `848726f025f127e6c8834d89ceabd84a893aec052d212d4d2026ba57ec28dfa9`
- Split dev sha256 `fc50c114513ffc1b...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 200 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 34
- Flips to fail (A pass, B fail): 21
- Both pass: 31; both fail: 114
- Net change: +13 items = +6.50 points of 200
- McNemar exact two-sided p (discordant pairs b=34, c=21): 0.104789

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 26.0% | 32.5% | +6.50 points | [-0.50, +14.00] points |
| flag_precision | 69.5% | 86.6% | +17.04 points | [+13.06, +21.15] points |
| pass_pow_k | 16.5% | 31.0% | +14.50 points | [+7.50, +21.50] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run dev_3b_sft)

Among 52 items the reference passed on greedy, B fails 21.

| item_id | family_id | case_type |
|---|---|---|
| p1-dev-000009 | F040 | pending_old |
| p1-dev-000036 | F029 | pending_old |
| p1-dev-000060 | F029 | by_date_old |
| p1-dev-000067 | F047 | pending_old |
| p1-dev-000098 | F040 | by_date_old |
| p1-dev-000110 | F040 | pending_old |
| p1-dev-000118 | F063 | by_date_old |
| p1-dev-000120 | F038 | normal_new |
| p1-dev-000127 | F046 | by_date_old |
| p1-dev-000129 | F060 | pending_old |
| p1-dev-000140 | F063 | by_date_old |
| p1-dev-000158 | F038 | normal_new |
| p1-dev-000161 | F038 | normal_new |
| p1-dev-000167 | F058 | date_trap |
| p1-dev-000175 | F046 | by_date_old |
| p1-dev-000176 | F063 | pending_old |
| p1-dev-000180 | F038 | normal_new |
| p1-dev-000182 | F046 | normal_new |
| p1-dev-000183 | F040 | by_date_old |
| p1-dev-000196 | F060 | normal_new |
| p1-dev-000198 | F038 | by_date_old |
