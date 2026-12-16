# Run summary: dev_3b_grpo1_s200

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `3e0b154641b3e951f53d7f4744aefce52ab73426a3d6b72a5d23c262449f24c3`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 3/200 = 1.5%, 95% Wilson [0.5%, 4.3%]
- Flag precision: 335/1152 = 29.1%
- Flag recall: 335/350 = 95.7%
- Mean flags raised per record: 1152/200 = 5.760; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 166/200 = 83.0%
- Clause accuracy: 179/200 = 89.5%
- Parse-failure rate: 7/200 = 3.5%
- Invented flags: 37 of 1152 flags raised

## Sampled (k=4)

- Mean pass rate: 12/800 = 1.5%
- pass@4 (any of k passes): 3/200 items = 1.5%
- pass^4 (all k pass): 3/200 items = 1.5%
- Parse-failure rate: 22/800 = 2.8%
- Truncated (finish_reason=length), all attempts: 29/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 0/50 = 0.0% [0.0%, 7.1%] | 61/280 = 21.8% | 61/69 = 88.4% | 47/50 | 47/50 | 3/50 | 17 |
| date_trap | 40 | 2/40 = 5.0% [1.4%, 16.5%] | 70/236 = 29.7% | 70/72 = 97.2% | 22/40 | 27/40 | 2/40 | 0 |
| normal_new | 80 | 1/80 = 1.2% [0.2%, 6.7%] | 154/466 = 33.0% | 154/156 = 98.7% | 79/80 | 79/80 | 1/80 | 1 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 32/121 = 26.4% | 32/32 = 100.0% | 9/20 | 17/20 | 0/20 | 12 |
| scope_excluded | 10 | 0/10 = 0.0% [0.0%, 27.8%] | 18/49 = 36.7% | 18/21 = 85.7% | 9/10 | 9/10 | 1/10 | 7 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 39/159 = 24.5% | 39/45 = 86.7% | 17/25 | 22/25 | 3/25 | 6 |
| F038 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 45/111 = 40.5% | 45/45 = 100.0% | 22/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 31/176 = 17.6% | 31/33 = 93.9% | 16/25 | 16/25 | 1/25 | 13 |
| F046 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 47/128 = 36.7% | 47/47 = 100.0% | 19/25 | 19/25 | 0/25 | 1 |
| F047 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 38/143 = 26.6% | 38/41 = 92.7% | 23/25 | 24/25 | 1/25 | 10 |
| F058 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/168 = 25.6% | 43/43 = 100.0% | 24/25 | 24/25 | 1/25 | 0 |
| F060 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/146 = 29.5% | 43/47 = 91.5% | 21/25 | 24/25 | 1/25 | 0 |
| F063 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 49/121 = 40.5% | 49/49 = 100.0% | 24/25 | 25/25 | 0/25 | 7 |
