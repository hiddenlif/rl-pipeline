# Run summary: dev_3b_grpo1_s450

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `9876cf0b19aacca11769506ed66486b2280c0e88a0e48eb717108abc04aba4fe`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 3/200 = 1.5%, 95% Wilson [0.5%, 4.3%]
- Flag precision: 345/1176 = 29.3%
- Flag recall: 345/350 = 98.6%
- Mean flags raised per record: 1176/200 = 5.880; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 163/200 = 81.5%
- Clause accuracy: 184/200 = 92.0%
- Parse-failure rate: 2/200 = 1.0%
- Invented flags: 38 of 1176 flags raised

## Sampled (k=4)

- Mean pass rate: 10/800 = 1.2%
- pass@4 (any of k passes): 3/200 items = 1.5%
- pass^4 (all k pass): 1/200 items = 0.5%
- Parse-failure rate: 7/800 = 0.9%
- Truncated (finish_reason=length), all attempts: 9/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 0/50 = 0.0% [0.0%, 7.1%] | 65/289 = 22.5% | 65/69 = 94.2% | 49/50 | 49/50 | 1/50 | 19 |
| date_trap | 40 | 2/40 = 5.0% [1.4%, 16.5%] | 71/239 = 29.7% | 71/72 = 98.6% | 9/40 | 27/40 | 1/40 | 0 |
| normal_new | 80 | 1/80 = 1.2% [0.2%, 6.7%] | 156/471 = 33.1% | 156/156 = 100.0% | 78/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 32/121 = 26.4% | 32/32 = 100.0% | 17/20 | 18/20 | 0/20 | 11 |
| scope_excluded | 10 | 0/10 = 0.0% [0.0%, 27.8%] | 21/56 = 37.5% | 21/21 = 100.0% | 10/10 | 10/10 | 0/10 | 8 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 45/182 = 24.7% | 45/45 = 100.0% | 16/25 | 25/25 | 0/25 | 7 |
| F038 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 45/100 = 45.0% | 45/45 = 100.0% | 19/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 33/185 = 17.8% | 33/33 = 100.0% | 19/25 | 19/25 | 0/25 | 13 |
| F046 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 47/126 = 37.3% | 47/47 = 100.0% | 17/25 | 17/25 | 0/25 | 0 |
| F047 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 41/149 = 27.5% | 41/41 = 100.0% | 24/25 | 25/25 | 0/25 | 10 |
| F058 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 42/166 = 25.3% | 42/43 = 97.7% | 21/25 | 24/25 | 1/25 | 0 |
| F060 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/144 = 29.9% | 43/47 = 91.5% | 22/25 | 24/25 | 1/25 | 0 |
| F063 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 49/124 = 39.5% | 49/49 = 100.0% | 25/25 | 25/25 | 0/25 | 8 |
