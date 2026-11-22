"""Grader for the Project 1 triage task (contract: TASK_SPEC.md).

grade() parses a completion and compares it to the item's truth. It decides pass/fail,
so it is frozen together with the eval harness and the held-out split (FROZEN.json):
run 1 and run 2 must be judged by the same grader, or their pass rates cannot be compared.
GRADER_VERSION changes only for a grader defect proven by a fixture, and that restarts
the run count.

Pricing a Grade into a training reward lives in reward.py, which is expected to change
between runs and is deliberately NOT part of the frozen set.

Standard library only. Grading runs offline, after the attempt has finished.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

GRADER_VERSION = "1.0.0"
GRADER_HASH = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

_ANSWER_OPEN = re.compile(r"<answer>", re.IGNORECASE)
_ANSWER_CLOSE = re.compile(r"</answer>", re.IGNORECASE)
_FENCE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.IGNORECASE)
_TRAILING_COMMA = re.compile(r",\s*([}\]])")
_REV_NUM = re.compile(r"\brev(?:ision)?\b\.?\s*(\d{1,3})\b", re.IGNORECASE)
_BARE_NUM = re.compile(r"\s*(\d{1,3})\s*")
_CLAUSE_NUM = re.compile(r"\d+(?:\.\d+)*")
_REQUIRED_KEYS = ("governing_revision", "clause", "flags")


@dataclass
class Grade:
    parse_ok: bool
    parse_error: str | None = None
    pred_revision: int | None = None
    pred_clause: str | None = None
    pred_flags: list[str] = field(default_factory=list)  # normalized, deduplicated
    revision_correct: bool = False
    clause_correct: bool = False
    tp: int = 0  # flagged and a true violation
    fp: int = 0  # flagged but not a violation (includes invented names)
    fn: int = 0  # true violation not flagged
    invented: int = 0  # flagged names that are not parameters in the record at all
    n_violations: int = 0
    passed: bool = False  # revision, clause, and flag set all exactly right


# ---------------------------------------------------------------- normalizing

def norm_name(name: str) -> str:
    """Parameter-name key: case-folded, punctuation to spaces, a trailing
    parenthetical (usually a unit) dropped, whitespace collapsed."""
    s = str(name).strip()
    s = re.sub(r"\s*\([^()]*\)\s*$", "", s)
    s = re.sub(r"[^0-9a-z+]+", " ", s.casefold())
    return " ".join(s.split())


def norm_revision(value) -> int | None:
    """'Rev 07', 'Rev. 7', 'Revision 07', 'SOP-CT-0412 Rev 07', 'Rev 07 (current)',
    '07', 7 -> 7. A bare SOP number like '0412' is not a revision -> None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    s = str(value)
    m = _REV_NUM.search(s) or _BARE_NUM.fullmatch(s)
    return int(m.group(1)) if m else None


def norm_clause(value) -> str | None:
    """'6.3', '§6.3', '§ 6.3', 'Section 6.3', 'clause 6.03.' -> '6.3'."""
    if isinstance(value, bool) or value is None:
        return None
    m = _CLAUSE_NUM.search(str(value))
    if not m:
        return None
    return ".".join(str(int(p)) for p in m.group(0).split("."))


# ---------------------------------------------------------------- parsing

def extract_answer(completion: str) -> tuple[dict | None, str | None]:
    """Return (answer_dict, error). Uses the LAST <answer> block; the closing tag
    may be missing (truncated generations). Lenient on fences and trailing commas,
    strict on the tag itself and on the three required keys."""
    opens = list(_ANSWER_OPEN.finditer(completion))
    if not opens:
        return None, "no <answer> tag"
    body = completion[opens[-1].end():]
    close = _ANSWER_CLOSE.search(body)
    if close:
        body = body[: close.start()]
    body = _FENCE.sub("", body.strip())
    start, end = body.find("{"), body.rfind("}")
    if start == -1 or end < start:
        return None, "no JSON object in answer block"
    raw = body[start : end + 1]
    for candidate in (raw, _TRAILING_COMMA.sub(r"\1", raw)):
        try:
            obj = json.loads(candidate)
            break
        except json.JSONDecodeError:
            obj = None
    if not isinstance(obj, dict):
        return None, "answer block is not valid JSON object"
    missing = [k for k in _REQUIRED_KEYS if k not in obj]
    if missing:
        return None, f"missing keys: {missing}"
    return obj, None


def _flag_names(flags) -> list[str] | None:
    if flags is None:  # "flags": null reads as "no violations"
        return []
    if isinstance(flags, str):
        flags = [f for f in re.split(r"[;,\n]", flags) if f.strip()]
    if not isinstance(flags, list):
        return None
    names = []
    for f in flags:
        if isinstance(f, dict):
            f = f.get("parameter", f.get("name"))
        if isinstance(f, str) and f.strip():
            names.append(f)
    return names


# ---------------------------------------------------------------- grading

def grade(completion: str, truth: dict) -> Grade:
    violations = {norm_name(v) for v in truth["violations"]}
    record_params = {norm_name(p) for p in truth["record_parameters"]}
    g = Grade(parse_ok=False, n_violations=len(violations), fn=len(violations))

    answer, err = extract_answer(completion)
    if answer is None:
        g.parse_error = err
        return g
    names = _flag_names(answer["flags"])
    if names is None:
        g.parse_error = "flags is not a list"
        return g

    g.parse_ok = True
    g.pred_revision = norm_revision(answer["governing_revision"])
    g.pred_clause = norm_clause(answer["clause"])
    g.revision_correct = g.pred_revision is not None and g.pred_revision == norm_revision(
        truth["governing_revision"]
    )
    g.clause_correct = g.pred_clause is not None and g.pred_clause == norm_clause(truth["clause"])

    # Dedupe: a parameter flagged twice is one flag. Without this, pricing that pays per
    # flag would pay unboundedly for repetition, which is a grader bug, not a pricing choice.
    flagged = list(dict.fromkeys(norm_name(n) for n in names))
    g.pred_flags = flagged
    g.tp = sum(1 for f in flagged if f in violations)
    g.fp = len(flagged) - g.tp
    g.fn = len(violations) - g.tp
    g.invented = sum(1 for f in flagged if f not in record_params)
    g.passed = g.revision_correct and g.clause_correct and g.fp == 0 and g.fn == 0
    return g
