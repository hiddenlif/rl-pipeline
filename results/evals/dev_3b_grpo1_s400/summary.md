# Run summary: dev_3b_grpo1_s400

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `e3e582d173f7eaec82d06e92c0b7b67d3f74619a9cfdc8ee6827a9d3ad01366d`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 1/200 = 0.5%, 95% Wilson [0.1%, 2.8%]
- Flag precision: 343/1190 = 28.8%
- Flag recall: 343/350 = 98.0%
- Mean flags raised per record: 1190/200 = 5.950; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 159/200 = 79.5%
- Clause accuracy: 185/200 = 92.5%
- Parse-failure rate: 2/200 = 1.0%
- Invented flags: 36 of 1190 flags raised

## Sampled (k=4)

- Mean pass rate: 4/800 = 0.5%
- pass@4 (any of k passes): 1/200 items = 0.5%
- pass^4 (all k pass): 1/200 items = 0.5%
- Parse-failure rate: 6/800 = 0.8%
- Truncated (finish_reason=length), all attempts: 8/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 0/50 = 0.0% [0.0%, 7.1%] | 65/293 = 22.2% | 65/69 = 94.2% | 49/50 | 49/50 | 1/50 | 18 |
| date_trap | 40 | 0/40 = 0.0% [0.0%, 8.8%] | 72/250 = 28.8% | 72/72 = 100.0% | 10/40 | 29/40 | 0/40 | 0 |
| normal_new | 80 | 1/80 = 1.2% [0.2%, 6.7%] | 156/475 = 32.8% | 156/156 = 100.0% | 78/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 29/115 = 25.2% | 29/32 = 90.6% | 12/20 | 17/20 | 1/20 | 11 |
| scope_excluded | 10 | 0/10 = 0.0% [0.0%, 27.8%] | 21/57 = 36.8% | 21/21 = 100.0% | 10/10 | 10/10 | 0/10 | 7 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 45/183 = 24.6% | 45/45 = 100.0% | 17/25 | 25/25 | 0/25 | 6 |
| F038 | 25 | 1/25 = 4.0% [0.7%, 19.5%] | 45/101 = 44.6% | 45/45 = 100.0% | 17/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 30/178 = 16.9% | 30/33 = 90.9% | 18/25 | 18/25 | 1/25 | 11 |
| F046 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 47/127 = 37.0% | 47/47 = 100.0% | 18/25 | 18/25 | 0/25 | 0 |
| F047 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 41/149 = 27.5% | 41/41 = 100.0% | 23/25 | 25/25 | 0/25 | 11 |
| F058 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/180 = 23.9% | 43/43 = 100.0% | 20/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/147 = 29.3% | 43/47 = 91.5% | 21/25 | 24/25 | 1/25 | 0 |
| F063 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 49/125 = 39.2% | 49/49 = 100.0% | 25/25 | 25/25 | 0/25 | 8 |
