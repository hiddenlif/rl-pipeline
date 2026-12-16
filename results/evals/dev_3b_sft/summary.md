# Run summary: dev_3b_sft

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `5ddd263432f0d3acec634e98dd700415e065e72bf198bc2ae298456d34fb529f`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 52/200 = 26.0%, 95% Wilson [20.4%, 32.5%]
- Flag precision: 242/348 = 69.5%
- Flag recall: 242/350 = 69.1%
- Mean flags raised per record: 348/200 = 1.740; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 164/200 = 82.0%
- Clause accuracy: 186/200 = 93.0%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 2 of 348 flags raised

## Sampled (k=4)

- Mean pass rate: 196/800 = 24.5%
- pass@4 (any of k passes): 63/200 items = 31.5%
- pass^4 (all k pass): 33/200 items = 16.5%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 18/50 = 36.0% [24.1%, 49.9%] | 47/75 = 62.7% | 47/69 = 68.1% | 50/50 | 50/50 | 0/50 | 1 |
| date_trap | 40 | 3/40 = 7.5% [2.6%, 19.9%] | 52/80 = 65.0% | 52/72 = 72.2% | 10/40 | 29/40 | 0/40 | 0 |
| normal_new | 80 | 23/80 = 28.7% [20.0%, 39.5%] | 105/140 = 75.0% | 105/156 = 67.3% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 6/20 = 30.0% [14.5%, 51.9%] | 24/34 = 70.6% | 24/32 = 75.0% | 14/20 | 17/20 | 0/20 | 1 |
| scope_excluded | 10 | 2/10 = 20.0% [5.7%, 51.0%] | 14/19 = 73.7% | 14/21 = 66.7% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 29/48 = 60.4% | 29/45 = 64.4% | 19/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 36/45 = 80.0% | 36/45 = 80.0% | 18/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 13/19 = 68.4% | 13/33 = 39.4% | 18/25 | 18/25 | 0/25 | 0 |
| F046 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 44/64 = 68.8% | 44/47 = 93.6% | 18/25 | 18/25 | 0/25 | 0 |
| F047 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 32/53 = 60.4% | 32/41 = 78.0% | 25/25 | 25/25 | 0/25 | 2 |
| F058 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 23/34 = 67.6% | 23/43 = 53.5% | 18/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 28/32 = 87.5% | 28/47 = 59.6% | 23/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 37/53 = 69.8% | 37/49 = 75.5% | 25/25 | 25/25 | 0/25 | 0 |
