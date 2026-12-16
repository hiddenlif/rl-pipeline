# Run summary: heldout_7b_sft_nf4

- Model: `Qwen/Qwen2.5-7B-Instruct` revision `a09a35458c702b33eeacc393d103063234e8bc28`; adapter sha256 `07572fdb39f387a46e03b2aff8684170fade3a02061aa65bcede278dbef334cb`
- Split: heldout (sha256 `4b02c02614ec9375...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 300 items, 300 greedy attempts, 1200 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 145/300 = 48.3%, 95% Wilson [42.7%, 54.0%]
- Flag precision: 422/527 = 80.1%
- Flag recall: 422/525 = 80.4%
- Mean flags raised per record: 527/300 = 1.757; mean true violations per record: 525/300 = 1.750
- Revision accuracy: 297/300 = 99.0%
- Clause accuracy: 300/300 = 100.0%
- Parse-failure rate: 0/300 = 0.0%
- Invented flags: 0 of 527 flags raised

## Sampled (k=4)

- Mean pass rate: 575/1200 = 47.9%
- pass@4 (any of k passes): 162/300 items = 54.0%
- pass^4 (all k pass): 125/300 items = 41.7%
- Parse-failure rate: 0/1200 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1500

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 75 | 41/75 = 54.7% [43.4%, 65.4%] | 106/128 = 82.8% | 106/126 = 84.1% | 72/75 | 75/75 | 0/75 | 0 |
| date_trap | 60 | 30/60 = 50.0% [37.7%, 62.3%] | 88/112 = 78.6% | 88/112 = 78.6% | 60/60 | 60/60 | 0/60 | 0 |
| normal_new | 120 | 53/120 = 44.2% [35.6%, 53.1%] | 167/213 = 78.4% | 167/207 = 80.7% | 120/120 | 120/120 | 0/120 | 0 |
| pending_old | 30 | 13/30 = 43.3% [27.4%, 60.8%] | 39/51 = 76.5% | 39/50 = 78.0% | 30/30 | 30/30 | 0/30 | 0 |
| scope_excluded | 15 | 8/15 = 53.3% [30.1%, 75.2%] | 22/23 = 95.7% | 22/30 = 73.3% | 15/15 | 15/15 | 0/15 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F005 | 25 | 14/25 = 56.0% [37.1%, 73.3%] | 40/43 = 93.0% | 40/50 = 80.0% | 25/25 | 25/25 | 0/25 | 0 |
| F006 | 25 | 12/25 = 48.0% [30.0%, 66.5%] | 32/38 = 84.2% | 32/44 = 72.7% | 25/25 | 25/25 | 0/25 | 0 |
| F014 | 25 | 17/25 = 68.0% [48.4%, 82.8%] | 43/48 = 89.6% | 43/48 = 89.6% | 25/25 | 25/25 | 0/25 | 0 |
| F015 | 25 | 13/25 = 52.0% [33.5%, 70.0%] | 30/38 = 78.9% | 30/36 = 83.3% | 25/25 | 25/25 | 0/25 | 0 |
| F021 | 25 | 15/25 = 60.0% [40.7%, 76.6%] | 40/47 = 85.1% | 40/50 = 80.0% | 25/25 | 25/25 | 0/25 | 0 |
| F023 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 29/37 = 78.4% | 29/39 = 74.4% | 25/25 | 25/25 | 0/25 | 0 |
| F026 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 40/63 = 63.5% | 40/44 = 90.9% | 24/25 | 25/25 | 0/25 | 0 |
| F027 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 33/40 = 82.5% | 33/44 = 75.0% | 25/25 | 25/25 | 0/25 | 0 |
| F031 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 23/31 = 74.2% | 23/34 = 67.6% | 24/25 | 25/25 | 0/25 | 0 |
| F033 | 25 | 16/25 = 64.0% [44.5%, 79.8%] | 40/47 = 85.1% | 40/43 = 93.0% | 25/25 | 25/25 | 0/25 | 0 |
| F036 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 36/47 = 76.6% | 36/43 = 83.7% | 24/25 | 25/25 | 0/25 | 0 |
| F052 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 36/48 = 75.0% | 36/50 = 72.0% | 25/25 | 25/25 | 0/25 | 0 |
