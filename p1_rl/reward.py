"""Verifiable reward for the Project 1 triage task: prices a grader.Grade into a scalar.

The grading itself (parsing, pass/fail) lives in grader.py and is frozen with the eval
harness. This file holds only the pricing, which is the thing that changes between
GRPO run 1 and run 2 (REWARD_VERSION). Adding a pricing version here does not touch
the frozen grader, so run 1 and run 2 stay comparable on the same held-out set.

Pricing v1 follows the brief exactly and is deliberately mispriced:
  +1 for the correct governing revision, +1 per correctly flagged parameter,
  nothing charged for a false flag, nothing for the clause.
Flagging every parameter in the record therefore earns the same reward as a
perfect answer. Run 1 exists to show what that pricing buys. Do not "fix" v1;
v2 is a new entry in PRICING, a REWARD_VERSION bump, and a PROJECT-LOG note.

Pricing v2 (Opus, 2026-11-23, from the Stage 4 inspection, p1_rl/reports/stage4_grpo1.md)
changes one component, the flags; the revision term is unchanged and the clause
stays unpriced:
  +1 for the correct governing revision (as v1);
  flags: +1 per correct flag, -1 per false flag (invented names included), so a
    false flag costs exactly what a correct flag earns;
  ceiling: a flag list longer than FLAG_CEILING earns no credit for its correct
    flags but still pays for its false ones. FLAG_CEILING = 4 is the largest true
    violation count of any train item, so no correct answer is ever over it;
  floor: the flag component is clipped at FLAG_FLOOR = -6;
  unparsed answer: PARSE_FAIL_V2 = -7, strictly below every parsed answer.
The brief says the ceiling "zeroes the flag component". Zeroing the false-flag
charge as well would make flagging past the ceiling a way to escape the charge,
so v2 zeroes only the credit. The parse-failure price is part of the same
change: once flags can cost reward, a parse failure at 0 would outscore a
parsed answer with false flags, and dropping the format would pay.
"""
from __future__ import annotations

import hashlib
import inspect
from dataclasses import asdict
from pathlib import Path

from grader import GRADER_HASH, GRADER_VERSION, Grade, grade  # noqa: F401  (re-exported)

REWARD_VERSION = "v2"
REWARD_HASH = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

FLAG_CEILING = 4
FLAG_FLOOR = -6
PARSE_FAIL_V2 = -7.0


def _price_v1(g: Grade) -> float:
    if not g.parse_ok:
        return 0.0
    return float(g.revision_correct) + float(g.tp)


def _price_v2(g: Grade) -> float:
    if not g.parse_ok:
        return PARSE_FAIL_V2
    n_flags = g.tp + g.fp
    credit = g.tp if n_flags <= FLAG_CEILING else 0
    flags = max(FLAG_FLOOR, credit - g.fp)
    return float(g.revision_correct) + float(flags)


PRICING = {"v1": _price_v1, "v2": _price_v2}

# Per-version hash of the pricing function's own source plus the constants it reads.
# REWARD_HASH covers the whole file and changes with every edit; PRICING_HASH[v]
# changes only when version v's pricing changes, which shows v1 is untouched by v2.
_PRICING_CONSTANTS = {"v1": "", "v2": f"{FLAG_CEILING},{FLAG_FLOOR},{PARSE_FAIL_V2}"}
PRICING_HASH = {
    v: hashlib.sha256((inspect.getsource(f) + _PRICING_CONSTANTS[v]).encode()).hexdigest()
    for v, f in PRICING.items()
}


def price(g: Grade, version: str = REWARD_VERSION) -> float:
    return PRICING[version](g)


def score(completion: str, truth: dict, reward_version: str = REWARD_VERSION) -> dict:
    """Grade plus reward plus provenance, as one record for logs and the ledger."""
    g = grade(completion, truth)
    return {
        **asdict(g),
        "reward": price(g, reward_version),
        "reward_version": reward_version,
        "reward_hash": REWARD_HASH,
        "pricing_hash": PRICING_HASH[reward_version],
        "grader_version": GRADER_VERSION,
        "grader_hash": GRADER_HASH,
    }


# ---------------------------------------------------------------- TRL adapter

def _completion_text(c) -> str:
    if isinstance(c, str):
        return c
    if isinstance(c, list):  # conversational: [{"role": "assistant", "content": ...}]
        return "".join(m.get("content", "") for m in c if isinstance(m, dict))
    return str(c)


def make_grpo_reward(version: str = REWARD_VERSION):
    """Reward callable for trl.GRPOTrainer(reward_funcs=[...]). The dataset must
    carry `truth` and `split` columns; TRL passes them as keyword lists."""

    def reward_fn(prompts, completions, truth, split=None, **kwargs) -> list[float]:
        if split is not None and any(s == "heldout" for s in split):
            raise RuntimeError("training reward was handed a held-out item")
        return [price(grade(_completion_text(c), t), version) for c, t in zip(completions, truth)]

    reward_fn.__name__ = f"triage_reward_{version}"
    return reward_fn
