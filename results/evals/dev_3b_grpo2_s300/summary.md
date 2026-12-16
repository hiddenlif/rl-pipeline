# Run summary: dev_3b_grpo2_s300

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `56bcc677ce1178034bb0af62241c3b8965150fe7fa8080b8b4d235b18751499b`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 70/200 = 35.0%, 95% Wilson [28.7%, 41.8%]
- Flag precision: 203/222 = 91.4%
- Flag recall: 203/350 = 58.0%
- Mean flags raised per record: 222/200 = 1.110; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 177/200 = 88.5%
- Clause accuracy: 191/200 = 95.5%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 1 of 222 flags raised

## Sampled (k=4)

- Mean pass rate: 281/800 = 35.1%
- pass@4 (any of k passes): 71/200 items = 35.5%
- pass^4 (all k pass): 70/200 items = 35.0%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 21/50 = 42.0% [29.4%, 55.8%] | 37/46 = 80.4% | 37/69 = 53.6% | 49/50 | 50/50 | 0/50 | 1 |
| date_trap | 40 | 17/40 = 42.5% [28.5%, 57.8%] | 45/49 = 91.8% | 45/72 = 62.5% | 38/40 | 38/40 | 0/40 | 0 |
| normal_new | 80 | 29/80 = 36.2% [26.6%, 47.2%] | 90/92 = 97.8% | 90/156 = 57.7% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 19/21 = 90.5% | 19/32 = 59.4% | 0/20 | 13/20 | 0/20 | 0 |
| scope_excluded | 10 | 3/10 = 30.0% [10.8%, 60.3%] | 12/14 = 85.7% | 12/21 = 57.1% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 28/30 = 93.3% | 28/45 = 62.2% | 23/25 | 25/25 | 0/25 | 1 |
| F038 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 26/29 = 89.7% | 26/45 = 57.8% | 24/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 13/14 = 92.9% | 13/33 = 39.4% | 19/25 | 19/25 | 0/25 | 0 |
| F046 | 25 | 12/25 = 48.0% [30.0%, 66.5%] | 36/37 = 97.3% | 36/47 = 76.6% | 22/25 | 22/25 | 0/25 | 0 |
| F047 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 26/29 = 89.7% | 26/41 = 63.4% | 20/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 22/25 = 88.0% | 22/43 = 51.2% | 24/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 21/21 = 100.0% | 21/47 = 44.7% | 21/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 31/37 = 83.8% | 31/49 = 63.3% | 24/25 | 25/25 | 0/25 | 0 |
