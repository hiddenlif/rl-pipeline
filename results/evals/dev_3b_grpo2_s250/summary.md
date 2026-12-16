# Run summary: dev_3b_grpo2_s250

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `158f8eb651dfc5529a42d5049592ae6f3db62222af9afe70b4bba6e1255a0497`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 66/200 = 33.0%, 95% Wilson [26.9%, 39.8%]
- Flag precision: 232/273 = 85.0%
- Flag recall: 232/350 = 66.3%
- Mean flags raised per record: 273/200 = 1.365; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 173/200 = 86.5%
- Clause accuracy: 189/200 = 94.5%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 1 of 273 flags raised

## Sampled (k=4)

- Mean pass rate: 265/800 = 33.1%
- pass@4 (any of k passes): 68/200 items = 34.0%
- pass^4 (all k pass): 65/200 items = 32.5%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 19/50 = 38.0% [25.9%, 51.8%] | 41/56 = 73.2% | 41/69 = 59.4% | 50/50 | 50/50 | 0/50 | 0 |
| date_trap | 40 | 14/40 = 35.0% [22.1%, 50.5%] | 51/59 = 86.4% | 51/72 = 70.8% | 31/40 | 35/40 | 0/40 | 0 |
| normal_new | 80 | 31/80 = 38.8% [28.8%, 49.7%] | 101/111 = 91.0% | 101/156 = 64.7% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 26/31 = 83.9% | 26/32 = 81.2% | 2/20 | 14/20 | 0/20 | 0 |
| scope_excluded | 10 | 2/10 = 20.0% [5.7%, 51.0%] | 13/16 = 81.2% | 13/21 = 61.9% | 10/10 | 10/10 | 0/10 | 1 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 34/37 = 91.9% | 34/45 = 75.6% | 21/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 31/36 = 86.1% | 31/45 = 68.9% | 23/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 16/19 = 84.2% | 16/33 = 48.5% | 19/25 | 19/25 | 0/25 | 0 |
| F046 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 37/47 = 78.7% | 37/47 = 78.7% | 20/25 | 20/25 | 0/25 | 0 |
| F047 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 33/38 = 86.8% | 33/41 = 80.5% | 20/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 23/27 = 85.2% | 23/43 = 53.5% | 25/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 24/26 = 92.3% | 24/47 = 51.1% | 21/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 34/43 = 79.1% | 34/49 = 69.4% | 24/25 | 25/25 | 0/25 | 1 |
