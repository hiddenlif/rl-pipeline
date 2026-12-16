"""Draw the README figures as SVG, in light and dark, from the files in results/. Standard library only.

  python p1_rl/tools/make_figures.py

No number is typed in here: every plotted value is read from results/, which publish_results.py writes.
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RES, OUT = REPO / "results", REPO / "docs" / "figures"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
THEMES = {
    "light": dict(bg="#ffffff", ink="#191919", sub="#666666", grid="#e7e7e7", axis="#c2c2c2", card="#f6f7f9", base="#8c8c8c",
                  sft="#00b894", run1="#f47230", run2="#257de0", trap="#6a4ce2", date="#008a17", pend="#ee7fac"),
    "dark": dict(bg="#191919", ink="#efefef", sub="#9c9c9c", grid="#303030", axis="#474747", card="#242424", base="#8c8c8c",
                 sft="#00a888", run1="#e76624", run2="#338ced", trap="#9887ef", date="#0aac23", pend="#e24d8b"),
}
W = 880
MODELS = [("base", "Base model", "heldout_3b_base"), ("sft", "SFT", "heldout_3b_sft"), ("run1", "RL run 1", "heldout_3b_grpo1"), ("run2", "RL run 2", "heldout_3b_grpo2")]
CASES = [("normal_new", "Ordinary record", "newer"), ("date_trap", "Early adoption", "newer"), ("by_date_old", "Before approval", "older"),
         ("pending_old", "Approved, not yet in force", "older"), ("scope_excluded", "Product moved out of scope", "older")]


def load(p):
    return json.loads((RES / p).read_text(encoding="utf-8"))


class Svg:
    def __init__(self, t, h, title, desc, w=W):
        self.t, self.h, self.w = t, h, w
        self.b = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d" font-family="{FONT}">',
                  f'<title id="t">{title}</title><desc id="d">{desc}</desc>', f'<rect width="{w}" height="{h}" rx="10" fill="{t["bg"]}"/>']

    def text(self, x, y, s, size=13, color="ink", anchor="start", weight=400):
        s = str(s).replace("&", "&amp;").replace("<", "&lt;")
        self.b.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{self.t.get(color, color)}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>')

    def line(self, x1, y1, x2, y2, color="grid", width=1, dash=""):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.b.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{self.t.get(color, color)}" stroke-width="{width}"{d}/>')

    def hbar(self, x, y, w, h, color):
        if w <= 0:
            return
        r = min(4, w)
        self.b.append(f'<path d="M{x:.1f} {y:.1f}h{w - r:.1f}a{r:.1f} {r:.1f} 0 0 1 {r:.1f} {r:.1f}v{h - 2 * r:.1f}a{r:.1f} {r:.1f} 0 0 1 -{r:.1f} {r:.1f}h-{w - r:.1f}z" fill="{self.t[color]}"/>')

    def path(self, pts, color, width=2):
        self.b.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" stroke="{self.t[color]}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>')

    def dot(self, x, y, color, r=5, hollow=False):
        fill, stroke = (self.t["bg"], self.t[color]) if hollow else (self.t[color], self.t["bg"])
        self.b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')

    def head(self, title, sub):
        self.text(28, 36, title, 18, weight=600)
        self.text(28, 58, sub, 13, "sub")

    def legend(self, x, y, items):
        for color, label in items:
            self.dot(x + 5, y - 4, color)
            self.text(x + 16, y, label, 13, "sub")
            x += 38 + 6.3 * len(label)

    def save(self, name, theme):
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{name}-{theme}.svg").write_text("\n".join(self.b + ["</svg>"]) + "\n", encoding="utf-8", newline="\n")


def fig_results(t, th):
    s = Svg(t, 250, "Held-out results for four models", "Records passed, false flags per record and violations caught, for the base model, SFT, RL run 1 and RL run 2")
    s.head("Run 1 broke the model. Run 2 repaired it.", "300 held-out records, one greedy answer each. The same four models in every panel.")
    d = {k: load(f"evals/{r}/summary.json")["greedy"] for k, _, r in MODELS}
    panels = [("Records passed, of 300", lambda g: g["pass"]["count"], "{:.0f}", 100),
              ("False flags per record", lambda g: (g["flag_precision"]["tp_plus_fp"] - g["flag_precision"]["tp"]) / g["n_items"], "{:.2f}", 4.6),
              ("Violations caught, of 525", lambda g: g["flag_recall"]["tp"], "{:.0f}", 525)]
    x0, pw, gap = 120, 190, 64
    for j, (k, label, _) in enumerate(MODELS):
        s.text(x0 - 12, 121 + j * 32, label, 13, anchor="end")
    for i, (name, f, fmt, mx) in enumerate(panels):
        x = x0 + i * (pw + gap)
        s.text(x, 92, name, 13, "sub", weight=600)
        s.line(x, 100, x, 230, "axis")
        for j, (k, _, _) in enumerate(MODELS):
            v = f(d[k])
            s.hbar(x, 107 + j * 32, pw * v / mx, 20, k)
            s.text(x + pw * v / mx + 7, 121.5 + j * 32, fmt.format(v), 13, weight=600)
    s.save("results", th)


def axes(s, x, y, w, h, xmax, ymax, yt, yfmt, xt, xlabel=True):
    for v in yt:
        yy = y + h - h * v / ymax
        s.line(x, yy, x + w, yy, "axis" if v == 0 else "grid")
        s.text(x - 8, yy + 4, yfmt(v), 12, "sub", "end")
    for v in xt:
        s.text(x + w * v / xmax, y + h + 18, f"{v}", 12, "sub", "middle")
    if xlabel:
        s.text(x + w / 2, y + h + 38, "Training step", 12, "sub", "middle")


def fig_training(t, th):
    c = load("training_curves.json")
    s = Svg(t, 350, "False flags and passes during RL training", "Run 1 climbs past three false flags per record while its pass rate falls to near zero. Run 2 stays below one false flag per record while its pass rate rises.")
    s.head("Run 1 learned to flag everything. Run 2 did not.", "Practice answers on training records, averaged over 20 steps. Run 2 also trained on 240 added hard records.")
    s.legend(28, 86, [("run1", "Run 1: false flags are free"), ("run2", "Run 2: a false flag costs a point")])
    panels = [("False flags per record", lambda r: r["false_flags"] / r["answers"], 4, [0, 1, 2, 3, 4], str),
              ("Answers passed", lambda r: 100 * r["passed"] / r["answers"], 50, [0, 10, 20, 30, 40, 50], lambda v: f"{v}%")]
    for i, (name, f, ymax, yt, yf) in enumerate(panels):
        x, y, w, h = 66 + i * 425, 130, 345, 160
        s.text(x - 38, 116, name, 13, weight=600)
        axes(s, x, y, w, h, 510, ymax, yt, yf, [0, 100, 200, 300, 400, 500])
        for key, col in (("run_1_per_20_steps", "run1"), ("run_2_per_20_steps", "run2")):
            pts = [(x + w * (sum(r["steps"]) / 2) / 510, y + h - h * f(r) / ymax) for r in c[key]]
            s.path(pts, col)
            s.dot(*pts[-1], col)
    s.save("training", th)


def fig_intervals(t, th):
    rows = {(r["a"], r["b"]): r for r in load("paired_comparisons.json")}
    use = [("SFT vs base model", ("heldout_3b_base", "heldout_3b_sft"), "sft"), ("Run 1 vs SFT", ("heldout_3b_sft", "heldout_3b_grpo1"), "run1"),
           ("Run 2 vs run 1", ("heldout_3b_grpo1", "heldout_3b_grpo2"), "run2"), ("Run 2 vs SFT", ("heldout_3b_sft", "heldout_3b_grpo2"), "run2")]
    s = Svg(t, 290, "Paired differences in pass rate", "Net change in percentage points with 95 percent intervals resampled by SOP family")
    s.head("The repair is clear. The gain over SFT is not settled.", "Change in pass rate on the same 300 held-out records, with 95% intervals resampled over 12 SOP families")
    x0, w, lo, hi = 180, 410, -40, 40
    X = lambda v: x0 + w * (v - lo) / (hi - lo)
    for v in range(-40, 41, 20):
        s.line(X(v), 92, X(v), 242, "axis" if v == 0 else "grid", 1.5 if v == 0 else 1)
        s.text(X(v), 260, f"{v:+d}" if v else "0", 12, "sub", "middle")
    s.text(X(0), 280, "Percentage points", 12, "sub", "middle")
    s.text(700, 84, "Change", 12, "sub", "end")
    s.text(848, 84, "95% interval", 12, "sub", "end")
    for j, (label, k, col) in enumerate(use):
        r, y = rows[k], 112 + j * 37
        a, b = r["ci95_by_family"]
        s.text(x0 - 14, y + 4, label, 13, anchor="end", weight=600 if j == 3 else 400)
        s.line(X(a), y, X(b), y, col, 2)
        for e in (a, b):
            s.line(X(e), y - 5, X(e), y + 5, col, 2)
        s.dot(X(r["net_points"]), y, col, 6)
        sg = lambda v: f"{v:+.1f}" if abs(v) >= 0.05 else "0.0"
        s.text(700, y + 4, sg(r["net_points"]), 13, anchor="end", weight=600)
        s.text(848, y + 4, f"{sg(a)} to {sg(b)}", 13, "sub", "end")
    s.save("intervals", th)


def fig_cases(t, th):
    a, b = (load(f"evals/heldout_3b_{k}/summary.json")["by_case_type"] for k in ("sft", "grpo2"))
    s = Svg(t, 330, "Pass rate by type of record", "Run 2 gains on records where the newer revision governs and loses where the older one governs")
    s.head("Run 2's gains come only where the newer revision governs", "Held-out pass rate by type of record")
    s.legend(28, 86, [("sft", "SFT"), ("run2", "RL run 2")])
    x0, w = 330, 400
    X = lambda v: x0 + w * v / 50
    for v in range(0, 51, 10):
        s.line(X(v), 102, X(v), 298, "axis" if v == 0 else "grid")
        s.text(X(v), 317, f"{v}%", 12, "sub", "middle")
    s.text(848, 96, "Passed", 12, "sub", "end")
    for j, (k, label, gov) in enumerate(CASES):
        y, n = 122 + j * 38, a[k]["n_items"]
        p, q = a[k]["pass"]["count"], b[k]["pass"]["count"]
        s.text(28, y, label, 13, weight=600)
        s.text(28, y + 16, f"{gov} revision governs, {n} records", 12, "sub")
        if p != q:
            s.line(X(100 * p / n), y + 4, X(100 * q / n), y + 4, "axis", 2)
        if p == q:
            s.dot(X(100 * p / n), y + 4, "sft", 9)
            s.dot(X(100 * q / n), y + 4, "run2", 5)
        else:
            s.dot(X(100 * p / n), y + 4, "sft", 6)
            s.dot(X(100 * q / n), y + 4, "run2", 6)
        s.text(848, y + 8, f"{p} to {q}", 13, anchor="end", weight=600)
    s.save("case_types", th)


def fig_shortcut(t, th):
    c = load("training_curves.json")["run_2_per_50_steps"]
    s = Svg(t, 340, "Right revision chosen during run 2", "Early adoption rises to 100 percent while approved but not in force falls to zero and before approval drops after step 400")
    s.head("The new shortcut: favor the newer revision", "Run 2 training answers that named the right SOP revision, averaged over 50 steps")
    x, y, w, h = 66, 92, 560, 190
    axes(s, x, y, w, h, 510, 100, [0, 25, 50, 75, 100], lambda v: f"{v}%", [0, 100, 200, 300, 400, 500])
    for k, col, label, sub in (("date_trap", "trap", "Early adoption", "newer revision is right"), ("by_date_old", "date", "Before approval", "older revision is right"),
                               ("pending_old", "pend", "Approved, not yet in force", "older revision is right")):
        pts = [(x + w * (sum(r["steps"]) / 2) / 510, y + h - h * r["right_revision"][k][0] / r["right_revision"][k][1]) for r in c]
        s.path(pts, col)
        s.dot(*pts[-1], col)
        s.text(pts[-1][0] + 42, pts[-1][1] + 1, label, 13, weight=600)
        s.text(pts[-1][0] + 42, pts[-1][1] + 17, sub, 12, "sub")
    s.save("shortcut", th)


def fig_overview(t, th):
    g = {k: load(f"evals/{r}/summary.json")["greedy"]["pass"]["count"] for k, _, r in MODELS}
    s = Svg(t, 214, "Study design", "Base model, supervised fine-tuning, RL run 1 with a flawed reward, inspection, then RL run 2 with a corrected reward")
    steps = [("base", "Base model", "Qwen2.5-3B-Instruct", g["base"]), ("sft", "SFT", "620 worked examples", g["sft"]), ("run1", "RL run 1", "flawed reward", g["run1"]),
             (None, "Inspect", "80 answers read,", None), ("run2", "RL run 2", "corrected reward", g["run2"])]
    cw, gap = 148, 21
    for i, (col, a, b, n) in enumerate(steps):
        x = 28 + i * (cw + gap)
        s.b.append(f'<rect x="{x}" y="28" width="{cw}" height="120" rx="8" fill="{t["card"]}"/>')
        s.b.append(f'<rect x="{x + 14}" y="44" width="26" height="4" rx="2" fill="{t[col] if col else t["axis"]}"/>')
        s.text(x + 14, 70, a, 15, weight=600)
        s.text(x + 14, 89, b, 12, "sub")
        if n is None:
            s.text(x + 14, 106, "reward corrected,", 12, "sub")
            s.text(x + 14, 123, "240 hard items added", 12, "sub")
        else:
            s.text(x + 14, 130, n, 26, weight=600)
            s.text(x + 14 + 15.5 * len(str(n)) + 5, 130, "of 300", 12, "sub")
        if i < len(steps) - 1:
            ax = x + cw + gap / 2
            s.b.append(f'<path d="M{ax - 4:.1f} 82l7 6-7 6" fill="none" stroke="{t["sub"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
    x1, x2, y = 28 + cw + gap + cw / 2, 28 + 4 * (cw + gap) + cw / 2, 172
    s.b.append(f'<path d="M{x1:.1f} 154v{y - 154 - 6}q0 6 6 6H{x2 - 6:.1f}q6 0 6 -6V158" fill="none" stroke="{t["axis"]}" stroke-width="1.5"/>')
    s.b.append(f'<path d="M{x2 - 5:.1f} 161l5 -6 5 6" fill="none" stroke="{t["axis"]}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>')
    s.text((x1 + x2) / 2, 196, "Run 2 restarts from the same SFT model. Both runs are scored on the same 300 held-out records.", 12, "sub", "middle")
    s.save("overview", th)


def fig_pipeline(t, th):
    s = Svg(t, 236, "Episode pipeline", "A worker pool starts one container per attempt. Containers ask the model server for answers. Results go to the ledger. The grader scores after exit and the exporter reads the ledger only.")

    def box(x, y, a, b, w=148, mark="axis"):
        s.b.append(f'<rect x="{x}" y="{y}" width="{w}" height="66" rx="8" fill="{t["card"]}"/>')
        s.b.append(f'<rect x="{x + 14}" y="{y + 12}" width="22" height="4" rx="2" fill="{t[mark]}"/>')
        s.text(x + 14, y + 36, a, 14, weight=600)
        s.text(x + 14, y + 53, b, 12, "sub")

    def arrow(x1, y1, x2, y2, both=False):
        s.line(x1, y1, x2, y2, "sub", 1.5)
        dx, dy = (x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1)
        for x, y, d in [(x2, y2, 1)] + ([(x1, y1, -1)] if both else []):
            u, v = dx * d * 5, dy * d * 5
            s.b.append(f'<path d="M{x - u - v:.1f} {y - v - u:.1f}L{x:.1f} {y:.1f}L{x - u + v:.1f} {y - v + u:.1f}" fill="none" stroke="{t["sub"]}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>')

    xs = [28 + i * 169 for i in range(5)]
    box(xs[0], 28, "Episode list", "hashed and fixed")
    box(xs[1], 28, "Worker pool", "retries as new rows")
    box(xs[2], 28, "Container", "one per attempt")
    box(xs[3], 28, "Ledger", "rows only added", mark="run2")
    box(xs[4], 28, "Exporter", "data and reports")
    box(xs[2], 142, "Model server", "answers requests")
    box(xs[3], 142, "Grader", "scores after exit")
    for i in range(4):
        arrow(xs[i] + 151, 61, xs[i + 1] - 4, 61)
    arrow(xs[2] + 74, 98, xs[2] + 74, 138, both=True)
    arrow(xs[3] + 74, 98, xs[3] + 74, 138, both=True)
    s.save("pipeline", th)


def banner():
    """Title banner. The two lines are the real pass rates of both RL runs, on one scale."""
    c = load("training_curves.json")
    w, h = 1280, 340
    t = dict(THEMES["dark"], bg="#0b1524", ink="#ffffff", sub="#a9b8cc")
    s = Svg(t, h, "Breaking and repairing a reward", "A reinforcement learning study on a verifiable document-review task, by Kalif Shear. Two lines show the pass rate of RL run 1 falling and RL run 2 rising.", w)
    s.text(64, 128, "Breaking and repairing", 50, weight=650)
    s.text(64, 186, "a reward", 50, weight=650)
    s.text(64, 236, "Reinforcement learning on a document-review task", 20, "sub")
    s.text(64, 263, "that a program can check", 20, "sub")
    x, y, pw, ph = 730, 70, 400, 190
    s.line(x, y + ph, x + pw, y + ph, "#2b3a50")
    for key, col, label in (("run_1_per_20_steps", "run1", "Run 1"), ("run_2_per_20_steps", "run2", "Run 2")):
        pts = [(x + pw * (sum(r["steps"]) / 2) / 510, y + ph - ph * r["passed"] / r["answers"] / 0.5) for r in c[key]]
        s.path(pts, col, 3)
        s.dot(*pts[-1], col, 7)
        s.text(1150, pts[-1][1] + 6, label, 18, weight=600)
    s.text(x, y + ph + 26, "Pass rate during RL training", 15, "sub")
    s.save("banner", "dark")


if __name__ == "__main__":
    banner()
    for name, theme in THEMES.items():
        for f in (fig_overview, fig_results, fig_training, fig_intervals, fig_cases, fig_shortcut, fig_pipeline):
            f(theme, name)
    print("wrote", len(list(OUT.glob("*.svg"))), "files to", OUT)
