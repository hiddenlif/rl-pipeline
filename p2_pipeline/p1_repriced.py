"""A second P1 grader version for the ledger: the same frozen grader priced with another reward version.

grader_service.P1Grader prices with the current reward.REWARD_VERSION and is versioned
"<grader>+reward-<current>". This class prices the SAME attempts with an older pricing (reward v1) and is a
separate grader object with its own version string ("<grader>+reward-v1+repriced") and its own hash, so the
ledger records it beside the first one (a new score row per attempt, nothing overwritten). Pass or fail comes
from the frozen grader and cannot differ between the two; only the reward does.

The hash covers the frozen grader's hash and the pricing function's own hash (reward.PRICING_HASH), so it
moves if either changes, and it does not move when an unrelated part of reward.py is edited.
P1Grader itself is untouched.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from grader_service import P1Grader, _load_p1


class P1PricedGrader(P1Grader):
    def __init__(self, bundles_root: str | Path, reward_version: str = "v1"):
        super().__init__(bundles_root)
        g, r = _load_p1()
        if reward_version == r.REWARD_VERSION:
            raise ValueError(f"reward version {reward_version!r} is already P1Grader's own pricing; "
                             "use P1Grader for it")
        if reward_version not in r.PRICING:
            raise ValueError(f"unknown reward version {reward_version!r}; known: {sorted(r.PRICING)}")
        self.reward_version = reward_version
        self.version = f"{g.GRADER_VERSION}+reward-{reward_version}+repriced"
        self.hash = hashlib.sha256(
            "|".join([g.GRADER_HASH, reward_version, r.PRICING_HASH[reward_version], "repriced"]).encode()
        ).hexdigest()

    def grade(self, output_path: str, spec: dict) -> tuple[float, bool, dict]:
        out = json.loads(Path(output_path).read_text())
        rec = self._reward.score(out["completion"], self.truth_for(spec), self.reward_version)
        details = dict(rec)
        if "worker_note" in out:
            details["worker_note"] = out["worker_note"]
        return float(rec["reward"]), bool(rec["passed"]), details
