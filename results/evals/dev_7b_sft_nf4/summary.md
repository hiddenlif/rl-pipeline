# Run summary: dev_7b_sft_nf4

- Model: `Qwen/Qwen2.5-7B-Instruct` revision `a09a35458c702b33eeacc393d103063234e8bc28`; adapter sha256 `07572fdb39f387a46e03b2aff8684170fade3a02061aa65bcede278dbef334cb`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 114/200 = 57.0%, 95% Wilson [50.1%, 63.7%]
- Flag precision: 288/333 = 86.5%
- Flag recall: 288/350 = 82.3%
- Mean flags raised per record: 333/200 = 1.665; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 198/200 = 99.0%
- Clause accuracy: 200/200 = 100.0%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 0 of 333 flags raised

## Sampled (k=4)

- Mean pass rate: 445/800 = 55.6%
- pass@4 (any of k passes): 120/200 items = 60.0%
- pass^4 (all k pass): 100/200 items = 50.0%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 23/50 = 46.0% [33.0%, 59.6%] | 54/75 = 72.0% | 54/69 = 78.3% | 49/50 | 50/50 | 0/50 | 0 |
| date_trap | 40 | 32/40 = 80.0% [65.2%, 89.5%] | 65/67 = 97.0% | 65/72 = 90.3% | 40/40 | 40/40 | 0/40 | 0 |
| normal_new | 80 | 48/80 = 60.0% [49.0%, 70.0%] | 125/134 = 93.3% | 125/156 = 80.1% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 7/20 = 35.0% [18.1%, 56.7%] | 26/35 = 74.3% | 26/32 = 81.2% | 19/20 | 20/20 | 0/20 | 0 |
| scope_excluded | 10 | 4/10 = 40.0% [16.8%, 68.7%] | 18/22 = 81.8% | 18/21 = 85.7% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 14/25 = 56.0% [37.1%, 73.3%] | 34/37 = 91.9% | 34/45 = 75.6% | 24/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 13/25 = 52.0% [33.5%, 70.0%] | 38/45 = 84.4% | 38/45 = 84.4% | 25/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 13/25 = 52.0% [33.5%, 70.0%] | 26/33 = 78.8% | 26/33 = 78.8% | 25/25 | 25/25 | 0/25 | 0 |
| F046 | 25 | 17/25 = 68.0% [48.4%, 82.8%] | 41/46 = 89.1% | 41/47 = 87.2% | 25/25 | 25/25 | 0/25 | 0 |
| F047 | 25 | 12/25 = 48.0% [30.0%, 66.5%] | 30/36 = 83.3% | 30/41 = 73.2% | 25/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 16/25 = 64.0% [44.5%, 79.8%] | 36/41 = 87.8% | 36/43 = 83.7% | 25/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 16/25 = 64.0% [44.5%, 79.8%] | 40/45 = 88.9% | 40/47 = 85.1% | 24/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 13/25 = 52.0% [33.5%, 70.0%] | 43/50 = 86.0% | 43/49 = 87.8% | 25/25 | 25/25 | 0/25 | 0 |
