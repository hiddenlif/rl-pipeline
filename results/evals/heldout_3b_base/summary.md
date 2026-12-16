# Run summary: heldout_3b_base

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `None`
- Split: heldout (sha256 `4b02c02614ec9375...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 300 items, 300 greedy attempts, 1200 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 36/300 = 12.0%, 95% Wilson [8.8%, 16.2%]
- Flag precision: 197/378 = 52.1%
- Flag recall: 197/525 = 37.5%
- Mean flags raised per record: 378/300 = 1.260; mean true violations per record: 525/300 = 1.750
- Revision accuracy: 188/300 = 62.7%
- Clause accuracy: 254/300 = 84.7%
- Parse-failure rate: 0/300 = 0.0%
- Invented flags: 1 of 378 flags raised

## Sampled (k=4)

- Mean pass rate: 110/1200 = 9.2%
- pass@4 (any of k passes): 62/300 items = 20.7%
- pass^4 (all k pass): 4/300 items = 1.3%
- Parse-failure rate: 0/1200 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1500

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 75 | 3/75 = 4.0% [1.4%, 11.1%] | 51/100 = 51.0% | 51/126 = 40.5% | 18/75 | 67/75 | 0/75 | 1 |
| date_trap | 60 | 8/60 = 13.3% [6.9%, 24.2%] | 40/65 = 61.5% | 40/112 = 35.7% | 58/60 | 49/60 | 0/60 | 0 |
| normal_new | 120 | 24/120 = 20.0% [13.8%, 28.0%] | 76/153 = 49.7% | 76/207 = 36.7% | 108/120 | 100/120 | 0/120 | 0 |
| pending_old | 30 | 1/30 = 3.3% [0.6%, 16.7%] | 17/39 = 43.6% | 17/50 = 34.0% | 2/30 | 25/30 | 0/30 | 0 |
| scope_excluded | 15 | 0/15 = 0.0% [0.0%, 20.4%] | 13/21 = 61.9% | 13/30 = 43.3% | 2/15 | 13/15 | 0/15 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F005 | 25 | 1/25 = 4.0% [0.7%, 19.5%] | 21/41 = 51.2% | 21/50 = 42.0% | 16/25 | 16/25 | 0/25 | 0 |
| F006 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 19/29 = 65.5% | 19/44 = 43.2% | 12/25 | 25/25 | 0/25 | 1 |
| F014 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 29/44 = 65.9% | 29/48 = 60.4% | 18/25 | 25/25 | 0/25 | 0 |
| F015 | 25 | 2/25 = 8.0% [2.2%, 25.0%] | 5/11 = 45.5% | 5/36 = 13.9% | 15/25 | 25/25 | 0/25 | 0 |
| F021 | 25 | 4/25 = 16.0% [6.4%, 34.7%] | 30/40 = 75.0% | 30/50 = 60.0% | 14/25 | 25/25 | 0/25 | 0 |
| F023 | 25 | 2/25 = 8.0% [2.2%, 25.0%] | 18/39 = 46.2% | 18/39 = 46.2% | 12/25 | 16/25 | 0/25 | 0 |
| F026 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 10/23 = 43.5% | 10/44 = 22.7% | 15/25 | 25/25 | 0/25 | 0 |
| F027 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 16/35 = 45.7% | 16/44 = 36.4% | 16/25 | 25/25 | 0/25 | 0 |
| F031 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 10/28 = 35.7% | 10/34 = 29.4% | 15/25 | 25/25 | 0/25 | 0 |
| F033 | 25 | 2/25 = 8.0% [2.2%, 25.0%] | 16/39 = 41.0% | 16/43 = 37.2% | 16/25 | 11/25 | 0/25 | 0 |
| F036 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 18/35 = 51.4% | 18/43 = 41.9% | 20/25 | 25/25 | 0/25 | 0 |
| F052 | 25 | 1/25 = 4.0% [0.7%, 19.5%] | 5/14 = 35.7% | 5/50 = 10.0% | 19/25 | 11/25 | 0/25 | 0 |
