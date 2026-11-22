"""Stage 2 real-model smoke: first N dev items -> episodes -> pool -> P1Grader, compared with the frozen
harness's greedy results for the same model. Needs a vLLM server (serve_model.sh) already running.

  python p2_pipeline/stage2_smoke.py --model Qwen/Qwen2.5-3B-Instruct --n 5 \
      --compare p1_rl/runs/dev_3b_base/scored.jsonl --out p2_pipeline/runs/stage2_smoke
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import docker  # noqa: E402

import p1_episodes as P1E  # noqa: E402
from grader_service import P1Grader, grade_pending  # noqa: E402
from ledger import Ledger  # noqa: E402
from pool import run_batch  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen2.5-3B-Instruct")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--image-tag", default="episode-runner/agent:dev")
    ap.add_argument("--model-url", default="http://127.0.0.1:8000")
    ap.add_argument("--compare", required=True, help="scored.jsonl of the frozen harness run for the same model")
    ap.add_argument("--out", required=True)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--network-mode", default="host")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    client = docker.from_env()
    items = P1E.load_items("dev", limit=args.n)
    image = P1E.local_image_id(client, args.image_tag)
    rev = P1E.resolve_model_revision(args.model)
    specs = [P1E.build_episode(it, bundles_root=out / "bundles", image_digest=image, model_id=args.model,
                               model_revision=rev) for it in items]
    ledger = Ledger(out / "ledger.db")
    hashes = [ledger.register_episode(s) for s in specs]
    batch = ledger.create_batch("stage2-smoke", hashes)
    grader = P1Grader(out / "bundles")
    report = run_batch(ledger, batch, outputs_root=out / "outputs", bundles_root=out / "bundles",
                       docker_client=client, concurrency=args.concurrency, model_url=args.model_url,
                       network_mode=args.network_mode, report_grader_version=grader.version)
    graded = grade_pending(ledger, grader, batch)
    report = ledger.report(grader.version, batch) | {"pool": report["pool"], "grading_run": graded}

    harness = {}
    for line in open(args.compare, encoding="utf-8"):
        r = json.loads(line)
        if r["decode"] == "greedy":
            harness[r["item_id"]] = r
    rows = []
    for o in ledger.episode_outcomes(grader.version, batch):
        h = harness.get(o["task_id"])
        res = ledger.get_result(o["final_attempt_id"])
        sc = ledger.conn.execute("SELECT details_json FROM scores WHERE attempt_id=? AND grader_version=?",
                                 (o["final_attempt_id"], grader.version)).fetchone()
        det = json.loads(sc["details_json"]) if sc else {}
        comp = json.loads(Path(res["output_path"]).read_text())["completion"] if res["output_path"] else None
        rows.append({"item_id": o["task_id"], "outcome": o["outcome"], "pipeline_passed": o["passed"],
                     "harness_passed": h["passed"] if h else None,
                     "agree": (o["passed"] == h["passed"]) if h and o["passed"] is not None else None,
                     "completion_identical": (comp == h["completion"]) if h and comp is not None else None,
                     "pipeline_pred": [det.get("pred_revision"), det.get("pred_clause"), det.get("pred_flags")],
                     "harness_pred": [h["pred_revision"], h["pred_clause"], h["pred_flags"]] if h else None,
                     "n_attempts": o["n_attempts"], "pipeline_score": o["score"], "harness_reward": h["reward"] if h else None})
    summary = {"model": args.model, "model_revision": rev, "image_digest": image, "grader_version": grader.version,
               "grader_hash": grader.hash, "report": report, "rows": rows}
    (out / "smoke_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(report, indent=2))
    print(f"{'item':16} {'outcome':14} {'pipeline':9} {'harness':8} {'agree':6} identical_text")
    for r in rows:
        print(f"{r['item_id']:16} {r['outcome']:14} {str(r['pipeline_passed']):9} {str(r['harness_passed']):8} "
              f"{str(r['agree']):6} {r['completion_identical']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
