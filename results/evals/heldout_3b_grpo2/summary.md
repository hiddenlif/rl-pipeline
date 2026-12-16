# Run summary: heldout_3b_grpo2

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `b96c81370118430a11ad4dcc0503e828b0167c2ce9ea7d2d6538830805b2a26e`
- Split: heldout (sha256 `4b02c02614ec9375...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 300 items, 300 greedy attempts, 1200 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 91/300 = 30.3%, 95% Wilson [25.4%, 35.8%]
- Flag precision: 325/373 = 87.1%
- Flag recall: 325/525 = 61.9%
- Mean flags raised per record: 373/300 = 1.243; mean true violations per record: 525/300 = 1.750
- Revision accuracy: 230/300 = 76.7%
- Clause accuracy: 280/300 = 93.3%
- Parse-failure rate: 0/300 = 0.0%
- Invented flags: 0 of 373 flags raised

## Sampled (k=4)

- Mean pass rate: 361/1200 = 30.1%
- pass@4 (any of k passes): 91/300 items = 30.3%
- pass^4 (all k pass): 89/300 items = 29.7%
- Parse-failure rate: 0/1200 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1500

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 75 | 11/75 = 14.7% [8.4%, 24.4%] | 77/89 = 86.5% | 77/126 = 61.1% | 39/75 | 68/75 | 0/75 | 0 |
| date_trap | 60 | 25/60 = 41.7% [30.1%, 54.3%] | 69/74 = 93.2% | 69/112 = 61.6% | 60/60 | 60/60 | 0/60 | 0 |
| normal_new | 120 | 52/120 = 43.3% [34.8%, 52.3%] | 137/161 = 85.1% | 137/207 = 66.2% | 120/120 | 120/120 | 0/120 | 0 |
| pending_old | 30 | 0/30 = 0.0% [0.0%, 11.4%] | 25/32 = 78.1% | 25/50 = 50.0% | 0/30 | 17/30 | 0/30 | 0 |
| scope_excluded | 15 | 3/15 = 20.0% [7.0%, 45.2%] | 17/17 = 100.0% | 17/30 = 56.7% | 11/15 | 15/15 | 0/15 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F005 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 28/29 = 96.6% | 28/50 = 56.0% | 21/25 | 21/25 | 0/25 | 0 |
| F006 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 28/33 = 84.8% | 28/44 = 63.6% | 17/25 | 25/25 | 0/25 | 0 |
| F014 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 31/36 = 86.1% | 31/48 = 64.6% | 22/25 | 25/25 | 0/25 | 0 |
| F015 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 22/26 = 84.6% | 22/36 = 61.1% | 20/25 | 25/25 | 0/25 | 0 |
| F021 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 31/32 = 96.9% | 31/50 = 62.0% | 17/25 | 25/25 | 0/25 | 0 |
| F023 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 21/25 = 84.0% | 21/39 = 53.8% | 19/25 | 19/25 | 0/25 | 0 |
| F026 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 32/36 = 88.9% | 32/44 = 72.7% | 18/25 | 25/25 | 0/25 | 0 |
| F027 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 30/31 = 96.8% | 30/44 = 68.2% | 19/25 | 25/25 | 0/25 | 0 |
| F031 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 20/26 = 76.9% | 20/34 = 58.8% | 16/25 | 25/25 | 0/25 | 0 |
| F033 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 30/34 = 88.2% | 30/43 = 69.8% | 18/25 | 18/25 | 0/25 | 0 |
| F036 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 25/30 = 83.3% | 25/43 = 58.1% | 21/25 | 25/25 | 0/25 | 0 |
| F052 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 27/35 = 77.1% | 27/50 = 54.0% | 22/25 | 22/25 | 0/25 | 0 |
