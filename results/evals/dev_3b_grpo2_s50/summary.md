# Run summary: dev_3b_grpo2_s50

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `638f2cbd123f590baa7dd8fbf3d59a5431121f5b2e87a2c67af24b0aabcd96ee`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 58/200 = 29.0%, 95% Wilson [23.2%, 35.6%]
- Flag precision: 176/201 = 87.6%
- Flag recall: 176/350 = 50.3%
- Mean flags raised per record: 201/200 = 1.005; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 174/200 = 87.0%
- Clause accuracy: 189/200 = 94.5%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 0 of 201 flags raised

## Sampled (k=4)

- Mean pass rate: 232/800 = 29.0%
- pass@4 (any of k passes): 61/200 items = 30.5%
- pass^4 (all k pass): 55/200 items = 27.5%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 15/50 = 30.0% [19.1%, 43.8%] | 34/47 = 72.3% | 34/69 = 49.3% | 50/50 | 50/50 | 0/50 | 0 |
| date_trap | 40 | 13/40 = 32.5% [20.1%, 48.0%] | 37/43 = 86.0% | 37/72 = 51.4% | 32/40 | 34/40 | 0/40 | 0 |
| normal_new | 80 | 25/80 = 31.2% [22.2%, 42.1%] | 74/78 = 94.9% | 74/156 = 47.4% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 2/20 = 10.0% [2.8%, 30.1%] | 18/20 = 90.0% | 18/32 = 56.2% | 2/20 | 15/20 | 0/20 | 0 |
| scope_excluded | 10 | 3/10 = 30.0% [10.8%, 60.3%] | 13/13 = 100.0% | 13/21 = 61.9% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 23/31 = 74.2% | 23/45 = 51.1% | 21/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 26/29 = 89.7% | 26/45 = 57.8% | 24/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 11/13 = 84.6% | 11/33 = 33.3% | 17/25 | 17/25 | 0/25 | 0 |
| F046 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 28/30 = 93.3% | 28/47 = 59.6% | 22/25 | 22/25 | 0/25 | 0 |
| F047 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 25/28 = 89.3% | 25/41 = 61.0% | 20/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 20/23 = 87.0% | 20/43 = 46.5% | 25/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 17/17 = 100.0% | 17/47 = 36.2% | 21/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 26/30 = 86.7% | 26/49 = 53.1% | 24/25 | 25/25 | 0/25 | 0 |
