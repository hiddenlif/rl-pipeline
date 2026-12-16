# Run summary: dev_3b_grpo1_s150

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `6d9426eb060de5bf47c6ea65723ba8ad45b14c892053a1990dafa31463a8891c`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 1/200 = 0.5%, 95% Wilson [0.1%, 2.8%]
- Flag precision: 337/1131 = 29.8%
- Flag recall: 337/350 = 96.3%
- Mean flags raised per record: 1131/200 = 5.655; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 154/200 = 77.0%
- Clause accuracy: 179/200 = 89.5%
- Parse-failure rate: 7/200 = 3.5%
- Invented flags: 34 of 1131 flags raised

## Sampled (k=4)

- Mean pass rate: 4/800 = 0.5%
- pass@4 (any of k passes): 1/200 items = 0.5%
- pass^4 (all k pass): 1/200 items = 0.5%
- Parse-failure rate: 20/800 = 2.5%
- Truncated (finish_reason=length), all attempts: 27/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 0/50 = 0.0% [0.0%, 7.1%] | 63/281 = 22.4% | 63/69 = 91.3% | 48/50 | 48/50 | 2/50 | 18 |
| date_trap | 40 | 0/40 = 0.0% [0.0%, 8.8%] | 71/240 = 29.6% | 71/72 = 98.6% | 3/40 | 25/40 | 1/40 | 0 |
| normal_new | 80 | 1/80 = 1.2% [0.2%, 6.7%] | 154/458 = 33.6% | 154/156 = 98.7% | 77/80 | 79/80 | 1/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 30/102 = 29.4% | 30/32 = 93.8% | 17/20 | 18/20 | 2/20 | 9 |
| scope_excluded | 10 | 0/10 = 0.0% [0.0%, 27.8%] | 19/50 = 38.0% | 19/21 = 90.5% | 9/10 | 9/10 | 1/10 | 7 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 42/154 = 27.3% | 42/45 = 93.3% | 14/25 | 22/25 | 3/25 | 5 |
| F038 | 25 | 1/25 = 4.0% [0.7%, 19.5%] | 45/103 = 43.7% | 45/45 = 100.0% | 17/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 31/173 = 17.9% | 31/33 = 93.9% | 18/25 | 18/25 | 1/25 | 12 |
| F046 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 47/126 = 37.3% | 47/47 = 100.0% | 17/25 | 17/25 | 0/25 | 0 |
| F047 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 41/146 = 28.1% | 41/41 = 100.0% | 25/25 | 25/25 | 0/25 | 10 |
| F058 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/177 = 24.3% | 43/43 = 100.0% | 19/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 41/136 = 30.1% | 41/47 = 87.2% | 20/25 | 23/25 | 2/25 | 0 |
| F063 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 47/116 = 40.5% | 47/49 = 95.9% | 24/25 | 24/25 | 1/25 | 7 |
