# Run summary: dev_3b_base

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `None`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.0.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 24/200 = 12.0%, 95% Wilson [8.2%, 17.2%]
- Flag precision: 128/256 = 50.0%
- Flag recall: 128/350 = 36.6%
- Mean flags raised per record: 256/200 = 1.280; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 121/200 = 60.5%
- Clause accuracy: 174/200 = 87.0%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 0 of 256 flags raised

## Sampled (k=4)

- Mean pass rate: 71/800 = 8.9%
- pass@4 (any of k passes): 45/200 items = 22.5%
- pass^4 (all k pass): 2/200 items = 1.0%
- Parse-failure rate: 3/800 = 0.4%
- Truncated (finish_reason=length), all attempts: 3/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 5/50 = 10.0% [4.3%, 21.4%] | 26/60 = 43.3% | 26/69 = 37.7% | 12/50 | 40/50 | 0/50 | 0 |
| date_trap | 40 | 7/40 = 17.5% [8.7%, 31.9%] | 21/42 = 50.0% | 21/72 = 29.2% | 37/40 | 34/40 | 0/40 | 0 |
| normal_new | 80 | 11/80 = 13.8% [7.9%, 23.0%] | 62/115 = 53.9% | 62/156 = 39.7% | 71/80 | 77/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 9/21 = 42.9% | 9/32 = 28.1% | 0/20 | 14/20 | 0/20 | 0 |
| scope_excluded | 10 | 1/10 = 10.0% [1.8%, 40.4%] | 10/18 = 55.6% | 10/21 = 47.6% | 1/10 | 9/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 16/44 = 36.4% | 16/45 = 35.6% | 17/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 20/35 = 57.1% | 20/45 = 44.4% | 18/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 1/25 = 4.0% [0.7%, 19.5%] | 5/16 = 31.2% | 5/33 = 15.2% | 13/25 | 13/25 | 0/25 | 0 |
| F046 | 25 | 4/25 = 16.0% [6.4%, 34.7%] | 17/27 = 63.0% | 17/47 = 36.2% | 17/25 | 11/25 | 0/25 | 0 |
| F047 | 25 | 4/25 = 16.0% [6.4%, 34.7%] | 13/27 = 48.1% | 13/41 = 31.7% | 12/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 11/23 = 47.8% | 11/43 = 25.6% | 15/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 2/25 = 8.0% [2.2%, 25.0%] | 13/33 = 39.4% | 13/47 = 27.7% | 16/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 4/25 = 16.0% [6.4%, 34.7%] | 33/51 = 64.7% | 33/49 = 67.3% | 13/25 | 25/25 | 0/25 | 0 |
