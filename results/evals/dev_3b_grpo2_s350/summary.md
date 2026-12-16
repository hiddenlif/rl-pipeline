# Run summary: dev_3b_grpo2_s350

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `97f14a7958d1e28173287bcdd66cb03d5cb18d0b16eec5da27acd9dd8de8f805`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 66/200 = 33.0%, 95% Wilson [26.9%, 39.8%]
- Flag precision: 202/220 = 91.8%
- Flag recall: 202/350 = 57.7%
- Mean flags raised per record: 220/200 = 1.100; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 177/200 = 88.5%
- Clause accuracy: 191/200 = 95.5%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 0 of 220 flags raised

## Sampled (k=4)

- Mean pass rate: 271/800 = 33.9%
- pass@4 (any of k passes): 68/200 items = 34.0%
- pass^4 (all k pass): 67/200 items = 33.5%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 19/50 = 38.0% [25.9%, 51.8%] | 36/46 = 78.3% | 36/69 = 52.2% | 50/50 | 50/50 | 0/50 | 0 |
| date_trap | 40 | 16/40 = 40.0% [26.3%, 55.4%] | 43/46 = 93.5% | 43/72 = 59.7% | 36/40 | 38/40 | 0/40 | 0 |
| normal_new | 80 | 29/80 = 36.2% [26.6%, 47.2%] | 91/92 = 98.9% | 91/156 = 58.3% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 21/23 = 91.3% | 21/32 = 65.6% | 1/20 | 13/20 | 0/20 | 0 |
| scope_excluded | 10 | 2/10 = 20.0% [5.7%, 51.0%] | 11/13 = 84.6% | 11/21 = 52.4% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 27/28 = 96.4% | 27/45 = 60.0% | 23/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 26/29 = 89.7% | 26/45 = 57.8% | 23/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 15/17 = 88.2% | 15/33 = 45.5% | 19/25 | 19/25 | 0/25 | 0 |
| F046 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 32/32 = 100.0% | 32/47 = 68.1% | 22/25 | 22/25 | 0/25 | 0 |
| F047 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 27/30 = 90.0% | 27/41 = 65.9% | 20/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 22/25 = 88.0% | 22/43 = 51.2% | 25/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 23/23 = 100.0% | 23/47 = 48.9% | 21/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 30/36 = 83.3% | 30/49 = 61.2% | 24/25 | 25/25 | 0/25 | 0 |
