"""Stage 5 exporter. Contract: EXPORT_SPEC.md.

export_batch(ledger, batch_id, grader_version, out_dir, bundles_root, split) turns one finished (or
unfinished) batch of the ledger into training and report files:

  episodes.jsonl      one row per episode whose outcome is pass or agent_failure (prompt/completion for TRL)
  not_exported.jsonl  one row for every other episode of the batch
  manifest.json       hashes, counts, provenance, finished flag
  report.json/.md     the run report (every figure with its denominator)

The ledger decides everything: which episodes, which attempt, which score, which cause. The only files
read are the two the ledger points at for each exported episode (the completion at the result row's
output_path, the prompt at <bundles_root>/<input_bundle_hash>/bundle.json), each checked against the hash
the ledger holds, plus the host-only truth.json beside the bundle for the split tags. No directory is ever
listed. A missing or mismatching pointer aborts the whole export with the attempt id. All checks run
before any file is written; files are written under temporary names and renamed.

The exporter only reads the ledger (episode_outcomes, report, get_result, episode_spec, plain SELECTs).
It adds no row.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import ledger as L  # noqa: E402
from worker import bundle_dir  # noqa: E402

EXPORTER_VERSION = "1.0.0"
EXPORT_SPLITS = ("dev", "train", "train_hardneg")
EXPORTED_OUTCOMES = ("pass", "agent_failure")
UNFINISHED_OUTCOMES = ("ungraded", "in_flight", "not_started", "retry_pending")
REAL_MODE = "chat"
OUTPUT_FILES = ("episodes.jsonl", "not_exported.jsonl", "report.json", "report.md", "manifest.json")  # write order


class ExportError(RuntimeError):
    def __init__(self, message: str, attempt_id: str | None = None, spec_hash: str | None = None):
        super().__init__(message)
        self.attempt_id = attempt_id
        self.spec_hash = spec_hash


class SplitMismatch(ExportError):
    pass


# ------------------------------------------------------------------ small helpers

def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _jsonl_line(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def _json_pretty(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def frac(n: int, of: int) -> dict:
    return {"n": n, "of": of, "rate": (n / of) if of else None}


def percentile(values, q: float):
    """Nearest-rank percentile: the smallest value with at least q of the sample at or below it."""
    xs = sorted(values)
    if not xs:
        return None
    return xs[max(0, min(len(xs) - 1, math.ceil(round(q * len(xs), 9)) - 1))]


def model_label(adapter_sha256: str | None) -> str:
    return "base" if adapter_sha256 is None else f"adapter:{adapter_sha256[:12]}"


def _read_file(path: str, what: str, attempt_id: str | None, spec_hash: str) -> bytes:
    try:
        return Path(path).read_bytes()
    except OSError as e:
        raise ExportError(f"attempt {attempt_id}: {what} unreadable at {path}: {e!r}",
                          attempt_id=attempt_id, spec_hash=spec_hash) from e


# ------------------------------------------------------------------ pointers

def _load_tags(o: dict, spec: dict, split: str, bundles_root) -> dict:
    p = bundle_dir(bundles_root, spec["input_bundle_hash"]) / "truth.json"
    aid = o["final_attempt_id"]
    try:
        t = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ExportError(f"episode {o['task_id']!r} ({o['spec_hash'][:16]}), attempt {aid}: truth.json "
                          f"unreadable at {p}: {e!r}", attempt_id=aid, spec_hash=o["spec_hash"]) from e
    tags = t.get("tags") if isinstance(t, dict) else None
    if not isinstance(tags, dict) or set(tags) != {"split", "family_id", "case_type"}:
        raise ExportError(f"episode {o['task_id']!r} ({o['spec_hash'][:16]}): truth.json has no valid `tags` "
                          "(split, family_id, case_type); rebuild the bundle with the current p1_episodes",
                          attempt_id=aid, spec_hash=o["spec_hash"])
    if t.get("item_id") != o["task_id"]:
        raise ExportError(f"episode {o['task_id']!r}: truth.json is for item {t.get('item_id')!r}",
                          attempt_id=aid, spec_hash=o["spec_hash"])
    if tags["split"] != split:
        raise SplitMismatch(f"episode {o['task_id']!r} ({o['spec_hash'][:16]}) carries split {tags['split']!r}, "
                            f"but this export is for split {split!r}", attempt_id=aid, spec_hash=o["spec_hash"])
    return tags


def _load_prompt_and_completion(o: dict, spec: dict, result: dict, bundles_root) -> tuple[list, str]:
    aid, h = o["final_attempt_id"], o["spec_hash"]
    out_bytes = _read_file(result["output_path"], "completion", aid, h)
    if _sha256(out_bytes) != result["output_sha256"]:
        raise ExportError(f"attempt {aid}: completion at {result['output_path']} does not match the ledger's "
                          f"output_sha256 {result['output_sha256']}", attempt_id=aid, spec_hash=h)
    bpath = bundle_dir(bundles_root, spec["input_bundle_hash"]) / "bundle.json"
    b_bytes = _read_file(str(bpath), "prompt bundle", aid, h)
    if "sha256:" + _sha256(b_bytes) != spec["input_bundle_hash"]:
        raise ExportError(f"attempt {aid}: bundle.json at {bpath} does not match input_bundle_hash "
                          f"{spec['input_bundle_hash']}", attempt_id=aid, spec_hash=h)
    try:
        completion = json.loads(out_bytes)["completion"]
        messages = json.loads(b_bytes)["messages"]
    except (ValueError, KeyError, TypeError) as e:
        raise ExportError(f"attempt {aid}: output or bundle is not the expected JSON: {e!r}",
                          attempt_id=aid, spec_hash=h) from e
    if not isinstance(completion, str) or not isinstance(messages, list):
        raise ExportError(f"attempt {aid}: completion must be a string and messages a list",
                          attempt_id=aid, spec_hash=h)
    return messages, completion


def trace_attempt(ledger, outcome: dict, bundles_root) -> dict:
    """Provenance of one scored attempt from the ledger, with its two files re-hashed. Never raises for a bad
    file: problems are listed and `verified` is False."""
    h, aid = outcome["spec_hash"], outcome["final_attempt_id"]
    spec = ledger.episode_spec(h)
    result = ledger.get_result(aid)
    problems = []
    if L.spec_hash(spec) != h:
        problems.append("spec does not hash to its spec_hash")
    answer = prompt = None
    try:
        answer = _sha256(Path(result["output_path"]).read_bytes())
        if answer != result["output_sha256"]:
            problems.append(f"answer sha256 mismatch: recorded {result['output_sha256']}, found {answer}")
    except OSError as e:
        problems.append(f"answer unreadable: {e!r}")
    try:
        prompt = _sha256((bundle_dir(bundles_root, spec["input_bundle_hash"]) / "bundle.json").read_bytes())
        if "sha256:" + prompt != spec["input_bundle_hash"]:
            problems.append(f"prompt sha256 mismatch: spec {spec['input_bundle_hash']}, found sha256:{prompt}")
    except OSError as e:
        problems.append(f"prompt unreadable: {e!r}")
    s = ledger.conn.execute("SELECT * FROM scores WHERE attempt_id=? AND grader_version=?",
                            (aid, outcome["grader_version"])).fetchone()
    if s is None:
        problems.append("no score row for this grader version")
    else:
        for k in ("model_id", "model_revision", "adapter_sha256", "image_digest", "seed", "scaffold_version"):
            if s[k] != spec[k]:
                problems.append(f"score row {k} {s[k]!r} differs from the episode spec {spec[k]!r}")
        if s["grader_hash"] != outcome["grader_hash"]:
            problems.append("score row grader_hash differs from the outcome's")
    return {"attempt_id": aid, "task_id": outcome["task_id"], "spec_hash": h, "model_id": spec["model_id"],
            "model_revision": spec["model_revision"], "adapter_sha256": spec["adapter_sha256"],
            "image_digest": spec["image_digest"], "seed": spec["seed"], "grader_version": outcome["grader_version"],
            "grader_hash": outcome["grader_hash"], "prompt_sha256": prompt, "answer_sha256": answer,
            "verified": not problems, "problems": problems}


# ------------------------------------------------------------------ report

def _batch_attempts(ledger, batch_id: str) -> list:
    return ledger.conn.execute(
        "SELECT a.attempt_id, a.started_at, r.state, r.cause, r.ended_at FROM attempts a "
        "LEFT JOIN results r USING (attempt_id) "
        "WHERE a.spec_hash IN (SELECT spec_hash FROM batch_members WHERE batch_id=?)", (batch_id,)).fetchall()


def batch_timing(ledger, batch_id: str) -> dict:
    """Wall time (first claim to last result) and attempt durations, from the ledger's timestamps."""
    rows = _batch_attempts(ledger, batch_id)
    ended = [r for r in rows if r["ended_at"] is not None]
    first = min((r["started_at"] for r in rows), default=None)
    last = max((r["ended_at"] for r in ended), default=None)
    durs = [r["ended_at"] - r["started_at"] for r in ended]
    return {"first_claim_at": first, "last_result_at": last,
            "wall_s": (last - first) if first is not None and last is not None else None,
            "attempt_duration_s": {"n": len(durs), "median": statistics.median(durs) if durs else None,
                                   "p95": percentile(durs, 0.95), "p95_method": "nearest rank"}}


def _outcome_counts(outs: list[dict]) -> dict:
    c = {k: 0 for k in L.OUTCOMES}
    for o in outs:
        c[o["outcome"]] += 1
    return c


def _pass_rates(outs: list[dict]) -> tuple[dict, dict]:
    c = _outcome_counts(outs)
    graded = c["pass"] + c["agent_failure"]
    return frac(c["pass"], len(outs)), frac(c["pass"], graded)


def build_report(ledger, batch_id, grader_version, outs, specs, grader_hash, *, split, label, finished, unfinished,
                 bundles_root, spot_check_seed, spot_check_n, grace_s) -> dict:
    led_rep = ledger.report(grader_version, batch_id, grace_s)
    by_state, ended = led_rep["attempts"]["by_state"], led_rep["attempts"]["terminal"]
    claimed = led_rep["attempts"]["claimed"]
    pass_all, pass_graded = _pass_rates(outs)

    groups: dict = {}
    for o in outs:
        s = specs[o["spec_hash"]]
        groups.setdefault((s["model_id"], s["model_revision"], s["adapter_sha256"]), []).append(o)
    by_model = []
    for (mid, rev, ad), g in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2] or "")):
        pa, pg = _pass_rates(g)
        by_model.append({"label": model_label(ad), "model_id": mid, "model_revision": rev, "adapter_sha256": ad,
                         "episodes": len(g), "by_outcome": _outcome_counts(g),
                         "pass_rate_all": pa, "pass_rate_graded": pg})

    infra = sum(by_state[s] for s in L.INFRA_STATES)
    causes = Counter(r["cause"] for r in _batch_attempts(ledger, batch_id) if r["state"] in L.INFRA_STATES)
    timing = batch_timing(ledger, batch_id)
    with_result = sum(1 for o in outs if o["outcome"] not in ("not_started", "in_flight", "retry_pending"))
    timing["episodes_per_hour_of"] = with_result
    timing["episodes_per_hour"] = (with_result / (timing["wall_s"] / 3600)) if timing["wall_s"] else None
    timing["episodes_per_hour_definition"] = ("episodes with a final result / wall hours "
                                              "(first claim to last result)")

    modes = Counter(specs[o["spec_hash"]]["params"].get("mode", REAL_MODE) for o in outs)
    real = modes.get(REAL_MODE, 0)

    cands = sorted((o for o in outs if o["outcome"] in EXPORTED_OUTCOMES), key=lambda o: (o["task_id"], o["spec_hash"]))
    picked = random.Random(spot_check_seed).sample(cands, min(spot_check_n, len(cands)))

    gr = led_rep["grading"]
    return {
        "exporter_version": EXPORTER_VERSION, "batch_id": batch_id, "label": label, "split": split,
        "grader_version": grader_version, "grader_hash": grader_hash,
        "finished": finished, "unfinished": unfinished,
        "denominator": len(outs), "episodes_by_outcome": _outcome_counts(outs),
        "pass_rate_all": pass_all,
        "pass_rate_graded": dict(pass_graded, definition="pass / (pass + agent_failure); unscored, "
                                 "infrastructure failures and unfinished episodes are left out of this one"),
        "by_model": by_model,
        "infrastructure": {
            "ended_attempts": ended, "infra_failures": infra, "rate": frac(infra, ended),
            "by_state": {s: frac(by_state[s], ended) for s in L.INFRA_STATES},
            "by_cause": dict(sorted(causes.items()))},
        "grading": {"graded_attempts": gr["graded_attempts"], "grader_errors": gr["grader_errors"],
                    "grader_error_rate": frac(gr["grader_errors"], gr["graded_attempts"])},
        "attempts": {"claimed": claimed, "ended": ended,
                     "retries": claimed - sum(1 for o in outs if o["n_attempts"] > 0),
                     "lost": led_rep["lost_attempts"]},
        "timing": timing,
        "generation": {"by_mode": dict(sorted(modes.items())), "real_generation_episodes": real,
                       "test_job_episodes": len(outs) - real, "all_real": len(outs) > 0 and real == len(outs),
                       "denominator": len(outs)},
        "provenance_spot_check": {"seed": spot_check_seed, "n_requested": spot_check_n,
                                  "pool": len(cands),
                                  "picked": [trace_attempt(ledger, o, bundles_root) for o in picked]},
    }


def _pct(x: dict) -> str:
    return f"{x['n']} of {x['of']} = {x['rate']:.1%}" if x["rate"] is not None else f"{x['n']} of {x['of']} = n/a"


def render_markdown(r: dict) -> str:
    t, tm = r["infrastructure"], r["timing"]
    out = [f"# Run report: {r['label']}", "",
           f"batch `{r['batch_id']}`, split `{r['split']}`, grader `{r['grader_version']}` "
           f"(hash `{(r['grader_hash'] or 'none')[:12]}`), exporter {r['exporter_version']}", "",
           f"**finished: {str(r['finished']).lower()}**"
           + ("" if r["finished"] else f" ({', '.join(f'{v} {k}' for k, v in r['unfinished'].items())})"), "",
           f"## Episodes (denominator: {r['denominator']} episodes, all episodes of the batch)", ""]
    out += [f"- {k}: {v}" for k, v in r["episodes_by_outcome"].items() if v]
    out += ["", f"- pass rate over all episodes: {_pct(r['pass_rate_all'])}",
            f"- pass rate over graded episodes only: {_pct(r['pass_rate_graded'])} "
            "(graded = pass + agent_failure)", "", "## By model", ""]
    for m in r["by_model"]:
        out.append(f"- {m['label']} ({m['model_id']}, {m['episodes']} episodes): all episodes "
                   f"{_pct(m['pass_rate_all'])}; graded episodes only {_pct(m['pass_rate_graded'])}")
    out += ["", "## Failures and attempts", "",
            f"- infrastructure failures over ended attempts: {_pct(t['rate'])}"]
    out += [f"  - {s}: {_pct(v)}" for s, v in t["by_state"].items() if v["n"]]
    gr = r["grading"]
    out += [f"- grader errors over graded attempts: {_pct(gr['grader_error_rate'])}",
            f"- attempts claimed {r['attempts']['claimed']}, ended {r['attempts']['ended']}, "
            f"retries {r['attempts']['retries']}, lost {len(r['attempts']['lost'])}", "", "## Time", ""]
    if tm["wall_s"] is None:
        out.append("- no attempt has ended yet")
    else:
        d = tm["attempt_duration_s"]
        eph = tm["episodes_per_hour"]
        out += [f"- wall time, first claim to last result: {tm['wall_s']:.1f} s",
                f"- episodes per hour: {eph:.1f} ({tm['episodes_per_hour_of']} episodes with a final result)"
                if eph is not None else "- episodes per hour: n/a",
                f"- attempt duration over {d['n']} ended attempts: median {d['median']:.2f} s, "
                f"95th percentile {d['p95']:.2f} s (nearest rank)"]
    g = r["generation"]
    out += ["", "## Real model or test job", "",
            f"- by params.mode over {g['denominator']} episodes: "
            + ", ".join(f"{k} {v}" for k, v in g["by_mode"].items()),
            f"- {g['real_generation_episodes']} episodes used a real model (mode chat); "
            f"{g['test_job_episodes']} were test jobs" + ("" if g["all_real"] else " (NOT all real generation)")]
    sc = r["provenance_spot_check"]
    out += ["", f"## Provenance spot check (seed {sc['seed']}, {len(sc['picked'])} of {sc['pool']} scored attempts)", ""]
    for p in sc["picked"]:
        out.append(f"- `{p['attempt_id']}` {p['task_id']}: {p['model_id']}@{p['model_revision'][:12]} "
                   f"adapter {p['adapter_sha256'][:12] if p['adapter_sha256'] else 'none'}, "
                   f"image {p['image_digest'][:19]}, seed {p['seed']}, grader {p['grader_version']} "
                   f"{(p['grader_hash'] or '')[:12]}, spec {p['spec_hash'][:12]}, prompt {(p['prompt_sha256'] or '?')[:12]}, "
                   f"answer {(p['answer_sha256'] or '?')[:12]}: "
                   + ("re-verified" if p["verified"] else "NOT VERIFIED: " + "; ".join(p["problems"])))
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ export

def _write_atomically(out_dir: Path, files: dict[str, bytes]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = {n: out_dir / f".{n}.tmp-{os.getpid()}" for n in files}
    try:
        for n, data in files.items():
            with open(tmp[n], "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
        for n in OUTPUT_FILES:
            os.replace(tmp[n], out_dir / n)
    finally:
        for p in tmp.values():
            if p.exists():
                p.unlink()


def export_batch(ledger, batch_id: str, grader_version: str, out_dir, bundles_root, split: str, *,
                 spot_check_seed: int = 1234, spot_check_n: int = 3, grace_s: float = L.DEFAULT_GRACE_S) -> dict:
    """Export one batch. See the module docstring. Returns {"manifest", "report", "paths"}."""
    if split == "heldout" or str(split).replace("-", "").replace("_", "") == "heldout":
        raise ExportError("split 'heldout' is refused: held-out data is touched only by the frozen evaluation harness")
    if split not in EXPORT_SPLITS:
        raise ExportError(f"cannot export split {split!r}; expected one of {EXPORT_SPLITS}. Held-out data is "
                          "touched only by the frozen evaluation harness")
    out_dir = Path(out_dir)

    outs = sorted(ledger.episode_outcomes(grader_version, batch_id), key=lambda o: (o["task_id"], o["spec_hash"]))
    specs = {o["spec_hash"]: ledger.episode_spec(o["spec_hash"]) for o in outs}
    tags = {o["spec_hash"]: _load_tags(o, specs[o["spec_hash"]], split, bundles_root) for o in outs}

    ex_rows, nex_rows = [], []
    for o in outs:
        h, aid, spec = o["spec_hash"], o["final_attempt_id"], specs[o["spec_hash"]]
        result = ledger.get_result(aid) if aid else None
        if o["outcome"] in EXPORTED_OUTCOMES:
            messages, completion = _load_prompt_and_completion(o, spec, result, bundles_root)
            n = ledger.conn.execute("SELECT attempt_number FROM attempts WHERE attempt_id=?", (aid,)).fetchone()[0]
            ex_rows.append({
                "prompt": messages, "completion": [{"role": "assistant", "content": completion}],
                "reward": o["score"], "passed": o["passed"], "task_id": o["task_id"], "spec_hash": h,
                "attempt_id": aid, "attempt_number": n, "n_attempts": o["n_attempts"],
                "final_state": o["final_state"], "model_id": spec["model_id"],
                "model_revision": spec["model_revision"], "adapter_sha256": spec["adapter_sha256"],
                "seed": spec["seed"], "image_digest": spec["image_digest"],
                "scaffold_version": spec["scaffold_version"], "grader_version": grader_version,
                "grader_hash": o["grader_hash"], "output_sha256": result["output_sha256"],
                "input_bundle_hash": spec["input_bundle_hash"], "tags": tags[h]})
        else:
            cause = result["cause"] if result else None
            if o["outcome"] == "unscored":
                s = ledger.conn.execute("SELECT details_json FROM scores WHERE attempt_id=? AND grader_version=?",
                                        (aid, grader_version)).fetchone()
                cause = cause or json.loads(s["details_json"]).get("error")
            nex_rows.append({
                "outcome": o["outcome"], "final_state": o["final_state"], "cause": cause,
                "n_attempts": o["n_attempts"], "task_id": o["task_id"], "spec_hash": h, "attempt_id": aid,
                "model_id": spec["model_id"], "model_revision": spec["model_revision"],
                "adapter_sha256": spec["adapter_sha256"], "seed": spec["seed"],
                "input_bundle_hash": spec["input_bundle_hash"], "tags": tags[h]})
    assert len(ex_rows) + len(nex_rows) == len(outs)

    counts = _outcome_counts(outs)
    unfinished = {k: counts[k] for k in UNFINISHED_OUTCOMES if counts[k]}
    row = ledger.conn.execute("SELECT label FROM batches WHERE batch_id=?", (batch_id,)).fetchone()
    g = ledger.conn.execute("SELECT grader_hash FROM graders WHERE grader_version=?", (grader_version,)).fetchone()
    grader_hash = g["grader_hash"] if g else None

    episodes_b = b"".join(_jsonl_line(r) for r in ex_rows)
    not_ex_b = b"".join(_jsonl_line(r) for r in nex_rows)
    report = build_report(ledger, batch_id, grader_version, outs, specs, grader_hash, split=split, label=row["label"],
                          finished=not unfinished, unfinished=unfinished, bundles_root=bundles_root,
                          spot_check_seed=spot_check_seed, spot_check_n=spot_check_n, grace_s=grace_s)
    sv = list(specs.values())
    manifest = {
        "exporter_version": EXPORTER_VERSION, "batch_id": batch_id, "label": row["label"], "split": split,
        "ledger_version": L.LEDGER_VERSION, "grader_version": grader_version, "grader_hash": grader_hash,
        "finished": not unfinished, "unfinished": unfinished,
        "counts": {"denominator": len(outs), "exported": len(ex_rows), "not_exported": len(nex_rows),
                   "by_outcome": counts},
        "files": {"episodes.jsonl": _sha256(episodes_b), "not_exported.jsonl": _sha256(not_ex_b)},
        "models": [{"model_id": m, "model_revision": r}
                   for m, r in sorted({(s["model_id"], s["model_revision"]) for s in sv})],
        "adapters": sorted({s["adapter_sha256"] for s in sv}, key=lambda a: (a is not None, a or "")),
        "images": sorted({s["image_digest"] for s in sv}),
        "scaffolds": sorted({s["scaffold_version"] for s in sv}),
    }
    files = {"episodes.jsonl": episodes_b, "not_exported.jsonl": not_ex_b, "report.json": _json_pretty(report),
             "report.md": render_markdown(report).encode("utf-8"), "manifest.json": _json_pretty(manifest)}
    _write_atomically(out_dir, files)
    return {"manifest": manifest, "report": report, "paths": {n: str(out_dir / n) for n in files}}


# ------------------------------------------------------------------ command line

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Export one ledger batch (EXPORT_SPEC.md).")
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--batch-id", required=True)
    ap.add_argument("--grader-version", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--bundles-root", required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--spot-check-seed", type=int, default=1234)
    a = ap.parse_args(argv)
    try:
        if a.split == "heldout":
            raise ExportError("split 'heldout' is refused: held-out data is touched only by the frozen "
                              "evaluation harness")
        if not Path(a.ledger).is_file():
            raise ExportError(f"no ledger file at {a.ledger}")
        led = L.Ledger(a.ledger)
        try:
            res = export_batch(led, a.batch_id, a.grader_version, a.out, a.bundles_root, a.split,
                               spot_check_seed=a.spot_check_seed)
        finally:
            led.close()
    except (ExportError, L.LedgerError) as e:
        print(f"export aborted: {e}", file=sys.stderr)
        return 2
    m = res["manifest"]
    print(json.dumps({"exported": m["counts"]["exported"], "not_exported": m["counts"]["not_exported"],
                      "denominator": m["counts"]["denominator"], "finished": m["finished"],
                      "out": str(a.out), "files": m["files"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
