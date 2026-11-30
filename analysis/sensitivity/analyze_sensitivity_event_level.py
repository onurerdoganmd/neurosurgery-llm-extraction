# -*- coding: utf-8 -*-
"""EVENT-LEVEL variant (2026-11-25) of analyze_sensitivity.py: 1 annotation per event via the writing folder's
data/derived/primary_annotation.csv (01_metrics.py now selects it). Output: writing analysis/outputs/sensitivity_event_level/.
Original docstring follows.
Phase 5 analysis, as prespecified in ANALYSIS_PLAN.md (2026-11-22). Standard library only.

    python analysis/sensitivity/analyze_sensitivity.py

The writing-folder scripts 01_metrics.py and 02_irr240.py are run unmodified on one scratch mirror
of data/raw per run, where model_b4.csv is replaced by that run's parsed file. Outputs go to
data/raw/sensitivity/outputs/sensitivity/.
"""
import contextlib
import csv
import importlib.util
import io
import json
import os
import random
import shutil
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
WRITING = os.environ["STUDY_WORK_DIR"]  # work directory with data/raw, data/derived and analysis/scripts
W_RAW = os.path.join(WRITING, "data", "raw")
W_SCRIPTS = os.path.join(WRITING, "analysis", "scripts")
DATA = os.environ["SENSITIVITY_DATA_DIR"]  # contains runs/<run>/model_<run>.csv and manifest.json
OUT = os.path.join(WRITING, "analysis", "outputs", "sensitivity_event_level")
MIRROR = os.path.join(WRITING, "_mirror_event_level")  # temporary; originally inside DATA
RUNS = {"original": os.path.join(W_RAW, "model_b4.csv")}
for r in ("rep2", "rep3", "thinking"):
    RUNS[r] = os.path.join(DATA, "runs", r, "model_%s.csv" % r)
REPS = ["original", "rep2", "rep3"]
SEED, N_BOOT = 20261123, 1000
P_IN, P_OUT, CW, CR = 0.05, 0.25, 1.25, 0.10


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def read_csv(p):
    return list(csv.DictReader(open(p, encoding="utf-8")))


def write_csv(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def run_scripts(run):
    """01_metrics + 02_irr240 unmodified, on a mirror whose model_b4.csv is this run's file."""
    root = os.path.join(MIRROR, run)
    raw, out = os.path.join(root, "data", "raw"), os.path.join(root, "analysis", "outputs")
    if os.path.exists(root):
        shutil.rmtree(root)
    os.makedirs(os.path.join(raw, "irr240"))
    os.makedirs(out)
    for f in ("annotations.csv", "events.csv", "taxonomy.csv"):
        shutil.copy2(os.path.join(W_RAW, f), raw)
    for f in os.listdir(os.path.join(W_RAW, "irr240")):
        shutil.copy2(os.path.join(W_RAW, "irr240", f), os.path.join(raw, "irr240"))
    shutil.copyfile(RUNS[run], os.path.join(raw, "model_b4.csv"))
    os.makedirs(os.path.join(root, "data", "derived"))
    shutil.copy2(os.path.join(WRITING, "data", "derived", "primary_annotation.csv"), os.path.join(root, "data", "derived"))
    res = {}
    for key, script in (("m1", "01_metrics.py"), ("irr", "02_irr240.py")):
        m = load("%s_%s" % (key, run), os.path.join(W_SCRIPTS, script))
        m.ROOT, m.RAW, m.OUT = root, raw, out
        with contextlib.redirect_stdout(io.StringIO()):
            m.main()
        res[key] = m
    res["key"] = json.load(open(os.path.join(out, "key_metrics.json"), encoding="utf-8"))
    res["irrj"] = json.load(open(os.path.join(out, "irr240_metrics.json"), encoding="utf-8"))
    res["rows"] = read_csv(os.path.join(out, "per_annotation.csv"))
    return res


def mech_both_pairs(rows):
    return [(r["h_mech"] or "unknown", r["m_mech"] or "unknown") for r in rows
            if r["h_primary"] == "TRAUMA" and r["m_primary"] == "TRAUMA"]


def main():
    os.makedirs(OUT, exist_ok=True)
    R = {run: run_scripts(run) for run in RUNS}
    M1 = R["original"]["m1"]
    tasks = [(name, key, flt, hv, mv, mets) for name, key, flt, hv, mv, mets in M1.TASKS]
    for run in RUNS:
        # repository copy: the study count (12549) is passed as EXPECTED_EVENTS by run_all.py; unset for synthetic data
        assert not os.environ.get("EXPECTED_EVENTS") or len(R[run]["rows"]) == int(os.environ["EXPECTED_EVENTS"]), (run, len(R[run]["rows"]))
    assert [r["annotation_id"] for r in R["original"]["rows"]] == [r["annotation_id"] for r in R["thinking"]["rows"]]

    # ---------------- main outcomes per run (01_metrics values) + mech both-trauma
    main_rows, val = [], defaultdict(dict)   # val[(task, metric)][run]
    for run in RUNS:
        for name, key, *_ in tasks:
            t = R[run]["key"]["tasks"][key]
            for met in ("acc", "kappa", "f1"):
                if met in t:
                    val[(key, met)][run] = t[met]
                    main_rows.append([run, key, name, t["n"], met, round(t[met], 4),
                                      round(t[met + "_ci"][0], 4), round(t[met + "_ci"][1], 4)])
        p = mech_both_pairs(R[run]["rows"])
        for met, fn in (("acc", M1.acc), ("kappa", M1.kappa)):
            val[("trauma_mechanism_both", met)][run] = fn(p)
            main_rows.append([run, "trauma_mechanism_both", "Trauma mechanism (annotator and model TRAUMA)",
                              len(p), met, round(fn(p), 4), "", ""])
    write_csv("main_outcomes_by_run.csv", ["run", "task", "task_label", "n", "metric", "value", "ci_lo", "ci_hi"], main_rows)

    rng_of = {}
    for k, v in val.items():
        xs = [v[r] for r in REPS]
        rng_of[k] = (min(xs), max(xs), max(xs) - min(xs))

    # ---------------- run-to-run agreement (events, original/rep2/rep3)
    I2 = R["original"]["irr"]
    scored_events = sorted({r["case_id"] for r in R["original"]["rows"]}, key=int)
    model = {run: {r["case_id"]: r for r in read_csv(RUNS[run])} for run in RUNS}
    band = M1.band
    fields = [("primary_category", lambda r: r["primary_category"]),
              ("subcategory", lambda r: r["subcategory"]),
              ("confidence", lambda r: r["confidence"]),
              ("disposition_4class", lambda r: r["disposition"]),
              ("gcs_value", lambda r: r["gcs"] or "none"),
              ("gcs_band", lambda r: band(r["gcs"])),
              ("trauma_mechanism", lambda r: r["trauma_mechanism"] or "not_trauma")]
    rr = []
    for fname, fv in fields:
        items = [[fv(model[run][e]) for run in REPS] for e in scored_events]
        ident = sum(len(set(it)) == 1 for it in items)
        rr.append([fname, len(items), ident, round(ident / len(items), 4), round(I2.fleiss(items), 4)])
    write_csv("run_to_run_agreement.csv",
              ["field", "n_events", "n_identical_all_3", "prop_identical_all_3", "fleiss_kappa_3_runs"], rr)

    # ---------------- thinking vs original: paired, event-level cluster bootstrap
    ro, rt = R["original"]["rows"], R["thinking"]["rows"]
    by_ev = defaultdict(list)
    for i, r in enumerate(ro):
        by_ev[r["case_id"]].append(i)
    evs = sorted(by_ev, key=int)
    comps = []   # (key, label, metric, fn(rows)->value)
    for name, key, flt, hv, mv, mets in tasks:
        for met in ("acc", "kappa"):
            if met in mets:
                fn = M1.FN[met]
                comps.append((key, name, met,
                              (lambda rows, flt=flt, hv=hv, mv=mv, fn=fn: fn([(hv(r), mv(r)) for r in rows if flt(r)])),
                              (lambda rows, flt=flt: sum(1 for r in rows if flt(r)))))
    for met, fn in (("acc", M1.acc), ("kappa", M1.kappa)):
        comps.append(("trauma_mechanism_both", "Trauma mechanism (annotator and model TRAUMA)", met,
                      (lambda rows, fn=fn: fn(mech_both_pairs(rows))), (lambda rows: len(mech_both_pairs(rows)))))
    point = [(c[3](ro), c[3](rt)) for c in comps]
    rnd = random.Random(SEED)
    boots = [[] for _ in comps]
    for _ in range(N_BOOT):
        idx = [i for e in (evs[rnd.randrange(len(evs))] for _ in evs) for i in by_ev[e]]
        so, st = [ro[i] for i in idx], [rt[i] for i in idx]
        for j, c in enumerate(comps):
            d = c[3](st) - c[3](so)
            if d == d:
                boots[j].append(d)
    tv = []
    for j, c in enumerate(comps):
        b = sorted(boots[j])
        lo, hi = b[int(0.025 * len(b))], b[int(0.975 * len(b)) - 1]
        o, t = point[j]
        rlo, rhi, rng = rng_of[(c[0], c[2])]
        tv.append([c[0], c[1], c[2], c[4](ro), c[4](rt), round(o, 4), round(t, 4), round(t - o, 4),
                   round(lo, 4), round(hi, 4), round(rlo, 4), round(rhi, 4), round(rng, 4),
                   int(abs(t - o) > rng), len(b)])
    write_csv("thinking_vs_original.csv",
              ["task", "task_label", "metric", "n_original", "n_thinking", "original", "thinking",
               "diff_thinking_minus_original", "diff_ci_lo", "diff_ci_hi", "rep_min", "rep_max",
               "run_to_run_range", "abs_diff_exceeds_range", "n_boot_valid"], tv)

    # ---------------- substudy
    sub = []
    for run in RUNS:
        for name, key, *_ in I2.TASKS:
            s = R[run]["irrj"]["tasks"][key]
            sub.append([run, key, s["n_events"], round(s["light_hh"], 4), round(s["mean_hm"], 4),
                        round(s["diff"], 4), round(s["ci"]["diff"][0], 4), round(s["ci"]["diff"][1], 4),
                        round(s["fleiss"], 4)])
    write_csv("substudy_by_run.csv", ["run", "task", "n_events", "light_kappa_annotators",
                                      "mean_model_annotator_kappa", "diff_model_minus_light",
                                      "diff_ci_lo", "diff_ci_hi", "fleiss_kappa_annotators"], sub)

    # ---------------- tokens and cost
    tc = []
    o = Counter()
    for l in open(os.environ["ORIGINAL_RESPONSES_JSONL"], encoding="utf-8"):
        u = json.loads(l)["usage"]
        for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
            o[k] += u.get(k) or 0
        o["n"] += 1
    oc = ((o["input_tokens"] + CW * o["cache_creation_input_tokens"] + CR * o["cache_read_input_tokens"]) * P_IN
          + o["output_tokens"] * P_OUT) / 1e6
    tc.append(["original", o["n"], 0, o["input_tokens"], o["cache_creation_input_tokens"], o["cache_read_input_tokens"],
               o["output_tokens"], 0, round(oc, 4), round(1000 * oc / o["n"], 4)])
    for run in ("rep2", "rep3", "thinking"):
        m = json.load(open(os.path.join(DATA, "runs", run, "manifest.json"), encoding="utf-8"))
        t, s = m["summary"]["token_totals"], m["summary"]
        tc.append([run, s["n_requests"], len(m["retries"]), t["input_tokens"], t["cache_creation_input_tokens"],
                   t["cache_read_input_tokens"], t["output_tokens"], t["thinking_tokens"], s["cost_usd"],
                   s["cost_per_1000_events_usd"]])
    write_csv("tokens_cost_by_run.csv", ["run", "n_events", "n_retried", "input_tokens", "cache_creation_tokens",
                                         "cache_read_tokens", "output_tokens", "thinking_tokens", "cost_usd",
                                         "cost_per_1000_events_usd"], tc)
    shutil.rmtree(MIRROR)
    print("outputs ->", OUT)


if __name__ == "__main__":
    main()
