# -*- coding: utf-8 -*-
"""Multimedia Appendix 3 — Supplementary Tables S1–S8 and S12–S14 (manuscript numbering), event level;
the combined appendix file also contains S9–S11 from 05_tables_figures.py.

    ../llm_emergency_notes/.venv_fig/Scripts/python.exe analysis/scripts/08_supplementary_tables.py

Girdi : analysis/outputs/{key_metrics,secondary_metrics}.json, perclass_*.csv (01/03; olay başına 1 anotasyon),
        analysis/outputs/sensitivity_event_level/*.csv (analyze_sensitivity_event_level.py, kaynak depo),
        data/raw/taxonomy.csv
Çıktı : manuscript/tables/supplementary/TableS{1..8,12..14}_*.docx ve tek dosya MultimediaAppendix3_S1-S14.docx
Biçim ve yardımcılar 05_tables_figures.py'den (table, new_doc, etiketler) alınır.
Not: S9–S11 05_tables_figures.py tarafından üretilir (TableS9/S10/S11; 25 Kasım'da makale numarasına eşitlendi).
"""
import csv
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("t05", os.path.join(HERE, "05_tables_figures.py"))
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
OUT, ROOT = T.OUT, T.ROOT
SENS = os.path.join(OUT, "sensitivity_event_level")
DST = os.path.join(ROOT, "manuscript", "tables", "supplementary")

UNIT = ("Unit of analysis: consultation event, with 1 annotation per event (that of the annotator to whom the event was "
        "allocated; for 25 events without such an annotation, the earliest scored annotation).")
TASKS = ["primary", "subcategory", "disp_determinable", "disp_4class", "gcs_presence_exact", "gcs_exact", "gcs_band",
         "trauma_mechanism"]
ACC_K = lambda d: "{:.1f} · {}".format(100 * d["acc"], "—" if d.get("kappa") is None else "{:.3f}".format(d["kappa"]))


def rd(p):
    return list(csv.DictReader(open(p, encoding="utf-8")))


def f3(x):
    return "{:.3f}".format(float(x))


def signed(x, dec=1, scale=100):
    v = float(x) * scale
    return ("−" if v < 0 else "") + "{:.{d}f}".format(abs(v), d=dec)


def kappa_or_dash(task):
    return task not in ("gcs_presence_exact",)


# ------------------------------------------------------------------ per-class tables (S1–S5)
def perclass(name, labels, title, notes, docs, number, first_col="Class", keep=None):
    rows_in = rd(os.path.join(OUT, "perclass_%s.csv" % name))
    rows = []
    for r in rows_in:
        if keep and not keep(r):
            continue
        sup = int(r["support_human"])
        rows.append([labels.get(r["class"], r["class"]), "{:,}".format(sup), "{:,}".format(int(r["n_model"])),
                     f3(r["precision"]) if r["precision"] not in ("", "nan") else "—",
                     f3(r["recall"]) if sup else "—", f3(r["f1"]) if r["f1"] not in ("", "nan") else "—"])
    return rows


def S1(d):
    rows = perclass("primary", T.PRIM, "", [], d, 1)
    T.table(d, "Table S1. Per-class agreement for the primary diagnostic category (n=12,549 events)",
            ["Primary category", "Reference, n", "Model, n", "Precision", "Recall", "F1"], rows,
            [UNIT, "Reference: annotator label. Model: number of events assigned the class by the model. "
             "CNS: central nervous system; CSF: cerebrospinal fluid."], [2.2, 0.9, 0.9, 0.8, 0.8, 0.8])


def S2(d):
    tax = rd(os.path.join(ROOT, "data", "raw", "taxonomy.csv"))
    lab = {r["subcategory_code"]: r["subcategory_label"] for r in tax if r["subcategory_code"]}
    prim_of = {r["subcategory_code"]: r["primary_code"] for r in tax if r["subcategory_code"]}
    order = list(T.PRIM)
    rows_in = rd(os.path.join(OUT, "perclass_subcategory.csv"))
    ref = [r for r in rows_in if int(r["support_human"]) > 0]
    model_only = [r for r in rows_in if int(r["support_human"]) == 0 and r["class"] not in ("", "(boş)")]
    rows = []
    for p in order:
        sub = sorted([r for r in ref if prim_of.get(r["class"]) == p], key=lambda r: -int(r["support_human"]))
        if not sub:
            continue
        rows.append(T.PRIM[p])
        for r in sub:
            rows.append(["    %s (%s)" % (lab.get(r["class"], r["class"]), r["class"]), "{:,}".format(int(r["support_human"])),
                         "{:,}".format(int(r["n_model"])), f3(r["precision"]), f3(r["recall"]), f3(r["f1"])])
    n90 = sum(float(r["f1"]) >= 0.90 for r in ref)
    n50 = sum(float(r["f1"]) < 0.50 for r in ref)
    T.table(d, "Table S2. Per-class agreement for the diagnostic subcategory (%d subcategories present in the reference "
               "standard; n=12,549 events)" % len(ref),
            ["Subcategory (code)", "Reference, n", "Model, n", "Precision", "Recall", "F1"], rows,
            [UNIT, "Subcategories are grouped by the primary category of the code and ordered by frequency in the "
             "reference standard. F1 ≥0.90: %d subcategories; F1 <0.50: %d. The model also used %d codes that were absent "
             "from the reference standard (%s) and returned no subcategory in %s events; these count as disagreements."
             % (n90, n50, len(model_only), ", ".join("%s n=%s" % (r["class"], r["n_model"]) for r in model_only),
                next((r["n_model"] for r in rows_in if r["class"] in ("", "(boş)")), "0"))],
            [3.6, 0.8, 0.8, 0.7, 0.7, 0.7])


def S3(d):
    lab = dict(T.DISP)
    rows = ["Disposition determinable in the reference standard (n=10,211 events; primary disposition outcome)"]
    rows += perclass("disp_determinable", lab, "", [], d, 3)
    rows += ["All events, 4 classes (n=12,549 events)"]
    rows += perclass("disp_4class", lab, "", [], d, 3)
    T.table(d, "Table S3. Per-class agreement for the disposition",
            ["Class", "Reference, n", "Model, n", "Precision", "Recall", "F1"], rows,
            [UNIT, "Undeterminable: disposition recorded as unknown or left blank. In the determinable analysis, a model "
             "output of undeterminable counts as a disagreement (reference n=0 for this class)."],
            [2.4, 0.9, 0.9, 0.8, 0.8, 0.8])


def S4(d):
    rows = perclass("trauma_mechanism", T.MECH, "", [], d, 4)
    T.table(d, "Table S4. Per-class agreement for the trauma mechanism in events labeled as trauma by the annotator "
               "(n=5,144 events)",
            ["Mechanism", "Reference, n", "Model, n", "Precision", "Recall", "F1"], rows,
            [UNIT, "A missing mechanism was treated as unknown; when the model did not classify the event as trauma, its "
             "mechanism was treated as unknown (193 events)."], [2.2, 0.9, 0.9, 0.8, 0.8, 0.8])


def S5(d):
    rows = perclass("gcs_band", T.GCSB, "", [], d, 5)
    T.table(d, "Table S5. Per-class agreement for the GCS severity band (n=12,549 events)",
            ["GCS band", "Reference, n", "Model, n", "Precision", "Recall", "F1"], rows,
            [UNIT, "Only explicitly recorded GCS scores were counted; a missing score was treated as no score recorded. "
             "GCS: Glasgow Coma Scale."], [2.2, 0.9, 0.9, 0.8, 0.8, 0.8])


# ------------------------------------------------------------------ S6–S8
def S6(d, K):
    PA = K["per_annotator"]
    rows = []
    for t in TASKS:
        cells = [T.TASK_LABEL[t]]
        for a in ("A1", "A2", "A3", "A4"):
            v = PA[t][a]
            k = "—" if not kappa_or_dash(t) else "{:.3f}".format(v["kappa"])
            cells.append("{:,} · {:.1f} · {}".format(v["n"], 100 * v["acc"], k))
        rows.append(cells)
    T.table(d, "Table S6. Agreement between the model and the annotators, by annotator",
            ["Outcome", "Annotator 1: n · accuracy, % · κ", "Annotator 2", "Annotator 3", "Annotator 4"], rows,
            [UNIT, "Each event was analyzed with the annotation of the annotator to whom it was allocated, so the "
             "annotator strata do not overlap. κ is not reported for GCS presence and exact value. GCS: Glasgow Coma Scale."],
            [2.6, 1.6, 1.6, 1.6, 1.6])


def strat(S, key, levels, labels):
    rows = []
    for t in TASKS:
        cells = [T.TASK_LABEL[t]]
        for lv in levels:
            v = S[key][t].get(lv)
            if not v:
                cells.append("—")
                continue
            k = "" if not kappa_or_dash(t) else " · {:.3f}".format(v["kappa"])
            cells.append("{:.1f}{} ({:,})".format(100 * v["acc"], k, v["n"]))
        rows.append(cells)
    return rows


def S7(d, S):
    years = sorted(S["by_year"]["primary"])
    rows = ["By study year"] + strat(S, "by_year", years, None)
    T.table(d, "Table S7. Agreement between the model and the annotators, by study year and triage area",
            ["Outcome"] + years, rows, [], [2.3] + [0.95] * len(years))
    tri = ["red", "yellow", "green", "unknown"]
    rows = ["By triage area"] + strat(S, "by_triage", tri, None)
    T.table(d, "", ["Outcome"] + [T.TRIAGE[t] for t in tri], rows,
            [UNIT, "Cells give accuracy, % · Cohen κ (number of events). κ is not reported for GCS presence and exact "
             "value. Triage area not recorded: unknown. GCS: Glasgow Coma Scale."], [2.3, 1.6, 1.6, 1.6, 1.6])


def S8(d, K, S):
    SU, V = K["sensitivity_untuned"], S["validation"]
    rows = []
    for t in TASKS:
        su, v = SU[t], V[t]
        k1 = "—" if not kappa_or_dash(t) else "{:.3f}".format(su["kappa"])
        k2 = "—" if "kappa" not in v or not kappa_or_dash(t) else T.k_ci(v["kappa"], v["kappa_ci"])
        rows.append([T.TASK_LABEL[t], "{:,}".format(su["n"]), "{:.1f}".format(100 * su["acc"]), k1,
                     "{:,}".format(v["n"]), T.pct_ci(v["acc"], v["acc_ci"]), k2])
    T.table(d, "Table S8. Sensitivity analyses: excluding the pilot and holdout samples, and the validation sample alone",
            ["Outcome", "Excluding pilot and holdout: events, n", "Accuracy, %", "κ",
             "Validation sample: events, n", "Accuracy, % (95% CI)", "κ (95% CI)"], rows,
            [UNIT, "The pilot and holdout samples (500 events each) were used during the prompt specification check; the "
             "validation sample (500 events) was not used to rewrite the prompt definitions, but its results were compared "
             "when selecting the final prompt version. 95% CIs from percentile bootstrap resampling "
             "of events (1000 replicates). GCS: Glasgow Coma Scale."],
            [2.4, 1.0, 0.8, 0.7, 1.0, 1.3, 1.3])


# ------------------------------------------------------------------ S12–S14 (repeat and reasoning runs)
RUNLAB = {"original": "Original", "rep2": "Repeat 1", "rep3": "Repeat 2", "thinking": "Reasoning"}
FIELD = {"primary_category": "Primary category", "subcategory": "Subcategory", "confidence": "Confidence",
         "disposition_4class": "Disposition (4 classes)", "gcs_value": "GCS score (value or none)",
         "gcs_band": "GCS severity band", "trauma_mechanism": "Trauma mechanism (or not trauma)"}
TASK_EXTRA = dict(T.TASK_LABEL, trauma_mechanism_both="Trauma mechanism (trauma for annotator and model)")


SENS_RUNS = os.environ.get("SENSITIVITY_RUNS_DIR", os.path.join(ROOT, "data", "restricted", "sensitivity_runs"))
RUNFILE = {"original": os.path.join(ROOT, "data", "raw", "model_b4.csv"),
           "rep2": os.path.join(SENS_RUNS, "rep2", "model_rep2.csv"),
           "rep3": os.path.join(SENS_RUNS, "rep3", "model_rep3.csv"),
           "thinking": os.path.join(SENS_RUNS, "thinking", "model_thinking.csv")}
_EXACT = {}
_RTR = {}


def exact():
    """Unrounded point estimates per run, recomputed with 01_metrics definitions on the event-level rows
    (the sensitivity CSVs are rounded to 4 decimals; their bootstrap CIs are used as is)."""
    if _EXACT:
        return _EXACT
    sp = importlib.util.spec_from_file_location("m01", os.path.join(HERE, "01_metrics.py"))
    M1 = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(M1)
    rows = rd(os.path.join(OUT, "per_annotation.csv"))
    hsh = {a["annotation_id"]: a["hash_id"] for a in rd(os.path.join(ROOT, "data", "raw", "annotations.csv"))}
    tasks = {k: (flt, hv, mv, mets) for _, k, flt, hv, mv, mets in M1.TASKS}
    tasks["trauma_mechanism_both"] = (lambda r: r["h_primary"] == "TRAUMA" and r["m_primary"] == "TRAUMA",
                                      lambda r: r["h_mech"] or "unknown", lambda r: r["m_mech"] or "unknown",
                                      ("acc", "kappa"))
    for run, p in RUNFILE.items():
        m = {r["hash_id"]: r for r in rd(p)}
        R = []
        for r in rows:
            mm = m[hsh[r["annotation_id"]]]
            q = dict(r)
            q.update(m_primary=mm["primary_category"], m_sub=mm["subcategory"], m_disp=mm["disposition"],
                     m_gcs=mm["gcs"], m_mech=mm["trauma_mechanism"])
            R.append(q)
        for k, (flt, hv, mv, mets) in tasks.items():
            pr = [(hv(r), mv(r)) for r in R if flt(r)]
            for met in ("acc", "kappa"):
                if met in mets:
                    _EXACT[(k, met, run)] = (M1.FN[met](pr), len(pr))
    return _EXACT


def run_to_run():
    """Exact identical-output proportions and Fleiss κ across original/rep2/rep3 (02_irr240.fleiss)."""
    sp = importlib.util.spec_from_file_location("m02", os.path.join(HERE, "02_irr240.py"))
    M2 = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(M2)
    if "rtr" in _RTR:
        return _RTR["rtr"]
    prim = {r["annotation_id"] for r in rd(os.path.join(OUT, "per_annotation.csv"))}
    evs = {a["hash_id"] for a in rd(os.path.join(ROOT, "data", "raw", "annotations.csv")) if a["annotation_id"] in prim}
    mods = {run: {r["hash_id"]: r for r in rd(RUNFILE[run])} for run in ("original", "rep2", "rep3")}
    band = lambda g: ("yok" if g == "" else ("13-15" if int(g) >= 13 else ("9-12" if int(g) >= 9 else "3-8")))
    fields = [("primary_category", lambda r: r["primary_category"]), ("subcategory", lambda r: r["subcategory"]),
              ("confidence", lambda r: r["confidence"]), ("disposition_4class", lambda r: r["disposition"]),
              ("gcs_value", lambda r: r["gcs"] or "none"), ("gcs_band", lambda r: band(r["gcs"])),
              ("trauma_mechanism", lambda r: r["trauma_mechanism"] or "not_trauma")]
    out = []
    for name, fv in fields:
        items = [[fv(mods[run][h]) for run in ("original", "rep2", "rep3")] for h in sorted(evs)]
        ident = sum(len(set(it)) == 1 for it in items)
        out.append((name, len(items), ident, M2.fleiss(items)))
    _RTR["rtr"] = out
    return out


def S12(d):
    rows = [[FIELD.get(f, f), "{:,} ({:.1f})".format(ident, 100 * ident / n), "{:.3f}".format(fk)]
            for f, n, ident, fk in run_to_run()]
    T.table(d, "Table S12. Run-to-run variability across the original run and 2 identical repeat runs",
            ["(A) Model output per event (n=12,549 scored events)", "Identical in all 3 runs, n (%)",
             "Fleiss κ across runs"], rows, [], [3.4, 1.8, 1.4])
    V = exact()
    rows = []
    for t in TASKS + ["trauma_mechanism_both"]:
        a = [V[(t, "acc", run)][0] for run in ("original", "rep2", "rep3")]
        k = [V[(t, "kappa", run)][0] if (t, "kappa", run) in V and kappa_or_dash(t) else None
             for run in ("original", "rep2", "rep3")]
        ns = [V[(t, "acc", run)][1] for run in ("original", "rep2", "rep3")]
        cell = lambda i: "{:.1f}".format(100 * a[i]) + ("" if k[i] is None else " ({:.3f})".format(k[i]))
        rng = "{:.1f}".format(100 * (max(a) - min(a))) + ("" if k[0] is None else " ({:.3f})".format(max(k) - min(k)))
        n = "{:,}".format(ns[0]) if len(set(ns)) == 1 else " / ".join("{:,}".format(x) for x in ns)
        rows.append([TASK_EXTRA[t], n, cell(0), cell(1), cell(2), rng])
    T.table(d, "", ["(B) Agreement with the annotators", "Events, n", "Original run, % (κ)", "Repeat 1, % (κ)",
                    "Repeat 2, % (κ)", "Range, percentage points (κ)"], rows,
            [UNIT, "(A) Proportion of events with identical model output in all 3 runs and Fleiss κ across the 3 runs. "
             "(B) Accuracy, % (Cohen κ) in each run; range = maximum − minimum across the 3 runs, computed from "
             "unrounded values. For the trauma mechanism in events labeled as trauma by both the annotator and the model, "
             "n differs between runs (original / repeat 1 / repeat 2). κ is not reported for GCS presence and exact value. "
             "GCS: Glasgow Coma Scale."], [2.6, 1.1, 1.2, 1.2, 1.2, 1.3])


def S13(d):
    tv = rd(os.path.join(SENS, "thinking_vs_original.csv"))
    V = exact()
    rows = []
    for r in tv:
        pct = r["metric"] == "acc"
        o, no = V[(r["task"], r["metric"], "original")]
        t, nt = V[(r["task"], r["metric"], "thinking")]
        reps = [V[(r["task"], r["metric"], x)][0] for x in ("original", "rep2", "rep3")]
        fmt = (lambda x: "{:.1f}".format(100 * float(x))) if pct else f3
        dif = (lambda x: signed(x, 1, 100)) if pct else (lambda x: signed(x, 3, 1))
        rows.append([TASK_EXTRA.get(r["task"], r["task"]), "Accuracy, %" if pct else "κ",
                     "{:,}".format(no) + ("" if no == nt else " / {:,}".format(nt)),
                     fmt(o), fmt(t),
                     "{} ({} to {})".format(dif(t - o), dif(r["diff_ci_lo"]), dif(r["diff_ci_hi"])),
                     dif(max(reps) - min(reps))])
    T.table(d, "Table S13. Agreement with the annotators with reasoning enabled compared with the original run",
            ["Outcome", "Metric", "Events, n", "Original run", "Reasoning run", "Difference (95% CI)",
             "Run-to-run range"], rows,
            [UNIT, "Differences are reasoning minus original, in percentage points for accuracy; 95% CIs from paired "
             "percentile bootstrap resampling of events (1000 replicates; seed 20261123). Run-to-run range: range across "
             "the original run and the 2 identical repeats. For the trauma mechanism in events labeled as trauma by both the "
             "annotator and the model, n differs between runs (original / reasoning). GCS: Glasgow Coma Scale."],
            [2.5, 0.8, 0.9, 0.8, 0.8, 1.5, 0.9])


S7NAME = {"Primary category": "primary", "Subcategory": "subcategory",
          "Disposition, annotator-determinable": "disp_determinable", "Disposition, all 4 classes": "disp_4class",
          "GCS presence and exact value": "gcs_presence_exact", "GCS exact value, annotator-scored": "gcs_exact",
          "GCS severity band": "gcs_band", "Trauma mechanism, annotator TRAUMA": "trauma_mechanism"}


def S14(d):
    # Substudy values are unaffected by the event-level switch (irr240_metrics identical); the 3-decimal values
    # are taken from the 2026-11-22 bundle (rounded from unrounded estimates), the event-level CSV is only 4-dec rounded.
    s7 = rd(os.path.join(SENS, "s7_substudy_from_bundle_20261122.csv"))
    sb = []
    for r in s7:
        ci = r["95% CI"].split(" to ")   # duplicate header: DictReader keeps the last "95% CI" = difference CI
        sb.append({"run": r["Run"], "task": S7NAME[r["Outcome"]], "n_events": r["n events"],
                   "light_kappa_annotators": r["Light κ (annotators)"], "mean_model_annotator_kappa": r["Mean model–annotator κ"],
                   "diff_model_minus_light": r["Difference (model − Light)"],
                   "diff_ci_lo": ci[0].replace("+", ""), "diff_ci_hi": ci[1].replace("+", "")})
    chk = {(r["run"], r["task"]): r for r in rd(os.path.join(SENS, "substudy_by_run.csv"))}
    for r in sb:   # consistency with the event-level rerun (difference only from rounding)
        assert abs(float(r["mean_model_annotator_kappa"]) - float(chk[(r["run"], r["task"])]["mean_model_annotator_kappa"])) < 0.0006
    rows = []
    tasks = []
    for r in sb:
        if r["task"] not in tasks:
            tasks.append(r["task"])
    for t in tasks:
        rs = [r for r in sb if r["task"] == t]
        rows.append("%s (n=%s events; annotator-annotator mean κ %s)" % (T.TASK_LABEL.get(t, t), rs[0]["n_events"],
                                                                     f3(rs[0]["light_kappa_annotators"])))
        for r in rs:
            rows.append(["    " + RUNLAB[r["run"]], f3(r["mean_model_annotator_kappa"]),
                         "{} ({} to {})".format(signed(r["diff_model_minus_light"], 3, 1), signed(r["diff_ci_lo"], 3, 1),
                                                signed(r["diff_ci_hi"], 3, 1))])
    T.table(d, "Table S14. Model-annotator agreement compared with annotator-annotator agreement in the interrater "
               "reliability substudy, by run",
            ["Outcome and run", "Model-annotator mean κ", "Difference, model − annotators (95% CI)"], rows,
            ["Substudy of 239 events labeled by all 4 annotators (unit: event; unchanged by the choice of 1 annotation per "
             "event in the main analysis). Annotator-annotator mean κ is the mean Cohen κ of the 6 annotator pairs (Light "
             "κ) and is the same in every run. 95% CIs from percentile bootstrap resampling of events (1000 replicates). "
             "For restricted outcomes, an event was included only when all 4 annotators met the condition. "
             "GCS: Glasgow Coma Scale."], [3.2, 1.4, 2.0])


class _Into:
    """Lets a 05_tables_figures table function write into the combined document (its own save is skipped)."""
    def __init__(self, doc):
        self._doc = doc

    def __getattr__(self, k):
        return getattr(self._doc, k)

    def save(self, *_):
        pass


def from05(d, fn, data):
    orig = T.new_doc
    T.new_doc = lambda landscape=False: _Into(d)
    try:
        fn(data)
    finally:
        T.new_doc = orig


def main():
    os.makedirs(DST, exist_ok=True)
    K, S = T.J("key_metrics.json"), T.J("secondary_metrics.json")
    builds = [("TableS1_perclass_primary", False, lambda d: S1(d)),
              ("TableS2_perclass_subcategory", False, lambda d: S2(d)),
              ("TableS3_perclass_disposition", False, lambda d: S3(d)),
              ("TableS4_perclass_trauma_mechanism", False, lambda d: S4(d)),
              ("TableS5_perclass_gcs_band", False, lambda d: S5(d)),
              ("TableS6_by_annotator", True, lambda d: S6(d, K)),
              ("TableS7_by_year_triage", True, lambda d: S7(d, S)),
              ("TableS8_sensitivity", True, lambda d: S8(d, K, S)),
              ("TableS9_overlap_families", None, lambda d: from05(d, T.table_s9, T.J("subcategory_deep.json"))),
              ("TableS10_blind_review", None, lambda d: from05(d, T.table_s10, T.J("blind_review_metrics.json"))),
              ("TableS11_family_level", None, lambda d: from05(d, T.table_s11, T.J("subcategory_deep.json"))),
              ("TableS12_run_to_run", True, lambda d: S12(d)),
              ("TableS13_reasoning", True, lambda d: S13(d)),
              ("TableS14_substudy_by_run", False, lambda d: S14(d))]
    allin = T.new_doc(landscape=True)
    h = allin.add_paragraph().add_run("Multimedia Appendix 3. Supplementary Tables S1-S14")
    h.bold = True
    for name, land, fn in builds:
        if land is not None:   # S9–S11: separate files are written by 05_tables_figures.py (manuscript/tables/)
            d = T.new_doc(landscape=land)
            fn(d)
            d.save(os.path.join(DST, name + ".docx"))
        allin.add_page_break()
        fn(allin)
    for old in ("MultimediaAppendix4_S1-S8_S12-S14.docx", "MultimediaAppendix4_S1-S14.docx"):   # earlier appendix numbering
        if os.path.exists(os.path.join(DST, old)):
            os.remove(os.path.join(DST, old))
    allin.save(os.path.join(DST, "MultimediaAppendix3_S1-S14.docx"))
    print("ok:", sorted(os.listdir(DST)))


if __name__ == "__main__":
    main()
