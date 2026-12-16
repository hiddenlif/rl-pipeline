# Run summary: dev_3b_grpo1_s300

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `a054de300b97d2dd3592d8720cd65ed17b538b1a50818b04a455d8dde864cbfa`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 3/200 = 1.5%, 95% Wilson [0.5%, 4.3%]
- Flag precision: 346/1174 = 29.5%
- Flag recall: 346/350 = 98.9%
- Mean flags raised per record: 1174/200 = 5.870; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 155/200 = 77.5%
- Clause accuracy: 183/200 = 91.5%
- Parse-failure rate: 1/200 = 0.5%
- Invented flags: 35 of 1174 flags raised

## Sampled (k=4)

- Mean pass rate: 12/800 = 1.5%
- pass@4 (any of k passes): 3/200 items = 1.5%
- pass^4 (all k pass): 3/200 items = 1.5%
- Parse-failure rate: 11/800 = 1.4%
- Truncated (finish_reason=length), all attempts: 12/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 0/50 = 0.0% [0.0%, 7.1%] | 65/282 = 23.0% | 65/69 = 94.2% | 49/50 | 49/50 | 1/50 | 16 |
| date_trap | 40 | 2/40 = 5.0% [1.4%, 16.5%] | 72/245 = 29.4% | 72/72 = 100.0% | 23/40 | 29/40 | 0/40 | 0 |
| normal_new | 80 | 1/80 = 1.2% [0.2%, 6.7%] | 156/467 = 33.4% | 156/156 = 100.0% | 65/80 | 77/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 32/123 = 26.0% | 32/32 = 100.0% | 9/20 | 18/20 | 0/20 | 11 |
| scope_excluded | 10 | 0/10 = 0.0% [0.0%, 27.8%] | 21/57 = 36.8% | 21/21 = 100.0% | 9/10 | 10/10 | 0/10 | 8 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 45/182 = 24.7% | 45/45 = 100.0% | 18/25 | 25/25 | 0/25 | 8 |
| F038 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 45/100 = 45.0% | 45/45 = 100.0% | 22/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 33/180 = 18.3% | 33/33 = 100.0% | 16/25 | 16/25 | 0/25 | 11 |
| F046 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 47/125 = 37.6% | 47/47 = 100.0% | 18/25 | 18/25 | 0/25 | 0 |
| F047 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 41/147 = 27.9% | 41/41 = 100.0% | 16/25 | 25/25 | 0/25 | 9 |
| F058 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/173 = 24.9% | 43/43 = 100.0% | 21/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/145 = 29.7% | 43/47 = 91.5% | 21/25 | 24/25 | 1/25 | 0 |
| F063 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 49/122 = 40.2% | 49/49 = 100.0% | 23/25 | 25/25 | 0/25 | 7 |
