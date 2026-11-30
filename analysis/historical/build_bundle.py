# -*- coding: utf-8 -*-
"""Aggregate-only results bundle for external review (2026-11-22). No API calls; standard library only.

    python analysis/sensitivity/build_bundle.py

Reads existing results; recomputes metrics with the unmodified writing-folder scripts (01_metrics.py,
02_irr240.py) through analyze_sensitivity.run_scripts. Stops after the manuscript sanity check if any
value mismatches. Output: data/raw/sensitivity/outputs/sensitivity/bundle/{RESULTS_BUNDLE.md, tables.zip}
"""
import csv
import datetime as dt
import hashlib
import importlib.util
import io
import json
import os
import random
import re
import shutil
import sys
import zipfile
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


A = load("ana", os.path.join(HERE, "analyze_sensitivity.py"))
RS = load("rs", os.path.join(HERE, "run_sensitivity.py"))
DATA, PROJECT = A.DATA, A.PROJECT
SENS = os.path.join(DATA, "outputs", "sensitivity")
BUNDLE = os.path.join(SENS, "bundle")
TMP = os.path.join(DATA, "_bundle_tmp")
RUNS = ["original", "rep2", "rep3", "thinking"]
REPS = ["original", "rep2", "rep3"]

LABEL = {"primary": "Primary category", "subcategory": "Subcategory",
         "disp_determinable": "Disposition, annotator-determinable", "disp_4class": "Disposition, all 4 classes",
         "gcs_presence_exact": "GCS presence and exact value", "gcs_exact": "GCS exact value, annotator-scored",
         "gcs_band": "GCS severity band", "trauma_mechanism": "Trauma mechanism, annotator TRAUMA",
         "trauma_mechanism_both": "Trauma mechanism, annotator and model TRAUMA"}
EN = {"belirlenemez": "undeterminable", "yok": "none", "": "(empty)"}


def en(x):
    return EN.get(x, x)


def f3(x):
    return "—" if x is None or x != x else "%.3f" % x


def p1(x):
    return "—" if x is None or x != x else "%.1f" % (100 * x)


def pp(x):
    return "—" if x is None or x != x else "%+.1f" % (100 * x)


def k3(x):
    return "—" if x is None or x != x else "%+.3f" % x


TABLES = {}   # name -> (header, rows)


def table(name, header, rows):
    TABLES[name] = (header, rows)
    md = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    md += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(md) + "\n\n*CSV: `%s.csv`*\n" % name


# ---------------------------------------------------------------- compute
def sanity(R):
    rows, key, irr = R["rows"], R["key"]["tasks"], R["irrj"]["tasks"]
    sc = [r for r in rows if r["h_gcs"] != ""]
    both = [r for r in sc if r["m_gcs"] != ""]
    tr = [r for r in rows if r["h_primary"] == "TRAUMA"]
    checks = [  # label, n, manuscript string, recomputed string
        ("Primary category accuracy", key["primary"]["n"], "89.4", p1(key["primary"]["acc"])),
        ("Primary category κ", key["primary"]["n"], "0.861", f3(key["primary"]["kappa"])),
        ("Primary category n", None, "12748", str(key["primary"]["n"])),
        ("Subcategory accuracy", key["subcategory"]["n"], "70.6", p1(key["subcategory"]["acc"])),
        ("Subcategory κ", key["subcategory"]["n"], "0.693", f3(key["subcategory"]["kappa"])),
        ("Disposition determinable n", None, "10372", str(key["disp_determinable"]["n"])),
        ("Disposition determinable accuracy", key["disp_determinable"]["n"], "76.9", p1(key["disp_determinable"]["acc"])),
        ("Disposition determinable κ", key["disp_determinable"]["n"], "0.595", f3(key["disp_determinable"]["kappa"])),
        ("Disposition 4-class accuracy", key["disp_4class"]["n"], "71.2", p1(key["disp_4class"]["acc"])),
        ("GCS presence and exact value accuracy", key["gcs_presence_exact"]["n"], "93.4", p1(key["gcs_presence_exact"]["acc"])),
        ("GCS exact n", None, "10142", str(key["gcs_exact"]["n"])),
        ("GCS exact accuracy", key["gcs_exact"]["n"], "91.9", p1(key["gcs_exact"]["acc"])),
        ("GCS exact κ", key["gcs_exact"]["n"], "0.781", f3(key["gcs_exact"]["kappa"])),
        ("GCS omitted by model (annotator scored)", len(sc), "524", str(len(sc) - len(both))),
        ("GCS both recorded, n", None, "9618", str(len(both))),
        ("GCS both recorded, values agree", len(both), "9322", str(sum(r["h_gcs"] == r["m_gcs"] for r in both))),
        ("GCS band accuracy", key["gcs_band"]["n"], "94.3", p1(key["gcs_band"]["acc"])),
        ("GCS band κ", key["gcs_band"]["n"], "0.888", f3(key["gcs_band"]["kappa"])),
        ("Trauma mechanism n", None, "5156", str(key["trauma_mechanism"]["n"])),
        ("Trauma mechanism accuracy", key["trauma_mechanism"]["n"], "80.1", p1(key["trauma_mechanism"]["acc"])),
        ("Trauma mechanism κ", key["trauma_mechanism"]["n"], "0.691", f3(key["trauma_mechanism"]["kappa"])),
        ("Trauma: model unknown (incl. not trauma)", len(tr), "618", str(sum((r["m_mech"] or "unknown") == "unknown" for r in tr))),
        ("Trauma: annotator unknown", len(tr), "182", str(sum((r["h_mech"] or "unknown") == "unknown" for r in tr))),
        ("Trauma: model not TRAUMA", len(tr), "194", str(sum(r["m_primary"] != "TRAUMA" for r in tr))),
    ]
    for k, mhm, mlight, nn in (("primary", "0.803", "0.932", None), ("subcategory", "0.676", "0.873", None),
                               ("disp_determinable", "0.502", "0.758", "157"), ("gcs_exact", "0.838", "0.920", "184"),
                               ("gcs_band", "0.874", "0.896", None), ("trauma_mechanism", "0.708", "0.801", "75")):
        s = irr[k]
        checks.append(("Substudy %s: mean model–annotator κ" % LABEL[k], s["n_events"], mhm, f3(s["mean_hm"])))
        checks.append(("Substudy %s: Light κ" % LABEL[k], s["n_events"], mlight, f3(s["light_hh"])))
        if nn:
            checks.append(("Substudy %s: n" % LABEL[k], None, nn, str(s["n_events"])))
    out = [[c[0], "" if c[1] is None else c[1], c[2], c[3], "match" if c[2] == c[3] else "MISMATCH"] for c in checks]
    return out


def confusion(pairs, labels):
    c = Counter(pairs)
    return [[en(h)] + [c[(h, m)] for m in labels] + [sum(c[(h, m)] for m in labels)] for h in labels]


def main():
    os.makedirs(BUNDLE, exist_ok=True)
    R = {}
    R["original"] = A.run_scripts("original")
    S = sanity(R["original"])
    md_sanity = table("s2_sanity_check", ["Check", "n", "Manuscript", "Recomputed", "Result"], S)
    if any(r[-1] != "match" for r in S):
        open(os.path.join(BUNDLE, "SANITY_FAILED.md"), "w", encoding="utf-8").write(
            "# Sanity check failed — bundle not built\n\n" + md_sanity)
        shutil.rmtree(A.MIRROR, ignore_errors=True)
        print("SANITY MISMATCH — stopped; see bundle/SANITY_FAILED.md")
        sys.exit(1)
    print("sanity check: all %d values match" % len(S), flush=True)
    for run in RUNS[1:]:
        R[run] = A.run_scripts(run)
    shutil.rmtree(A.MIRROR, ignore_errors=True)
    M1 = R["original"]["m1"]
    I2 = R["original"]["irr"]
    md = {"s2": md_sanity}

    # ---------------- section 1: provenance
    idx = RS.dict_index()
    meta = {"original": json.load(open(os.path.join(DATA, "original_batches_meta.json")))}
    man = {}
    for run in RUNS[1:] + ["pilot_thinking"]:
        meta[run] = json.load(open(os.path.join(DATA, "runs", run, "batches_meta.json")))
        man[run] = json.load(open(os.path.join(DATA, "runs", run, "manifest.json"), encoding="utf-8"))
    orig_resp = [json.loads(l) for l in open(A.os.path.join(PROJECT, "analysis", "rerun_pilot_500", "full_12656", "responses_B4.jsonl"), encoding="utf-8")]
    prov = []
    for run in RUNS:
        dates = sorted({m["created_at"][:10] for m in meta[run]})
        span = "%s – %s UTC" % (min(m["created_at"] for m in meta[run])[11:16], max(m["ended_at"] for m in meta[run])[11:16])
        if run == "original":
            models = Counter(r["model"] for r in orig_resp)
            n = len(orig_resp)
            ok = sum(r["ok"] for r in orig_resp)
            errored = expired = retried = 0
            trunc = sum(r.get("stop_reason") == "max_tokens" for r in orig_resp)
            rows, bad = RS.model_rows(orig_resp, lambda c: c.split("_", 1)[1])
            invalid = len(bad)
        else:
            s, f = man[run]["summary"], man[run]["failures"]
            models, n = Counter(s["models_returned"]), s["n_requests"]
            rt = s["result_types"]
            ok, errored, expired = rt.get("succeeded", 0), rt.get("errored", 0), rt.get("expired", 0)
            retried, trunc, invalid = len(man[run]["retries"]), len(f["max_tokens"]), len(f["unparseable_json"])
        prov.append([run, ", ".join(dates), span, "; ".join("%s (%d)" % kv for kv in models.items()), n,
                     n - invalid - (n - ok), errored, expired, retried, trunc, invalid])
    md["s1_runs"] = table("s1_runs", ["Run", "Date", "Batch window", "Model string returned (n)", "Requests",
                                      "Valid JSON", "Errored", "Expired", "Retried", "Truncated (max_tokens)",
                                      "Invalid JSON"], prov)

    # hashes per run, recomputed from the request files
    def req_hashes(path, hid):
        sysh, sch, ev = set(), set(), []
        for l in open(path, encoding="utf-8"):
            r = json.loads(l)
            p = r["params"]
            sysh.add(RS.sha(p["system"][0]["text"]))
            sch.add(RS.sha(RS.canon(p["output_config"]["format"]["schema"])))
            ev.append(hid(r["custom_id"]))
        return sysh, sch, RS.sha("\n".join(sorted(ev))), len(ev)
    H = {"original": req_hashes(RS.ORIG_REQ, lambda c: c.split("_", 1)[1])}
    for run in RUNS[1:]:
        H[run] = req_hashes(os.path.join(DATA, "runs", run, "requests.jsonl"), lambda c: idx[c])
    o = H["original"]
    hrows = []
    for run in RUNS:
        s, c, e, n = H[run]
        assert len(s) == 1 and len(c) == 1
        s, c = next(iter(s)), next(iter(c))
        hrows.append([run, s, c, e, n, "yes" if (s, c, e) == (next(iter(o[0])), next(iter(o[1])), o[2]) else "NO"])
    md["s1_hashes"] = table("s1_hashes", ["Run", "System prompt SHA-256", "Schema SHA-256 (canonical JSON)",
                                          "Event-set SHA-256", "Events", "Matches original"], hrows)

    # ---------------- section 4: tokens and cost
    tc = list(csv.reader(open(os.path.join(SENS, "tokens_cost_by_run.csv"), encoding="utf-8")))
    trows = [[r[0], r[1], r[3], r[4], r[5], r[6], r[7], "%.3f" % float(r[8]), "%.3f" % float(r[9])] for r in tc[1:]]
    md["s4_tokens"] = table("s4_tokens_cost", ["Run", "Events", "Input", "Cache creation", "Cache read",
                                               "Output (incl. thinking)", "of which thinking", "Cost (USD)",
                                               "Cost per 1,000 events (USD)"], trows)
    th = man["thinking"]["summary"]
    zero = sum(1 for l in open(os.path.join(DATA, "runs", "thinking", "records.jsonl"), encoding="utf-8")
               if not (json.loads(l)["usage"].get("output_tokens_details") or {}).get("thinking_tokens"))
    md["s4_dist"] = table("s4_thinking_token_distribution", ["Quantity (per event, thinking run)", "n", "Median",
                                                             "Q1", "Q3", "Maximum"],
                          [["Thinking tokens", th["n_requests"]] + [th["thinking_tokens"][k] for k in ("median", "q1", "q3", "max")],
                           ["Output tokens (incl. thinking)", th["n_requests"]] + [th["output_tokens"][k] for k in ("median", "q1", "q3", "max")],
                           ["Events with 0 thinking tokens", th["n_requests"], zero, "", "", ""]])

    # ---------------- section 3: pilot
    ps = man["pilot_thinking"]["summary"]
    pf = man["pilot_thinking"]["failures"]
    per_event = ps["cost_usd"] / ps["n_requests"]
    md["s3"] = table("s3_pilot", ["Item", "Value"], [
        ["Events (validation sample, seed 20261122)", ps["n_requests"]],
        ["Result types", "; ".join("%s %d" % kv for kv in ps["result_types"].items())],
        ["Valid JSON", ps["n_requests"] - len(pf["unparseable_json"])],
        ["stop_reason", "; ".join("%s %d" % kv for kv in ps["stop_reasons"].items())],
        ["max_tokens truncations / refusals", "%d / %d" % (len(pf["max_tokens"]), len(pf["refusal"]))],
        ["Thinking tokens median (IQR), max", "%d (%d–%d), %d" % tuple(ps["thinking_tokens"][k] for k in ("median", "q1", "q3", "max"))],
        ["Output tokens median (IQR), max", "%d (%d–%d), %d" % tuple(ps["output_tokens"][k] for k in ("median", "q1", "q3", "max"))],
        ["Cache creation / cache read tokens", "%d / %d" % (ps["token_totals"]["cache_creation_input_tokens"], ps["token_totals"]["cache_read_input_tokens"])],
        ["Batch wall-clock (min)", ", ".join(str(x) for x in ps["batch_wallclock_min"])],
        ["Model string returned", "; ".join("%s (%d)" % kv for kv in ps["models_returned"].items())],
        ["Actual cost (USD)", "%.3f" % ps["cost_usd"]],
        ["Extrapolated full thinking run, 12,656 events (USD)", "%.2f" % (per_event * 12656)],
        ["Extrapolated each repeat (original run cost, same prices) (USD)", "%.2f" % float(tc[1][8])],
    ])

    # ---------------- section 5: run-to-run
    model = {run: {r["case_id"]: r for r in A.read_csv(A.RUNS[run])} for run in RUNS}
    evs = sorted({r["case_id"] for r in R["original"]["rows"]}, key=int)
    fields = [("Primary category", lambda r: r["primary_category"]), ("Subcategory", lambda r: r["subcategory"]),
              ("Disposition (4 classes)", lambda r: r["disposition"]), ("GCS score", lambda r: r["gcs"] or "none"),
              ("GCS severity band", lambda r: M1.band(r["gcs"])),
              ("Trauma mechanism", lambda r: r["trauma_mechanism"] or "not_trauma")]
    rr = []
    for name, fv in fields:
        items = [[fv(model[run][e]) for run in REPS] for e in evs]
        ident = sum(len(set(i)) == 1 for i in items)
        rr.append([name, len(items), ident, p1(ident / len(items)), f3(I2.fleiss(items))])
    md["s5_fields"] = table("s5_run_to_run_fields", ["Field", "n events", "Identical in all 3 runs, n",
                                                      "Identical, %", "Fleiss κ (3 runs)"], rr)

    def mech_both(rows):
        return A.mech_both_pairs(rows)
    tasks = [(key, flt, hv, mv, mets) for _, key, flt, hv, mv, mets in M1.TASKS]
    V = defaultdict(dict)   # (key, metric) -> run -> (value, n)
    for run in RUNS:
        rows = R[run]["rows"]
        for key, flt, hv, mv, mets in tasks:
            p = [(hv(r), mv(r)) for r in rows if flt(r)]
            for met in ("acc", "kappa"):
                if met in mets:
                    V[(key, met)][run] = (M1.FN[met](p), len(p))
                    assert abs(V[(key, met)][run][0] - R[run]["key"]["tasks"][key][met]) < 1e-12
        p = mech_both(rows)
        V[("trauma_mechanism_both", "acc")][run] = (M1.acc(p), len(p))
        V[("trauma_mechanism_both", "kappa")][run] = (M1.kappa(p), len(p))
    mo, RANGE = [], {}
    for (key, met), d in V.items():
        xs = [d[r][0] for r in REPS]
        RANGE[(key, met)] = max(xs) - min(xs)
        fmt = p1 if met == "acc" else f3
        rfmt = (lambda x: "%.1f" % (100 * x)) if met == "acc" else (lambda x: "%.3f" % x)
        mo.append([LABEL[key], "accuracy, %" if met == "acc" else "κ", "/".join(sorted({str(d[r][1]) for r in REPS})),
                   fmt(d["original"][0]), fmt(d["rep2"][0]), fmt(d["rep3"][0]), rfmt(RANGE[(key, met)])])
    md["s5_outcomes"] = table("s5_run_to_run_outcomes", ["Outcome", "Metric", "n", "Original", "rep2", "rep3",
                                                          "Range (max − min)"], mo)

    # ---------------- section 6: thinking vs original, paired event-level bootstrap (recomputed)
    ro, rt = R["original"]["rows"], R["thinking"]["rows"]
    by_ev = defaultdict(list)
    for i, r in enumerate(ro):
        by_ev[r["case_id"]].append(i)
    ev6 = sorted(by_ev, key=int)
    comps = []
    for key, flt, hv, mv, mets in tasks:
        for met in ("acc", "kappa"):
            if met in mets:
                comps.append((key, met, lambda rows, flt=flt, hv=hv, mv=mv, fn=M1.FN[met]: fn([(hv(r), mv(r)) for r in rows if flt(r)])))
    for met, fn in (("acc", M1.acc), ("kappa", M1.kappa)):
        comps.append(("trauma_mechanism_both", met, lambda rows, fn=fn: fn(mech_both(rows))))
    rnd = random.Random(A.SEED)
    boots = [[] for _ in comps]
    for _ in range(A.N_BOOT):
        ix = [i for e in (ev6[rnd.randrange(len(ev6))] for _ in ev6) for i in by_ev[e]]
        so, st = [ro[i] for i in ix], [rt[i] for i in ix]
        for j, c in enumerate(comps):
            d = c[2](st) - c[2](so)
            if d == d:
                boots[j].append(d)
    stored = {(r["task"], r["metric"]): r for r in csv.DictReader(open(os.path.join(SENS, "thinking_vs_original.csv"), encoding="utf-8"))}
    tv = []
    for j, (key, met, fn) in enumerate(comps):
        b = sorted(boots[j])
        lo, hi = b[int(0.025 * len(b))], b[int(0.975 * len(b)) - 1]
        o, t = V[(key, met)]["original"], V[(key, met)]["thinking"]
        d = t[0] - o[0]
        st_ = stored[(key, met)]
        assert all(abs(float(st_[k]) - v) < 6e-5 for k, v in (("diff_thinking_minus_original", d), ("diff_ci_lo", lo), ("diff_ci_hi", hi))), key
        fmt, dfmt = (p1, pp) if met == "acc" else (f3, k3)
        unit = " (pp)" if met == "acc" else ""
        tv.append([LABEL[key], ("accuracy, %" if met == "acc" else "κ"), o[1], t[1], fmt(o[0]), fmt(t[0]),
                   dfmt(d) + unit, "%s to %s" % (dfmt(lo), dfmt(hi)),
                   ("%.1f" % (100 * RANGE[(key, met)])) if met == "acc" else "%.3f" % RANGE[(key, met)],
                   "yes" if abs(d) > RANGE[(key, met)] else "no", len(b)])
    md["s6_paired"] = table("s6_thinking_vs_original", ["Outcome", "Metric", "n original", "n thinking", "Original",
                                                         "Thinking", "Δ thinking − original", "95% CI",
                                                         "Run-to-run range", "abs(Δ) > range", "Valid bootstrap replicates"], tv)

    # confusion matrices, F1, counts (scored annotations; counts only)
    prim = sorted({r["h_primary"] for r in ro} | {r["m_primary"] for run in RUNS for r in R[run]["rows"]})
    disp = ["discharge", "admission", "surgery", "belirlenemez"]
    mech = ["fall", "traffic", "assault", "sport", "work", "gunshot", "other", "unknown"]
    tax = defaultdict(set)
    for r in A.read_csv(os.path.join(A.W_RAW, "taxonomy.csv")):
        if r["subcategory_code"]:
            tax[r["primary_code"]].add(r["subcategory_code"])
    md["s6_conf"], md["s6_f1"], cnt = [], [], []
    for run in RUNS:
        rows = R[run]["rows"]
        md["s6_conf"].append("**%s — primary category** (rows annotator, columns model; n=%d)\n\n" % (run, len(rows)) +
                             table("s6_confusion_primary_%s" % run, ["Annotator \\ Model"] + prim + ["Total"],
                                   confusion([(r["h_primary"], r["m_primary"]) for r in rows], prim)))
        md["s6_conf"].append("**%s — disposition, 4 classes** (n=%d)\n\n" % (run, len(rows)) +
                             table("s6_confusion_disposition_%s" % run, ["Annotator \\ Model"] + [en(x) for x in disp] + ["Total"],
                                   confusion([(r["h_disp"], r["m_disp"]) for r in rows], disp)))
        tr = [r for r in rows if r["h_primary"] == "TRAUMA"]
        mlab = mech + ["model_not_trauma"]
        mp = [((r["h_mech"] or "unknown"), (r["m_mech"] or "unknown") if r["m_primary"] == "TRAUMA" else "model_not_trauma") for r in tr]
        c = Counter(mp)
        md["s6_conf"].append(("**%s — trauma mechanism** (annotator TRAUMA, n=%d; the metric scores 'model_not_trauma' as unknown)\n\n" % (run, len(tr))) +
                             table("s6_confusion_mechanism_%s" % run, ["Annotator \\ Model"] + mlab + ["Total"],
                                   [[h] + [c[(h, m)] for m in mlab] + [sum(c[(h, m)] for m in mlab)] for h in mech]))
        p = [(r["h_primary"], r["m_primary"]) for r in rows]
        tp, hc, mc = Counter(), Counter(h for h, _ in p), Counter(m for _, m in p)
        for h, m in p:
            if h == m:
                tp[h] += 1
        md["s6_f1"].append([run] + ["%.3f" % (2 * tp[k] / (hc[k] + mc[k])) if hc[k] + mc[k] else "—" for k in prim])
        sc = [r for r in rows if r["h_gcs"] != ""]
        scored_ev = {r["case_id"] for r in rows}
        mo_ev = [model[run][e] for e in scored_ev]
        cnt.append([run, len(rows), sum(r["m_disp"] == "discharge" for r in rows),
                    sum(r["m_disp"] == "belirlenemez" for r in rows), sum(r["m_primary"] == "OTHER" for r in rows),
                    len(tr), sum(x[1] in ("unknown", "model_not_trauma") for x in mp),
                    sum(x[1] == "model_not_trauma" for x in mp), sum(x[1] == "work" for x in mp),
                    len(sc), sum(r["m_gcs"] == "" for r in sc), len(mo_ev),
                    sum(1 for r in mo_ev if r["subcategory"] and r["subcategory"] not in tax[r["primary_category"]]),
                    sum(1 for r in mo_ev if not r["subcategory"])])
    md["s6_f1"] = ("Per-class F1, primary category (2TP / (annotator n + model n); scored annotations n=12,748)\n\n" +
                   table("s6_f1_primary", ["Run"] + prim, md["s6_f1"]))
    md["s6_counts"] = table("s6_counts", ["Run", "Scored annotations", "Model discharge", "Model undeterminable",
                                          "Model OTHER", "Annotator TRAUMA annotations",
                                          "Model unknown mechanism (incl. not trauma)", "of which model not TRAUMA",
                                          "Model occupational (work)", "Annotator recorded GCS",
                                          "GCS omitted by model", "Scored events (model outputs)",
                                          "Subcategory not in model's primary category", "Subcategory empty"], cnt)

    # ---------------- section 7: substudy
    sub = []
    for run in RUNS:
        for _, key, *_ in I2.TASKS:
            s = R[run]["irrj"]["tasks"][key]
            ci = s["ci"]
            sub.append([run, LABEL[key], s["n_events"], f3(s["mean_hm"]), "%s to %s" % (f3(ci["mean_hm"][0]), f3(ci["mean_hm"][1])),
                        f3(s["light_hh"]), "%s to %s" % (f3(ci["light_hh"][0]), f3(ci["light_hh"][1])),
                        k3(s["diff"]), "%s to %s" % (k3(ci["diff"][0]), k3(ci["diff"][1]))])
    md["s7"] = table("s7_substudy", ["Run", "Outcome", "n events", "Mean model–annotator κ", "95% CI", "Light κ (annotators)",
                                     "95% CI", "Difference (model − Light)", "95% CI"], sub)

    # ---------------- plan provenance
    plan_p = os.path.join(HERE, "ANALYSIS_PLAN.md")
    st = os.stat(plan_p)
    ctime = dt.datetime.fromtimestamp(st.st_ctime, dt.timezone.utc).isoformat(timespec="seconds")
    mtime = dt.datetime.fromtimestamp(st.st_mtime, dt.timezone.utc).isoformat(timespec="seconds")
    first_fetch = min(json.loads(l)["fetched_at"] for run in RUNS[1:]
                      for l in open(os.path.join(DATA, "runs", run, "records.jsonl"), encoding="utf-8"))
    pilot_fetch = min(json.loads(l)["fetched_at"] for l in open(os.path.join(DATA, "runs", "pilot_thinking", "records.jsonl"), encoding="utf-8"))
    first_submit = min(m["created_at"] for run in RUNS[1:] for m in meta[run])
    plan = open(plan_p, encoding="utf-8").read()
    write_md(md, ctime, mtime, first_fetch, pilot_fetch, first_submit, meta["pilot_thinking"][0]["created_at"], plan)


# ---------------------------------------------------------------- markdown
PHASE1 = """| # | Manuscript description | Code / request files | Status |
|---|---|---|---|
| 1 | Thinking disabled | `"thinking": {"type": "disabled"}` sent explicitly; effort not set (default medium, where disabling is allowed) | consistent |
| 2 | Temperature not set (provider default) | no temperature/top_p/top_k sent; SDK 2.3.0 sends API version 2026-10-21, under which any temperature value is rejected | consistent |
| 3 | Max output 1,000 tokens | `"max_tokens": 1000`; original maximum used 518 | consistent |
| 4 | Message Batches API | 4 batches (3,200/3,200/3,200/3,056), Nov 11, 2026, 12:20–12:32 UTC | consistent |
| 5 | Structured outputs | `output_config.format` = json_schema (schema identical to `schema_v2.json`) | consistent |
| 6 | "The system prompt was cached" | `cache_control: {"type": "ephemeral"}` (5-minute TTL) on the system block | consistent; TTL not stated in manuscript |
| 7 | 12,654 annotated events | 12,656 events sent; the 2 extra events were annotated only by an excluded annotator (A5) and are not scored | count differs, explained |
| 8 | "Only de-identified text was sent" | additionally, at request build time, dates are masked with a date placeholder token and numbers of ≥7 digits as [NO]; text = processed merged text, falling back to the raw merged note | preprocessing not described |
| 9 | Output handling rules | implemented in `export_writing.py` (strict JSON parse) and `06_score.py` (regex JSON parse); neither documents handling of invalid JSON, truncation or refusal; none occurred | rule for unusable output not stated in manuscript |
| 10 | Model version | API returns only the alias `claude-haiku-5-5`; no dated snapshot | version beyond alias unverifiable |
| 11 | — | original raw responses stored no request IDs or per-request timestamps (batch timestamps retrieved later from the API) | record-keeping gap |
| 12 | System prompt in English (Appendix 3) | prompt as sent: 12,942 bytes UTF-8, LF line endings; on-disk copies use CRLF (different file hash, identical text) | consistent; hash basis noted |
"""

DOCS = """| Topic | Documentation (checked 2026-11-22, platform.claude.com) | What was used |
|---|---|---|
| Thinking on/off, Haiku 5.5 | No `thinking` field or `{"type":"adaptive"}` = adaptive thinking (on by default); `{"type":"disabled"}` accepted at effort `high` or below; default effort `medium`; an explicit default equals omission | original/rep2/rep3: `{"type":"disabled"}`, no effort; thinking: `{"type":"adaptive"}`, no effort |
| Thinking with structured outputs | No incompatibility listed; the Haiku 5.5 prompting guide recommends adaptive thinking when requesting JSON output. The docs do not state explicitly that the schema constrains only the final text | thinking run used the unchanged `output_config.format`; 12,656/12,656 valid JSON |
| Temperature with thinking | On Haiku 5.5 non-default sampling values return 400 regardless of thinking; from API version 2026-10-21 any `temperature` value returns 400 | not sent in any run |
| Max output | 128K `max_tokens` (300K in batches with a beta header) | 1,000 (thinking off), 16,000 (thinking) |
| Batch limits | 100,000 requests or 256 MB per batch; 24-h expiry; results downloadable 29 days | 4 batches per run, ≤3,200 requests, ≤62 MB |
| Caching | Changing the thinking mode invalidates the cache; batch cache hits best-effort | same `cache_control` as original in all runs |
"""

PARAMS = """| Parameter | original (Nov 11) | rep2, rep3 | thinking |
|---|---|---|---|
| model | `claude-haiku-5-5` | same | same |
| thinking | `{"type": "disabled"}` | same | `{"type": "adaptive"}` (no effort field → default medium) |
| max_tokens | 1000 | same | 16000 |
| temperature / top_p / top_k | not sent | same | same |
| output_config | `{"format": {"type": "json_schema", "schema": <schema_v2>}}`, no effort | same | same |
| system | 1 text block, `cache_control: {"type": "ephemeral"}` | same | same |
| messages | 1 user message per event | byte-identical | byte-identical |
| Request body vs original | — | byte-identical (only `custom_id` and batch differ) | differs only in `thinking` and `max_tokens` |
| custom_id | arm prefix + event ID | opaque sequential number (no event ID) | opaque sequential number (no event ID) |
"""

DEVIATIONS = """| # | Deviation | Reason |
|---|---|---|
| 1 | `custom_id` is an opaque sequential number instead of the event ID | user decision (data protection, KVKK): no hospital-side identifier sent to the provider; map kept locally |
| 2 | Latency reported as batch wall-clock time, not per request | the Batch API does not report per-request latency |
| 3 | Per-request "request ID" stored as the message ID; timestamps are batch-level plus local fetch time | batch results carry no per-request request ID or timestamps |
| 4 | Run-to-run analysis also reported the confidence field (in the analysis CSV; omitted here per this bundle's field list) | added in ANALYSIS_PLAN.md before results |
| 5 | "Annotator and model TRAUMA" subset defined by each run's own model labels (n differs: 4,962 vs 5,017) | definition fixed in ANALYSIS_PLAN.md before results |
| 6 | Writing-folder scripts run unmodified on a scratch mirror of `data/raw` | no edits to the writing folder or manuscript |
| 7 | Bundle written to `data/raw/sensitivity/outputs/sensitivity/bundle/` | keeps all outputs under a gitignored data folder |
| 8 | No retries performed | no request errored or expired |
"""


def write_md(md, ctime, mtime, first_fetch, pilot_fetch, first_submit, pilot_submit, plan):
    summary = open(os.path.join(SENS, "results_summary.md"), encoding="utf-8").read()
    methods = open(os.path.join(SENS, "methods_draft.md"), encoding="utf-8").read()
    L = ["# Results bundle — reproducibility and thinking-mode sensitivity (Claude Haiku 5.5)\n",
         "Aggregate statistics only. Generated 2026-11-22 by `analysis/sensitivity/build_bundle.py` (no API calls). "
         "κ to 3 decimals, percentages to 1 decimal; differences computed from unrounded values.\n",
         "## 1. Provenance\n", "### Runs\n", md["s1_runs"],
         "### Request parameters (diff from original)\n", PARAMS,
         "### Hashes (recomputed from each run's request file)\n", md["s1_hashes"],
         "### API documentation vs what was used\n", DOCS,
         "### Phase 1 discrepancies between code and manuscript\n", PHASE1,
         "### ANALYSIS_PLAN.md\n",
         "| Item | Value |\n|---|---|\n"
         "| Git history | none (file is untracked in git; filesystem times used) |\n"
         "| Created (filesystem) | %s |\n| Last modified (filesystem) | %s |\n"
         "| Pilot submitted | %s |\n| Pilot results retrieved | %s |\n"
         "| First full-run batch submitted | %s |\n| First full-run result retrieved | %s |\n" % (
             ctime, mtime, pilot_submit, pilot_fetch, first_submit, first_fetch),
         "\nPlan, verbatim:\n", "````markdown\n" + plan.rstrip() + "\n````\n",
         "### Deviations from the plan\n", DEVIATIONS,
         "## 2. Sanity check against the manuscript (original run, recomputed)\n", md["s2"],
         "## 3. Pilot (thinking configuration, 100 events; not used in any analysis)\n", md["s3"],
         "## 4. Tokens and cost\n", "Batch prices, Haiku 5.5, prompts ≤100K tokens: input $0.05/MTok, output $0.25/MTok, "
         "5-min cache write 1.25× input, cache read 0.1× input.\n\n", md["s4_tokens"], md["s4_dist"],
         "## 5. Run-to-run variability (original, rep2, rep3)\n", "Fields, 12,549 scored events:\n\n", md["s5_fields"],
         "Main outcomes against the annotators (accuracy and κ):\n\n", md["s5_outcomes"],
         "## 6. Thinking vs original\n",
         "Paired difference with 95% CI from an event-level cluster bootstrap (1000 replicates, seed 20261123). "
         "The range is from the 3 thinking-off runs; the thinking configuration was run once. pp = percentage points.\n\n",
         md["s6_paired"], "### Confusion matrices (counts)\n"] + md["s6_conf"] + [
         "### Per-class F1\n", md["s6_f1"], "### Counts\n",
         "Annotation-level unless stated; subcategory columns are per model output for the scored events.\n\n", md["s6_counts"],
         "## 7. Substudy (events labeled by all 4 annotators; `02_irr240.py`, event-level bootstrap as in that script)\n", md["s7"],
         "## 8. Draft text (verbatim)\n", "### Results summary\n", "````markdown\n" + summary.rstrip() + "\n````\n",
         "### Draft Methods paragraph\n", "````markdown\n" + methods.rstrip() + "\n````\n",
         "## 9. Open issues\n", "%%OPEN%%\n"]
    text = "\n".join(L)
    if os.path.exists(TMP):
        shutil.rmtree(TMP)
    os.makedirs(TMP)
    for name, (h, rows) in TABLES.items():
        with open(os.path.join(TMP, name + ".csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(h)
            w.writerows(rows)
    open(os.path.join(TMP, "RESULTS_BUNDLE.md"), "w", encoding="utf-8").write(text)
    print("draft written to", TMP, "— run scan next")


if __name__ == "__main__":
    main()
