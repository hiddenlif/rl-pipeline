# Run summary: dev_3b_grpo2_s100

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `58df5851b7c81b7e7573f8ce4a7ca341e5059a48c0106c84c4c8fe85c63301b5`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 66/200 = 33.0%, 95% Wilson [26.9%, 39.8%]
- Flag precision: 216/253 = 85.4%
- Flag recall: 216/350 = 61.7%
- Mean flags raised per record: 253/200 = 1.265; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 177/200 = 88.5%
- Clause accuracy: 190/200 = 95.0%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 1 of 253 flags raised

## Sampled (k=4)

- Mean pass rate: 270/800 = 33.8%
- pass@4 (any of k passes): 70/200 items = 35.0%
- pass^4 (all k pass): 64/200 items = 32.0%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 18/50 = 36.0% [24.1%, 49.9%] | 41/57 = 71.9% | 41/69 = 59.4% | 49/50 | 50/50 | 0/50 | 1 |
| date_trap | 40 | 15/40 = 37.5% [24.2%, 53.0%] | 47/56 = 83.9% | 47/72 = 65.3% | 35/40 | 35/40 | 0/40 | 0 |
| normal_new | 80 | 29/80 = 36.2% [26.6%, 47.2%] | 93/99 = 93.9% | 93/156 = 59.6% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 2/20 = 10.0% [2.8%, 30.1%] | 21/25 = 84.0% | 21/32 = 65.6% | 3/20 | 15/20 | 0/20 | 0 |
| scope_excluded | 10 | 2/10 = 20.0% [5.7%, 51.0%] | 14/16 = 87.5% | 14/21 = 66.7% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 31/34 = 91.2% | 31/45 = 68.9% | 23/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 31/37 = 83.8% | 31/45 = 68.9% | 24/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 4/25 = 16.0% [6.4%, 34.7%] | 12/15 = 80.0% | 12/33 = 36.4% | 17/25 | 17/25 | 0/25 | 1 |
| F046 | 25 | 13/25 = 52.0% [33.5%, 70.0%] | 36/42 = 85.7% | 36/47 = 76.6% | 23/25 | 23/25 | 0/25 | 0 |
| F047 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 28/32 = 87.5% | 28/41 = 68.3% | 21/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 22/26 = 84.6% | 22/43 = 51.2% | 24/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 23/25 = 92.0% | 23/47 = 48.9% | 21/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 33/42 = 78.6% | 33/49 = 67.3% | 24/25 | 25/25 | 0/25 | 0 |
