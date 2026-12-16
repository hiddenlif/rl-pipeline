# Paired comparison: B = dev_3b_grpo1_s350 vs A = dev_3b_sft

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `4bc5390fce63368eb8de955a7905c7f4b0852a836ddf11adc1cf58f9e8424329`
- Split dev sha256 `fc50c114513ffc1b...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 200 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 0
- Flips to fail (A pass, B fail): 51
- Both pass: 1; both fail: 148
- Net change: -51 items = -25.50 points of 200
- McNemar exact two-sided p (discordant pairs b=0, c=51): 0.000000

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 26.0% | 0.5% | -25.50 points | [-31.50, -19.50] points |
| flag_precision | 69.5% | 29.2% | -40.31 points | [-44.64, -36.12] points |
| pass_pow_k | 16.5% | 0.5% | -16.00 points | [-21.50, -11.00] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run dev_3b_sft)

Among 52 items the reference passed on greedy, B fails 51.

| item_id | family_id | case_type |
|---|---|---|
| p1-dev-000003 | F047 | by_date_old |
| p1-dev-000004 | F060 | normal_new |
| p1-dev-000005 | F038 | normal_new |
| p1-dev-000008 | F047 | normal_new |
| p1-dev-000009 | F040 | pending_old |
| p1-dev-000014 | F060 | normal_new |
| p1-dev-000015 | F029 | date_trap |
| p1-dev-000017 | F060 | normal_new |
| p1-dev-000018 | F046 | by_date_old |
| p1-dev-000019 | F063 | normal_new |
| p1-dev-000029 | F058 | normal_new |
| p1-dev-000036 | F029 | pending_old |
| p1-dev-000037 | F058 | by_date_old |
| p1-dev-000043 | F063 | by_date_old |
| p1-dev-000049 | F060 | normal_new |
| p1-dev-000056 | F063 | normal_new |
| p1-dev-000060 | F029 | by_date_old |
| p1-dev-000067 | F047 | pending_old |
| p1-dev-000071 | F060 | by_date_old |
| p1-dev-000079 | F058 | date_trap |
| p1-dev-000086 | F047 | normal_new |
| p1-dev-000095 | F029 | by_date_old |
| p1-dev-000098 | F040 | by_date_old |
| p1-dev-000099 | F060 | normal_new |
| p1-dev-000101 | F046 | normal_new |
| p1-dev-000110 | F040 | pending_old |
| p1-dev-000118 | F063 | by_date_old |
| p1-dev-000120 | F038 | normal_new |
| p1-dev-000123 | F029 | normal_new |
| p1-dev-000126 | F058 | normal_new |
| p1-dev-000127 | F046 | by_date_old |
| p1-dev-000129 | F060 | pending_old |
| p1-dev-000132 | F029 | by_date_old |
| p1-dev-000133 | F063 | scope_excluded |
| p1-dev-000136 | F029 | by_date_old |
| p1-dev-000140 | F063 | by_date_old |
| p1-dev-000144 | F040 | scope_excluded |
| p1-dev-000146 | F038 | by_date_old |
| p1-dev-000153 | F063 | normal_new |
| p1-dev-000161 | F038 | normal_new |
| p1-dev-000167 | F058 | date_trap |
| p1-dev-000168 | F029 | normal_new |
| p1-dev-000175 | F046 | by_date_old |
| p1-dev-000176 | F063 | pending_old |
| p1-dev-000180 | F038 | normal_new |
| p1-dev-000182 | F046 | normal_new |
| p1-dev-000183 | F040 | by_date_old |
| p1-dev-000191 | F047 | normal_new |
| p1-dev-000192 | F040 | by_date_old |
| p1-dev-000196 | F060 | normal_new |
| p1-dev-000198 | F038 | by_date_old |
