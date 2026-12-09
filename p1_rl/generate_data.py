#!/usr/bin/env python3
"""Seeded data generator for Project 1 (SOP revision / clause / violation task).

Contract: p1_rl/TASK_SPEC.md (v1). Standard library only.

Usage:
    python3 p1_rl/generate_data.py --seed 20261121 --out p1_rl/splits
    python3 p1_rl/generate_data.py --seed 20261121 --out p1_rl/splits \
        --hard-negatives 240 --hn-seed 20261123  # writes only train_hardneg.jsonl + hardneg_manifest.json

Determinism: every random stream is a random.Random seeded from a sha256 of the
master seed plus a label (one stream per family, one per item, one per planner).
The global `random` module is never used.
"""
import argparse
import calendar
import datetime as dt
import hashlib
import json
import math
import os
import random
import sys

GEN_VERSION = "1.0.0"
HN_VERSION = "1.0.0"  # hard-negative mode (Stage 5); versioned separately, the default splits never use it
DEFAULT_SEED = 20261121

SPLITS = ["train", "dev", "heldout"]
N_FAMILIES = {"train": 44, "dev": 8, "heldout": 12}
SPLIT_SIZES = {"train": 1800, "dev": 200, "heldout": 300}
N_DEMOS = 620

CASE_TYPES = ["normal_new", "by_date_old", "date_trap", "pending_old", "scope_excluded"]
CASE_MIX = {
    "train": [0.52, 0.28, 0.08, 0.07, 0.05],
    "dev": [0.40, 0.25, 0.20, 0.10, 0.05],
    "heldout": [0.40, 0.25, 0.20, 0.10, 0.05],
}
VIOL_MIX = [0.15, 0.30, 0.30, 0.15, 0.10]  # 0..4 violations
DISAGREE_RATE = 0.66  # spec requires >= 0.60; quota-built so the count is exact
FAMILY_FEATURE_RATES = {"renumbered": 0.30, "early": 0.75, "dropped": 0.50, "newparam": 0.50}

EPS = 1e-9
MAX_PROMPT_CHARS = 6000

# --------------------------------------------------------------------------
# Seeds and small helpers
# --------------------------------------------------------------------------


def derive_seed(*parts):
    h = hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).digest()
    return int.from_bytes(h[:8], "big")


def rng_for(*parts):
    return random.Random(derive_seed(*parts))


def apportion(n, fracs):
    """Largest-remainder allocation of n items over fractions (sums to n exactly)."""
    raw = [n * f for f in fracs]
    base = [int(math.floor(x + 1e-9)) for x in raw]
    rem = n - sum(base)
    order = sorted(range(len(fracs)), key=lambda i: (-(raw[i] - base[i]), i))
    for i in order[:rem]:
        base[i] += 1
    return base


def add_months(d, m):
    y = d.year + (d.month - 1 + m) // 12
    mo = (d.month - 1 + m) % 12 + 1
    return dt.date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))


# --------------------------------------------------------------------------
# Pools
# --------------------------------------------------------------------------

P = {}


def _p(key, name, unit, lo, hi, dec, step, kinds):
    assert abs(round(step * 10 ** dec) - step * 10 ** dec) < 1e-6, key
    assert step / (hi - lo) <= 0.03, key  # needed to fit 7-16% band deltas
    P[key] = dict(key=key, name=name, unit=unit, lo=float(lo), hi=float(hi),
                  dec=dec, step=step, kinds=kinds)


_p("viab", "Viability", "%", 50, 100, 1, 1, ["ge"])
_p("vcc", "Viable cell concentration", "x10^6 cells/mL", 0.2, 6.0, 2, 0.1, ["range", "ge"])
_p("tvc", "Total viable cell count", "x10^9 cells", 0.5, 15, 2, 0.2, ["ge", "range"])
_p("cd3", "CD3+ purity", "%", 60, 100, 1, 1, ["ge"])
_p("car", "CAR+ fraction", "%", 10, 80, 1, 1, ["ge"])
_p("endo", "Endotoxin", "EU/mL", 0, 2, 2, 0.02, ["le"])
_p("bead", "Residual bead count", "beads per 10^6 cells", 0, 800, 0, 10, ["le"])
_p("hold", "Hold time", "h", 0, 48, 1, 1, ["le"])
_p("ptr", "Post-thaw recovery", "%", 40, 100, 1, 1, ["ge"])
_p("ptv", "Post-thaw viability", "%", 50, 100, 1, 1, ["ge"])
_p("fill", "Fill volume", "mL", 15, 75, 1, 0.5, ["range"])
_p("fcv", "Fill volume CV", "%", 0, 15, 1, 0.2, ["le"])
_p("teff", "Transduction efficiency", "%", 10, 90, 1, 1, ["ge"])
_p("moi", "Multiplicity of infection", "TU/cell", 0.5, 10, 1, 0.2, ["range"])
_p("vcn", "Vector copy number", "copies/cell", 0.2, 8, 2, 0.1, ["le"])
_p("fold", "Fold expansion", "fold", 5, 80, 1, 1, ["ge"])
_p("dur", "Culture duration", "h", 24, 240, 0, 4, ["range"])
_p("seed", "Seeding density", "x10^6 cells/mL", 0.1, 2.0, 2, 0.02, ["range"])
_p("gluc", "Glucose", "g/L", 0.5, 5.0, 2, 0.05, ["ge"])
_p("lact", "Lactate concentration", "mmol/L", 2, 40, 1, 1, ["le"])
_p("ph", "pH", "pH units", 6.5, 8.0, 2, 0.02, ["range"])
_p("osm", "Osmolality", "mOsm/kg", 200, 400, 0, 4, ["range"])
_p("dmso", "DMSO concentration", "% v/v", 3, 15, 1, 0.2, ["range"])
_p("rate", "Cooling rate", "degC/min", 0.3, 3.0, 2, 0.05, ["range"])
_p("t2f", "Time from formulation to freeze", "min", 10, 120, 0, 2, ["le"])
_p("dbead", "Bead-to-cell ratio", "beads per cell", 0.5, 5, 2, 0.05, ["range"])
_p("temp", "Incubation temperature", "degC", 34, 40, 1, 0.1, ["range"])
_p("rpm", "Centrifugation force", "x g", 100, 800, 0, 10, ["range"])
_p("ril2", "Residual IL-2", "IU/mL", 0, 100, 1, 2, ["le"])
_p("rdmso", "Residual DMSO", "% v/v", 0, 6, 1, 0.1, ["le"])
_p("rec", "Cell recovery", "%", 40, 100, 1, 1, ["ge"])
_p("bre", "Bead removal efficiency", "%", 70, 100, 1, 0.5, ["ge"])
_p("cd4", "CD4+ fraction", "%", 20, 80, 1, 1, ["range"])
_p("cd8", "CD8+ fraction", "%", 15, 75, 1, 1, ["range"])
_p("transit", "Transit time", "h", 0, 48, 1, 1, ["le"])
_p("rtemp", "Receipt temperature", "degC", 1, 15, 1, 0.2, ["range"])
_p("rbc", "Red cell contamination", "%", 0, 10, 1, 0.2, ["le"])
_p("tnc", "Total nucleated cell count", "x10^9 cells", 1, 40, 1, 0.5, ["ge"])
_p("memory", "Central memory fraction", "%", 5, 60, 1, 1, ["ge"])
_p("pd", "Population doublings", "doublings", 1, 12, 1, 0.2, ["range", "ge"])

# The degree sign is used in rendered text; keep source ASCII-safe.
for _k in ("temp", "rtemp"):
    P[_k]["unit"] = "°C"
P["rate"]["unit"] = "°C/min"

STEPS = [
    dict(key="apheresis", name="Apheresis Intake", clause_name="apheresis intake", prefix="QC",
         titles=["Receipt and Inspection of Apheresis Material", "Apheresis Starting Material Intake",
                 "Incoming Leukapheresis Acceptance"],
         params=["viab", "cd3", "transit", "rtemp", "rbc", "tnc", "hold", "tvc", "vcc"]),
    dict(key="harvest", name="Harvest", clause_name="harvest", prefix="MFG",
         titles=["Cell Harvest and Wash", "Harvest and In-Process Testing", "Harvest of Expanded Cells"],
         params=["viab", "vcc", "tvc", "rec", "hold", "bead", "cd3", "endo", "ph", "rpm", "ril2"]),
    dict(key="expansion", name="Expansion", clause_name="expansion", prefix="MFG",
         titles=["Cell Expansion Culture", "Expansion in Bioreactor Culture", "In-Process Control of Expansion"],
         params=["viab", "seed", "fold", "dur", "gluc", "lact", "ph", "pd", "vcc", "temp"]),
    dict(key="transduction", name="Transduction", clause_name="transduction", prefix="MFG",
         titles=["Viral Vector Transduction", "Transduction of Activated Cells", "Gene Transfer and Transduction Control"],
         params=["teff", "moi", "vcn", "viab", "temp", "seed", "hold", "dur", "cd3", "car"]),
    dict(key="activation", name="T Cell Activation", clause_name="T cell activation", prefix="MFG",
         titles=["T Cell Activation and Selection", "Bead-Based Activation", "Activation of Starting Cells"],
         params=["viab", "cd3", "seed", "dbead", "temp", "dur", "vcc", "ph", "memory"]),
    dict(key="wash", name="Wash and Concentration", clause_name="wash and concentration", prefix="CT",
         titles=["Cell Wash and Concentration", "Automated Wash and Volume Reduction", "Wash Step Control"],
         params=["rec", "viab", "rdmso", "rpm", "vcc", "ril2", "osm", "hold", "ph"]),
    dict(key="beadremoval", name="Bead Removal", clause_name="bead removal", prefix="CT",
         titles=["Magnetic Bead Removal", "Debeading of Activated Cells", "Bead Removal and Recovery"],
         params=["bead", "bre", "viab", "rec", "hold", "vcc", "tvc", "endo", "rpm"]),
    dict(key="formulation", name="Formulation", clause_name="formulation", prefix="MFG",
         titles=["Drug Product Formulation", "Formulation in Cryomedium", "Final Formulation and Dilution"],
         params=["vcc", "viab", "dmso", "osm", "ph", "tvc", "hold", "endo", "t2f"]),
    dict(key="cryo", name="Cryopreservation", clause_name="cryopreservation", prefix="CT",
         titles=["Controlled-Rate Cryopreservation", "Cryopreservation and Storage Transfer", "Freezing of Drug Product"],
         params=["dmso", "rate", "t2f", "hold", "viab", "vcc", "fill", "ptv", "ptr"]),
    dict(key="fillfinish", name="Fill-Finish", clause_name="fill-finish", prefix="MFG",
         titles=["Aseptic Fill and Finish", "Bag and Vial Filling", "Fill-Finish Operations"],
         params=["fill", "fcv", "vcc", "tvc", "hold", "endo", "viab", "ph", "t2f"]),
    dict(key="release", name="Release Testing", clause_name="release testing", prefix="QC",
         titles=["Lot Release Testing", "Drug Product Release Specifications", "Release Testing of Final Product"],
         params=["viab", "cd3", "car", "endo", "vcn", "ptv", "ptr", "cd4", "cd8", "bead", "memory"]),
    dict(key="postthaw", name="Post-Thaw Testing", clause_name="post-thaw testing", prefix="QC",
         titles=["Post-Thaw Characterization", "Thaw Recovery Testing", "Post-Thaw Quality Control"],
         params=["ptv", "ptr", "vcc", "cd3", "car", "viab", "cd4", "cd8", "endo", "memory"]),
]
STEP_BY_KEY = {s["key"]: s for s in STEPS}
for _s in STEPS:
    assert len(_s["params"]) >= 8 and len(set(_s["params"])) == len(_s["params"])
    assert len({P[k]["name"] for k in _s["params"]}) == len(_s["params"])

PRODUCT_PHRASES = [
    "Autologous CAR-T Cells", "Transduced T Cells", "TCR-T Cell Product", "Autologous T Cell Drug Product",
    "CAR-NK Cells", "Tumor-Infiltrating Lymphocytes", "Allogeneic T Cell Product", "Gene-Modified T Cells",
]

STEM_PREFIXES = ["CT", "TC", "NK", "BC", "GD", "HE", "MS", "LV", "AB", "TL"]

DISTRACTORS = [
    dict(name="Ambient humidity", unit="%RH", lo=20, hi=70, dec=0),
    dict(name="Room temperature", unit="°C", lo=17, hi=25, dec=1),
    dict(name="Differential pressure", unit="Pa", lo=5, hi=25, dec=0),
    dict(name="Cleanroom particle count", unit="particles/m3", lo=100, hi=3000, dec=0),
    dict(name="Equipment run time", unit="min", lo=20, hi=240, dec=0),
    dict(name="Media age", unit="days", lo=1, hi=21, dec=0),
    dict(name="Centrifuge rotor temperature", unit="°C", lo=2, hi=12, dec=1),
    dict(name="Incubator door openings", unit="count", lo=0, hi=12, dec=0),
    dict(name="Sample volume", unit="mL", lo=0.5, hi=5, dec=1),
    dict(name="Process duration", unit="min", lo=30, hi=360, dec=0),
]

FILLERS = {
    "Purpose": [
        "This procedure defines the controls and acceptance limits applied during {step} of the cell therapy manufacturing process.",
        "The purpose of this procedure is to describe how {step} is verified against defined limits before material moves to the next process step.",
        "This document sets out the requirements for {step} and the limits that in-process results must meet.",
        "This SOP describes the controls applied at {step} and the criteria used to decide whether a batch may proceed.",
    ],
    "Responsibilities": [
        "The production operator performs {step} and records all results in the batch record. The shift supervisor reviews the record before the batch proceeds.",
        "Quality assurance reviews completed batch records and approves any deviation before material is moved to the next step.",
        "Operators trained on this procedure carry out {step}. A second trained person verifies critical entries.",
        "The manufacturing lead is responsible for ensuring that {step} is carried out as written and that results are recorded on the day.",
    ],
    "Materials and Equipment": [
        "All operations are performed in a Grade B cleanroom, using closed systems where possible. Equipment must be within its calibration interval.",
        "Use only qualified equipment and reagents released by quality control. Record lot numbers and expiry dates in the batch record.",
        "Work is carried out in a biosafety cabinet or closed system. Single-use contact materials are discarded after each batch.",
        "Equipment used for {step} must be clean, labelled and logged before use. Do not use items past their calibration due date.",
    ],
    "Documentation": [
        "Entries are made in indelible ink, dated and initialed by the operator. Corrections are made with a single line strike-through.",
        "All results are entered in the batch record at the time of measurement. Attach printouts to the record where the instrument provides them.",
        "The batch record is reviewed by a second person before it is signed. Missing entries are reported to quality assurance.",
        "Raw data from instruments are retained with the batch record and filed according to the document control procedure.",
    ],
    "Deviations": [
        "Any result outside the limits in this procedure is a deviation and must be reported to quality assurance before further processing.",
        "Unexpected events during {step} are recorded and assessed by quality assurance. Processing continues only after approval.",
        "Operators must stop and notify the supervisor when a result cannot be explained. Quality assurance decides on disposition.",
        "Deviations are raised on the same day and investigated under the deviation management procedure.",
    ],
    "Safety": [
        "Handle all human-derived material as potentially infectious and follow universal precautions. Wear the gowning required for the room grade.",
        "Operators wear appropriate protective equipment. Spills are cleaned immediately according to the site biosafety procedure.",
        "Personnel must be trained on biosafety before handling patient material. Report any exposure to the shift supervisor.",
        "Dispose of biological waste in the marked containers. Cryogenic materials require insulated gloves and a face shield.",
    ],
}

SUBCLAUSES = [
    ("Sampling", "A representative sample is taken after gentle mixing and processed within 30 minutes of collection."),
    ("Equipment checks", "Confirm that balances, pipettes and the cell counter are within their calibration interval before testing."),
    ("Record review", "A second operator verifies each entry against the source printout before the record is signed."),
    ("Cell counting", "Counts are performed in duplicate and the mean is entered in the record."),
    ("Sample labelling", "Label every sample with batch ID, product code and time of collection."),
    ("Reagent use", "Use only reagent lots released by quality control and within their expiry date."),
    ("Environmental checks", "Confirm that room pressure and temperature readings are within the daily log limits before starting."),
    ("Timing", "Start the clock at the end of the previous step and note the time in the record."),
]

OPERATORS = ["AK", "BL", "CM", "DR", "EJ", "FS", "GT", "HN", "IV", "JW", "KP", "LO", "MD", "NH", "OQ",
             "PB", "QR", "RS", "SY", "TZ", "UC", "VK", "WM", "XD", "YL", "ZE", "JK", "MT", "RP", "AS"]

SYSTEM_PROMPT = (
    "You are a quality assurance reviewer at a cell therapy manufacturer. You are given two revisions of a "
    "Standard Operating Procedure (SOP), labelled Document A and Document B, and one batch record.\n\n"
    "Your tasks:\n"
    "1. Name the governing revision for the batch record.\n"
    "2. Cite the clause that holds the acceptance limits for the record's process step, numbered as it appears "
    "in the governing revision.\n"
    "3. Flag every parameter in the batch record whose measured value breaks the limits in that clause. "
    "Parameters that have no limit in the governing clause are never flagged.\n\n"
    "Governing-revision rule: The governing revision is the most recent revision that (1) lists the record's "
    "product code in its §1 Scope and (2) is in force on the record's execution date. A revision is in force "
    "from its Effective date, except that for product codes it lists under \"Mandatory early adoption\" it is in "
    "force from its Approved date.\n\n"
    "First write brief reasoning (a few sentences). Then end your reply with exactly one answer block in this "
    "format:\n"
    "<answer>\n"
    "{\"governing_revision\": \"Rev NN\", \"clause\": \"X.Y\", \"flags\": [\"Parameter name\", \"Parameter name\"]}\n"
    "</answer>\n"
    "\"flags\" holds the exact parameter names from the batch record table; use an empty list if no value "
    "breaks the limits."
)

# --------------------------------------------------------------------------
# Bounds
# --------------------------------------------------------------------------

# Where (as a fraction of the plausible range above its low end) each kind of edge may sit.
INTERVALS = {("ge", "lo"): (0.25, 0.70), ("le", "hi"): (0.30, 0.75),
             ("range", "lo"): (0.25, 0.45), ("range", "hi"): (0.55, 0.75)}
KIND_EDGES = {"ge": ["lo"], "le": ["hi"], "range": ["lo", "hi"]}
BAND_MIN, BAND_MAX = 0.07, 0.16  # revision-to-revision edge shift, fraction of range


def _quant(p, x):
    return round(round(x / p["step"]) * p["step"], p["dec"])


def _fv(p, f):
    return p["lo"] + f * (p["hi"] - p["lo"])


def build_param_bounds(r, p, kind, changes):
    """Return (old, new) bounds dicts {"lo":..,"hi":..}. `changes` maps edge -> 'tighten'|'loosen'."""
    old = {"lo": None, "hi": None}
    new = {"lo": None, "hi": None}
    R = p["hi"] - p["lo"]
    for edge in KIND_EDGES[kind]:
        a, b = (_fv(p, f) for f in INTERVALS[(kind, edge)])
        if edge in changes:
            sign = 1 if (changes[edge] == "tighten") == (edge == "lo") else -1
            kmin = math.ceil(BAND_MIN * R / p["step"] - 1e-9)
            kmax = math.floor(BAND_MAX * R / p["step"] + 1e-9)
            delta = r.randint(kmin, kmax) * p["step"]
            lo_o, hi_o = (a, b - delta) if sign > 0 else (a + delta, b)
            assert hi_o >= lo_o, (p["key"], kind, edge)
            o = _quant(p, r.uniform(lo_o, hi_o))
            n = _quant(p, o + sign * delta)
            old[edge], new[edge] = o, n
        else:
            o = _quant(p, r.uniform(a, b))
            old[edge] = new[edge] = o
    return old, dict(new)


def single_bounds(r, p, kind):
    out = {"lo": None, "hi": None}
    for edge in KIND_EDGES[kind]:
        a, b = (_fv(p, f) for f in INTERVALS[(kind, edge)])
        out[edge] = _quant(p, r.uniform(a, b))
    return out


def bound_text(p, b):
    d = p["dec"]
    f = lambda x: f"{x:.{d}f}"
    if b["lo"] is not None and b["hi"] is not None:
        return f"{f(b['lo'])} – {f(b['hi'])} {p['unit']}"
    if b["lo"] is not None:
        return f"≥ {f(b['lo'])} {p['unit']}"
    return f"≤ {f(b['hi'])} {p['unit']}"


def eval_status(b, x):
    """('pass'|'fail', violated_edge, miss_distance)."""
    if b["lo"] is not None and x < b["lo"]:
        return "fail", "lo", b["lo"] - x
    if b["hi"] is not None and x > b["hi"]:
        return "fail", "hi", x - b["hi"]
    return "pass", None, 0.0


def edge_values(b):
    return [e for e in (b["lo"], b["hi"]) if e is not None]


# --------------------------------------------------------------------------
# Families
# --------------------------------------------------------------------------


def governing_revision(family, product_code, exec_date):
    """The spec's rule: most recent revision that lists the code and is in force on exec_date."""
    best = None
    for rev in family["revisions"]:
        if product_code not in rev["scope"]:
            continue
        start = rev["approved"] if product_code in rev["early_adoption"] else rev["effective"]
        if exec_date >= start and (best is None or rev["num"] > best["num"]):
            best = rev
    if best is None:
        raise ValueError(f"no revision governs {product_code} on {exec_date}")
    return best


def classify_case(family, product_code, exec_date):
    """Case type implied by the structured data (independent of how the item was constructed)."""
    old, new = family["revisions"]
    gov = governing_revision(family, product_code, exec_date)
    if gov is new:
        return "normal_new" if exec_date >= new["effective"] else "date_trap"
    if exec_date < new["approved"]:
        return "by_date_old"
    if exec_date < new["effective"]:
        return "pending_old"
    return "scope_excluded"


def build_families(master_seed):
    """All 64 families, deterministic in master_seed. Returns a list ordered by family index."""
    total = sum(N_FAMILIES.values())
    r = rng_for(master_seed, "families", "global")
    order = list(range(total))
    r.shuffle(order)
    split_of, pos = {}, 0
    for s in SPLITS:
        for i in order[pos:pos + N_FAMILIES[s]]:
            split_of[i] = s
        pos += N_FAMILIES[s]
    stems = r.sample([f"{p}{n}" for p in STEM_PREFIXES for n in range(10, 100)], total)
    nums = r.sample(range(100, 9900), 2 * total)
    step_keys = [STEPS[i % len(STEPS)]["key"] for i in range(total)]
    r.shuffle(step_keys)
    feats = {i: {} for i in range(total)}
    for s in SPLITS:
        idx = [i for i in range(total) if split_of[i] == s]
        for feat, rate in FAMILY_FEATURE_RATES.items():
            k = int(round(rate * len(idx)))
            flags = [True] * k + [False] * (len(idx) - k)
            r.shuffle(flags)
            for i, fl in zip(idx, flags):
                feats[i][feat] = fl
    fams = []
    for i in range(total):
        spec = dict(feats[i], split=split_of[i], step_key=step_keys[i], stem=stems[i],
                    sop_num=nums[i], moved_num=nums[total + i])
        fams.append(build_family(master_seed, i, spec))
    return fams


def build_family(master_seed, i, spec):
    r = rng_for(master_seed, "family", i)
    step = STEP_BY_KEY[spec["step_key"]]
    fid = f"F{i + 1:03d}"
    sop_id = f"SOP-{step['prefix']}-{spec['sop_num']:04d}"
    moved_sop = f"SOP-CT-{spec['moved_num']:04d}"
    title = f"{r.choice(step['titles'])} for {r.choice(PRODUCT_PHRASES)}"

    ncodes = r.randint(3, 5)
    letters = sorted(r.sample(list("ABCDEFGH"), ncodes))
    codes = [f"{spec['stem']}-{l}" for l in letters]
    dropped = [r.choice(codes)] if spec["dropped"] else []
    scope_new = [c for c in codes if c not in dropped]
    ea = []
    if spec["early"]:
        ea = sorted(r.sample(scope_new, r.randint(1, min(2, len(scope_new) - 1))))

    # --- parameters ---
    add_new = spec["newparam"]
    n_old = r.randint(4, 6 if add_new else 7)
    keys = r.sample(step["params"], n_old + (1 if add_new else 0))
    shared = keys[:n_old]
    pdefs, kinds = {}, {}
    for k in keys:
        kinds[k] = r.choice(P[k]["kinds"])
        pdefs[P[k]["name"]] = dict(P[k], kind=kinds[k])
    n_changed = r.randint(2, min(4, n_old))
    changed = r.sample(shared, n_changed)
    dirs = ["tighten", "loosen"] + [r.choice(["tighten", "loosen"]) for _ in range(n_changed - 2)]
    old_bounds, new_bounds = {}, {}
    for k in shared:
        p = P[k]
        changes = {}
        if k in changed:
            d = dirs[changed.index(k)]
            if kinds[k] == "range":
                edge = r.choice(["lo", "hi"])
                changes[edge] = d
                if r.random() < 0.25:
                    other = "hi" if edge == "lo" else "lo"
                    changes[other] = r.choice(["tighten", "loosen"])
            else:
                changes[KIND_EDGES[kinds[k]][0]] = d
        o, n = build_param_bounds(r, p, kinds[k], changes)
        old_bounds[p["name"]], new_bounds[p["name"]] = o, n
    old_params = [P[k]["name"] for k in shared]
    new_params = list(old_params)
    if add_new:
        k = keys[n_old]
        new_bounds[P[k]["name"]] = single_bounds(r, P[k], kinds[k])
        new_params.insert(r.randint(0, len(new_params)), P[k]["name"])
    n_diff = sum(1 for nm in old_params if old_bounds[nm] != new_bounds[nm])
    assert n_diff >= 2

    # --- distractors (no limit in either revision) ---
    used = {nm for nm in new_params}
    dpool = [d for d in DISTRACTORS if d["name"] not in used]
    distractors = [dict(d) for d in r.sample(dpool, 4)]

    # --- dates ---
    e_old = dt.date(2018, 1, 1) + dt.timedelta(days=r.randint(0, (dt.date(2022, 6, 30) - dt.date(2018, 1, 1)).days))
    a_old = e_old - dt.timedelta(days=r.randint(10, 40))
    e_new = add_months(e_old, r.randint(6, 29)) + dt.timedelta(days=r.randint(0, 27))
    a_new = e_new - dt.timedelta(days=r.randint(10, 40))
    rev_old_num = r.randint(2, 18)

    # --- prose and clause numbers ---
    nf = r.choice([2, 3])
    sec_titles = r.sample(list(FILLERS.keys()), nf)
    var_old = {t: r.randrange(len(FILLERS[t])) for t in sec_titles}
    var_new = {}
    for t in sec_titles:
        if r.random() < 0.55:
            var_new[t] = var_old[t]
        else:
            var_new[t] = r.choice([v for v in range(len(FILLERS[t])) if v != var_old[t]])
    X = nf + 2
    y_old = r.choice([2, 3])
    y_new = y_old
    renumbered = bool(spec["renumbered"])
    if renumbered:
        y_new = 3 if y_old == 2 else r.choice([2, 4])
    subs = r.sample(SUBCLAUSES, 4)

    def mk_rev(num, approved, effective, scope, early, dropped_codes, params, bounds, y, var):
        return dict(num=num, label=f"Rev {num:02d}", approved=approved, effective=effective,
                    scope=list(scope), early_adoption=list(early), dropped=list(dropped_codes),
                    params=list(params), bounds=bounds, clause=f"{X}.{y}",
                    sections=[(t, var[t]) for t in sec_titles], subclauses=subs[:y - 1])

    rev_old = mk_rev(rev_old_num, a_old, e_old, codes, [], [], old_params, old_bounds, y_old, var_old)
    rev_new = mk_rev(rev_old_num + 1, a_new, e_new, scope_new, ea, dropped, new_params, new_bounds, y_new, var_new)
    return dict(
        family_id=fid, split=spec["split"], sop_id=sop_id, title=title, step=step["name"],
        step_key=step["key"], clause_name=step["clause_name"], codes=codes, dropped=dropped,
        moved_sop=moved_sop, early_adoption=ea, renumbered=renumbered, param_defs=pdefs,
        distractors=distractors, revisions=[rev_old, rev_new],
    )


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------


def render_revision(fam, rev):
    L = [f"{fam['sop_id']}: {fam['title']}",
         f"Revision: {rev['label']}",
         f"Approved: {rev['approved'].isoformat()}",
         f"Effective: {rev['effective'].isoformat()}",
         "",
         "§1 Scope",
         "This procedure applies to product codes: " + ", ".join(rev["scope"])]
    if rev["early_adoption"]:
        L.append("Mandatory early adoption from approval date: " + ", ".join(rev["early_adoption"]))
    for code in rev["dropped"]:
        L.append(f"Product code {code} is no longer covered by this SOP and is now managed under {fam['moved_sop']}.")
    for n, (title, vi) in enumerate(rev["sections"], start=2):
        L += ["", f"§{n} {title}", FILLERS[title][vi].format(step=fam["clause_name"])]
    X = rev["clause"].split(".")[0]
    L += ["", f"§{X} Process Controls"]
    for j, (t, txt) in enumerate(rev["subclauses"], start=1):
        L.append(f"§{X}.{j} {t}: {txt}")
    L.append(f"§{rev['clause']} Acceptance limits for {fam['clause_name']}")
    for nm in rev["params"]:
        L.append(f"{nm}: {bound_text(fam['param_defs'][nm], rev['bounds'][nm])}")
    return "\n".join(L)


def fmt_val(dec, x):
    return f"{x:.{dec}f}"


def render_record(fam, batch_id, code, d, operator, rows):
    """rows: list of (name, unit, dec, value)"""
    L = [f"Batch ID: {batch_id}",
         f"Product code: {code}",
         f"Execution date: {d.isoformat()}",
         f"Process step: {fam['step']}",
         f"Operator initials: {operator}",
         "Measured values:"]
    for nm, unit, dec, x in rows:
        L.append(f"{nm} | {fmt_val(dec, x)} {unit}")
    return "\n".join(L)


# --------------------------------------------------------------------------
# Value sampling
# --------------------------------------------------------------------------


def sample_value(r, pdef, gb, ob, want, mode, band=None):
    """Draw one printed value for a parameter.

    gb/ob: bounds in the governing / other revision (ob is None if the parameter is not in the other one).
    want: 'pass' or 'fail' under gb.  mode: 'band' (must flip between revisions; sample inside `band`),
    'noband' (must not flip), 'free'.
    """
    R = pdef["hi"] - pdef["lo"]
    margin = 0.01 * R
    clear = edge_values(gb) + (edge_values(ob) if ob is not None else [])
    for _ in range(20000):
        if mode == "band":
            x = r.uniform(band[0], band[1])
        elif want == "fail":
            edge, e = r.choice([(k, gb[k]) for k in ("lo", "hi") if gb[k] is not None])
            dist = r.uniform(0.02 * R, 0.25 * R)
            x = e - dist if edge == "lo" else e + dist
        else:
            a = gb["lo"] if gb["lo"] is not None else pdef["lo"]
            b = gb["hi"] if gb["hi"] is not None else pdef["hi"]
            x = r.uniform(a, b)
        x = round(x, pdef["dec"])
        if any(abs(x - e) < margin + EPS for e in clear):
            continue
        st, _edge, miss = eval_status(gb, x)
        if st != want:
            continue
        if want == "fail" and not (0.02 * R + EPS <= miss <= 0.25 * R - EPS):
            continue
        if ob is not None:
            so = eval_status(ob, x)[0]
            if mode == "band" and so == st:
                continue
            if mode == "noband" and so != st:
                continue
        return x
    raise RuntimeError(f"could not sample value for {pdef['name']} want={want} mode={mode}")


NEAR_TRIES = 400


def sample_value_near(r, pdef, gb, ob, want, mode):
    """Hard-negative sampler (HN v1): draw a value near an edge of the governing bounds, or return None.

    want='fail': misses a governing edge by more than 1% and at most 5% of R = pdef hi - lo.
    want='pass': sits inside the governing bounds, more than 1% and at most 5% of R from some governing edge.
    The normal sampler's other rules still hold: the printed value is more than 1% of R from every edge of
    either revision, and mode 'noband' means the status must not flip between revisions.
    Returns None if no admissible value is found in NEAR_TRIES draws (the caller falls back to sample_value).
    Never called for 'band' parameters (those are placed by the band, not near an edge).
    """
    assert mode in ("noband", "free") and want in ("pass", "fail")
    R = pdef["hi"] - pdef["lo"]
    lo_m, hi_m = 0.01 * R, 0.05 * R
    gedges = [(k, gb[k]) for k in ("lo", "hi") if gb[k] is not None]
    clear = edge_values(gb) + (edge_values(ob) if ob is not None else [])
    for _ in range(NEAR_TRIES):
        edge, e = r.choice(gedges)
        dist = r.uniform(lo_m, hi_m)
        outward = -1 if edge == "lo" else 1
        x = e + (outward if want == "fail" else -outward) * dist
        x = round(x, pdef["dec"])
        if any(abs(x - c) < lo_m + EPS for c in clear):
            continue
        st, _edge, miss = eval_status(gb, x)
        if st != want:
            continue
        if want == "fail":
            if not (lo_m + EPS < miss <= hi_m + EPS):
                continue
        else:
            inside = min(abs(x - c) for _k, c in gedges)
            if not (lo_m + EPS < inside <= hi_m + EPS):
                continue
        if ob is not None and mode == "noband" and eval_status(ob, x)[0] != st:
            continue
        return x
    return None


def band_candidates(fam, gov, oth):
    """(param, interval, outcome) for every edge whose position differs between the revisions.

    outcome is what a value inside the band does under the *governing* revision: 'fail' if the governing
    revision is the stricter one on that edge, else 'pass'.
    """
    out = []
    for nm in gov["params"]:
        if nm not in oth["bounds"]:
            continue
        g, o = gov["bounds"][nm], oth["bounds"][nm]
        for edge in ("lo", "hi"):
            if g[edge] is None or g[edge] == o[edge]:
                continue
            iv = (min(g[edge], o[edge]), max(g[edge], o[edge]))
            stricter = g[edge] > o[edge] if edge == "lo" else g[edge] < o[edge]
            out.append((nm, iv, "fail" if stricter else "pass"))
    return out


# --------------------------------------------------------------------------
# Items
# --------------------------------------------------------------------------


def pick_code_and_date(r, fam, case):
    old, new = fam["revisions"]
    if case == "normal_new":
        code = r.choice(new["scope"])
    elif case == "by_date_old":
        code = r.choice(old["scope"])
    elif case == "date_trap":
        code = r.choice(new["early_adoption"])
    elif case == "pending_old":
        code = r.choice([c for c in new["scope"] if c not in new["early_adoption"]])
    elif case == "scope_excluded":
        code = r.choice(new["dropped"])
    else:
        raise ValueError(case)
    if case in ("normal_new", "scope_excluded"):
        off = r.randint(1, 14) if r.random() < 0.25 else r.randint(1, 420)
        d = new["effective"] + dt.timedelta(days=off)
    elif case == "by_date_old":
        hi = new["approved"] - dt.timedelta(days=1)
        if r.random() < 0.3:
            d = max(old["effective"], hi - dt.timedelta(days=r.randint(0, 13)))
        else:
            d = old["effective"] + dt.timedelta(days=r.randint(0, (hi - old["effective"]).days))
    else:  # date_trap, pending_old: 0-30 days after approval, still before effective
        gap = (new["effective"] - new["approved"]).days
        d = new["approved"] + dt.timedelta(days=r.randint(0, min(30, gap - 1)))
    return code, d


HN_KINDS = ["early_after_approval", "pending_after_approval", "early_before_approval"]
HN_CASE = {"early_after_approval": "date_trap", "pending_after_approval": "pending_old",
           "early_before_approval": "by_date_old"}
HN_FRACS = [0.50, 0.25, 0.25]
HN_DEFAULT_N = 240
HN_WINDOW_DAYS = 10


def pick_code_and_date_hn(r, fam, kind):
    """HN v1 code and execution date for one hard-negative kind (all near the new revision's approval date)."""
    old, new = fam["revisions"]
    early = new["early_adoption"]
    if kind == "pending_after_approval":
        code = r.choice([c for c in new["scope"] if c not in early])
    else:
        code = r.choice(early)
    if kind == "early_before_approval":
        hi = new["approved"] - dt.timedelta(days=1)
        lo = max(new["approved"] - dt.timedelta(days=HN_WINDOW_DAYS), old["effective"])
        d = lo + dt.timedelta(days=r.randint(0, (hi - lo).days))
    else:
        gap = (new["effective"] - new["approved"]).days
        d = new["approved"] + dt.timedelta(days=r.randint(0, min(HN_WINDOW_DAYS, gap - 1)))
    return code, d


def make_item(fam, split, idx, case, n_viol, want_band, a_is_newer, item_seed, id_label, hn=None):
    """`hn` (None for every normal split) is {"kind", "near_limit", "hn_seed"} and switches on HN v1 behaviour:
    the code/date come from pick_code_and_date_hn and, if near_limit, non-band parameters are sampled near a
    governing edge. With hn=None the code path and RNG order are exactly those of GEN_VERSION 1.0.0."""
    r = random.Random(item_seed)
    old, new = fam["revisions"]
    if hn is None:
        code, d = pick_code_and_date(r, fam, case)
    else:
        assert HN_CASE[hn["kind"]] == case
        code, d = pick_code_and_date_hn(r, fam, hn["kind"])
    gov = governing_revision(fam, code, d)
    oth = old if gov is new else new
    assert classify_case(fam, code, d) == case, (fam["family_id"], case, code, d)
    assert gov is (old if case in ("by_date_old", "pending_old", "scope_excluded") else new)
    pdefs = fam["param_defs"]
    names = list(gov["params"])
    n = len(names)
    assert 0 <= n_viol <= n

    # --- decide per-parameter targets ---
    want = {nm: None for nm in names}
    bands = {}
    if want_band:
        cands = [c for c in band_candidates(fam, gov, oth)
                 if (c[2] == "fail" and n_viol >= 1) or (c[2] == "pass" and n - n_viol >= 1)]
        assert cands, (fam["family_id"], case, n_viol)
        nm, iv, outcome = r.choice(cands)
        bands[nm] = iv
        want[nm] = outcome
        if r.random() < 0.2:  # sometimes a second flipping parameter
            nf_ = sum(1 for v in want.values() if v == "fail")
            np_ = sum(1 for v in want.values() if v == "pass")
            more = [c for c in band_candidates(fam, gov, oth) if c[0] not in bands
                    and ((c[2] == "fail" and nf_ + 1 <= n_viol) or (c[2] == "pass" and np_ + 1 <= n - n_viol))]
            if more:
                nm2, iv2, out2 = r.choice(more)
                bands[nm2] = iv2
                want[nm2] = out2
    n_forced_fail = sum(1 for v in want.values() if v == "fail")
    rest = [nm for nm in names if want[nm] is None]
    fail_rest = set(r.sample(rest, n_viol - n_forced_fail))
    for nm in rest:
        want[nm] = "fail" if nm in fail_rest else "pass"

    # --- sample values ---
    values = {}
    near_names = []
    for nm in names:
        gb = gov["bounds"][nm]
        ob = oth["bounds"].get(nm)
        if nm in bands:
            values[nm] = sample_value(r, pdefs[nm], gb, ob, want[nm], "band", bands[nm])
        else:
            mode = "free" if want_band else "noband"
            x = None
            if hn is not None and hn["near_limit"]:
                x = sample_value_near(r, pdefs[nm], gb, ob, want[nm], mode)
                if x is not None:
                    near_names.append(nm)
            if x is None:  # normal sampler (always, outside near-limit hard negatives; deterministic fallback)
                x = sample_value(r, pdefs[nm], gb, ob, want[nm], mode)
            values[nm] = x

    # --- ground truth from the printed values ---
    violations, disagreement = [], []
    for nm in names:
        st = eval_status(gov["bounds"][nm], values[nm])[0]
        if st == "fail":
            violations.append(nm)
        ob = oth["bounds"].get(nm)
        if ob is not None and eval_status(ob, values[nm])[0] != st:
            disagreement.append(nm)
    assert len(violations) == n_viol
    assert bool(disagreement) == bool(want_band)

    # --- record table ---
    rows = [(nm, pdefs[nm]["unit"], pdefs[nm]["dec"], values[nm]) for nm in names]
    for dd in r.sample(fam["distractors"], r.randint(1, 2)):
        x = round(r.uniform(dd["lo"], dd["hi"]), dd["dec"])
        rows.append((dd["name"], dd["unit"], dd["dec"], x))
    r.shuffle(rows)
    batch_id = f"BR-{d:%y%m%d}-{r.randint(10000, 99999)}"
    operator = r.choice(OPERATORS)
    record = render_record(fam, batch_id, code, d, operator, rows)

    new_text, old_text = render_revision(fam, new), render_revision(fam, old)
    doc_a, doc_b = (new_text, old_text) if a_is_newer else (old_text, new_text)
    user = f"=== SOP DOCUMENT A ===\n{doc_a}\n\n=== SOP DOCUMENT B ===\n{doc_b}\n\n=== BATCH RECORD ===\n{record}"
    prompt = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]
    assert sum(len(m["content"]) for m in prompt) <= MAX_PROMPT_CHARS

    item = {
        "id": f"p1-{id_label}-{idx:06d}",
        "split": split,
        "family_id": fam["family_id"],
        "sop_id": fam["sop_id"],
        "case_type": case,
        "prompt": prompt,
        "truth": {
            "governing_revision": gov["label"],
            "clause": gov["clause"],
            "violations": violations,
            "record_parameters": [row[0] for row in rows],
            "disagreement_parameters": disagreement,
        },
        "meta": {
            "product_code": code,
            "execution_date": d.isoformat(),
            "renumbered": fam["renumbered"],
            "doc_a_is_newer": bool(a_is_newer),
            "n_violations": n_viol,
            "gen_version": GEN_VERSION,
            "item_seed": item_seed,
        },
    }
    if hn is not None:
        item["meta"].update({
            "hn_version": HN_VERSION,
            "hn_seed": hn["hn_seed"],
            "hn_kind": hn["kind"],
            "near_limit": bool(hn["near_limit"]),
            "near_limit_params": [nm for nm in names if nm in near_names],
        })
    aux = dict(fam=fam, gov=gov, code=code, date=d, values=values, case=case,
               n_near_eligible=len([nm for nm in names if nm not in bands]))
    return item, aux


# --------------------------------------------------------------------------
# Split planning
# --------------------------------------------------------------------------


def _eligible(fam, case):
    new = fam["revisions"][1]
    if case == "date_trap":
        return bool(new["early_adoption"])
    if case == "scope_excluded":
        return bool(new["dropped"])
    if case == "pending_old":
        return any(c not in new["early_adoption"] for c in new["scope"])
    return True


def _assign_ab(cases, r):
    out = [None] * len(cases)
    balance = 0  # (#True - #False) so far
    for c in CASE_TYPES:
        idxs = [i for i, x in enumerate(cases) if x == c]
        r.shuffle(idxs)
        vals = [True] * (len(idxs) // 2) + [False] * (len(idxs) // 2)
        if len(idxs) % 2:
            extra = balance <= 0
            vals.append(extra)
            balance += 1 if extra else -1
        r.shuffle(vals)
        for i, v in zip(idxs, vals):
            out[i] = v
    return out


def plan_items(seed_parts, fams, case_counts, n_flag):
    n = sum(case_counts)
    r = rng_for(*seed_parts, "plan")
    cases = [c for c, k in zip(CASE_TYPES, case_counts) for _ in range(k)]
    r.shuffle(cases)
    v_counts = apportion(n, VIOL_MIX)
    vs = [v for v, k in enumerate(v_counts) for _ in range(k)]
    r.shuffle(vs)
    flags = [True] * n_flag + [False] * (n - n_flag)
    r.shuffle(flags)
    ab = _assign_ab(cases, r)
    load = {f["family_id"]: 0 for f in fams}
    plan = []
    for i, case in enumerate(cases):
        elig = [f for f in fams if _eligible(f, case)]
        m = min(load[f["family_id"]] for f in elig)
        fam = r.choice([f for f in elig if load[f["family_id"]] == m])
        load[fam["family_id"]] += 1
        plan.append(dict(fam=fam, case=case, v=vs[i], flag=flags[i], a_newer=ab[i]))
    return plan


def build_items(seed_parts, split, id_label, fams, case_counts, n_flag):
    plan = plan_items(seed_parts, fams, case_counts, n_flag)
    items, auxs = [], []
    for idx, p in enumerate(plan):
        item_seed = derive_seed(*seed_parts, "item", idx) % (2 ** 31)
        item, aux = make_item(p["fam"], split, idx, p["case"], p["v"], p["flag"], p["a_newer"], item_seed, id_label)
        items.append(item)
        auxs.append(aux)
    return items, auxs


# --------------------------------------------------------------------------
# Demonstrations
# --------------------------------------------------------------------------


def build_trace(item, aux):
    fam, gov, code, d, case = aux["fam"], aux["gov"], aux["code"], aux["date"], aux["case"]
    old, new = fam["revisions"]
    nl, ol = new["label"], old["label"]
    truth = item["truth"]
    viol = truth["violations"]
    merged = len(viol) == 4
    subj = f"Product {code} was executed on {d.isoformat()}, which" if merged else "The execution date"
    if case == "normal_new":
        why = f"{subj} is after the {nl} effective date of {new['effective']} and {code} is listed in its scope, so {nl} governs"
    elif case == "by_date_old":
        why = f"{subj} is before the {nl} approval date of {new['approved']}, so {ol}, in force since {old['effective']}, governs"
    elif case == "date_trap":
        why = (f"{subj} falls between the {nl} approval date of {new['approved']} and its effective date of "
               f"{new['effective']}, but {code} is under its mandatory early adoption line, so {nl} is already in force and governs")
    elif case == "pending_old":
        why = (f"{subj} falls between the {nl} approval date of {new['approved']} and its effective date of "
               f"{new['effective']}, and {code} is not under its early adoption line, so {ol} still governs")
    else:
        why = f"{subj} is after the {nl} effective date of {new['effective']}, but its scope drops {code} and moves it to {fam['moved_sop']}, so {ol} governs"
    sents = []
    if not merged:
        sents.append(f"Product {code} was executed on {d.isoformat()}.")
    sents.append(why + ".")
    sents.append(f"The acceptance limits for {fam['clause_name']} are in clause {gov['clause']} of {gov['label']}.")
    if viol:
        for nm in viol:
            pdef = fam["param_defs"][nm]
            x = aux["values"][nm]
            b = gov["bounds"][nm]
            st, edge, _ = eval_status(b, x)
            val = f"{fmt_val(pdef['dec'], x)} {pdef['unit']}"
            if edge == "lo":
                sents.append(f"{nm} is {val}, below the {gov['label']} minimum of {fmt_val(pdef['dec'], b['lo'])} {pdef['unit']}.")
            else:
                sents.append(f"{nm} is {val}, above the {gov['label']} maximum of {fmt_val(pdef['dec'], b['hi'])} {pdef['unit']}.")
    else:
        sents.append("No measured value breaks the limits.")
    assert 3 <= len(sents) <= 6
    answer = {"governing_revision": truth["governing_revision"], "clause": truth["clause"], "flags": list(viol)}
    return " ".join(sents) + "\n<answer>\n" + json.dumps(answer, ensure_ascii=False) + "\n</answer>"


def build_demonstrations(master_seed, items, auxs):
    r = rng_for(master_seed, "demos")
    counts = apportion(N_DEMOS, CASE_MIX["train"])
    chosen = []
    for case, k in zip(CASE_TYPES, counts):
        pool = [i for i, it in enumerate(items) if it["case_type"] == case]
        chosen += r.sample(pool, k)
    chosen.sort()
    demos = []
    for i in chosen:
        it = items[i]
        msgs = list(it["prompt"]) + [{"role": "assistant", "content": build_trace(it, auxs[i])}]
        demos.append({"id": it["id"], "family_id": it["family_id"], "case_type": it["case_type"], "messages": msgs})
    return demos


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------


def dumps_line(obj):
    return json.dumps(obj, ensure_ascii=False) + "\n"


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(dumps_line(row))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def split_summary(items, fams):
    n = len(items)
    cc = {c: 0 for c in CASE_TYPES}
    vh = {str(k): 0 for k in range(5)}
    dis = ren = 0
    for it in items:
        cc[it["case_type"]] += 1
        vh[str(it["meta"]["n_violations"])] += 1
        dis += bool(it["truth"]["disagreement_parameters"])
        ren += bool(it["meta"]["renumbered"])
    return {
        "n_items": n,
        "n_families": len(fams),
        "family_ids": sorted(f["family_id"] for f in fams),
        "sop_ids": sorted(f["sop_id"] for f in fams),
        "case_type_counts": cc,
        "violation_hist": vh,
        "mean_violations": round(sum(int(k) * v for k, v in vh.items()) / n, 4),
        "disagreement_rate": round(dis / n, 4),
        "renumbered_rate": round(ren / n, 4),
        "renumbered_family_rate": round(sum(f["renumbered"] for f in fams) / len(fams), 4),
        "doc_a_is_newer_rate": round(sum(it["meta"]["doc_a_is_newer"] for it in items) / n, 4),
    }


def generate(seed, out_dir):
    fams = build_families(seed)
    by_split = {s: [f for f in fams if f["split"] == s] for s in SPLITS}
    os.makedirs(out_dir, exist_ok=True)
    files, summaries = {}, {}
    train_items = train_aux = None
    for s in SPLITS:
        n = SPLIT_SIZES[s]
        counts = apportion(n, CASE_MIX[s])
        n_flag = int(round(DISAGREE_RATE * n))
        items, auxs = build_items((seed, s), s, s, by_split[s], counts, n_flag)
        assert [it["case_type"] for it in items].count("date_trap") == counts[2]
        write_jsonl(os.path.join(out_dir, f"{s}.jsonl"), items)
        files[f"{s}.jsonl"] = os.path.join(out_dir, f"{s}.jsonl")
        summaries[s] = split_summary(items, by_split[s])
        if s == "train":
            train_items, train_aux = items, auxs
    demos = build_demonstrations(seed, train_items, train_aux)
    demo_path = os.path.join(os.path.dirname(os.path.abspath(out_dir)), "demonstrations.jsonl")
    write_jsonl(demo_path, demos)
    files["demonstrations.jsonl"] = demo_path
    dcc = {c: 0 for c in CASE_TYPES}
    for dm in demos:
        dcc[dm["case_type"]] += 1
    manifest = {
        "generator_version": GEN_VERSION,
        "task_spec": "TASK_SPEC v1",
        "master_seed": seed,
        "splits": summaries,
        "demonstrations": {"n_items": len(demos), "case_type_counts": dcc,
                           "case_type_rates": {c: round(v / len(demos), 4) for c, v in dcc.items()}},
        "sha256": {name: sha256_file(path) for name, path in files.items()},
    }
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return manifest


def _hn_eligible(fam, kind):
    old, new = fam["revisions"]
    if not new["early_adoption"]:
        return False
    if kind == "pending_after_approval":
        return any(c not in new["early_adoption"] for c in new["scope"])
    if kind == "early_before_approval":
        return new["approved"] - dt.timedelta(days=1) >= old["effective"]
    return (new["effective"] - new["approved"]).days >= 2


def plan_hard_negatives(seed_parts, fams, n):
    """Plan n hard negatives: kind groups 50/25/25, half of each group near_limit, VIOL_MIX violation counts,
    DISAGREE_RATE band items, A/B order balanced per case type, family load balanced as plan_items does."""
    r = rng_for(*seed_parts, "plan")
    kcounts = apportion(n, HN_FRACS)
    kinds, near = [], []
    for kind, k in zip(HN_KINDS, kcounts):
        flags = [True] * apportion(k, [0.5, 0.5])[0] + [False] * apportion(k, [0.5, 0.5])[1]
        r.shuffle(flags)
        kinds += [kind] * k
        near += flags
    order = list(range(n))
    r.shuffle(order)
    kinds = [kinds[i] for i in order]
    near = [near[i] for i in order]
    v_counts = apportion(n, VIOL_MIX)
    vs = [v for v, k in enumerate(v_counts) for _ in range(k)]
    r.shuffle(vs)
    n_flag = int(round(DISAGREE_RATE * n))
    flags = [True] * n_flag + [False] * (n - n_flag)
    r.shuffle(flags)
    ab = _assign_ab([HN_CASE[k] for k in kinds], r)
    load = {f["family_id"]: 0 for f in fams}
    plan = []
    for i, kind in enumerate(kinds):
        elig = [f for f in fams if _hn_eligible(f, kind)]
        assert elig, kind
        m = min(load[f["family_id"]] for f in elig)
        fam = r.choice([f for f in elig if load[f["family_id"]] == m])
        load[fam["family_id"]] += 1
        plan.append(dict(fam=fam, kind=kind, case=HN_CASE[kind], near=near[i], v=vs[i], flag=flags[i],
                         a_newer=ab[i]))
    return plan


def build_hard_negatives(seed, hn_seed, n, fams):
    seed_parts = (seed, "hn", HN_VERSION, hn_seed)
    plan = plan_hard_negatives(seed_parts, fams, n)
    items, auxs = [], []
    for idx, p in enumerate(plan):
        item_seed = derive_seed(*seed_parts, "item", idx) % (2 ** 31)
        hn = {"kind": p["kind"], "near_limit": p["near"], "hn_seed": hn_seed}
        item, aux = make_item(p["fam"], "train_hardneg", idx, p["case"], p["v"], p["flag"], p["a_newer"],
                              item_seed, "train_hardneg", hn=hn)
        # the case type and governing revision are re-derived from the structured data, independent of the picker
        old, new = p["fam"]["revisions"]
        assert classify_case(p["fam"], aux["code"], aux["date"]) == HN_CASE[p["kind"]], item["id"]
        want_gov = new if p["kind"] == "early_after_approval" else old
        assert governing_revision(p["fam"], aux["code"], aux["date"]) is want_gov, item["id"]
        items.append(item)
        auxs.append(aux)
    return items, auxs


def generate_hard_negatives(seed, hn_seed, n=HN_DEFAULT_N, out_dir="p1_rl/splits"):
    """HN v1: n hard negatives from TRAIN families only. Writes train_hardneg.jsonl and hardneg_manifest.json
    into out_dir (nothing else). Returns (jsonl path, items)."""
    fams = [f for f in build_families(seed) if f["split"] == "train"]
    items, auxs = build_hard_negatives(seed, hn_seed, n, fams)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "train_hardneg.jsonl")
    write_jsonl(path, items)

    by_kind = {k: {"near_limit": 0, "not_near_limit": 0} for k in HN_KINDS}
    cc = {c: 0 for c in CASE_TYPES}
    vh = {str(k): 0 for k in range(5)}
    dis = n_near_sampled = n_near_eligible = 0
    per_fam = {}
    for it, aux in zip(items, auxs):
        m = it["meta"]
        by_kind[m["hn_kind"]]["near_limit" if m["near_limit"] else "not_near_limit"] += 1
        cc[it["case_type"]] += 1
        vh[str(m["n_violations"])] += 1
        dis += bool(it["truth"]["disagreement_parameters"])
        per_fam[it["family_id"]] = per_fam.get(it["family_id"], 0) + 1
        if m["near_limit"]:
            n_near_sampled += len(m["near_limit_params"])
            n_near_eligible += aux["n_near_eligible"]
    manifest = {
        "hn_version": HN_VERSION,
        "gen_version": GEN_VERSION,
        "master_seed": seed,
        "hn_seed": hn_seed,
        "n_items": n,
        "counts_by_hn_kind_x_near_limit": by_kind,
        "case_type_counts": cc,
        "violation_hist": vh,
        "disagreement_rate": round(dis / n, 4),
        "near_limit_params_sampled_near": n_near_sampled,
        "near_limit_params_eligible_non_band": n_near_eligible,
        "family_ids": sorted(per_fam),
        "items_per_family": dict(sorted(per_fam.items())),
        "sha256": {"train_hardneg.jsonl": sha256_file(path)},
    }
    with open(os.path.join(out_dir, "hardneg_manifest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return path, items


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--out", default="p1_rl/splits")
    ap.add_argument("--hard-negatives", type=int, default=0, metavar="N")
    ap.add_argument("--hn-seed", type=int, default=None)
    args = ap.parse_args(argv)
    if args.hard_negatives:
        if args.hn_seed is None:
            ap.error("--hard-negatives requires --hn-seed")
        path, items = generate_hard_negatives(args.seed, args.hn_seed, args.hard_negatives, args.out)
        print(f"wrote {len(items)} hard negatives to {path}")
        return 0
    m = generate(args.seed, args.out)
    for s in SPLITS:
        print(s, json.dumps({k: v for k, v in m["splits"][s].items() if k not in ("family_ids", "sop_ids")}))
    print("demonstrations", json.dumps(m["demonstrations"]))
    print("sha256", json.dumps(m["sha256"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
