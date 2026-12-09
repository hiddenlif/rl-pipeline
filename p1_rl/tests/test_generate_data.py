"""Tests for p1_rl/generate_data.py.

Runs under pytest, `python3 -m unittest`, or directly (`python3 p1_rl/tests/test_generate_data.py`).
The central test (test_prompt_text_supports_truth) re-derives the answer from the rendered prompt text
alone, with a parser written independently of the generator's data structures.
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import generate_data as gen  # noqa: E402

SEED = 20261121
HN_SEED = 4242  # test seed; the committed file uses --hn-seed 20261123
EPS = 1e-9
REPO_P1 = os.path.dirname(HERE)


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# ---------------------------------------------------------------------------
# Independent text parser
# ---------------------------------------------------------------------------

NUM = r"(\d+(?:\.\d+)?)"


def parse_bound(s):
    m = re.match(r"^≥ " + NUM + r" (.+)$", s)
    if m:
        return dict(lo=float(m.group(1)), hi=None, unit=m.group(2))
    m = re.match(r"^≤ " + NUM + r" (.+)$", s)
    if m:
        return dict(lo=None, hi=float(m.group(1)), unit=m.group(2))
    m = re.match(r"^" + NUM + r" – " + NUM + r" (.+)$", s)
    if m:
        return dict(lo=float(m.group(1)), hi=float(m.group(2)), unit=m.group(3))
    raise AssertionError(f"unparseable bound: {s!r}")


def parse_doc(text):
    d = {}
    lines = text.split("\n")
    m = re.match(r"^(SOP-[A-Z]+-\d{4}): (.+)$", lines[0])
    assert m, lines[0]
    d["sop_id"], d["title"] = m.group(1), m.group(2)
    d["rev"] = int(re.search(r"^Revision: Rev (\d{2})$", text, re.M).group(1))
    d["approved"] = dt.date.fromisoformat(re.search(r"^Approved: (\d{4}-\d{2}-\d{2})$", text, re.M).group(1))
    d["effective"] = dt.date.fromisoformat(re.search(r"^Effective: (\d{4}-\d{2}-\d{2})$", text, re.M).group(1))
    d["scope"] = re.search(r"^This procedure applies to product codes: (.+)$", text, re.M).group(1).split(", ")
    m = re.search(r"^Mandatory early adoption from approval date: (.+)$", text, re.M)
    d["early"] = m.group(1).split(", ") if m else []
    m = re.search(r"^§(\d+\.\d+) Acceptance limits for (.+)$", text, re.M)
    d["clause"], d["step"] = m.group(1), m.group(2)
    after = text[m.end():].strip("\n").split("\n")
    d["limits"], d["units"] = {}, {}
    for ln in after:
        name, rest = ln.split(": ", 1)
        b = parse_bound(rest)
        d["units"][name] = b.pop("unit")
        d["limits"][name] = b
    return d


def parse_prompt(prompt):
    user = prompt[1]["content"]
    m = re.match(r"^=== SOP DOCUMENT A ===\n(.*)\n\n=== SOP DOCUMENT B ===\n(.*)\n\n=== BATCH RECORD ===\n(.*)$",
                 user, re.S)
    assert m, "user message layout"
    docs = [parse_doc(m.group(1)), parse_doc(m.group(2))]
    rec = m.group(3)
    r = {}
    r["batch_id"] = re.search(r"^Batch ID: (.+)$", rec, re.M).group(1)
    r["code"] = re.search(r"^Product code: (.+)$", rec, re.M).group(1)
    r["date"] = dt.date.fromisoformat(re.search(r"^Execution date: (\d{4}-\d{2}-\d{2})$", rec, re.M).group(1))
    r["step"] = re.search(r"^Process step: (.+)$", rec, re.M).group(1)
    assert re.search(r"^Operator initials: [A-Z]{2,3}$", rec, re.M)
    table = rec.split("Measured values:\n", 1)[1].split("\n")
    r["values"], r["units"], r["order"] = {}, {}, []
    for ln in table:
        mm = re.match(r"^(.+?) \| " + NUM + r" (.+)$", ln)
        assert mm, ln
        r["values"][mm.group(1)] = float(mm.group(2))
        r["units"][mm.group(1)] = mm.group(3)
        r["order"].append(mm.group(1))
    return docs, r


def text_governing(docs, rec):
    best = None
    for doc in docs:
        if rec["code"] not in doc["scope"]:
            continue
        start = doc["approved"] if rec["code"] in doc["early"] else doc["effective"]
        if rec["date"] >= start and (best is None or doc["rev"] > best["rev"]):
            best = doc
    return best


def text_status(limit, x):
    if limit["lo"] is not None and x < limit["lo"]:
        return False
    if limit["hi"] is not None and x > limit["hi"]:
        return False
    return True


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class GeneratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = os.path.join(cls.tmp.name, "run1", "splits")
        cls.manifest = gen.generate(SEED, cls.out)
        cls.demo_path = os.path.join(cls.tmp.name, "run1", "demonstrations.jsonl")
        cls.items = {s: read_jsonl(os.path.join(cls.out, f"{s}.jsonl")) for s in gen.SPLITS}
        cls.demos = read_jsonl(cls.demo_path)
        cls.fams = {f["sop_id"]: f for f in gen.build_families(SEED)}
        cls.hn_path, cls.hn = gen.generate_hard_negatives(SEED, HN_SEED, 240, cls.out)
        cls.hn = read_jsonl(cls.hn_path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # -- structure ---------------------------------------------------------
    def test_family_counts_and_structure(self):
        fams = list(self.fams.values())
        self.assertEqual(len(fams), 64)
        for s, n in gen.N_FAMILIES.items():
            self.assertEqual(sum(f["split"] == s for f in fams), n)
        for f in fams:
            old, new = f["revisions"]
            self.assertTrue(3 <= len(f["codes"]) <= 5)
            self.assertEqual(new["num"], old["num"] + 1)
            for rev in (old, new):
                self.assertTrue(4 <= len(rev["params"]) <= 7, f["family_id"])
                self.assertEqual(len(set(rev["params"])), len(rev["params"]))
                self.assertTrue(10 <= (rev["effective"] - rev["approved"]).days <= 40)
            lo6, hi30 = gen.add_months(old["effective"], 6), gen.add_months(old["effective"], 30)
            self.assertTrue(lo6 <= new["effective"] <= hi30)
            shared = [n for n in old["params"] if n in new["bounds"]]
            self.assertEqual(shared, old["params"])
            diff = [n for n in shared if old["bounds"][n] != new["bounds"][n]]
            self.assertGreaterEqual(len(diff), 2)
            self.assertEqual(f["renumbered"], old["clause"] != new["clause"])
            for dd in f["distractors"]:
                self.assertNotIn(dd["name"], new["params"])

    def test_no_sharing_across_splits(self):
        sets = {}
        for s in gen.SPLITS + ["train_hardneg"]:
            items = self.hn if s == "train_hardneg" else self.items[s]
            sets[s] = dict(fam={i["family_id"] for i in items}, sop={i["sop_id"] for i in items},
                           code=set())
            for i in items:
                docs, rec = parse_prompt(i["prompt"])
                sets[s]["code"].add(i["meta"]["product_code"])
                for d in docs:
                    sets[s]["code"].update(d["scope"])
                    sets[s]["sop"].add(d["sop_id"])
        names = list(sets)
        for a in range(len(names)):
            for b in range(a + 1, len(names)):
                if {names[a], names[b]} == {"train", "train_hardneg"}:
                    continue
                for key in ("fam", "sop", "code"):
                    self.assertFalse(sets[names[a]][key] & sets[names[b]][key], (names[a], names[b], key))
        train_fams = {f["family_id"] for f in self.fams.values() if f["split"] == "train"}
        self.assertTrue(sets["train_hardneg"]["fam"] <= train_fams)
        self.assertTrue(sets["train_hardneg"]["code"] <= sets["train"]["code"] | {c for f in self.fams.values() if f["split"] == "train" for c in f["codes"]})
        # the moved-to SOP ids named inside documents never collide with a family SOP id
        fam_sops = set(self.fams)
        for f in self.fams.values():
            self.assertNotIn(f["moved_sop"], fam_sops)
        # manifest family lists are disjoint and match items
        mf = self.manifest["splits"]
        allf = [x for s in gen.SPLITS for x in mf[s]["family_ids"]]
        self.assertEqual(len(allf), len(set(allf)))
        for s in gen.SPLITS:
            self.assertEqual(set(mf[s]["family_ids"]), {i["family_id"] for i in self.items[s]})

    # -- quotas ------------------------------------------------------------
    def test_counts_and_quotas_exact(self):
        expected_cases = {
            "train": dict(normal_new=936, by_date_old=504, date_trap=144, pending_old=126, scope_excluded=90),
            "dev": dict(normal_new=80, by_date_old=50, date_trap=40, pending_old=20, scope_excluded=10),
            "heldout": dict(normal_new=120, by_date_old=75, date_trap=60, pending_old=30, scope_excluded=15),
        }
        expected_viol = {"train": [270, 540, 540, 270, 180], "dev": [30, 60, 60, 30, 20],
                         "heldout": [45, 90, 90, 45, 30]}
        for s, n in (("train", 1800), ("dev", 200), ("heldout", 300)):
            items = self.items[s]
            self.assertEqual(len(items), n)
            cc = {c: 0 for c in gen.CASE_TYPES}
            for i in items:
                cc[i["case_type"]] += 1
            self.assertEqual(cc, expected_cases[s])
            vh = [sum(i["meta"]["n_violations"] == k for i in items) for k in range(5)]
            self.assertEqual(vh, expected_viol[s])
            dis = sum(bool(i["truth"]["disagreement_parameters"]) for i in items) / n
            self.assertGreaterEqual(dis, 0.60)
            self.assertEqual(sum(i["meta"]["doc_a_is_newer"] for i in items), n // 2)
            ren = sum(i["meta"]["renumbered"] for i in items) / n
            self.assertTrue(0.22 <= ren <= 0.38, (s, ren))
            self.assertEqual([i["id"] for i in items], [f"p1-{s}-{k:06d}" for k in range(n)])
            for i in items:
                self.assertEqual(i["split"], s)
                self.assertEqual(i["meta"]["gen_version"], "1.0.0")
        self.assertEqual(len(self.demos), 620)
        self.assertEqual(len(self.hn), 240)
        self.assertEqual({c: sum(i["case_type"] == c for i in self.hn) for c in gen.CASE_TYPES},
                         {"normal_new": 0, "by_date_old": 60, "date_trap": 120, "pending_old": 60, "scope_excluded": 0})
        # A/B balance inside each case type is within one item
        for s in gen.SPLITS:
            for c in gen.CASE_TYPES:
                sub = [i for i in self.items[s] if i["case_type"] == c]
                a = sum(i["meta"]["doc_a_is_newer"] for i in sub)
                self.assertLessEqual(abs(2 * a - len(sub)), 1, (s, c))
        self.assertEqual(gen.GEN_VERSION, "1.0.0")

    def test_manifest_matches_files(self):
        m = self.manifest
        self.assertEqual(m["master_seed"], SEED)
        self.assertEqual(m["generator_version"], "1.0.0")
        base = os.path.dirname(self.out)
        paths = {f"{s}.jsonl": os.path.join(self.out, f"{s}.jsonl") for s in gen.SPLITS}
        paths["demonstrations.jsonl"] = os.path.join(base, "demonstrations.jsonl")
        for name, p in paths.items():
            self.assertEqual(m["sha256"][name], sha(p), name)
        with open(os.path.join(self.out, "manifest.json"), encoding="utf-8") as fh:
            on_disk = json.load(fh)
        self.assertEqual(on_disk, m)

    # -- determinism and CLI isolation -------------------------------------
    def test_determinism(self):
        with tempfile.TemporaryDirectory() as t2, tempfile.TemporaryDirectory() as t3:
            o2, o3 = os.path.join(t2, "splits"), os.path.join(t3, "splits")
            gen.generate(SEED, o2)
            gen.generate(SEED, o3)
            for rel in ("splits/train.jsonl", "splits/dev.jsonl", "splits/heldout.jsonl",
                        "splits/manifest.json", "demonstrations.jsonl"):
                self.assertEqual(sha(os.path.join(t2, rel)), sha(os.path.join(t3, rel)), rel)
                self.assertEqual(sha(os.path.join(t2, rel)), sha(os.path.join(self.tmp.name, "run1", rel)), rel)
            # different seed -> different data
            with tempfile.TemporaryDirectory() as t4:
                gen.generate(SEED + 1, os.path.join(t4, "splits"))
                self.assertNotEqual(sha(os.path.join(t4, "splits", "train.jsonl")), sha(os.path.join(t2, "splits", "train.jsonl")))

    def test_hard_negatives_isolated_and_deterministic(self):
        with tempfile.TemporaryDirectory() as t:
            out = os.path.join(t, "splits")
            gen.generate(SEED, out)
            before = {n: sha(os.path.join(out, n)) for n in os.listdir(out)}
            dbefore = sha(os.path.join(t, "demonstrations.jsonl"))
            rc = gen.main(["--seed", str(SEED), "--out", out, "--hard-negatives", "240", "--hn-seed", str(HN_SEED)])
            self.assertEqual(rc, 0)
            after = {n: sha(os.path.join(out, n)) for n in os.listdir(out)}
            self.assertEqual(set(after) - set(before), {"train_hardneg.jsonl", "hardneg_manifest.json"})
            for n in before:
                self.assertEqual(before[n], after[n], n)
            self.assertEqual(dbefore, sha(os.path.join(t, "demonstrations.jsonl")))
            self.assertEqual(sha(os.path.join(out, "train_hardneg.jsonl")), sha(self.hn_path))
        # a different hn seed gives different items from the same train families
        _, other = gen.generate_hard_negatives(SEED, HN_SEED + 1, 240, os.path.join(self.tmp.name, "hn2"))
        self.assertNotEqual([i["prompt"][1]["content"] for i in other], [i["prompt"][1]["content"] for i in self.hn])
        self.assertEqual({i["family_id"] for i in other} - {i["family_id"] for i in self.items["train"]}, set())

    # -- hard negatives (HN v1) ----------------------------------------------
    def _hn_parsed(self, it):
        docs, rec = parse_prompt(it["prompt"])
        gov = text_governing(docs, rec)
        new = docs[0] if docs[0]["rev"] > docs[1]["rev"] else docs[1]
        old = docs[1] if new is docs[0] else docs[0]
        return docs, rec, gov, new, old

    def test_default_splits_unchanged(self):
        """Regenerating the default splits (HN code present) reproduces the committed hashes byte for byte."""
        with open(os.path.join(REPO_P1, "splits", "manifest.json"), encoding="utf-8") as f:
            committed = json.load(f)["sha256"]
        for name in ("train.jsonl", "dev.jsonl", "heldout.jsonl"):
            self.assertEqual(sha(os.path.join(self.out, name)), committed[name], name)  # hashes the temp copy
        self.assertEqual(sha(self.demo_path), committed["demonstrations.jsonl"])
        self.assertEqual(gen.GEN_VERSION, "1.0.0")
        self.assertEqual(self.manifest["sha256"], committed)

    def test_hn_group_counts(self):
        self.assertEqual(len(self.hn), 240)
        self.assertEqual([i["id"] for i in self.hn], [f"p1-train_hardneg-{k:06d}" for k in range(240)])
        by_kind = {k: [i for i in self.hn if i["meta"]["hn_kind"] == k] for k in gen.HN_KINDS}
        self.assertEqual({k: len(v) for k, v in by_kind.items()},
                         {"early_after_approval": 120, "pending_after_approval": 60, "early_before_approval": 60})
        for k, v in by_kind.items():
            self.assertEqual(sum(i["meta"]["near_limit"] for i in v), len(v) // 2, k)
            self.assertTrue(all(i["case_type"] == gen.HN_CASE[k] for i in v), k)
        for i in self.hn:
            self.assertEqual(i["split"], "train_hardneg")
            self.assertEqual(i["meta"]["hn_version"], gen.HN_VERSION)
            self.assertEqual(i["meta"]["hn_seed"], HN_SEED)
            self.assertEqual(i["meta"]["gen_version"], gen.GEN_VERSION)
            self.assertIsInstance(i["meta"]["near_limit"], bool)
            if not i["meta"]["near_limit"]:
                self.assertEqual(i["meta"]["near_limit_params"], [])
        # odd n still apportions 50/25/25 and splits each group in halves
        fams = [f for f in gen.build_families(SEED) if f["split"] == "train"]
        items, _ = gen.build_hard_negatives(SEED, 9, 37, fams)
        self.assertEqual([sum(i["meta"]["hn_kind"] == k for i in items) for k in gen.HN_KINDS], [19, 9, 9])
        # violation counts and disagreement follow the planned mixes exactly
        hist = [sum(i["meta"]["n_violations"] == v for i in self.hn) for v in range(5)]
        self.assertEqual(hist, gen.apportion(240, gen.VIOL_MIX))
        self.assertEqual(sum(bool(i["truth"]["disagreement_parameters"]) for i in self.hn),
                         int(round(gen.DISAGREE_RATE * 240)))
        for k, v in by_kind.items():
            ab = [i["meta"]["doc_a_is_newer"] for i in v]
            self.assertLessEqual(abs(sum(ab) - (len(ab) - sum(ab))), 1, k)

    def test_hn_date_windows_and_governing(self):
        for it in self.hn:
            docs, rec, gov, new, old = self._hn_parsed(it)
            kind, d, code = it["meta"]["hn_kind"], rec["date"], rec["code"]
            gap = (new["effective"] - new["approved"]).days
            after = (d - new["approved"]).days
            if kind == "early_after_approval":
                self.assertIn(code, new["early"], it["id"])
                self.assertTrue(0 <= after <= min(10, gap - 1), (it["id"], after))
                self.assertIs(gov, new)
                self.assertEqual(it["case_type"], "date_trap")
            elif kind == "pending_after_approval":
                self.assertIn(code, new["scope"], it["id"])
                self.assertNotIn(code, new["early"], it["id"])
                self.assertTrue(new["early"], it["id"])  # the new revision does carry an early adoption line
                self.assertTrue(0 <= after <= min(10, gap - 1), (it["id"], after))
                self.assertIs(gov, old)
                self.assertEqual(it["case_type"], "pending_old")
            else:
                self.assertIn(code, new["early"], it["id"])
                self.assertTrue(-10 <= after <= -1, (it["id"], after))
                self.assertGreaterEqual(d, old["effective"], it["id"])
                self.assertIs(gov, old)
                self.assertEqual(it["case_type"], "by_date_old")
            # case_type / governing revision agree with the generator's structured data too
            fam = self.fams[it["sop_id"]]
            self.assertEqual(gen.classify_case(fam, code, d), it["case_type"], it["id"])
            self.assertEqual(gen.governing_revision(fam, code, d)["label"], it["truth"]["governing_revision"])

    def test_hn_train_families_only(self):
        with open(os.path.join(REPO_P1, "splits", "manifest.json"), encoding="utf-8") as f:
            mf = json.load(f)["splits"]
        train_f = set(mf["train"]["family_ids"])
        other_f = set(mf["dev"]["family_ids"]) | set(mf["heldout"]["family_ids"])
        built = {f["family_id"]: f["split"] for f in gen.build_families(SEED)}
        self.assertEqual({k for k, v in built.items() if v == "train"}, train_f)
        hn_f = {i["family_id"] for i in self.hn}
        self.assertTrue(hn_f <= train_f)
        self.assertFalse(hn_f & other_f)
        self.assertGreater(len(hn_f), 20)  # load is spread over many families, not a few
        counts = {}
        for i in self.hn:
            counts[i["family_id"]] = counts.get(i["family_id"], 0) + 1
        self.assertLessEqual(max(counts.values()) - min(counts.values()), 2)
        # hard negatives live in a different id space from train/dev/heldout ids
        self.assertFalse({i["id"] for i in self.hn} & {i["id"] for s in gen.SPLITS for i in self.items[s]})

    def test_hn_near_limit_margins(self):
        near_ok = near_eligible = 0
        for it in self.hn:
            docs, rec, gov, new, old = self._hn_parsed(it)
            other = old if gov is new else new
            fam = self.fams[it["sop_id"]]
            dis = set(it["truth"]["disagreement_parameters"])
            verified = set()
            for name, lim in gov["limits"].items():
                R = fam["param_defs"][name]["hi"] - fam["param_defs"][name]["lo"]
                x = rec["values"][name]
                govedges = [e for e in (lim["lo"], lim["hi"]) if e is not None]
                alledges = list(govedges)
                if name in other["limits"]:
                    alledges += [e for e in (other["limits"][name]["lo"], other["limits"][name]["hi"]) if e is not None]
                for e in alledges:  # the normal 1% clearance holds for every hard negative
                    self.assertGreaterEqual(abs(x - e), 0.01 * R - EPS, (it["id"], name))
                if text_status(lim, x):
                    d = min(abs(x - e) for e in govedges)
                else:
                    d = (lim["lo"] - x) if (lim["lo"] is not None and x < lim["lo"]) else (x - lim["hi"])
                if 0.01 * R + EPS < d <= 0.05 * R + EPS:
                    verified.add(name)
            near = set(it["meta"]["near_limit_params"])
            self.assertTrue(near <= verified, (it["id"], near - verified))
            if it["meta"]["near_limit"]:
                eligible = set(gov["limits"]) - dis  # band (revision-disagreement) parameters are not targeted
                near_eligible += len(eligible)
                near_ok += len(eligible & verified)
        share = near_ok / near_eligible
        print(f"\n[hn] near-limit share of eligible governing parameters: {near_ok}/{near_eligible} = {share:.4f}")
        self.assertGreaterEqual(share, 0.70)

    def test_hn_deterministic_and_seed_sensitive(self):
        with tempfile.TemporaryDirectory() as t:
            a, _ = gen.generate_hard_negatives(SEED, HN_SEED, 240, os.path.join(t, "a"))
            b, _ = gen.generate_hard_negatives(SEED, HN_SEED, 240, os.path.join(t, "b"))
            c, _ = gen.generate_hard_negatives(SEED, HN_SEED + 1, 240, os.path.join(t, "c"))
            self.assertEqual(sha(a), sha(b))
            self.assertEqual(sha(a), sha(self.hn_path))
            self.assertEqual(sha(os.path.join(t, "a", "hardneg_manifest.json")),
                             sha(os.path.join(t, "b", "hardneg_manifest.json")))
            self.assertNotEqual(sha(a), sha(c))
            ia, ic = read_jsonl(a), read_jsonl(c)
            self.assertNotEqual([i["prompt"][1]["content"] for i in ia], [i["prompt"][1]["content"] for i in ic])
            with open(os.path.join(t, "a", "hardneg_manifest.json"), encoding="utf-8") as f:
                man = json.load(f)
            self.assertEqual(man["sha256"]["train_hardneg.jsonl"], sha(a))
            self.assertEqual(man["n_items"], 240)
            self.assertEqual(man["hn_seed"], HN_SEED)
            self.assertEqual(sum(v["near_limit"] for v in man["counts_by_hn_kind_x_near_limit"].values()), 120)

    def test_hn_prompt_length_and_format(self):
        for it in self.hn:
            self.assertLessEqual(sum(len(m["content"]) for m in it["prompt"]), gen.MAX_PROMPT_CHARS, it["id"])
            self.assertEqual(it["prompt"][0]["content"], gen.SYSTEM_PROMPT)

    def test_committed_hardneg_file_matches_regeneration(self):
        path = os.path.join(REPO_P1, "splits", "train_hardneg.jsonl")
        mpath = os.path.join(REPO_P1, "splits", "hardneg_manifest.json")
        if not os.path.exists(path):
            self.skipTest("train_hardneg.jsonl not generated yet")
        with open(mpath, encoding="utf-8") as f:
            man = json.load(f)
        self.assertEqual(man["sha256"]["train_hardneg.jsonl"], sha(path))
        with tempfile.TemporaryDirectory() as t:
            p, _ = gen.generate_hard_negatives(man["master_seed"], man["hn_seed"], man["n_items"], t)
            self.assertEqual(sha(p), sha(path))
            self.assertEqual(sha(os.path.join(t, "hardneg_manifest.json")), sha(mpath))

    # -- the key test ------------------------------------------------------
    def _check_item_from_text(self, it):
        docs, rec = parse_prompt(it["prompt"])
        gov = text_governing(docs, rec)
        self.assertIsNotNone(gov, it["id"])
        t = it["truth"]
        self.assertEqual(f"Rev {gov['rev']:02d}", t["governing_revision"], it["id"])
        self.assertEqual(gov["clause"], t["clause"], it["id"])
        self.assertEqual(gov["step"].lower(), rec["step"].lower(), it["id"])
        # same unit in record and SOP
        for name in gov["limits"]:
            self.assertIn(name, rec["values"], it["id"])
            self.assertEqual(gov["units"][name], rec["units"][name], it["id"])
        viol = [n for n in gov["limits"] if not text_status(gov["limits"][n], rec["values"][n])]
        self.assertEqual(sorted(viol), sorted(t["violations"]), it["id"])
        self.assertEqual(len(viol), it["meta"]["n_violations"])
        other = docs[0] if gov is docs[1] else docs[1]
        dis = [n for n in gov["limits"] if n in other["limits"]
               and text_status(gov["limits"][n], rec["values"][n]) != text_status(other["limits"][n], rec["values"][n])]
        self.assertEqual(sorted(dis), sorted(t["disagreement_parameters"]), it["id"])
        self.assertEqual(rec["order"], t["record_parameters"], it["id"])
        self.assertEqual(rec["code"], it["meta"]["product_code"])
        self.assertEqual(rec["date"].isoformat(), it["meta"]["execution_date"])
        self.assertEqual(it["meta"]["doc_a_is_newer"], docs[0]["rev"] > docs[1]["rev"])
        self.assertEqual(docs[0]["sop_id"], it["sop_id"])
        self.assertEqual(docs[1]["sop_id"], it["sop_id"])
        self.assertEqual(abs(docs[0]["rev"] - docs[1]["rev"]), 1)
        # case type is recoverable from the text
        new, old = (docs[0], docs[1]) if docs[0]["rev"] > docs[1]["rev"] else (docs[1], docs[0])
        code, d = rec["code"], rec["date"]
        if gov is new and d >= new["effective"]:
            c = "normal_new"
        elif gov is new:
            c = "date_trap"
        elif d < new["approved"]:
            c = "by_date_old"
        elif d < new["effective"]:
            c = "pending_old"
        else:
            c = "scope_excluded"
        self.assertEqual(c, it["case_type"], it["id"])
        if c == "date_trap":
            self.assertTrue(0 <= (d - new["approved"]).days <= 30)
            self.assertIn(code, new["early"])
        if c == "pending_old":
            self.assertNotIn(code, new["early"])
            self.assertIn(code, new["scope"])
            self.assertTrue(0 <= (d - new["approved"]).days <= 30)
        if c == "scope_excluded":
            self.assertNotIn(code, new["scope"])
        # distractors
        distractors = set(rec["order"]) - set(gov["limits"])
        self.assertTrue(1 <= len(distractors) <= 2, it["id"])
        for n in distractors:
            self.assertNotIn(n, t["violations"])
            self.assertTrue(all(n not in dd["limits"] for dd in docs))
        self.assertEqual(it["prompt"][0]["role"], "system")
        self.assertEqual(it["prompt"][1]["role"], "user")
        self.assertIn("is in force from its Approved date", it["prompt"][0]["content"])

    def test_prompt_text_supports_truth(self):
        n = 0
        for s in gen.SPLITS:
            for it in self.items[s]:
                self._check_item_from_text(it)
                n += 1
        for it in self.hn:
            self._check_item_from_text(it)
            n += 1
        self.assertEqual(n, 2300 + 240)

    def test_generator_rule_matches_text_parser(self):
        for s in gen.SPLITS:
            for it in self.items[s][:200]:
                fam = self.fams[it["sop_id"]]
                d = dt.date.fromisoformat(it["meta"]["execution_date"])
                g = gen.governing_revision(fam, it["meta"]["product_code"], d)
                self.assertEqual(g["label"], it["truth"]["governing_revision"])
                self.assertEqual(gen.classify_case(fam, it["meta"]["product_code"], d), it["case_type"])

    # -- length, margins ---------------------------------------------------
    def test_prompt_length(self):
        worst = 0
        for s in gen.SPLITS:
            for it in self.items[s]:
                L = sum(len(m["content"]) for m in it["prompt"])
                worst = max(worst, L)
                self.assertLessEqual(L, 6000, it["id"])
        for it in self.hn:
            self.assertLessEqual(sum(len(m["content"]) for m in it["prompt"]), 6000)
        self.assertGreater(worst, 2000)

    def test_value_margins(self):
        for s in gen.SPLITS:
            for it in self.items[s]:
                docs, rec = parse_prompt(it["prompt"])
                gov = text_governing(docs, rec)
                other = docs[0] if gov is docs[1] else docs[1]
                fam = self.fams[it["sop_id"]]
                for name, lim in gov["limits"].items():
                    R = fam["param_defs"][name]["hi"] - fam["param_defs"][name]["lo"]
                    x = rec["values"][name]
                    edges = [e for e in (lim["lo"], lim["hi"]) if e is not None]
                    if name in other["limits"]:
                        edges += [e for e in (other["limits"][name]["lo"], other["limits"][name]["hi"]) if e is not None]
                    for e in edges:
                        self.assertNotEqual(x, e, (it["id"], name))  # no ties, either revision
                    if text_status(lim, x):
                        # passing values sit at least 1% of the range from every bound
                        for e in edges:
                            self.assertGreaterEqual(abs(x - e), 0.01 * R - EPS, (it["id"], name))
                    else:
                        miss = (lim["lo"] - x) if (lim["lo"] is not None and x < lim["lo"]) else (x - lim["hi"])
                        self.assertGreaterEqual(miss, 0.02 * R - EPS, (it["id"], name))
                        self.assertLessEqual(miss, 0.25 * R + EPS, (it["id"], name))
                for name in it["truth"]["record_parameters"]:
                    if name not in gov["limits"]:
                        self.assertNotIn(name, it["truth"]["violations"])

    # -- demonstrations ----------------------------------------------------
    def test_demonstrations(self):
        by_id = {i["id"]: i for i in self.items["train"]}
        self.assertEqual(len({d["id"] for d in self.demos}), 620)
        cc = {c: 0 for c in gen.CASE_TYPES}
        for dm in self.demos:
            it = by_id[dm["id"]]
            cc[dm["case_type"]] += 1
            self.assertEqual(dm["case_type"], it["case_type"])
            self.assertEqual(dm["family_id"], it["family_id"])
            self.assertEqual([m["role"] for m in dm["messages"]], ["system", "user", "assistant"])
            self.assertEqual(dm["messages"][:2], it["prompt"])
            text = dm["messages"][2]["content"]
            self.assertTrue(text.rstrip().endswith("</answer>"))
            self.assertEqual(text.count("<answer>"), 1)
            m = re.search(r"<answer>\s*(\{.*\})\s*</answer>\s*$", text, re.S)
            self.assertIsNotNone(m, dm["id"])
            ans = json.loads(m.group(1))
            t = it["truth"]
            self.assertEqual(ans["governing_revision"], t["governing_revision"])
            self.assertEqual(ans["clause"], t["clause"])
            self.assertEqual(sorted(ans["flags"]), sorted(t["violations"]))
            self.assertEqual(set(ans), {"governing_revision", "clause", "flags"})
            trace = text[:m.start()].strip()
            sentences = [x for x in re.split(r"(?<=[.!?])\s+", trace) if x]
            self.assertTrue(3 <= len(sentences) <= 6, (dm["id"], len(sentences), trace))
            self.assertIn(it["meta"]["product_code"], trace)
            self.assertIn(t["governing_revision"], trace)
            self.assertIn(t["clause"], trace)
            for v in t["violations"]:
                self.assertIn(v, trace)
        for c in gen.CASE_TYPES:
            demo_rate = 100 * cc[c] / 620
            train_rate = 100 * sum(i["case_type"] == c for i in self.items["train"]) / 1800
            self.assertLessEqual(abs(demo_rate - train_rate), 2.0, c)


if __name__ == "__main__":
    unittest.main(verbosity=2)
