# Paired comparison: B = dev_3b_grpo2_s450 vs A = dev_3b_sft

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `c22156b542cb13a0e4b5fc6c63c1b99068aa34ce8eafd10d3f094815bc170838`
- Split dev sha256 `fc50c114513ffc1b...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 200 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 31
- Flips to fail (A pass, B fail): 22
- Both pass: 30; both fail: 117
- Net change: +9 items = +4.50 points of 200
- McNemar exact two-sided p (discordant pairs b=31, c=22): 0.271679

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 26.0% | 30.5% | +4.50 points | [-2.50, +11.50] points |
| flag_precision | 69.5% | 74.6% | +5.10 points | [+1.01, +9.11] points |
| pass_pow_k | 16.5% | 28.5% | +12.00 points | [+5.50, +18.50] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run dev_3b_sft)

Among 52 items the reference passed on greedy, B fails 22.

| item_id | family_id | case_type |
|---|---|---|
| p1-dev-000003 | F047 | by_date_old |
| p1-dev-000009 | F040 | pending_old |
| p1-dev-000036 | F029 | pending_old |
| p1-dev-000060 | F029 | by_date_old |
| p1-dev-000067 | F047 | pending_old |
| p1-dev-000071 | F060 | by_date_old |
| p1-dev-000079 | F058 | date_trap |
| p1-dev-000086 | F047 | normal_new |
| p1-dev-000098 | F040 | by_date_old |
| p1-dev-000110 | F040 | pending_old |
| p1-dev-000120 | F038 | normal_new |
| p1-dev-000126 | F058 | normal_new |
| p1-dev-000127 | F046 | by_date_old |
| p1-dev-000129 | F060 | pending_old |
| p1-dev-000133 | F063 | scope_excluded |
| p1-dev-000158 | F038 | normal_new |
| p1-dev-000168 | F029 | normal_new |
| p1-dev-000175 | F046 | by_date_old |
| p1-dev-000176 | F063 | pending_old |
| p1-dev-000183 | F040 | by_date_old |
| p1-dev-000191 | F047 | normal_new |
| p1-dev-000198 | F038 | by_date_old |
