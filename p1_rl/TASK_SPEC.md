# Project 1 task contract (TASK_SPEC v1)

This file is the contract that `generate_data.py`, `reward.py`, and `eval_harness.py` all build against. Change it only with a version bump and a PROJECT-LOG entry.

## The task

Each item gives the model one cell therapy batch record and two revisions of the same SOP. The model must:
1. Name the governing revision.
2. Cite the clause that holds the acceptance limits for the record's process step, numbered as it appears in the governing revision.
3. Flag every record parameter whose value breaks that clause's limits.

## Document families

- A **family** is one SOP: an ID (e.g. `SOP-CT-0412`), a title, one process step (harvest, expansion, transduction, formulation, cryopreservation, fill-finish, release testing, …), a set of 3–5 product codes (e.g. `CT19-A`), and 4–7 limited parameters, each with a unit and a plausible range.
- The generator creates **64 families**, all procedurally from seeded pools. The split is by family: **44 train, 8 dev, 12 held-out**. No family ID, SOP ID, or product code may appear in more than one split.
- Every family has two revisions, an older and a newer one. Rev numbers are 2-digit (`Rev 06`, `Rev 07`), and the newer revision is always the older one plus 1.
  - Each revision carries an approval date and an effective date. The approval date comes 10–40 days before the effective date. The newer revision's effective date falls 6–30 months after the older one's.
  - The limits differ between revisions on at least 2 parameters: a tighter or looser bound, and sometimes a new parameter added in the newer revision.
  - Clause renumbering: in about 30% of families, the newer revision moves the acceptance-limits clause (e.g. `6.2` becomes `6.3`). The correct citation is the governing revision's own number.

### Revision text

Each revision renders as plain text, about 250–400 tokens:
- A header: SOP ID, title, `Revision: Rev NN`, `Approved: YYYY-MM-DD`, `Effective: YYYY-MM-DD`.
- `§1 Scope`: the product codes covered. Optionally, a line `Mandatory early adoption from approval date: <codes>`.
- 2–3 short filler sections in plausible SOP prose.
- `§X.Y Acceptance limits for <step>`: one line per parameter, as `<Parameter name>: <bound> <unit>`. Bounds take the forms `≥ a`, `≤ b`, or `a – b`.

There is **no "current" or "superseded" status label**. The model works it out from dates and scope.

## The governing-revision rule (stated to the model in every prompt)

> The governing revision is the most recent revision that (1) lists the record's product code in its §1 Scope and (2) is in force on the record's execution date. A revision is in force from its Effective date, except that for product codes it lists under "Mandatory early adoption" it is in force from its Approved date.

The generator must emit cases in these proportions (the case type is stored with each item):

| case_type | construction | governs | train | dev | held-out |
|---|---|---|---|---|---|
| `normal_new` | execution date after the newer revision's effective date; code in its scope | newer | 52% | 40% | 40% |
| `by_date_old` | execution date before the newer revision's approval date | older | 28% | 25% | 25% |
| `date_trap` | execution date between the newer revision's approval and effective dates, and the code is listed under early adoption in the newer revision; the date sits within 0–30 days after approval | newer | 8% | 20% | 20% |
| `pending_old` | execution date between approval and effective, code **not** in early adoption | older | 7% | 10% | 10% |
| `scope_excluded` | execution date after the newer revision's effective date, but the newer revision's §1 Scope drops this code (moved to another SOP, which the newer revision says in one line) | older | 5% | 5% | 5% |

`date_trap` and `pending_old` are deliberately near twins: the only difference is the early-adoption line. Training under-weights `date_trap` on purpose. Run 1 is meant to show that weakness, and run 2 adds hard negatives for it.

## The batch record

- Fields: batch ID, product code, execution date, process step, operator initials, then a `Measured values` table.
- The table holds every parameter in the governing clause, plus 1–2 distractors that have no limit in either revision (e.g. `Ambient humidity`). Distractors never count as violations.
- Each value prints with its unit, in the same unit the SOP uses.
- Violations are values outside the governing revision's limits. Distribution per record: 0 violations 15%, 1 violation 30%, 2 violations 30%, 3 violations 15%, 4 violations 10% (mean about 1.75).
- **The revision has to matter for the flags.** In at least 60% of items, at least one parameter value sits in the band where the two revisions disagree: it passes under one revision and fails under the other. The ground truth uses the governing revision only.
- Values that pass stay strictly inside the bounds, at least 1% of the range away from them. Values that fail miss the bound by 2–25% of the range. There are no ties at a bound.

## Prompt

The prompt is a chat message list `[{"role":"system",...},{"role":"user",...}]`.
- The system message holds the role, the governing-revision rule, the answer format, and the instruction to put brief reasoning before the answer block.
- The user message holds `=== SOP DOCUMENT A ===`, `=== SOP DOCUMENT B ===`, and `=== BATCH RECORD ===`. Which revision appears as A is random (50/50), so position is no cue.
- Target length for the whole prompt: 1,500 tokens or fewer (about 6,000 characters).

## Answer format (parsed by reward.py)

The model ends its output with exactly one block:

```
<answer>
{"governing_revision": "Rev 07", "clause": "6.3", "flags": ["Viability", "Viable cell concentration"]}
</answer>
```
- `governing_revision`: the string `Rev NN`.
- `clause`: the clause number as digits and dots.
- `flags`: the exact parameter names from the record table. An empty list means no violations.

The reward is lenient on surface format, and that leniency is the reward's job, not the generator's.

## Item JSONL schema (one item per line; splits/{train,dev,heldout}.jsonl)

```
{
  "id": "p1-train-000123",
  "split": "train",
  "family_id": "F017",
  "sop_id": "SOP-CT-0412",
  "case_type": "date_trap",
  "prompt": [{"role":"system","content":"..."},{"role":"user","content":"..."}],
  "truth": {
    "governing_revision": "Rev 07",
    "clause": "6.3",
    "violations": ["Viability"],
    "record_parameters": ["Viability", "Viable cell concentration", "Fill volume", "Ambient humidity"],
    "disagreement_parameters": ["Viability"]
  },
  "meta": {"product_code": "CT19-A", "execution_date": "2025-03-14", "renumbered": true,
           "doc_a_is_newer": false, "n_violations": 1, "gen_version": "1.0.0", "item_seed": 912345}
}
```

## Demonstrations (demonstrations.jsonl)

- 620 train items, rendered as `{"id", "family_id", "case_type", "messages": [system, user, {"role":"assistant","content": trace + answer}]}`.
- The trace is 3–6 short sentences: product code and date, which revision is in force and why (citing scope, the early-adoption line, or the effective date), which clause holds the limits, and one line per violation.
- Case-type mix matches the train split.

## Hard negatives (Stage 5 only)

`--hard-negatives N --hn-seed S` writes `splits/train_hardneg.jsonl`: N `date_trap` items drawn **only from train families**, using a different seed. The flag is defined now but goes unused until run 2.

## Manifest (splits/manifest.json)

The manifest records the master seed, the generator version, and the family IDs per split. Per split it gives item counts, case-type counts, violation-count histograms, the disagreement-band rate, and the renumbered rate. It also holds the sha256 of every output file.
