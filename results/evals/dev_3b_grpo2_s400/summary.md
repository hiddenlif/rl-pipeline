# Run summary: dev_3b_grpo2_s400

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `aa0d3e44be5f7ec98f0605270f90a21b95ce7e15c88eb5db10c2312e297714de`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 74/200 = 37.0%, 95% Wilson [30.6%, 43.9%]
- Flag precision: 210/234 = 89.7%
- Flag recall: 210/350 = 60.0%
- Mean flags raised per record: 234/200 = 1.170; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 173/200 = 86.5%
- Clause accuracy: 188/200 = 94.0%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 0 of 234 flags raised

## Sampled (k=4)

- Mean pass rate: 298/800 = 37.2%
- pass@4 (any of k passes): 76/200 items = 38.0%
- pass^4 (all k pass): 74/200 items = 37.0%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 18/50 = 36.0% [24.1%, 49.9%] | 36/48 = 75.0% | 36/69 = 52.2% | 45/50 | 47/50 | 0/50 | 0 |
| date_trap | 40 | 20/40 = 50.0% [35.2%, 64.8%] | 49/53 = 92.5% | 49/72 = 68.1% | 38/40 | 38/40 | 0/40 | 0 |
| normal_new | 80 | 33/80 = 41.2% [31.1%, 52.2%] | 93/96 = 96.9% | 93/156 = 59.6% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 20/23 = 87.0% | 20/32 = 62.5% | 0/20 | 13/20 | 0/20 | 0 |
| scope_excluded | 10 | 3/10 = 30.0% [10.8%, 60.3%] | 12/14 = 85.7% | 12/21 = 57.1% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 29/32 = 90.6% | 29/45 = 64.4% | 23/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 29/34 = 85.3% | 29/45 = 64.4% | 24/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 15/16 = 93.8% | 15/33 = 45.5% | 17/25 | 17/25 | 0/25 | 0 |
| F046 | 25 | 12/25 = 48.0% [30.0%, 66.5%] | 34/36 = 94.4% | 34/47 = 72.3% | 21/25 | 21/25 | 0/25 | 0 |
| F047 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 26/30 = 86.7% | 26/41 = 63.4% | 20/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 23/25 = 92.0% | 23/43 = 53.5% | 24/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 23/24 = 95.8% | 23/47 = 48.9% | 20/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 31/37 = 83.8% | 31/49 = 63.3% | 24/25 | 25/25 | 0/25 | 0 |
