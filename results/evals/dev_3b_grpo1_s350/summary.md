# Run summary: dev_3b_grpo1_s350

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `4bc5390fce63368eb8de955a7905c7f4b0852a836ddf11adc1cf58f9e8424329`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 1/200 = 0.5%, 95% Wilson [0.1%, 2.8%]
- Flag precision: 344/1177 = 29.2%
- Flag recall: 344/350 = 98.3%
- Mean flags raised per record: 1177/200 = 5.885; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 152/200 = 76.0%
- Clause accuracy: 181/200 = 90.5%
- Parse-failure rate: 3/200 = 1.5%
- Invented flags: 34 of 1177 flags raised

## Sampled (k=4)

- Mean pass rate: 4/800 = 0.5%
- pass@4 (any of k passes): 1/200 items = 0.5%
- pass^4 (all k pass): 1/200 items = 0.5%
- Parse-failure rate: 10/800 = 1.2%
- Truncated (finish_reason=length), all attempts: 13/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 0/50 = 0.0% [0.0%, 7.1%] | 63/277 = 22.7% | 63/69 = 91.3% | 47/50 | 47/50 | 3/50 | 16 |
| date_trap | 40 | 0/40 = 0.0% [0.0%, 8.8%] | 72/247 = 29.1% | 72/72 = 100.0% | 14/40 | 29/40 | 0/40 | 0 |
| normal_new | 80 | 1/80 = 1.2% [0.2%, 6.7%] | 156/475 = 32.8% | 156/156 = 100.0% | 71/80 | 78/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 32/122 = 26.2% | 32/32 = 100.0% | 11/20 | 17/20 | 0/20 | 10 |
| scope_excluded | 10 | 0/10 = 0.0% [0.0%, 27.8%] | 21/56 = 37.5% | 21/21 = 100.0% | 9/10 | 10/10 | 0/10 | 8 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 45/185 = 24.3% | 45/45 = 100.0% | 14/25 | 25/25 | 0/25 | 6 |
| F038 | 25 | 1/25 = 4.0% [0.7%, 19.5%] | 45/100 = 45.0% | 45/45 = 100.0% | 21/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 32/176 = 18.2% | 32/33 = 97.0% | 16/25 | 16/25 | 1/25 | 11 |
| F046 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 47/126 = 37.3% | 47/47 = 100.0% | 17/25 | 17/25 | 0/25 | 0 |
| F047 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 40/141 = 28.4% | 40/41 = 97.6% | 18/25 | 24/25 | 1/25 | 8 |
| F058 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/177 = 24.3% | 43/43 = 100.0% | 21/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/145 = 29.7% | 43/47 = 91.5% | 22/25 | 24/25 | 1/25 | 0 |
| F063 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 49/127 = 38.6% | 49/49 = 100.0% | 23/25 | 25/25 | 0/25 | 9 |
