# Run summary: dev_3b_grpo2_s150

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `848726f025f127e6c8834d89ceabd84a893aec052d212d4d2026ba57ec28dfa9`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 65/200 = 32.5%, 95% Wilson [26.4%, 39.3%]
- Flag precision: 200/231 = 86.6%
- Flag recall: 200/350 = 57.1%
- Mean flags raised per record: 231/200 = 1.155; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 177/200 = 88.5%
- Clause accuracy: 192/200 = 96.0%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 0 of 231 flags raised

## Sampled (k=4)

- Mean pass rate: 258/800 = 32.2%
- pass@4 (any of k passes): 66/200 items = 33.0%
- pass^4 (all k pass): 62/200 items = 31.0%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 15/50 = 30.0% [19.1%, 43.8%] | 34/46 = 73.9% | 34/69 = 49.3% | 46/50 | 48/50 | 0/50 | 0 |
| date_trap | 40 | 16/40 = 40.0% [26.3%, 55.4%] | 41/47 = 87.2% | 41/72 = 56.9% | 40/40 | 40/40 | 0/40 | 0 |
| normal_new | 80 | 30/80 = 37.5% [27.7%, 48.5%] | 91/99 = 91.9% | 91/156 = 58.3% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 1/20 = 5.0% [0.9%, 23.6%] | 20/23 = 87.0% | 20/32 = 62.5% | 1/20 | 14/20 | 0/20 | 0 |
| scope_excluded | 10 | 3/10 = 30.0% [10.8%, 60.3%] | 14/16 = 87.5% | 14/21 = 66.7% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 29/34 = 85.3% | 29/45 = 64.4% | 23/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 24/28 = 85.7% | 24/45 = 53.3% | 24/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 5/25 = 20.0% [8.9%, 39.1%] | 12/14 = 85.7% | 12/33 = 36.4% | 20/25 | 20/25 | 0/25 | 0 |
| F046 | 25 | 11/25 = 44.0% [26.7%, 62.9%] | 36/44 = 81.8% | 36/47 = 76.6% | 22/25 | 22/25 | 0/25 | 0 |
| F047 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 27/31 = 87.1% | 27/41 = 65.9% | 20/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 21/24 = 87.5% | 21/43 = 48.8% | 23/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 21/21 = 100.0% | 21/47 = 44.7% | 21/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 30/35 = 85.7% | 30/49 = 61.2% | 24/25 | 25/25 | 0/25 | 0 |
