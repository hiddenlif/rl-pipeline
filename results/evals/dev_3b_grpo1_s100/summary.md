# Run summary: dev_3b_grpo1_s100

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `6288cf26c82df44e35d935dcdea267144a35965493741c74f2cc1e069e1b21ee`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 3/200 = 1.5%, 95% Wilson [0.5%, 4.3%]
- Flag precision: 341/1096 = 31.1%
- Flag recall: 341/350 = 97.4%
- Mean flags raised per record: 1096/200 = 5.480; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 159/200 = 79.5%
- Clause accuracy: 183/200 = 91.5%
- Parse-failure rate: 3/200 = 1.5%
- Invented flags: 24 of 1096 flags raised

## Sampled (k=4)

- Mean pass rate: 12/800 = 1.5%
- pass@4 (any of k passes): 3/200 items = 1.5%
- pass^4 (all k pass): 3/200 items = 1.5%
- Parse-failure rate: 13/800 = 1.6%
- Truncated (finish_reason=length), all attempts: 16/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 0/50 = 0.0% [0.0%, 7.1%] | 65/258 = 25.2% | 65/69 = 94.2% | 48/50 | 48/50 | 2/50 | 9 |
| date_trap | 40 | 2/40 = 5.0% [1.4%, 16.5%] | 72/236 = 30.5% | 72/72 = 100.0% | 11/40 | 26/40 | 0/40 | 0 |
| normal_new | 80 | 1/80 = 1.2% [0.2%, 6.7%] | 153/435 = 35.2% | 153/156 = 98.1% | 73/80 | 79/80 | 1/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 30/115 = 26.1% | 30/32 = 93.8% | 17/20 | 20/20 | 0/20 | 11 |
| scope_excluded | 10 | 0/10 = 0.0% [0.0%, 27.8%] | 21/52 = 40.4% | 21/21 = 100.0% | 10/10 | 10/10 | 0/10 | 4 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 41/159 = 25.8% | 41/45 = 91.1% | 14/25 | 23/25 | 2/25 | 5 |
| F038 | 25 | 3/25 = 12.0% [4.2%, 30.0%] | 45/101 = 44.6% | 45/45 = 100.0% | 20/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 31/162 = 19.1% | 31/33 = 93.9% | 18/25 | 18/25 | 1/25 | 9 |
| F046 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 47/125 = 37.6% | 47/47 = 100.0% | 17/25 | 17/25 | 0/25 | 0 |
| F047 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 41/138 = 29.7% | 41/41 = 100.0% | 20/25 | 25/25 | 0/25 | 9 |
| F058 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 42/162 = 25.9% | 42/43 = 97.7% | 24/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 45/134 = 33.6% | 45/47 = 95.7% | 21/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 49/115 = 42.6% | 49/49 = 100.0% | 25/25 | 25/25 | 0/25 | 1 |
