# Run summary: dev_3b_grpo2_s510

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `b96c81370118430a11ad4dcc0503e828b0167c2ce9ea7d2d6538830805b2a26e`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 58/200 = 29.0%, 95% Wilson [23.2%, 35.6%]
- Flag precision: 205/233 = 88.0%
- Flag recall: 205/350 = 58.6%
- Mean flags raised per record: 233/200 = 1.165; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 150/200 = 75.0%
- Clause accuracy: 184/200 = 92.0%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 0 of 233 flags raised

## Sampled (k=4)

- Mean pass rate: 235/800 = 29.4%
- pass@4 (any of k passes): 61/200 items = 30.5%
- pass^4 (all k pass): 58/200 items = 29.0%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 10/50 = 20.0% [11.2%, 33.0%] | 37/49 = 75.5% | 37/69 = 53.6% | 20/50 | 41/50 | 0/50 | 0 |
| date_trap | 40 | 18/40 = 45.0% [30.7%, 60.2%] | 44/48 = 91.7% | 44/72 = 61.1% | 40/40 | 40/40 | 0/40 | 0 |
| normal_new | 80 | 27/80 = 33.8% [24.3%, 44.6%] | 92/99 = 92.9% | 92/156 = 59.0% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 18/22 = 81.8% | 18/32 = 56.2% | 0/20 | 13/20 | 0/20 | 0 |
| scope_excluded | 10 | 3/10 = 30.0% [10.8%, 60.3%] | 14/15 = 93.3% | 14/21 = 66.7% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 28/31 = 90.3% | 28/45 = 62.2% | 18/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 26/30 = 86.7% | 26/45 = 57.8% | 20/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 11/13 = 84.6% | 11/33 = 33.3% | 17/25 | 17/25 | 0/25 | 0 |
| F046 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 34/37 = 91.9% | 34/47 = 72.3% | 17/25 | 17/25 | 0/25 | 0 |
| F047 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 27/31 = 87.1% | 27/41 = 65.9% | 18/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 23/26 = 88.5% | 23/43 = 53.5% | 20/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 21/24 = 87.5% | 21/47 = 44.7% | 18/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 35/41 = 85.4% | 35/49 = 71.4% | 22/25 | 25/25 | 0/25 | 0 |
