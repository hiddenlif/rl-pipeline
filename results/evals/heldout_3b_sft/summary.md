# Run summary: heldout_3b_sft

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- Split: heldout (sha256 `4b02c02614ec9375...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 300 items, 300 greedy attempts, 1200 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 71/300 = 23.7%, 95% Wilson [19.2%, 28.8%]
- Flag precision: 349/557 = 62.7%
- Flag recall: 349/525 = 66.5%
- Mean flags raised per record: 557/300 = 1.857; mean true violations per record: 525/300 = 1.750
- Revision accuracy: 261/300 = 87.0%
- Clause accuracy: 284/300 = 94.7%
- Parse-failure rate: 0/300 = 0.0%
- Invented flags: 0 of 557 flags raised

## Sampled (k=4)

- Mean pass rate: 280/1200 = 23.3%
- pass@4 (any of k passes): 98/300 items = 32.7%
- pass^4 (all k pass): 45/300 items = 15.0%
- Parse-failure rate: 0/1200 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1500

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 75 | 17/75 = 22.7% [14.7%, 33.3%] | 90/159 = 56.6% | 90/126 = 71.4% | 73/75 | 75/75 | 0/75 | 0 |
| date_trap | 60 | 13/60 = 21.7% [13.1%, 33.6%] | 71/98 = 72.4% | 71/112 = 63.4% | 33/60 | 47/60 | 0/60 | 0 |
| normal_new | 120 | 31/120 = 25.8% [18.8%, 34.3%] | 136/229 = 59.4% | 136/207 = 65.7% | 119/120 | 120/120 | 0/120 | 0 |
| pending_old | 30 | 7/30 = 23.3% [11.8%, 40.9%] | 33/50 = 66.0% | 33/50 = 66.0% | 22/30 | 27/30 | 0/30 | 0 |
| scope_excluded | 15 | 3/15 = 20.0% [7.0%, 45.2%] | 19/21 = 90.5% | 19/30 = 63.3% | 14/15 | 15/15 | 0/15 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F005 | 25 | 2/25 = 8.0% [2.2%, 25.0%] | 33/45 = 73.3% | 33/50 = 66.0% | 18/25 | 18/25 | 0/25 | 0 |
| F006 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 29/38 = 76.3% | 29/44 = 65.9% | 25/25 | 25/25 | 0/25 | 0 |
| F014 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 36/43 = 83.7% | 36/48 = 75.0% | 21/25 | 25/25 | 0/25 | 0 |
| F015 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 25/44 = 56.8% | 25/36 = 69.4% | 22/25 | 25/25 | 0/25 | 0 |
| F021 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 34/39 = 87.2% | 34/50 = 68.0% | 21/25 | 25/25 | 0/25 | 0 |
| F023 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 26/52 = 50.0% | 26/39 = 66.7% | 25/25 | 25/25 | 0/25 | 0 |
| F026 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 31/48 = 64.6% | 31/44 = 70.5% | 23/25 | 25/25 | 0/25 | 0 |
| F027 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 35/52 = 67.3% | 35/44 = 79.5% | 24/25 | 25/25 | 0/25 | 0 |
| F031 | 25 | 2/25 = 8.0% [2.2%, 25.0%] | 19/60 = 31.7% | 19/34 = 55.9% | 21/25 | 25/25 | 0/25 | 0 |
| F033 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 27/37 = 73.0% | 27/43 = 62.8% | 21/25 | 21/25 | 0/25 | 0 |
| F036 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 24/42 = 57.1% | 24/43 = 55.8% | 20/25 | 25/25 | 0/25 | 0 |
| F052 | 25 | 4/25 = 16.0% [6.4%, 34.7%] | 30/57 = 52.6% | 30/50 = 60.0% | 20/25 | 20/25 | 0/25 | 0 |
