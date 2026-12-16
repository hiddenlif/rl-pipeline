"""Ten blind pairs from the fresh ranking check, for a person to judge which answer is better.

  python tools/ranking_sheet.py --out reports/ranking_sheet

Writes sheet.html (no scores, no answer key) and key.html. Each pair comes from one group of eight answers at
0.9 with different v2 rewards: 4 pairs of a pass against a fail, 6 pairs of two fails (the harder judgment).
Pairs, order and sides are drawn with a recorded seed. Reads train and train_hardneg items only.
"""
import argparse
import collections
import html
import json
import random
import re
import sys
from pathlib import Path

P1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P1))
import grader  # noqa: E402
import reward  # noqa: E402

SEED, RUN = 20261217, P1 / "runs" / "stage5_ranking_check"
CSS = """@page{size:Letter;margin:.6in .65in .65in;@bottom-right{content:"Page " counter(page) " of " counter(pages);font:8pt "Segoe UI";color:#5b6776}}
body{font:9.2pt/1.4 "Segoe UI",Arial,sans-serif;color:#1c2733;margin:0;-webkit-print-color-adjust:exact}h1{font-size:18pt;color:#12304f;margin:0 0 4pt}
h2{font-size:12.5pt;color:#12304f;margin:0 0 5pt}.item{break-before:page}.cols{display:grid;grid-template-columns:1fr 1fr;gap:10pt}
pre{white-space:pre-wrap;font:7.1pt/1.27 Consolas,monospace;background:#f4f6f9;padding:5pt;margin:0 0 6pt}.rec{columns:2}.ans{border:1px solid #b9c4d0;padding:6pt;font-size:8.3pt;line-height:1.33}
.ans b{color:#12304f}.pick{margin-top:8pt;padding:7pt;background:#eef3f8;break-inside:avoid}table{border-collapse:collapse;width:100%;font-size:8.8pt}
td,th{border-bottom:1px solid #d3dbe4;padding:4pt 6pt;text-align:left;vertical-align:top}th{background:#12304f;color:#fff}"""


def pairs():
    items = {r["id"]: r for n in ("train", "train_hardneg") for r in map(json.loads, open(P1 / "splits" / f"{n}.jsonl"))}
    groups = collections.defaultdict(list)
    for c in map(json.loads, open(RUN / "completions.jsonl")):
        if c["temperature"] == 0.9:
            g = grader.grade(c["completion"], items[c["item_id"]]["truth"])
            groups[c["item_id"]].append({**c, "grade": g, "reward": reward.price(g, "v2")})
    rng = random.Random(SEED)
    ids = sorted(groups)
    rng.shuffle(ids)
    want, out = {"pass/fail": 4, "fail/fail": 6}, []
    for i in ids:
        kind = "pass/fail" if any(a["grade"].passed for a in groups[i]) else "fail/fail"
        rows = sorted(groups[i], key=lambda a: (a["reward"], a["g"]))
        if want[kind] and rows[-1]["reward"] > rows[0]["reward"] and rows[0]["grade"].pred_flags != rows[-1]["grade"].pred_flags:
            want[kind] -= 1
            two = [rows[-1], rows[0]]
            rng.shuffle(two)
            out.append((items[i], kind, two))
    assert not any(want.values()), want
    rng.shuffle(out)
    return out


def docs(item):
    u = item["prompt"][1]["content"]
    a, b, r = (u.index(f"=== {s} ===") for s in ("SOP DOCUMENT A", "SOP DOCUMENT B", "BATCH RECORD"))
    # drop the filler sections so the page shows what the decision needs
    cut = lambda t: re.sub(r"\n{2,}", "\n", re.sub(r"\n§[23] [^\n]+\n[^\n]+\n", "\n", t)).strip()
    return cut(u[a:b]), cut(u[b:r]), u[r:].strip()


def reason(text):
    return html.escape(text.split("<answer>")[0].strip()), html.escape(text.split("<answer>")[1].split("</answer>")[0].strip())


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    ps, e = pairs(), html.escape
    head = f'<!doctype html><meta charset="utf-8"><style>{CSS}</style>'
    s = [head, "<title>Reward ranking check</title><h1>Which answer is better?</h1><p>Ten pairs. Both answers in a pair are the SFT model's, to the same batch record. "
         "Work out the right answer yourself, then mark the better of the two. Write one line on why. The key is a separate file, so look at it only when you are done.</p>"
         "<p>How to judge: (1) find the revision in force on the execution date, using the early adoption line if the product is on it; (2) find its limits; (3) check each measured value."
         " Then weigh what each answer got wrong, as a reviewer who has to act on it.</p>"
         "<table><tr><th>Pair</th><th>Better: A, B or equal</th><th>Pair</th><th>Better: A, B or equal</th></tr>" + "".join(f"<tr><td>{i}</td><td></td><td>{i+5}</td><td></td></tr>" for i in range(1, 6)) + "</table>"]
    k = [head, "<title>Reward ranking key</title><h1>Key: what the reward says</h1><p>Compare with your own picks. Where you disagree, note why: that is the useful part.</p>"
         "<table><tr><th>Pair</th><th>Reward prefers</th><th>Rewards A / B</th><th>Right answer</th><th>A got wrong</th><th>B got wrong</th></tr>"]
    for n, (it, kind, two) in enumerate(ps, 1):
        a, b, r = docs(it)
        s.append(f'<div class="item"><h2>Pair {n}</h2><div class="cols"><pre>{e(a)}</pre><pre>{e(b)}</pre></div><pre class="rec">{e(r)}</pre><div class="cols">')
        for lbl, x in zip("AB", two):
            why, ans = reason(x["completion"])
            s.append(f'<div class="ans"><b>Answer {lbl}</b><br>{why}<br><br><code>{ans}</code></div>')
        s.append('</div><div class="pick"><b>Better:</b> &nbsp; A &nbsp;&nbsp; B &nbsp;&nbsp; equal<br><b>Why:</b></div></div>')

        def wrong(x):
            g = x["grade"]
            t = [] if g.revision_correct else [f"revision ({e(str(g.pred_revision))})"]
            t += [f"{g.fp} false flag(s)"] if g.fp else []
            t += [f"{g.fn} missed"] if g.fn else []
            return ", ".join(t) or "nothing: full pass"
        t = it["truth"]
        k.append(f"<tr><td>{n}<br><small>{e(it['id'])}</small></td><td><b>{'A' if two[0]['reward'] > two[1]['reward'] else 'B'}</b></td><td>{two[0]['reward']:+.0f} / {two[1]['reward']:+.0f}</td>"
                 f"<td>{e(t['governing_revision'])}, {e(t['clause'])}; flags: {e(', '.join(t['violations']) or 'none')}</td><td>{wrong(two[0])}</td><td>{wrong(two[1])}</td></tr>")
    k.append(f"</table><p>Rewards: +1 right revision, +1 per correct flag, -1 per false flag; above four flags, correct ones earn nothing. Drawn with seed {SEED} from the fresh ranking check at 0.9.</p>")
    (out / "sheet.html").write_text("\n".join(s), encoding="utf-8")
    (out / "key.html").write_text("\n".join(k), encoding="utf-8")
    print("pairs:", [(it["id"][3:], kind, [x["reward"] for x in two]) for it, kind, two in ps])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/ranking_sheet")
    o = Path(ap.parse_args().out)
    main(o if o.is_absolute() else P1 / o)
