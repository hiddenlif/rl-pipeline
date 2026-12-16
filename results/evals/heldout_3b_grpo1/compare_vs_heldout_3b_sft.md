# Paired comparison: B = heldout_3b_grpo1 vs A = heldout_3b_sft

- A: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- B: `Qwen/Qwen2.5-3B-Instruct` rev `aa8e72537993ba99e69dfaafa59ed015b17504d1` adapter `9876cf0b19aacca11769506ed66486b2280c0e88a0e48eb717108abc04aba4fe`
- Split heldout sha256 `4b02c02614ec9375...`; grader 1.0.0 `0c618dce2b27d09a...`
- Denominator: 300 items, identical in A and B. Excluded: nothing; same item set in all runs.

## Greedy pass (paired)

- Flips to pass (A fail, B pass): 1
- Flips to fail (A pass, B fail): 71
- Both pass: 0; both fail: 228
- Net change: -70 items = -23.33 points of 300
- McNemar exact two-sided p (discordant pairs b=1, c=71): 0.000000

## Paired bootstrap, B minus A (10000 item-level resamples, seed 20240611)

| metric | A | B | diff | 95% CI of diff |
|---|---|---|---|---|
| greedy_pass | 23.7% | 0.3% | -23.33 points | [-28.33, -18.67] points |
| flag_precision | 62.7% | 28.5% | -34.14 points | [-37.69, -30.74] points |
| pass_pow_k | 15.0% | 0.0% | -15.00 points | [-19.00, -11.00] points |

Flag precision = sum(tp)/sum(tp+fp) on greedy; resamples recompute the ratio of sums.

## Regression check (reference run heldout_3b_sft)

Among 71 items the reference passed on greedy, B fails 71.

| item_id | family_id | case_type |
|---|---|---|
| p1-heldout-000000 | F005 | date_trap |
| p1-heldout-000002 | F052 | by_date_old |
| p1-heldout-000003 | F023 | pending_old |
| p1-heldout-000010 | F027 | by_date_old |
| p1-heldout-000011 | F014 | by_date_old |
| p1-heldout-000012 | F033 | by_date_old |
| p1-heldout-000020 | F014 | date_trap |
| p1-heldout-000021 | F006 | pending_old |
| p1-heldout-000023 | F052 | date_trap |
| p1-heldout-000025 | F026 | scope_excluded |
| p1-heldout-000034 | F027 | by_date_old |
| p1-heldout-000042 | F026 | date_trap |
| p1-heldout-000044 | F033 | date_trap |
| p1-heldout-000045 | F027 | by_date_old |
| p1-heldout-000046 | F006 | by_date_old |
| p1-heldout-000052 | F052 | pending_old |
| p1-heldout-000054 | F014 | normal_new |
| p1-heldout-000058 | F027 | date_trap |
| p1-heldout-000059 | F006 | normal_new |
| p1-heldout-000066 | F015 | normal_new |
| p1-heldout-000071 | F023 | normal_new |
| p1-heldout-000076 | F033 | by_date_old |
| p1-heldout-000078 | F014 | normal_new |
| p1-heldout-000079 | F005 | by_date_old |
| p1-heldout-000088 | F033 | date_trap |
| p1-heldout-000089 | F052 | normal_new |
| p1-heldout-000093 | F014 | pending_old |
| p1-heldout-000094 | F006 | normal_new |
| p1-heldout-000096 | F021 | normal_new |
| p1-heldout-000099 | F014 | date_trap |
| p1-heldout-000101 | F015 | normal_new |
| p1-heldout-000111 | F021 | by_date_old |
| p1-heldout-000121 | F015 | by_date_old |
| p1-heldout-000128 | F014 | normal_new |
| p1-heldout-000136 | F031 | normal_new |
| p1-heldout-000138 | F033 | normal_new |
| p1-heldout-000142 | F021 | by_date_old |
| p1-heldout-000143 | F006 | by_date_old |
| p1-heldout-000148 | F036 | normal_new |
| p1-heldout-000162 | F014 | normal_new |
| p1-heldout-000171 | F006 | normal_new |
| p1-heldout-000173 | F026 | pending_old |
| p1-heldout-000175 | F033 | normal_new |
| p1-heldout-000177 | F027 | pending_old |
| p1-heldout-000187 | F021 | date_trap |
| p1-heldout-000191 | F023 | normal_new |
| p1-heldout-000195 | F006 | scope_excluded |
| p1-heldout-000197 | F031 | normal_new |
| p1-heldout-000209 | F015 | normal_new |
| p1-heldout-000212 | F021 | scope_excluded |
| p1-heldout-000214 | F023 | by_date_old |
| p1-heldout-000218 | F027 | by_date_old |
| p1-heldout-000219 | F026 | by_date_old |
| p1-heldout-000221 | F033 | normal_new |
| p1-heldout-000225 | F014 | normal_new |
| p1-heldout-000231 | F015 | pending_old |
| p1-heldout-000234 | F027 | normal_new |
| p1-heldout-000236 | F036 | normal_new |
| p1-heldout-000238 | F026 | date_trap |
| p1-heldout-000241 | F021 | normal_new |
| p1-heldout-000243 | F014 | by_date_old |
| p1-heldout-000251 | F036 | date_trap |
| p1-heldout-000252 | F006 | normal_new |
| p1-heldout-000253 | F027 | date_trap |
| p1-heldout-000255 | F033 | date_trap |
| p1-heldout-000258 | F014 | normal_new |
| p1-heldout-000264 | F023 | normal_new |
| p1-heldout-000276 | F027 | normal_new |
| p1-heldout-000281 | F023 | normal_new |
| p1-heldout-000283 | F033 | normal_new |
| p1-heldout-000288 | F006 | normal_new |
