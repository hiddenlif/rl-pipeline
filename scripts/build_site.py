#!/usr/bin/env python3
"""Build the static GitHub Pages report (docs/index.html) for rl-pipeline
directly from results/evals/heldout_*/summary.json, paired_comparisons.json,
and training_curves.json (zero invented numbers, zero em dashes).
"""
from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>rl-pipeline: Breaking and Repairing a GRPO Reward</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Source+Sans+3:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600;8..60,700&display=swap" rel="stylesheet">
<style>
  :root {
    --page: #F7F4EC;
    --surface: #FFFDF8;
    --surface-alt: #F1EDE2;
    --rule: #D6CFC0;
    --rule-strong: #232923;
    --ink: #232923;
    --muted: #586157;
    --primary: #145D50;
    --primary-tint: #E7F2EF;
    --rust: #934229;
    --rust-tint: #F8ECE7;
    --success: #24623B;
    --error: #A13329;
    --error-tint: #FCECEA;

    --insp-bg: #14191F;
    --insp-surface: #1C242D;
    --insp-rule: #2E3A47;
    --insp-ink: #E9EFF3;
    --insp-muted: #B0BFCA;
    --insp-cyan: #82D4E9;
    --insp-apricot: #F5BB8A;
    --insp-ok: #88DCA7;
    --insp-err: #FF9D98;

    --font-serif: "Source Serif 4", Georgia, serif;
    --font-sans: "Source Sans 3", -apple-system, sans-serif;
    --font-mono: "IBM Plex Mono", ui-monospace, monospace;
    --font-code: "JetBrains Mono", "IBM Plex Mono", monospace;
  }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body { margin: 0; background: var(--page); color: var(--ink); font-family: var(--font-sans); font-size: 17px; line-height: 1.62; -webkit-font-smoothing: antialiased; }
  a { color: var(--primary); text-decoration: none; border-bottom: 1px solid rgba(20,93,80,0.3); }
  a:hover { border-bottom-color: var(--primary); }

  .topbar { border-bottom: 1px solid var(--rule); background: var(--surface); position: sticky; top: 0; z-index: 30; }
  .topbar-inner { max-width: 1180px; margin: 0 auto; padding: 0.7rem 1.5rem; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.75rem; font-size: 0.85rem; }
  .brand { font-family: var(--font-mono); font-weight: 600; color: var(--ink); border: none; }
  .brand span { color: var(--primary); }
  .nav-links { display: flex; flex-wrap: wrap; gap: 1.1rem; }
  .nav-links a { color: var(--muted); border: none; font-weight: 500; }
  .nav-links a:hover { color: var(--primary); }

  .wrap { max-width: 1180px; margin: 0 auto; padding: 2.2rem 1.5rem 5rem; }
  .meta-band { border-top: 2px solid var(--rule-strong); border-bottom: 1px solid var(--rule); display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); background: var(--surface); margin-bottom: 2rem; }
  .meta-cell { padding: 0.75rem 1rem; border-right: 1px solid var(--rule); }
  .meta-cell:last-child { border-right: none; }
  .meta-k { font-family: var(--font-mono); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin-bottom: 0.2rem; }
  .meta-v { font-family: var(--font-mono); font-size: 0.82rem; color: var(--ink); }

  .kicker { font-family: var(--font-mono); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--primary); margin-bottom: 0.5rem; }
  h1 { font-family: var(--font-serif); font-size: clamp(2rem, 3.5vw, 2.65rem); line-height: 1.14; font-weight: 600; margin: 0 0 1rem; max-width: 880px; }
  .lede { font-size: 1.08rem; color: var(--muted); max-width: 760px; margin: 0 0 1.5rem; }
  .header-links { display: flex; flex-wrap: wrap; gap: 0.6rem; margin-bottom: 2.2rem; }
  .link-chip { font-family: var(--font-mono); font-size: 0.78rem; padding: 0.35rem 0.65rem; border: 1px solid var(--rule); background: var(--surface); color: var(--ink); }
  .link-chip:hover { border-color: var(--primary); color: var(--primary); }

  .kpi-strip { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); border-top: 2px solid var(--rule-strong); border-bottom: 1px solid var(--rule); background: var(--surface); margin-bottom: 2.6rem; }
  .kpi { padding: 1.1rem 1.15rem; border-right: 1px solid var(--rule); }
  .kpi:last-child { border-right: none; }
  .kpi-label { font-family: var(--font-mono); font-size: 0.71rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 0.35rem; }
  .kpi-num { font-family: var(--font-serif); font-size: 2rem; line-height: 1.05; font-weight: 600; }
  .kpi-num.primary { color: var(--primary); }
  .kpi-num.rust { color: var(--rust); }
  .kpi-num.error { color: var(--error); }
  .kpi-sub { font-size: 0.84rem; color: var(--muted); margin-top: 0.35rem; line-height: 1.45; }

  .section-block { margin: 3rem 0; padding-top: 2rem; border-top: 1px solid var(--rule); }
  .sec-tag { font-family: var(--font-mono); font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--primary); margin-bottom: 0.35rem; }
  .journal-grid { display: grid; grid-template-columns: minmax(0, 68ch) 240px; gap: 2.5rem; align-items: start; margin-bottom: 1.8rem; }
  .prose h2 { font-family: var(--font-serif); font-size: 1.62rem; line-height: 1.24; font-weight: 600; margin: 0 0 0.75rem; }
  .prose p { margin: 0 0 1rem; }
  .margin-note { border-left: 2px solid var(--rust); padding-left: 0.85rem; font-size: 0.84rem; line-height: 1.5; color: var(--muted); margin-top: 0.35rem; }
  .margin-note .mn-label { font-family: var(--font-mono); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--rust); display: block; margin-bottom: 0.25rem; font-weight: 600; }

  .figure-card { background: var(--surface); border: 1px solid var(--rule); padding: 1.35rem 1.45rem; margin-top: 1rem; }
  .figure-head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 1rem; padding-bottom: 0.9rem; border-bottom: 1px solid var(--rule); margin-bottom: 1.1rem; }
  .figure-title { font-family: var(--font-serif); font-size: 1.2rem; font-weight: 600; margin: 0; }
  .figure-caption { font-size: 0.84rem; color: var(--muted); margin-top: 0.85rem; padding-top: 0.75rem; border-top: 1px solid var(--rule); display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.5rem; }

  .seg-group { display: inline-flex; flex-wrap: wrap; border: 1px solid var(--rule); background: var(--page); }
  .seg-btn { border: none; border-right: 1px solid var(--rule); background: transparent; color: var(--muted); font-family: var(--font-mono); font-size: 0.75rem; padding: 0.4rem 0.74rem; cursor: pointer; }
  .seg-btn:last-child { border-right: none; }
  .seg-btn.active { background: var(--primary); color: #FFFFFF; font-weight: 500; }
  .action-btn { font-family: var(--font-mono); font-size: 0.75rem; padding: 0.4rem 0.72rem; border: 1px solid var(--rule-strong); background: var(--surface); color: var(--ink); cursor: pointer; }
  .action-btn:hover { background: var(--ink); color: var(--surface); }

  .table-wrap { overflow-x: auto; }
  table.data-table { width: 100%; border-collapse: collapse; font-size: 0.87rem; }
  table.data-table th { font-family: var(--font-mono); font-size: 0.71rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); text-align: left; padding: 0.62rem 0.6rem; border-top: 2px solid var(--rule-strong); border-bottom: 1px solid var(--rule-strong); white-space: nowrap; }
  table.data-table th.num, table.data-table td.num { text-align: right; }
  table.data-table td { padding: 0.62rem 0.6rem; border-bottom: 1px solid var(--rule); vertical-align: middle; }
  table.data-table tbody tr:hover { background: var(--page); }
  table.data-table tbody tr.clickable { cursor: pointer; }
  .mono { font-family: var(--font-mono); font-size: 0.81rem; }
  .tag { display: inline-block; font-family: var(--font-mono); font-size: 0.68rem; padding: 0.12rem 0.42rem; border: 1px solid var(--rust); color: var(--rust); background: var(--rust-tint); margin-left: 0.35rem; }
  .tag.ok { border-color: var(--success); color: var(--success); background: var(--primary-tint); }
  .tag.err { border-color: var(--error); color: var(--error); background: var(--error-tint); }

  .backdrop { position: fixed; inset: 0; background: rgba(20,25,31,0.45); z-index: 60; display: none; }
  .backdrop.open { display: block; }
  .drawer { position: fixed; top: 0; right: 0; bottom: 0; width: min(560px, 100vw); background: var(--insp-bg); color: var(--insp-ink); border-left: 1px solid var(--insp-rule); z-index: 70; display: none; flex-direction: column; box-shadow: -12px 0 36px rgba(0,0,0,0.35); }
  .drawer.open { display: flex; }
  .drawer-head { padding: 1rem 1.25rem; border-bottom: 1px solid var(--insp-rule); background: var(--insp-surface); display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; }
  .drawer-body { flex: 1; overflow-y: auto; padding: 1.15rem 1.25rem 2rem; font-size: 0.86rem; }
  .insp-card { background: var(--insp-surface); border: 1px solid var(--insp-rule); padding: 0.85rem 1rem; margin-bottom: 0.85rem; }
  .insp-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.6rem; margin-top: 0.5rem; }
  .insp-kv { background: var(--insp-bg); border: 1px solid var(--insp-rule); padding: 0.5rem 0.65rem; }

  footer { margin-top: 3.5rem; padding-top: 1.25rem; border-top: 2px solid var(--rule-strong); font-family: var(--font-mono); font-size: 0.76rem; color: var(--muted); display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.75rem; }

  @media (max-width: 960px) {
    .journal-grid, .insp-grid { grid-template-columns: 1fr; }
    .meta-band, .kpi-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="#top">rl-pipeline <span>/ public report</span></a>
    <nav class="nav-links">
      <a href="#heldout">1. Held-out results</a>
      <a href="#curves">2. Training curves</a>
      <a href="#shortcut">3. New shortcut</a>
      <a href="#pipeline">4. Episode pipeline</a>
      <a href="https://hiddenlif.github.io/">Portfolio index</a>
      <a href="https://github.com/hiddenlif/rl-pipeline" target="_blank" rel="noopener">GitHub repo ↗</a>
    </nav>
  </div>
</header>

<main class="wrap" id="top">
  <section class="meta-band">
    <div class="meta-cell">
      <div class="meta-k">Held-out split</div>
      <div class="meta-v">300 records · 12 unseen SOP families</div>
    </div>
    <div class="meta-cell">
      <div class="meta-k">Models trained</div>
      <div class="meta-v">Qwen2.5-3B (SFT + GRPO) · 7B (SFT ref)</div>
    </div>
    <div class="meta-cell">
      <div class="meta-k">Grader checks</div>
      <div class="meta-v">100% match on 30,720 training replies</div>
    </div>
    <div class="meta-cell">
      <div class="meta-k">Test suite</div>
      <div class="meta-v">100 passing tests · crash-tested workers</div>
    </div>
  </section>

  <div class="kicker">Reinforcement Learning Reward-Hacking Study &amp; Containerized Episode Pipeline</div>
  <h1>Breaking and repairing a GRPO reward on verifiable SOP and batch-record review</h1>
  <p class="lede">
    Each record pairs two revisions of a standard operating procedure with one batch record. The model names the governing revision, cites the clause, and flags every value outside limits. Training with a reward that paid for true flags and charged nothing for false flags pushed exact passes from 71 down to 1 of 300. Charging one point per false flag and adding 240 hard training records lifted passes to 91 of 300, though the gain over SFT (+6.7 points, 95% interval 0.0 to +13.3) missed the pre-registered cutoff and exposed a new date shortcut.
  </p>
  <div class="header-links">
    <a class="link-chip" href="https://github.com/hiddenlif/rl-pipeline/blob/main/README.md" target="_blank" rel="noopener">README.md ↗</a>
    <a class="link-chip" href="https://github.com/hiddenlif/rl-pipeline/blob/main/docs/STATUS-REPORT-2026-12-16.pdf" target="_blank" rel="noopener">Status Report (PDF) ↗</a>
    <a class="link-chip" href="https://github.com/hiddenlif/rl-pipeline/tree/main/weights" target="_blank" rel="noopener">Trained Adapters ↗</a>
  </div>

  <section class="kpi-strip">
    <div class="kpi">
      <div class="kpi-label">Held-out passes (Qwen2.5-3B)</div>
      <div class="kpi-num primary">91 / 300</div>
      <div class="kpi-sub">Moved 36 (base) to 71 (SFT), dropped to 1 (flawed RL run 1), and recovered to 91 (repaired RL run 2).</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">False flags per record</div>
      <div class="kpi-num error">4.37 → 0.16</div>
      <div class="kpi-sub">With zero penalty for false alarms, RL run 1 reported 1,311 false flags across 300 records. Run 2 dropped that to 48.</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Passed all 4 repeat tries</div>
      <div class="kpi-num primary">89 / 300</div>
      <div class="kpi-sub">Repaired RL run 2 doubled 4-repeat consistency compared with SFT (45 of 300) and base (4 of 300).</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Run 2 vs. SFT pre-registered rule</div>
      <div class="kpi-num rust">Inconclusive</div>
      <div class="kpi-sub">+6.7 points (95% family CI 0.0 to +13.3). Met 3 of 4 pre-registered criteria; lower bound touched zero.</div>
    </div>
  </section>

  <!-- SECTION 1: Held-Out Comparison -->
  <section class="section-block" id="heldout">
    <div class="sec-tag">Section 01 · Held-out results on 300 records (click any row for case-type breakdown)</div>
    <div class="journal-grid">
      <div class="prose">
        <h2>Training with no penalty for false alarms taught the model to flag nearly everything</h2>
        <p>
          RL run 1 rewarded +1 for each true violation caught and 0 for false flags. It caught 523 of 525 real violations (99.6%), but it also raised 1,311 flags that were not violations (4.37 false flags per record), cutting exact record passes from 71 to 1. It even wrote invented comparisons to justify those flags, such as calling pH 7.47 above a maximum of 7.50.
        </p>
        <p>
          RL run 2 charged -1 per false flag, capped credit above four flags, and added 240 hard training records. Flag accuracy rose from 28.5% to 87.1% (325 of 373), false flags fell to 0.16 per record, and held-out passes climbed to 91 of 300.
        </p>
      </div>
      <aside class="margin-note">
        <span class="mn-label">Independent grader check</span>
        Before blaming the model, we checked the grader against an independent derivation across all 14,400 training answers from run 1 and all 16,320 from run 2. Both agreed on 100% of answers.
      </aside>
    </div>

    <div class="figure-card">
      <div class="figure-head">
        <div>
          <h3 class="figure-title">All six held-out checkpoints (300 records across 12 unseen SOP families)</h3>
          <div class="mono" style="color:var(--muted); margin-top:0.2rem;">Click any checkpoint row to open the dark detail drawer with all 5 case-type scores</div>
        </div>
        <button class="action-btn" id="heldout-export">Download CSV</button>
      </div>
      <div class="table-wrap" id="heldout-table"></div>
    </div>

    <div class="figure-card" style="margin-top:1rem;">
      <div class="figure-head">
        <div>
          <h3 class="figure-title">Paired comparisons with family-clustered 95% confidence intervals</h3>
          <div class="mono" style="color:var(--muted); margin-top:0.2rem;">Resampled across the 12 unseen SOP families · Run 2 vs. SFT touched 0.0 and is reported as inconclusive</div>
        </div>
      </div>
      <div class="table-wrap" id="paired-table"></div>
    </div>
  </section>

  <!-- SECTION 2: Interactive Training Curves -->
  <section class="section-block" id="curves">
    <div class="sec-tag">Section 02 · Training trajectories: RL run 1 (flawed) vs. RL run 2 (repaired)</div>
    <div class="journal-grid">
      <div class="prose">
        <h2>Watch false flags climb in run 1 and stay low in run 2</h2>
        <p>
          Each point averages 640 training answers across a 20-step window. Toggle between false flags per record and batch exact pass rate below, and hover over any step window to read exact counts.
        </p>
      </div>
      <aside class="margin-note">
        <span class="mn-label">Reward formulas</span>
        <strong>Run 1:</strong> +1 right revision, +1 true flag, 0 false flag, no cap.<br>
        <strong>Run 2:</strong> +1 right revision, +1 true flag, -1 false flag, 0 flag credit above 4 flags.
      </aside>
    </div>

    <div class="figure-card">
      <div class="figure-head">
        <div>
          <h3 class="figure-title" id="curve-title">False flags per record during GRPO training (20-step windows)</h3>
          <div class="mono" style="color:var(--muted); margin-top:0.2rem;" id="curve-readout">Move over or click any point to inspect exact step counts</div>
        </div>
        <div class="seg-group" id="curve-mode">
          <button class="seg-btn active" data-cm="false_flags">False flags / record</button>
          <button class="seg-btn" data-cm="pass_rate">Exact pass rate (%)</button>
        </div>
      </div>
      <div style="overflow-x:auto;" id="curve-wrap"></div>
      <div class="figure-caption">
        <span>Rust line: RL run 1 (no false-flag penalty). Green line: RL run 2 (-1 per false flag + 240 hard records).</span>
        <span class="mono">Source: results/training_curves.json</span>
      </div>
    </div>
  </section>

  <!-- SECTION 3: The New Shortcut -->
  <section class="section-block" id="shortcut">
    <div class="sec-tag">Section 03 · Repairing one shortcut exposed a date shortcut</div>
    <div class="journal-grid">
      <div class="prose">
        <h2>Run 2 learned to favor the newer revision, winning early adoption and failing its mirror image</h2>
        <p>
          Comparing SFT against RL run 2 across the five case types shows where the net +20 passes came from: ordinary newer-revision records gained +21 passes (31 to 52) from cleaner flagging, and early-adoption records gained +12 (13 to 25). At the same time, run 2 dropped from 7 to 0 passes on records where the new revision was approved but not yet in force (<code>pending_old</code>), and dropped from 17 to 11 on pre-approval records (<code>by_date_old</code>). It favored the newer revision without reliably checking the date.
        </p>
      </div>
      <aside class="margin-note">
        <span class="mn-label">Why break down by case type?</span>
        An overall +6.7 point gain hides opposite movements: +12 passes on one date rule paired with -13 passes on the two opposite date rules.
      </aside>
    </div>

    <div class="figure-card">
      <div class="figure-head">
        <div>
          <h3 class="figure-title">Held-out passes by case type: SFT vs. RL run 1 vs. RL run 2 (300 records)</h3>
          <div class="mono" style="color:var(--muted); margin-top:0.2rem;">Shows exact passes and revision accuracy side by side</div>
        </div>
        <button class="action-btn" id="case-export">Download CSV</button>
      </div>
      <div class="table-wrap" id="case-table"></div>
    </div>
  </section>

  <!-- SECTION 4: Containerized Pipeline -->
  <section class="section-block" id="pipeline">
    <div class="sec-tag">Section 04 · Crash-tested episode pipeline and append-only ledger</div>
    <div class="journal-grid">
      <div class="prose">
        <h2>Running attempts in isolated containers and keeping a complete count of crashes</h2>
        <p>
          The second part of this repository runs each model attempt in its own container, grades only after the container exits, and writes every outcome (including crashes and timeouts) to an append-only ledger. In testing, a 200-attempt scale run completed in 374 seconds with zero lost attempts, deliberate worker/grader/container kills produced zero lost or double-counted rows, and exported records fed directly into a training run without manual editing.
        </p>
      </div>
      <aside class="margin-note">
        <span class="mn-label">Honest limits</span>
        Run 2 changed the reward and added 240 hard records together, each RL run used one seed, the data is synthetic, and pipeline tests ran on one PC with a 16 GB GPU.
      </aside>
    </div>
  </section>

  <footer>
    <span>rl-pipeline · Built from results/ JSON files by scripts/build_site.py</span>
    <span>100 passing tests · Append-only ledger verified under mid-run kills</span>
  </footer>
</main>

<div class="backdrop" id="backdrop"></div>
<aside class="drawer" id="drawer" role="dialog" aria-modal="true">
  <div class="drawer-head">
    <div>
      <div class="mono" style="color:var(--insp-cyan); font-size:0.71rem;" id="d-eyebrow">CHECKPOINT DETAIL</div>
      <div style="font-weight:600; font-size:1.05rem; margin-top:0.2rem;" id="d-title">Model</div>
      <div class="mono" style="color:var(--insp-muted); font-size:0.74rem; margin-top:0.2rem;" id="d-sub"></div>
    </div>
    <button class="action-btn" style="background:var(--insp-bg); color:var(--insp-ink); border-color:var(--insp-rule);" id="d-close">Esc · Close ×</button>
  </div>
  <div class="drawer-body" id="d-body"></div>
</aside>

<script>
const HELDOUT = __HELDOUT_JSON__;
const PAIRED = __PAIRED_JSON__;
const CURVES = __CURVES_JSON__;

function esc(s) {
  return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function downloadCsv(filename, rows) {
  const csv = rows.map(r => r.map(v => `"${String(v ?? "").replace(/"/g, '""')}"`).join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

const CASE_LABELS = {
  normal_new: "Ordinary newer revision (n=120)",
  date_trap: "Early adoption list (n=60)",
  by_date_old: "Before new revision approved (n=75)",
  pending_old: "Approved, not yet in force (n=30)",
  scope_excluded: "Product moved out of scope (n=15)",
};

let heldoutCsv = [];
function renderHeldout() {
  heldoutCsv = [["checkpoint", "passed", "pass_pct", "flag_precision_pct", "flag_recall_pct", "false_flags_per_record", "revision_acc_pct", "all_4_repeats"]];
  const tbody = HELDOUT.map((m, i) => {
    const g = m.greedy;
    const fp = g.flag_precision.tp_plus_fp - g.flag_precision.tp;
    const ffPerRec = fp / 300;
    const rep4 = m.sampled?.all_four_pass?.count ?? "n/a";
    heldoutCsv.push([m.label, g.pass.count, (g.pass.rate*100).toFixed(1), (g.flag_precision.value*100).toFixed(1), (g.flag_recall.value*100).toFixed(1), ffPerRec.toFixed(2), (g.revision_accuracy.rate*100).toFixed(1), rep4]);
    const tag = m.key === "heldout_3b_grpo1" ? '<span class="tag err">Reward hacked</span>' : (m.key === "heldout_3b_grpo2" ? '<span class="tag ok">Repaired</span>' : '');
    return `
      <tr class="clickable" data-midx="${i}">
        <td><strong>${esc(m.label)}</strong>${tag}</td>
        <td class="mono num"><strong>${g.pass.count}/300 (${(g.pass.rate*100).toFixed(1)}%)</strong></td>
        <td class="mono num">${g.flag_precision.tp}/${g.flag_precision.tp_plus_fp} (${(g.flag_precision.value*100).toFixed(1)}%)</td>
        <td class="mono num">${g.flag_recall.tp}/${g.flag_recall.tp_plus_fn} (${(g.flag_recall.value*100).toFixed(1)}%)</td>
        <td class="mono num" style="${ffPerRec > 1 ? 'color:var(--error); font-weight:600;' : ''}">${ffPerRec.toFixed(2)}</td>
        <td class="mono num">${g.revision_accuracy.correct}/300 (${(g.revision_accuracy.rate*100).toFixed(1)}%)</td>
        <td class="mono num">${rep4 === "n/a" ? "n/a" : `${rep4}/300`}</td>
        <td class="mono" style="color:var(--primary); font-weight:600;">Inspect →</td>
      </tr>
    `;
  }).join("");
  document.getElementById("heldout-table").innerHTML = `
    <table class="data-table">
      <thead>
        <tr>
          <th>Checkpoint (300 held-out records)</th>
          <th class="num">Exact pass</th>
          <th class="num">Correct flags</th>
          <th class="num">Violations caught</th>
          <th class="num">False flags / rec</th>
          <th class="num">Right revision</th>
          <th class="num">All 4 repeats</th>
          <th></th>
        </tr>
      </thead>
      <tbody>${tbody}</tbody>
    </table>
  `;
}

function renderPaired() {
  const names = {
    heldout_3b_base: "3B Base",
    heldout_3b_sft: "3B SFT",
    heldout_3b_grpo1: "3B RL Run 1 (flawed)",
    heldout_3b_grpo2: "3B RL Run 2 (repaired)",
    heldout_7b_base_nf4: "7B Base",
    heldout_7b_sft_nf4: "7B SFT",
  };
  const tbody = PAIRED.map(p => {
    const lo = p.ci95_by_family[0], hi = p.ci95_by_family[1];
    const tag = (p.a === "heldout_3b_sft" && p.b === "heldout_3b_grpo2")
      ? '<span class="tag">Inconclusive (CI touches 0.0)</span>'
      : (lo > 0 ? '<span class="tag ok">Clear gain</span>' : '<span class="tag err">Clear drop</span>');
    return `
      <tr>
        <td><strong>${esc(names[p.b] || p.b)} vs. ${esc(names[p.a] || p.a)}</strong>${tag}</td>
        <td class="mono num"><strong>${p.net_points >= 0 ? '+' : ''}${p.net_points.toFixed(1)} pp</strong></td>
        <td class="mono num">[${lo >= 0 ? '+' : ''}${lo.toFixed(1)}, ${hi >= 0 ? '+' : ''}${hi.toFixed(1)}] pp</td>
        <td class="mono num">${p.gained} gained / ${p.lost} lost</td>
        <td class="mono num">${p.families_up_flat_down[0]} up · ${p.families_up_flat_down[1]} flat · ${p.families_up_flat_down[2]} down</td>
      </tr>
    `;
  }).join("");
  document.getElementById("paired-table").innerHTML = `
    <table class="data-table">
      <thead>
        <tr>
          <th>Paired comparison (12 unseen SOP families)</th>
          <th class="num">Net change</th>
          <th class="num">95% family CI</th>
          <th class="num">Record flips</th>
          <th class="num">Families (up/flat/down)</th>
        </tr>
      </thead>
      <tbody>${tbody}</tbody>
    </table>
  `;
}

let curveMode = "false_flags";
function renderCurve() {
  const r1 = CURVES.run_1_per_20_steps;
  const r2 = CURVES.run_2_per_20_steps;
  const isFF = curveMode === "false_flags";
  document.getElementById("curve-title").textContent = isFF
    ? "False flags per record during GRPO training (20-step windows, 640 answers each)"
    : "Batch exact pass rate (%) during GRPO training (20-step windows, 640 answers each)";

  const val = pt => isFF ? (pt.false_flags / pt.answers) : (100 * pt.passed / pt.answers);
  const maxStep = Math.max(r1[r1.length-1].steps[1], r2[r2.length-1].steps[1]);
  const maxY = isFF ? Math.max(...r1.map(val), ...r2.map(val), 4.5) : 50;
  const W = 940, H = 250, padL = 54, padR = 24, padT = 20, padB = 34;
  const toX = s => padL + (s / maxStep) * (W - padL - padR);
  const toY = v => padT + (1 - Math.min(maxY, v) / maxY) * (H - padT - padB);

  const p1 = r1.map(pt => `${toX(pt.steps[1]).toFixed(1)},${toY(val(pt)).toFixed(1)}`).join(" ");
  const p2 = r2.map(pt => `${toX(pt.steps[1]).toFixed(1)},${toY(val(pt)).toFixed(1)}`).join(" ");

  const dots1 = r1.map((pt, i) => `<circle cx="${toX(pt.steps[1]).toFixed(1)}" cy="${toY(val(pt)).toFixed(1)}" r="3.6" fill="#934229" class="c-dot" data-run="1" data-idx="${i}" style="cursor:pointer;"/>`).join("");
  const dots2 = r2.map((pt, i) => `<circle cx="${toX(pt.steps[1]).toFixed(1)}" cy="${toY(val(pt)).toFixed(1)}" r="3.6" fill="#145D50" class="c-dot" data-run="2" data-idx="${i}" style="cursor:pointer;"/>`).join("");

  document.getElementById("curve-wrap").innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%; min-width:680px; height:auto;">
      <rect x="${padL}" y="${padT}" width="${W-padL-padR}" height="${H-padT-padB}" fill="#FFFDF8" stroke="#D6CFC0"/>
      <polyline fill="none" stroke="#934229" stroke-width="2.2" points="${p1}"/>
      <polyline fill="none" stroke="#145D50" stroke-width="2.2" points="${p2}"/>
      ${dots1}${dots2}
      <text x="8" y="${padT+10}" font-family="IBM Plex Mono" font-size="10" fill="#586157">${isFF ? maxY.toFixed(1) : maxY + "%"}</text>
      <text x="8" y="${H-padB}" font-family="IBM Plex Mono" font-size="10" fill="#586157">0</text>
      <text x="${padL}" y="${H-10}" font-family="IBM Plex Mono" font-size="10" fill="#586157">Step 0</text>
      <text x="${W-padR-55}" y="${H-10}" font-family="IBM Plex Mono" font-size="10" fill="#586157">Step ${maxStep}</text>
    </svg>
  `;
  document.querySelectorAll(".c-dot").forEach(dot => {
    const show = () => {
      const isR1 = dot.dataset.run === "1";
      const pt = (isR1 ? r1 : r2)[Number(dot.dataset.idx)];
      document.getElementById("curve-readout").textContent =
        `RL Run ${dot.dataset.run} (${isR1 ? 'flawed reward' : 'repaired reward'}), steps ${pt.steps[0]}-${pt.steps[1]}: ${(pt.false_flags/pt.answers).toFixed(2)} false flags/record, ${pt.passed}/${pt.answers} passed (${(100*pt.passed/pt.answers).toFixed(1)}%)`;
    };
    dot.addEventListener("mouseenter", show);
    dot.addEventListener("click", show);
  });
}

let caseCsv = [];
function renderCaseTable() {
  const sft = HELDOUT.find(x => x.key === "heldout_3b_sft").by_case_type;
  const r1 = HELDOUT.find(x => x.key === "heldout_3b_grpo1").by_case_type;
  const r2 = HELDOUT.find(x => x.key === "heldout_3b_grpo2").by_case_type;
  const keys = ["normal_new", "date_trap", "by_date_old", "pending_old", "scope_excluded"];
  caseCsv = [["case_type", "n", "sft_pass", "grpo1_pass", "grpo2_pass", "sft_rev_acc_pct", "grpo2_rev_acc_pct"]];
  const tbody = keys.map(k => {
    const a = sft[k], b = r1[k], c = r2[k];
    const diff = c.pass.count - a.pass.count;
    caseCsv.push([k, c.n_items, a.pass.count, b.pass.count, c.pass.count, (a.revision_accuracy.rate*100).toFixed(1), (c.revision_accuracy.rate*100).toFixed(1)]);
    const tag = k === "pending_old" ? '<span class="tag err">Shortcut failure</span>' : (k === "date_trap" ? '<span class="tag">Shortcut boost</span>' : '');
    return `
      <tr>
        <td><strong>${esc(CASE_LABELS[k])}</strong>${tag}</td>
        <td class="mono num">${a.pass.count}/${a.n_items}</td>
        <td class="mono num">${b.pass.count}/${b.n_items}</td>
        <td class="mono num"><strong>${c.pass.count}/${c.n_items}</strong></td>
        <td class="mono num" style="color:${diff > 0 ? 'var(--primary)' : (diff < 0 ? 'var(--error)' : 'var(--muted)')}; font-weight:600;">${diff >= 0 ? '+' : ''}${diff}</td>
        <td class="mono num">${(a.revision_accuracy.rate*100).toFixed(1)}% → <strong>${(c.revision_accuracy.rate*100).toFixed(1)}%</strong></td>
      </tr>
    `;
  }).join("");
  document.getElementById("case-table").innerHTML = `
    <table class="data-table">
      <thead>
        <tr>
          <th>Case type</th>
          <th class="num">3B SFT pass</th>
          <th class="num">RL Run 1 pass</th>
          <th class="num">RL Run 2 pass</th>
          <th class="num">Run 2 vs. SFT</th>
          <th class="num">Right revision (SFT → Run 2)</th>
        </tr>
      </thead>
      <tbody>${tbody}</tbody>
    </table>
  `;
}

function openDrawer(idx) {
  const m = HELDOUT[idx];
  const g = m.greedy;
  document.getElementById("d-eyebrow").textContent = `HELD-OUT CHECKPOINT · N = 300`;
  document.getElementById("d-title").textContent = m.label;
  document.getElementById("d-sub").textContent = `${g.pass.count}/300 exact pass (${(g.pass.rate*100).toFixed(1)}%) · Revision right ${(g.revision_accuracy.rate*100).toFixed(1)}%`;

  const casesHtml = Object.entries(m.by_case_type).map(([k, v]) => `
    <div class="insp-kv" style="grid-column: span 2;">
      <div class="mono" style="color:var(--insp-cyan); font-size:0.72rem;">${esc(CASE_LABELS[k] || k)}</div>
      <div class="mono" style="margin-top:0.2rem;">Pass: ${v.pass.count}/${v.n_items} (${(v.pass.rate*100).toFixed(1)}%, Wilson 95% ${(v.pass.wilson95[0]*100).toFixed(1)}-${(v.pass.wilson95[1]*100).toFixed(1)}%) · Rev right: ${(v.revision_accuracy.rate*100).toFixed(1)}% · Flag precision: ${(v.flag_precision.value*100).toFixed(1)}%</div>
    </div>
  `).join("");

  document.getElementById("d-body").innerHTML = `
    <div class="insp-card">
      <div class="mono" style="color:var(--insp-apricot); font-size:0.72rem; text-transform:uppercase;">Breakdown across all 5 case types</div>
      <div class="insp-grid">${casesHtml}</div>
    </div>
  `;
  document.getElementById("backdrop").classList.add("open");
  document.getElementById("drawer").classList.add("open");
}

function closeDrawer() {
  document.getElementById("backdrop").classList.remove("open");
  document.getElementById("drawer").classList.remove("open");
}

document.getElementById("heldout-table").addEventListener("click", e => {
  const tr = e.target.closest("tr[data-midx]");
  if (tr) openDrawer(Number(tr.dataset.midx));
});
document.getElementById("curve-mode").addEventListener("click", e => {
  const b = e.target.closest("[data-cm]"); if (!b) return;
  curveMode = b.dataset.cm;
  document.querySelectorAll("#curve-mode .seg-btn").forEach(x => x.classList.toggle("active", x === b));
  renderCurve();
});
document.getElementById("heldout-export").addEventListener("click", () => downloadCsv("rl_pipeline_heldout_300.csv", heldoutCsv));
document.getElementById("case-export").addEventListener("click", () => downloadCsv("rl_pipeline_case_types.csv", caseCsv));
document.getElementById("d-close").addEventListener("click", closeDrawer);
document.getElementById("backdrop").addEventListener("click", closeDrawer);
document.addEventListener("keydown", e => { if (e.key === "Escape") closeDrawer(); });

renderHeldout();
renderPaired();
renderCurve();
renderCaseTable();
</script>
</body>
</html>
"""


def main() -> None:
    specs = [
        ("heldout_3b_base", "Qwen2.5-3B Base"),
        ("heldout_3b_sft", "Qwen2.5-3B SFT"),
        ("heldout_3b_grpo1", "Qwen2.5-3B RL Run 1 (flawed reward)"),
        ("heldout_3b_grpo2", "Qwen2.5-3B RL Run 2 (repaired reward)"),
        ("heldout_7b_base_nf4", "Qwen2.5-7B Base (NF4 reference)"),
        ("heldout_7b_sft_nf4", "Qwen2.5-7B SFT (NF4 reference)"),
        ("heldout_7b_base_bf16", "Qwen2.5-7B Base (Modal H100 bf16)"),
        ("heldout_7b_sft_bf16", "Qwen2.5-7B SFT (Modal H100 bf16)"),
        ("heldout_7b_grpo1_bf16", "Qwen2.5-7B RL Run 1 (80 steps, flawed reward)"),
        ("heldout_7b_grpo2_bf16", "Qwen2.5-7B RL Run 2 (120 steps, repaired reward)"),
    ]
    heldout = []
    for key, label in specs:
        p = REPO_ROOT / "results" / "evals" / key / "summary.json"
        if p.exists():
            obj = json.loads(p.read_text(encoding="utf-8"))
            heldout.append({
                "key": key,
                "label": label,
                "greedy": obj["greedy"],
                "sampled": obj.get("sampled") or {},
                "by_case_type": obj["by_case_type"],
            })

    paired = json.loads((REPO_ROOT / "results" / "paired_comparisons.json").read_text(encoding="utf-8"))
    curves = json.loads((REPO_ROOT / "results" / "training_curves.json").read_text(encoding="utf-8"))

    html = (
        HTML_TEMPLATE
        .replace("__HELDOUT_JSON__", json.dumps(heldout))
        .replace("__PAIRED_JSON__", json.dumps(paired))
        .replace("__CURVES_JSON__", json.dumps(curves))
    )
    out_path = REPO_ROOT / "docs" / "index.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes).")


if __name__ == "__main__":
    main()
