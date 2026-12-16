# Run summary: dev_3b_grpo2_s200

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `cca9c2faf1870fad635b2019f6133ad9afa6358778e7ac91b436364ac8944bf2`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 67/200 = 33.5%, 95% Wilson [27.3%, 40.3%]
- Flag precision: 220/253 = 87.0%
- Flag recall: 220/350 = 62.9%
- Mean flags raised per record: 253/200 = 1.265; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 178/200 = 89.0%
- Clause accuracy: 192/200 = 96.0%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 1 of 253 flags raised

## Sampled (k=4)

- Mean pass rate: 269/800 = 33.6%
- pass@4 (any of k passes): 69/200 items = 34.5%
- pass^4 (all k pass): 66/200 items = 33.0%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 19/50 = 38.0% [25.9%, 51.8%] | 41/53 = 77.4% | 41/69 = 59.4% | 49/50 | 50/50 | 0/50 | 1 |
| date_trap | 40 | 17/40 = 42.5% [28.5%, 57.8%] | 47/53 = 88.7% | 47/72 = 65.3% | 38/40 | 38/40 | 0/40 | 0 |
| normal_new | 80 | 29/80 = 36.2% [26.6%, 47.2%] | 96/103 = 93.2% | 96/156 = 61.5% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 23/27 = 85.2% | 23/32 = 71.9% | 1/20 | 14/20 | 0/20 | 0 |
| scope_excluded | 10 | 2/10 = 20.0% [5.7%, 51.0%] | 13/17 = 76.5% | 13/21 = 61.9% | 10/10 | 10/10 | 0/10 | 0 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 12/25 = 48.0% [30.0%, 66.5%] | 32/34 = 94.1% | 32/45 = 71.1% | 23/25 | 25/25 | 0/25 | 0 |
| F038 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 29/32 = 90.6% | 29/45 = 64.4% | 24/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 4/25 = 16.0% [6.4%, 34.7%] | 14/16 = 87.5% | 14/33 = 42.4% | 19/25 | 19/25 | 0/25 | 1 |
| F046 | 25 | 10/25 = 40.0% [23.4%, 59.3%] | 36/45 = 80.0% | 36/47 = 76.6% | 23/25 | 23/25 | 0/25 | 0 |
| F047 | 25 | 9/25 = 36.0% [20.2%, 55.5%] | 30/36 = 83.3% | 30/41 = 73.2% | 20/25 | 25/25 | 0/25 | 0 |
| F058 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 22/24 = 91.7% | 22/43 = 51.2% | 24/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 6/25 = 24.0% [11.5%, 43.4%] | 22/22 = 100.0% | 22/47 = 46.8% | 21/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 8/25 = 32.0% [17.2%, 51.6%] | 35/44 = 79.5% | 35/49 = 71.4% | 24/25 | 25/25 | 0/25 | 0 |
