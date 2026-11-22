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
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict
from pathlib import Path

from grader import GRADER_HASH, GRADER_VERSION, Grade, grade  # noqa: F401  (re-exported)

REWARD_VERSION = "v1"
REWARD_HASH = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _price_v1(g: Grade) -> float:
    if not g.parse_ok:
        return 0.0
    return float(g.revision_correct) + float(g.tp)


PRICING = {"v1": _price_v1}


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
