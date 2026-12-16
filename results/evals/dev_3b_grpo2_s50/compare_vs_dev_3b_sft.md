# Paired comparison: B = dev_3b_grpo2_s50 vs A = dev_3b_sft

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `638f2cbd123f590baa7dd8fbf3d59a5431121f5b2e87a2c67af24b0aabcd96ee`
- Split dev sha256 `fc50c114513ffc1b...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 200 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 26
- Flips to fail (A pass, B fail): 20
- Both pass: 32; both fail: 122
- Net change: +6 items = +3.00 points of 200
- McNemar exact two-sided p (discordant pairs b=26, c=20): 0.461391

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 26.0% | 29.0% | +3.00 points | [-3.50, +9.50] points |
| flag_precision | 69.5% | 87.6% | +18.02 points | [+14.19, +21.81] points |
| pass_pow_k | 16.5% | 27.5% | +11.00 points | [+5.00, +17.00] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run dev_3b_sft)

Among 52 items the reference passed on greedy, B fails 20.

| item_id | family_id | case_type |
|---|---|---|
| p1-dev-000005 | F038 | normal_new |
| p1-dev-000019 | F063 | normal_new |
| p1-dev-000036 | F029 | pending_old |
| p1-dev-000049 | F060 | normal_new |
| p1-dev-000060 | F029 | by_date_old |
| p1-dev-000067 | F047 | pending_old |
| p1-dev-000110 | F040 | pending_old |
| p1-dev-000118 | F063 | by_date_old |
| p1-dev-000129 | F060 | pending_old |
| p1-dev-000132 | F029 | by_date_old |
| p1-dev-000140 | F063 | by_date_old |
| p1-dev-000158 | F038 | normal_new |
| p1-dev-000161 | F038 | normal_new |
| p1-dev-000167 | F058 | date_trap |
| p1-dev-000168 | F029 | normal_new |
| p1-dev-000175 | F046 | by_date_old |
| p1-dev-000176 | F063 | pending_old |
| p1-dev-000183 | F040 | by_date_old |
| p1-dev-000196 | F060 | normal_new |
| p1-dev-000198 | F038 | by_date_old |
