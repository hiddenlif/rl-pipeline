# Run summary: dev_3b_grpo2_s500

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `c1860d5f785cdf802b8c1aaab430bcddb681b98b692f288015ba836a294d7373`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 66/200 = 33.0%, 95% Wilson [26.9%, 39.8%]
- Flag precision: 218/253 = 86.2%
- Flag recall: 218/350 = 62.3%
- Mean flags raised per record: 253/200 = 1.265; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 153/200 = 76.5%
- Clause accuracy: 184/200 = 92.0%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 0 of 253 flags raised

## Sampled (k=4)

- Mean pass rate: 260/800 = 32.5%
- pass@4 (any of k passes): 66/200 items = 33.0%
- pass^4 (all k pass): 64/200 items = 32.0%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 11/50 = 22.0% [12.8%, 35.2%] | 37/50 = 74.0% | 37/69 = 53.6% | 23/50 | 41/50 | 0/50 | 0 |
| date_trap | 40 | 19/40 = 47.5% [32.9%, 62.5%] | 46/51 = 90.2% | 46/72 = 63.9% | 40/40 | 40/40 | 0/40 | 0 |
| normal_new | 80 | 33/80 = 41.2% [31.1%, 52.2%] | 102/111 = 91.9% | 102/156 = 65.4% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 19/26 = 73.1% | 19/32 = 59.4% | 0/20 | 13/20 | 0/20 | 0 |
| scope_excluded | 10 | 3/10 = 30.0% [10.8%, 60.3%] | 14/15 = 93.3% | 14/21 = 66.7% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 32/37 = 86.5% | 32/45 = 71.1% | 21/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 24/29 = 82.8% | 24/45 = 53.3% | 20/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 11/13 = 84.6% | 11/33 = 33.3% | 17/25 | 17/25 | 0/25 | 0 |
| F046 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 39/43 = 90.7% | 39/47 = 83.0% | 17/25 | 17/25 | 0/25 | 0 |
| F047 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 30/35 = 85.7% | 30/41 = 73.2% | 18/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 23/27 = 85.2% | 23/43 = 53.5% | 20/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 7/25 = 28.0% [14.3%, 47.6%] | 24/28 = 85.7% | 24/47 = 51.1% | 18/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 35/41 = 85.4% | 35/49 = 71.4% | 22/25 | 25/25 | 0/25 | 0 |
