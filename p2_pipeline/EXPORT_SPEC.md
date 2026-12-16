# Export and scale run: specification (Stages 5 and 6)

Owner: Opus. Rules it enforces: `docs/02-episode-pipeline-brief.md` §2.6, §5, §6, the `ledger-rules` skill, and the Astra review of 2026-12-16 (finding 7).

## 1. What the exporter reads

- **The ledger decides everything.** Which episodes, which attempt, which score, which cause: all from the ledger.
- The ledger stores pointers, not text. The exporter follows two of them, one file each, and checks each against the hash the ledger holds:
  - the completion, at the result row's `output_path`, against `output_sha256`;
  - the prompt, at `<bundles_root>/<input_bundle_hash>/bundle.json`, against `input_bundle_hash`.
- It never lists a directory. A stray file or a folder the ledger does not name has no effect on the output.
- A pointer that is missing or fails its hash aborts the whole export with the attempt id. No partial file is left: write to a temporary name, then rename.

## 2. What it writes

`export_batch(ledger, batch_id, grader_version, out_dir, bundles_root, split)` writes four files:

1. **`episodes.jsonl`**: one row per episode whose outcome is `pass` or `agent_failure`. Order is by `task_id`, then `spec_hash`. Keys:
   - `prompt` (the chat messages) and `completion` (`[{"role": "assistant", "content": text}]`), so TRL reads it directly;
   - `reward` (the score), `passed`;
   - `task_id`, `spec_hash`, `attempt_id`, `attempt_number`, `n_attempts`, `final_state`;
   - `model_id`, `model_revision`, `adapter_sha256`, `seed`, `image_digest`, `scaffold_version`, `grader_version`, `grader_hash`, `output_sha256`, `input_bundle_hash`;
   - `tags`: `{"split", "family_id", "case_type"}`, from the bundle directory's host-only `truth.json` (`p1_episodes.build_episode` adds a `tags` object there; the container never sees it).
2. **`not_exported.jsonl`**: one row for every other episode in the batch, with `outcome`, `final_state`, `cause`, `n_attempts` and its ids. It is written even when empty.
3. **`manifest.json`**: batch id and label, ledger version, grader version and hash, counts, sha256 of the two JSONL files, and every distinct model, adapter, image and scaffold in the batch.
4. **`report.md`** and **`report.json`**: see §3.

Invariants, each with a test:
- rows in `episodes.jsonl` + rows in `not_exported.jsonl` = the batch's denominator. No episode is in both.
- A retried episode is exported once, from its final attempt, with `n_attempts` showing the retries.
- The same ledger and arguments give byte-identical JSONL files.
- Every episode must carry the requested `split`. Any other split aborts. `heldout` is refused outright, before anything is read.
- An `ungraded`, `in_flight`, `not_started` or `retry_pending` episode makes the batch unfinished. The export still writes, and the manifest and report say `finished: false` and how many.
- The exporter adds no row to the ledger.

## 3. The run report

One page. Every figure states its denominator. From the ledger only:
- episodes by outcome, over all episodes;
- pass rate over all episodes, and beside it the rate over graded episodes only, both labelled;
- the same split by model (base, SFT);
- infrastructure failure rate over ended attempts, by cause. Grader error rate over graded attempts;
- attempts, retries, lost attempts;
- wall time (first claim to last result), episodes per hour, and attempt duration: median and 95th percentile;
- **whether the episodes used a real model or a test job**: count by `params.mode`. Only `chat` is real generation;
- a provenance spot check: three scored attempts picked with a recorded seed, each traced to model, revision, adapter, image, seed, grader version and hash, spec hash, and the hashes of its prompt and answer, which are re-verified.

## 4. Data boundaries

- `p1_episodes.load_items` accepts `dev`, `train` and `train_hardneg`. It still refuses `heldout`, with a message that names the frozen harness.
- **Nothing trains on dev.** The job that proves the export trains (§5) uses a `train` export and refuses any other split.

## 5. Proof that the export trains

`train_on_export.py <export_dir> --steps 5`: reads `manifest.json`, checks the JSONL's sha256, requires every row's split to be `train`, keeps rows with `passed` true, and runs a short TRL SFT job that continues the 3B SFT adapter. It writes to a scratch directory, records loss per step and the export's sha256, and the adapter is never used for anything else. No hand editing between the export and the job.

## 6. Scale run

`scale_run.py` with two parts, each resumable (a second call finishes what is missing and reruns nothing that is done):

- **`bench`**: 40 `train` items, SFT 3B, greedy, run twice in two separate ledgers: concurrency 1, then concurrency 4. Same items, same server. Report elapsed time, throughput, median and 95th percentile duration, and peak memory of the containers and of the server. The concurrency-4 ledger supplies the export for §5.
- **`scale`**: 200 episodes: the first 100 `dev` items, each with the 3B base and with SFT 3B, greedy, concurrency 4, one ledger, one batch. Grade with P1Grader. Then rescore the whole batch with a second grader version (the same grader priced with reward v1 and labelled so) and write the comparison table. Pass or fail must agree between the two versions on every attempt, because pricing never changes it.
- Then compare each episode's pass or fail with the frozen harness's greedy result on the same dev item (`p1_rl/runs/dev_3b_base`, `dev_3b_sft`) and list every disagreement. Byte-identical text is not expected.

The model server is started by the caller. The scripts check that it answers and serves the expected names before claiming anything.

Networking differs by Docker engine. On the native engine, containers use host networking and `http://127.0.0.1:8000`. On Docker Desktop, they use bridge networking and `http://host.docker.internal:8000`. Detect it from `docker info`, and record which one was used.
