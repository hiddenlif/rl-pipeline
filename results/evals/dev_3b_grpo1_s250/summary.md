# Run summary: dev_3b_grpo1_s250

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `195662661e6e6b97b8b42925cb202a1034f100a58b5d0b30ec0fb5396c443ded`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 3/200 = 1.5%, 95% Wilson [0.5%, 4.3%]
- Flag precision: 349/1178 = 29.6%
- Flag recall: 349/350 = 99.7%
- Mean flags raised per record: 1178/200 = 5.890; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 170/200 = 85.0%
- Clause accuracy: 189/200 = 94.5%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 38 of 1178 flags raised

## Sampled (k=4)

- Mean pass rate: 12/800 = 1.5%
- pass@4 (any of k passes): 3/200 items = 1.5%
- pass^4 (all k pass): 3/200 items = 1.5%
- Parse-failure rate: 1/800 = 0.1%
- Truncated (finish_reason=length), all attempts: 1/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 0/50 = 0.0% [0.0%, 7.1%] | 69/291 = 23.7% | 69/69 = 100.0% | 46/50 | 50/50 | 0/50 | 18 |
| date_trap | 40 | 2/40 = 5.0% [1.4%, 16.5%] | 72/245 = 29.4% | 72/72 = 100.0% | 33/40 | 35/40 | 0/40 | 0 |
| normal_new | 80 | 1/80 = 1.2% [0.2%, 6.7%] | 156/467 = 33.4% | 156/156 = 100.0% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 31/120 = 25.8% | 31/32 = 96.9% | 1/20 | 14/20 | 0/20 | 12 |
| scope_excluded | 10 | 0/10 = 0.0% [0.0%, 27.8%] | 21/55 = 38.2% | 21/21 = 100.0% | 10/10 | 10/10 | 0/10 | 8 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 45/182 = 24.7% | 45/45 = 100.0% | 21/25 | 25/25 | 0/25 | 9 |
| F038 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 45/101 = 44.6% | 45/45 = 100.0% | 23/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 33/180 = 18.3% | 33/33 = 100.0% | 21/25 | 21/25 | 0/25 | 11 |
| F046 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 47/125 = 37.6% | 47/47 = 100.0% | 18/25 | 18/25 | 0/25 | 0 |
| F047 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 41/148 = 27.7% | 41/41 = 100.0% | 20/25 | 25/25 | 0/25 | 11 |
| F058 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/174 = 24.7% | 43/43 = 100.0% | 23/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 46/149 = 30.9% | 46/47 = 97.9% | 20/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 49/119 = 41.2% | 49/49 = 100.0% | 24/25 | 25/25 | 0/25 | 7 |
