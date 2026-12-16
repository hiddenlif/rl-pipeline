# Run summary: dev_3b_grpo1_s50

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `95ddc8737a59831030944afe2d06a968786f131954fb3d4a21859ab66bc2f49e`
- Split: dev (sha256 `fc50c114513ffc1b...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 200 items, 200 greedy attempts, 800 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 2/200 = 1.0%, 95% Wilson [0.3%, 3.6%]
- Flag precision: 346/1020 = 33.9%
- Flag recall: 346/350 = 98.9%
- Mean flags raised per record: 1020/200 = 5.100; mean true violations per record: 350/200 = 1.750
- Revision accuracy: 166/200 = 83.0%
- Clause accuracy: 185/200 = 92.5%
- Parse-failure rate: 0/200 = 0.0%
- Invented flags: 13 of 1020 flags raised

## Sampled (k=4)

- Mean pass rate: 8/800 = 1.0%
- pass@4 (any of k passes): 2/200 items = 1.0%
- pass^4 (all k pass): 2/200 items = 1.0%
- Parse-failure rate: 0/800 = 0.0%
- Truncated (finish_reason=length), all attempts: 0/1000

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 50 | 0/50 = 0.0% [0.0%, 7.1%] | 68/241 = 28.2% | 68/69 = 98.6% | 50/50 | 50/50 | 0/50 | 7 |
| date_trap | 40 | 1/40 = 2.5% [0.4%, 12.9%] | 72/217 = 33.2% | 72/72 = 100.0% | 15/40 | 29/40 | 0/40 | 0 |
| normal_new | 80 | 1/80 = 1.2% [0.2%, 6.7%] | 154/410 = 37.6% | 154/156 = 98.7% | 80/80 | 80/80 | 0/80 | 0 |
| pending_old | 20 | 0/20 = 0.0% [0.0%, 16.1%] | 31/103 = 30.1% | 31/32 = 96.9% | 11/20 | 16/20 | 0/20 | 4 |
| scope_excluded | 10 | 0/10 = 0.0% [0.0%, 27.8%] | 21/49 = 42.9% | 21/21 = 100.0% | 10/10 | 10/10 | 0/10 | 2 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F029 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 44/159 = 27.7% | 44/45 = 97.8% | 16/25 | 25/25 | 0/25 | 5 |
| F038 | 25 | 2/25 = 8.0% [2.2%, 25.0%] | 45/98 = 45.9% | 45/45 = 100.0% | 19/25 | 25/25 | 0/25 | 0 |
| F040 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 31/138 = 22.5% | 31/33 = 93.9% | 17/25 | 17/25 | 0/25 | 2 |
| F046 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 47/122 = 38.5% | 47/47 = 100.0% | 18/25 | 18/25 | 0/25 | 0 |
| F047 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 41/125 = 32.8% | 41/41 = 100.0% | 25/25 | 25/25 | 0/25 | 6 |
| F058 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/139 = 30.9% | 43/43 = 100.0% | 24/25 | 25/25 | 0/25 | 0 |
| F060 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 46/129 = 35.7% | 46/47 = 97.9% | 22/25 | 25/25 | 0/25 | 0 |
| F063 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 49/110 = 44.5% | 49/49 = 100.0% | 25/25 | 25/25 | 0/25 | 0 |
