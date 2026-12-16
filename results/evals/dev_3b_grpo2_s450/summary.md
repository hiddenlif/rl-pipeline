# Run summary: dev_3b_grpo2_s450

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `c22156b542cb13a0e4b5fc6c63c1b99068aa34ce8eafd10d3f094815bc170838`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 61/200 = 30.5%, 95% Wilson [24.5%, 37.2%]
- Flag precision: 262/351 = 74.6%
- Flag recall: 262/350 = 74.9%
- Mean flags raised per record: 351/200 = 1.755; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 163/200 = 81.5%
- Clause accuracy: 187/200 = 93.5%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 1 of 351 flags raised

## Sampled (k=4)

- Mean pass rate: 242/800 = 30.2%
- pass@4 (any of k passes): 63/200 items = 31.5%
- pass^4 (all k pass): 57/200 items = 28.5%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 12/50 = 24.0% [14.3%, 37.4%] | 46/75 = 61.3% | 46/69 = 66.7% | 33/50 | 44/50 | 0/50 | 0 |
| date_trap | 40 | 16/40 = 40.0% [26.3%, 55.4%] | 58/75 = 77.3% | 58/72 = 80.6% | 40/40 | 40/40 | 0/40 | 0 |
| normal_new | 80 | 32/80 = 40.0% [30.0%, 51.0%] | 118/146 = 80.8% | 118/156 = 75.6% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 25/35 = 71.4% | 25/32 = 78.1% | 0/20 | 13/20 | 0/20 | 0 |
| scope_excluded | 10 | 1/10 = 10.0% [1.8%, 40.4%] | 15/20 = 75.0% | 15/21 = 71.4% | 10/10 | 10/10 | 0/10 | 1 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 35/52 = 67.3% | 35/45 = 77.8% | 22/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 31/42 = 73.8% | 31/45 = 68.9% | 22/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 20/30 = 66.7% | 20/33 = 60.6% | 18/25 | 18/25 | 0/25 | 0 |
| F046 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 40/47 = 85.1% | 40/47 = 85.1% | 19/25 | 19/25 | 0/25 | 0 |
| F047 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 35/47 = 74.5% | 35/41 = 85.4% | 19/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 29/46 = 63.0% | 29/43 = 67.4% | 21/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 31/36 = 86.1% | 31/47 = 66.0% | 19/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 41/51 = 80.4% | 41/49 = 83.7% | 23/25 | 25/25 | 0/25 | 1 |
