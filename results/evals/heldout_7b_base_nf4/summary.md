# Run summary: heldout_7b_base_nf4

- Model: `Qwen/Qwen2.5-7B-Instruct` revision `a09a35458c702b33eeacc393d103063234e8bc28`; adapter sha256 `None`
- Split: heldout (sha256 `4b02c02614ec9375...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 300 items, 300 greedy attempts, 1200 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 19/300 = 6.3%, 95% Wilson [4.1%, 9.7%]
- Flag precision: 383/804 = 47.6%
- Flag recall: 383/525 = 73.0%
- Mean flags raised per record: 804/300 = 2.680; mean true violations per record: 525/300 = 1.750
- Revision accuracy: 188/300 = 62.7%
- Clause accuracy: 255/300 = 85.0%
- Parse-failure rate: 0/300 = 0.0%
- Invented flags: 2 of 804 flags raised

## Sampled (k=4)

- Mean pass rate: 73/1200 = 6.1%
- pass@4 (any of k passes): 31/300 items = 10.3%
- pass^4 (all k pass): 6/300 items = 2.0%
- Parse-failure rate: 0/1200 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1500

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 75 | 1/75 = 1.3% [0.2%, 7.2%] | 86/187 = 46.0% | 86/126 = 68.3% | 5/75 | 65/75 | 0/75 | 1 |
| date_trap | 60 | 8/60 = 13.3% [6.9%, 24.2%] | 84/180 = 46.7% | 84/112 = 75.0% | 60/60 | 49/60 | 0/60 | 0 |
| normal_new | 120 | 10/120 = 8.3% [4.6%, 14.7%] | 152/322 = 47.2% | 152/207 = 73.4% | 120/120 | 104/120 | 0/120 | 1 |
| pending_old | 30 | 0/30 = 0.0% [0.0%, 11.4%] | 39/78 = 50.0% | 39/50 = 78.0% | 0/30 | 24/30 | 0/30 | 0 |
| scope_excluded | 15 | 0/15 = 0.0% [0.0%, 20.4%] | 22/37 = 59.5% | 22/30 = 73.3% | 3/15 | 13/15 | 0/15 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F005 | 25 | 2/25 = 8.0% [2.2%, 25.0%] | 35/59 = 59.3% | 35/50 = 70.0% | 16/25 | 16/25 | 0/25 | 1 |
| F006 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 29/50 = 58.0% | 29/44 = 65.9% | 12/25 | 25/25 | 0/25 | 1 |
| F014 | 25 | 4/25 = 16.0% [6.4%, 34.7%] | 41/66 = 62.1% | 41/48 = 85.4% | 19/25 | 25/25 | 0/25 | 0 |
| F015 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 27/80 = 33.8% | 27/36 = 75.0% | 19/25 | 25/25 | 0/25 | 0 |
| F021 | 25 | 4/25 = 16.0% [6.4%, 34.7%] | 42/67 = 62.7% | 42/50 = 84.0% | 14/25 | 25/25 | 0/25 | 0 |
| F023 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 36/82 = 43.9% | 36/39 = 92.3% | 10/25 | 18/25 | 0/25 | 0 |
| F026 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 26/60 = 43.3% | 26/44 = 59.1% | 14/25 | 25/25 | 0/25 | 0 |
| F027 | 25 | 2/25 = 8.0% [2.2%, 25.0%] | 31/71 = 43.7% | 31/44 = 70.5% | 18/25 | 25/25 | 0/25 | 0 |
| F031 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 22/57 = 38.6% | 22/34 = 64.7% | 11/25 | 25/25 | 0/25 | 0 |
| F033 | 25 | 1/25 = 4.0% [0.7%, 19.5%] | 26/60 = 43.3% | 26/43 = 60.5% | 15/25 | 10/25 | 0/25 | 0 |
| F036 | 25 | 1/25 = 4.0% [0.7%, 19.5%] | 29/76 = 38.2% | 29/43 = 67.4% | 19/25 | 25/25 | 0/25 | 0 |
| F052 | 25 | 2/25 = 8.0% [2.2%, 25.0%] | 39/76 = 51.3% | 39/50 = 78.0% | 21/25 | 11/25 | 0/25 | 0 |
