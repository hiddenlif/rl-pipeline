# Run summary: heldout_3b_grpo1

- Model: `Qwen/Qwen2.5-3B-Instruct` revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; adapter sha256 `9876cf0b19aacca11769506ed66486b2280c0e88a0e48eb717108abc04aba4fe`
- Split: heldout (sha256 `4b02c02614ec9375...`); seed 1234; k=4; temperature 0.2
- Harness 1.1.0; grader 1.0.0 (`0c618dce2b27d09a...`); reward v1
- Denominators: 300 items, 300 greedy attempts, 1200 sampled attempts. Excluded: nothing: parse failures count as failures; no attempt is dropped.

## Greedy

- Pass rate: 1/300 = 0.3%, 95% Wilson [0.1%, 1.9%]
- Flag precision: 523/1834 = 28.5%
- Flag recall: 523/525 = 99.6%
- Mean flags raised per record: 1834/300 = 6.113; mean true violations per record: 525/300 = 1.750
- Revision accuracy: 234/300 = 78.0%
- Clause accuracy: 275/300 = 91.7%
- Parse-failure rate: 2/300 = 0.7%
- Invented flags: 43 of 1834 flags raised

## Sampled (k=4)

- Mean pass rate: 3/1200 = 0.2%
- pass@4 (any of k passes): 1/300 items = 0.3%
- pass^4 (all k pass): 0/300 items = 0.0%
- Parse-failure rate: 10/1200 = 0.8%
- Truncated (finish_reason=length), all attempts: 12/1500

## By case_type (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| by_date_old | 75 | 0/75 = 0.0% [0.0%, 4.9%] | 126/462 = 27.3% | 126/126 = 100.0% | 74/75 | 75/75 | 0/75 | 24 |
| date_trap | 60 | 0/60 = 0.0% [0.0%, 6.0%] | 112/358 = 31.3% | 112/112 = 100.0% | 11/60 | 40/60 | 0/60 | 0 |
| normal_new | 120 | 0/120 = 0.0% [0.0%, 3.1%] | 206/749 = 27.5% | 206/207 = 99.5% | 113/120 | 118/120 | 1/120 | 0 |
| pending_old | 30 | 0/30 = 0.0% [0.0%, 11.4%] | 49/178 = 27.5% | 49/50 = 98.0% | 21/30 | 27/30 | 1/30 | 11 |
| scope_excluded | 15 | 1/15 = 6.7% [1.2%, 29.8%] | 30/87 = 34.5% | 30/30 = 100.0% | 15/15 | 15/15 | 0/15 | 8 |

## By family_id (greedy)

| group | items | greedy pass (95% Wilson) | precision | recall | revision ok | clause ok | parse fail | invented |
|---|---|---|---|---|---|---|---|---|
| F005 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 49/140 = 35.0% | 49/50 = 98.0% | 16/25 | 16/25 | 1/25 | 7 |
| F006 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 44/151 = 29.1% | 44/44 = 100.0% | 25/25 | 25/25 | 0/25 | 12 |
| F014 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 48/122 = 39.3% | 48/48 = 100.0% | 16/25 | 25/25 | 0/25 | 3 |
| F015 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 36/175 = 20.6% | 36/36 = 100.0% | 18/25 | 25/25 | 0/25 | 0 |
| F021 | 25 | 1/25 = 4.0% [0.7%, 19.5%] | 50/127 = 39.4% | 50/50 = 100.0% | 17/25 | 25/25 | 0/25 | 12 |
| F023 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 39/176 = 22.2% | 39/39 = 100.0% | 24/25 | 24/25 | 0/25 | 0 |
| F026 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 44/144 = 30.6% | 44/44 = 100.0% | 19/25 | 25/25 | 0/25 | 6 |
| F027 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 44/176 = 25.0% | 44/44 = 100.0% | 21/25 | 25/25 | 0/25 | 0 |
| F031 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 34/176 = 19.3% | 34/34 = 100.0% | 24/25 | 25/25 | 0/25 | 0 |
| F033 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 43/125 = 34.4% | 43/43 = 100.0% | 20/25 | 20/25 | 0/25 | 0 |
| F036 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 42/167 = 25.1% | 42/43 = 97.7% | 18/25 | 24/25 | 1/25 | 0 |
| F052 | 25 | 0/25 = 0.0% [0.0%, 13.3%] | 50/155 = 32.3% | 50/50 = 100.0% | 16/25 | 16/25 | 0/25 | 3 |
