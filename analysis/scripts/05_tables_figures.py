# -*- coding: utf-8 -*-
"""Table 1–3 (.docx) ve Figure 1–4 (300 dpi PNG + TIFF) — yalnız analiz çıktılarından okur.

    python analysis/scripts/05_tables_figures.py

Girdi : analysis/outputs/{key_metrics,irr240_metrics,secondary_metrics,results_extras}.json,
        confusion_primary.csv, perclass_subcategory.csv; data/raw/taxonomy.csv;
        subcategory_deep.json (06), blind_review_metrics.json (07) → ek tablolar S9–S11 (makale numarası, 25 Kasım 2026)
Çıktı : manuscript/tables/Table{1,2,3}_*.docx, TableS9–S11_*.docx, manuscript/figures/Figure{1..4}_*.{png,tif}
Sıra  : 01 → 02 → 03 → 04 → 06 → 07 → 05
Gereken: matplotlib, python-docx, Pillow (yalnız biçimlendirme; hiçbir sayı burada hesaplanmaz,
         yalnız JSON/CSV değerleri biçimlenir ve sayımlardan yüzde alınır).
Renk: dataviz referans paleti — kategorik slot 1 mavi #2a78d6 (insan–insan), slot 2 turuncu #eb6834
      (model–insan; ikili doğrulandı), sıralı mavi rampa (confusion).
"""
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Inches

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "analysis", "outputs")
TAB = os.path.join(ROOT, "manuscript", "tables")
FIG = os.path.join(ROOT, "manuscript", "figures")

BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, INK2, MUTED, GRID, SURF = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df", "#ffffff"
SEQ = ["#ffffff", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

PRIM = {  # makale etiketleri (Methods ile aynı adlar)
    "TRAUMA": "Trauma", "TUMOR": "CNS neoplasm", "VASC": "Cerebrovascular", "HYDRO": "Hydrocephalus/CSF",
    "OTHER": "Other", "SPINE_DEG": "Degenerative spine", "PEDS": "Pediatric/congenital",
    "INFECT": "CNS infection", "FUNC": "Functional", "PERIPH": "Peripheral nerve"}
DISP = {"discharge": "Discharge", "admission": "Admission", "surgery": "Surgery", "belirlenemez": "Undeterminable"}
CONF = {"H": "High", "M": "Medium", "L": "Low"}
GCSB = {"13-15": "13-15", "9-12": "9-12", "3-8": "3-8", "yok": "No score recorded"}
MECH = {"fall": "Fall", "traffic": "Traffic accident", "assault": "Assault", "gunshot": "Gunshot wound",
        "work": "Occupational accident", "sport": "Sports injury", "other": "Other", "unknown": "Unknown"}
TRIAGE = {"red": "Red", "yellow": "Yellow", "green": "Green", "unknown": "Not recorded"}
TASK_LABEL = {
    "primary": "Primary diagnostic category (10 classes)",
    "subcategory": "Diagnostic subcategory (115 codes)",
    "disp_determinable": "Disposition, determinable in reference (3 classes)",
    "disp_4class": "Disposition, all events (4 classes)",
    "gcs_presence_exact": "GCS score, presence and exact value",
    "gcs_exact": "GCS score, exact value (score in reference)",
    "gcs_band": "GCS severity band (4 classes)",
    "trauma_mechanism": "Trauma mechanism (trauma in reference; 8 classes)",
}


def J(name):
    return json.load(open(os.path.join(OUT, name), encoding="utf-8"))


def n_pct(c, n, dec=1):
    return "{:,} ({:.{d}f})".format(c, 100 * c / n, d=dec)


def pct_ci(v, ci):
    return "{:.1f} ({:.1f}-{:.1f})".format(100 * v, 100 * ci[0], 100 * ci[1])


def k_ci(v, ci):
    f = lambda x: ("−" if x < 0 else "") + "{:.3f}".format(abs(x))
    return "{} ({} to {})".format(f(v), f(ci[0]), f(ci[1])) if min(ci) < 0 else "{:.3f} ({:.3f}-{:.3f})".format(v, *ci)


# ============================================================ DOCX yardımcıları
def new_doc(landscape=False):
    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Arial", Pt(9)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    sec = d.sections[0]
    if landscape:
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for m in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, m, Inches(0.8))
    return d


def borders(cell, top=None, bottom=None):
    tcPr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for side, val in (("top", top), ("bottom", bottom)):
        if val:
            e = OxmlElement("w:%s" % side)
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), str(val))
            e.set(qn("w:color"), "000000")
            b.append(e)
    tcPr.append(b)


def table(d, title, header, rows, notes, widths):
    p = d.add_paragraph()
    r = p.add_run(title)
    r.bold = True
    t = d.add_table(rows=1, cols=len(header))
    t.autofit = False
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        run = c.paragraphs[0].add_run(h)
        run.bold = True
        borders(c, top=8, bottom=4)
    for row in rows:
        section = isinstance(row, str)
        cells = t.add_row().cells
        if section:
            m = cells[0].merge(cells[-1])
            m.text = ""
            run = m.paragraphs[0].add_run(row)
            run.bold = True
            continue
        for i, v in enumerate(row):
            cells[i].text = ""
            cells[i].paragraphs[0].add_run(str(v))
            if i:
                cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
    for c in t.rows[-1].cells:
        borders(c, bottom=8)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Inches(w)
            for par in row.cells[i].paragraphs:
                par.paragraph_format.space_after = Pt(0)
    for n in notes:
        p = d.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.add_run(n).font.size = Pt(8)
    return t


# ============================================================ TABLOLAR
def table1(S, R):
    T = S["table1"]
    nE, nA = T["events"], T["annotations"]
    a, nt = T["age"], T["notes"]
    rows = ["Consultation events (n={:,})".format(nE),
            ["Age, years, median (IQR)", "{:g} ({:g}-{:g})".format(a["median"], a["q1"], a["q3"])],
            ["Age <18 years, n (%)", n_pct(a["lt18"], nE)],
            ["Age ≥65 years, n (%)", n_pct(a["ge65"], nE)],
            ["Year, n (%)", ""]]
    rows += [["    " + y, n_pct(c, nE)] for y, c in T["year"].items()]
    rows += [["Triage area, n (%)", ""]]
    rows += [["    " + TRIAGE[k], n_pct(T["triage"][k], nE)] for k in ("red", "yellow", "green", "unknown")]
    rows += [["Consultation notes per event, median (IQR)", "{:g} ({:g}-{:g})".format(nt["median"], nt["q1"], nt["q3"])],
             ["Events with >1 consultation note, n (%)", n_pct(nt["gt1"], nE)],
             ["Events with >1 scored annotation, n (%)", n_pct(T["multi_events"], nE)],
             "Reference standard, 1 annotation per event (n={:,})".format(nA),
             ["Annotator, n (%)", ""]]
    rows += [["    Annotator %s" % k[1], n_pct(v, nA)] for k, v in T["annotator"].items()]
    rows += [["Primary diagnostic category, n (%)", ""]]
    rows += [["    " + PRIM[k], n_pct(v, nA)] for k, v in T["h_primary"].items()]
    rows += [["Annotator confidence in the diagnostic label, n (%)", ""]]
    rows += [["    " + CONF[k], n_pct(T["h_conf"][k], nA)] for k in ("H", "M", "L")]
    rows += [["Disposition, n (%)", ""]]
    rows += [["    " + DISP[k], n_pct(T["h_disp"][k], nA)] for k in ("discharge", "admission", "surgery", "belirlenemez")]
    rows += [["GCS score, n (%)", ""]]
    rows += [["    " + GCSB[k], n_pct(T["h_gcs_band"][k], nA)] for k in ("13-15", "9-12", "3-8", "yok")]
    nT = T["h_primary"]["TRAUMA"]
    rows += [["Trauma mechanism (trauma annotations, n={:,}), n (%)".format(nT), ""]]
    rows += [["    " + MECH[k], n_pct(v, nT)] for k, v in T["h_mech_trauma"].items()]
    d = new_doc()
    table(d, "Table 1. Characteristics of the scored consultation events and annotations, 2019-2025",
          ["Characteristic", "Value"], rows,
          ["Reference-standard characteristics are those recorded by the annotators, using 1 annotation per event "
           "(that of the annotator to whom the event was allocated; for events without such an annotation, the earliest "
           "scored annotation). Undeterminable disposition includes labels recorded as unknown or left blank. "
           "CNS: central nervous system; CSF: cerebrospinal fluid; GCS: Glasgow Coma Scale."],
          [4.4, 1.9])
    d.save(os.path.join(TAB, "Table1_characteristics.docx"))


def table2(K):
    rows = []
    for key, lab in TASK_LABEL.items():
        t = K["tasks"][key]
        rows.append([lab, "{:,}".format(t["n"]), pct_ci(t["acc"], t["acc_ci"]),
                     k_ci(t["kappa"], t["kappa_ci"]) if "kappa" in t else "—",
                     k_ci(t["f1"], t["f1_ci"]) if "f1" in t else "—"])
    d = new_doc(landscape=True)
    table(d, "Table 2. Agreement between the language model and the annotators",
          ["Outcome", "Events, n", "Accuracy, % (95% CI)", "Cohen κ (95% CI)", "Macro F1 (95% CI)"], rows,
          ["The unit of analysis was the consultation event, with 1 annotation per event (that of the annotator to whom "
           "the event was allocated; for events without such an annotation, the earliest scored annotation); 95% CIs were "
           "estimated by percentile bootstrap resampling of events (1000 replicates). Macro F1 was averaged over the "
           "classes present in the reference standard.",
           "Disposition, determinable: events in which the annotator recorded discharge, admission, or surgery "
           "(primary disposition outcome). GCS presence and exact value: a missing score in both counted as agreement; "
           "κ and F1 are not reported because the scale mixes presence with value. GCS severity band: 13-15, 9-12, 3-8, "
           "or no score recorded. Trauma mechanism: a missing mechanism was treated as unknown.",
           "GCS: Glasgow Coma Scale."],
          [3.4, 1.0, 1.6, 1.6, 1.6])
    d.save(os.path.join(TAB, "Table2_agreement.docx"))


IRR_TASKS = [("primary", "Primary diagnostic category"), ("subcategory", "Diagnostic subcategory"),
             ("disp_determinable", "Disposition, determinable"), ("disp_4class", "Disposition, all (4 classes)"),
             ("gcs_exact", "GCS score, exact value"), ("gcs_band", "GCS severity band"),
             ("trauma_mechanism", "Trauma mechanism")]


def table3(I):
    rows = []
    for key, lab in IRR_TASKS:
        t = I["tasks"][key]
        c = t["ci"]
        nu = t["n_unanimous"]
        ok = round(t["model_acc_unanimous"] * nu)
        rows.append([lab, str(t["n_events"]), k_ci(t["fleiss"], c["fleiss"]), k_ci(t["light_hh"], c["light_hh"]),
                     k_ci(t["mean_hm"], c["mean_hm"]), k_ci(t["diff"], c["diff"]),
                     "{}/{} ({:.1f})".format(ok, nu, 100 * ok / nu)])
    d = new_doc(landscape=True)
    table(d, "Table 3. Agreement among 4 annotators and between the language model and each annotator on the "
             "same consultation events (interrater reliability substudy, n={} events)".format(I["n_events_used"]),
          ["Outcome", "Events, n", "Fleiss κ, 4 annotators (95% CI)", "Annotator-annotator mean κ (95% CI)",
           "Model-annotator mean κ (95% CI)", "Difference, model − annotators (95% CI)",
           "Model agreement when all 4 annotators agreed, n/N (%)"], rows,
          ["Each event was labeled by its original annotator and, blinded, by the other 3 annotators. Annotator-annotator "
           "mean κ is the mean Cohen κ of the 6 annotator pairs (Light κ); model-annotator mean κ is the mean Cohen κ "
           "between the model and each of the 4 annotators. 95% CIs from percentile bootstrap resampling of events "
           "(1000 replicates). For restricted outcomes, an event was included only when all 4 annotators met the "
           "condition (determinable disposition, recorded GCS score, trauma). One event with a label flagged for "
           "treatment refusal was excluded.", "GCS: Glasgow Coma Scale."],
          [2.0, 0.6, 1.25, 1.25, 1.25, 1.35, 1.3])
    d.save(os.path.join(TAB, "Table3_interrater.docx"))


# ============================================================ EK TABLOLAR — kör uzman okuması (S9–S11; makale numarası)
FAM_EN = {  # örtüşme ailesi → İngilizce eksen açıklaması (06_subcategory_deep.py FAMILIES ile aynı aileler)
    "TRAUMA_CRANIAL": "Severity (mild/moderate/severe TBI) × lesion type × timing of SDH",
    "TRAUMA_SPINAL": "Level (cervical/thoracic/lumbar) × spinal cord injury",
    "VASC_SAH_ANEUR": "Aneurysm status",
    "VASC_ICH": "Cause (hypertensive) × location (lobar/infratentorial)",
    "VASC_MALFORMATION": "Malformation type (requires imaging or angiography)",
    "VASC_ISCHEMIC": "Vessel or cause",
    "TUMOR_META_BRAIN": "Number of lesions",
    "TUMOR_PRIMARY_INTRACRANIAL": "Histology or grade (requires pathology) × location × age",
    "TUMOR_SPINAL": "Primary vs metastatic",
    "SPINE_DEG_CERV": "Disc × stenosis × myelopathy",
    "SPINE_DEG_THORACOLUMBAR": "Disc × stenosis × listhesis × instability × facet × adjacent segment",
    "HYDRO_TYPE": "Timing × mechanism × NPH × congenital (same diagnosis in 2 primary categories)",
    "CSF_DEVICE": "Type of shunt or ETV complication (overlaps with device infection)",
    "INFECT_CRANIAL": "Location × pathogen",
    "INFECT_SPINAL": "Abscess × discitis",
    "FUNC_FACIAL_PAIN": "Type of trigeminal or glossopharyngeal neuralgia",
    "PEDS_CRANIO": "Suture",
    "PEDS_DYSRAPHISM": "Type of dysraphism",
    "PERIPH_ENTRAPMENT": "Nerve",
    "PERIPH_INJURY": "Severity × plexus",
    "OTHER_RESIDUAL": "Residual or service codes (nonsurgical, normal, unclear, neurology-only, follow-up, second opinion)",
}
FAM_NAME = {'TRAUMA_CRANIAL': 'Cranial trauma', 'TRAUMA_SPINAL': 'Spinal trauma', 'VASC_SAH_ANEUR': 'Subarachnoid hemorrhage and aneurysm', 'VASC_ICH': 'Intracerebral hemorrhage', 'VASC_MALFORMATION': 'Vascular malformation', 'VASC_ISCHEMIC': 'Ischemic stroke', 'TUMOR_META_BRAIN': 'Brain metastases', 'TUMOR_PRIMARY_INTRACRANIAL': 'Primary intracranial tumor', 'TUMOR_SPINAL': 'Spinal tumor', 'SPINE_DEG_CERV': 'Cervical degenerative spine', 'SPINE_DEG_THORACOLUMBAR': 'Thoracolumbar degenerative spine', 'HYDRO_TYPE': 'Hydrocephalus type', 'CSF_DEVICE': 'CSF device complication', 'INFECT_CRANIAL': 'Cranial infection', 'INFECT_SPINAL': 'Spinal infection', 'FUNC_FACIAL_PAIN': 'Facial pain', 'PEDS_CRANIO': 'Craniosynostosis', 'PEDS_DYSRAPHISM': 'Spinal dysraphism', 'PERIPH_ENTRAPMENT': 'Peripheral nerve entrapment', 'PERIPH_INJURY': 'Peripheral nerve injury', 'OTHER_RESIDUAL': 'Residual codes'}
BR_V = [("both", "Both codes clinically defensible"), ("human", "Human annotator's code only"), ("model", "Model's code only"),
        ("neither", "Neither code appropriate")]
BR_STRATA = [("aile", "Within overlap family"), ("ana", "Between families, same primary category"),
             ("capraz", "Between primary categories")]


def tax_labels():
    return {r["subcategory_code"]: r["subcategory_label"] for r in
            csv.DictReader(open(os.path.join(ROOT, "data", "raw", "taxonomy.csv"), encoding="utf-8")) if r["subcategory_code"]}


def table_s9(D):
    lab = tax_labels()
    rows = [[FAM_NAME[f], FAM_EN[f],
             "; ".join(lab.get(c, c) for c in v["codes"])] for f, v in D["families"].items()]
    d = new_doc(landscape=True)
    table(d, "Table S9. Subcategory overlap families, defined post hoc (n={} families)".format(len(rows)),
          ["Family", "Axes along which sibling codes describe the same condition", "Subcategories"], rows,
          ["Overlap families were defined post hoc from the taxonomy labels, before the blinded review sample was drawn: sibling subcategories that describe "
           "the same condition along different, nonexclusive axes. A subcategory not listed forms a family of its own. "
           "Only 2 links cross a primary category: congenital hydrocephalus (hydrocephalus and pediatric categories) and "
           "device infection (CSF device complications and CNS infection).",
           "CNS: central nervous system; CSF: cerebrospinal fluid; ETV: endoscopic third ventriculostomy; ICH: "
           "intracerebral hemorrhage; NPH: normal pressure hydrocephalus; SAH: subarachnoid hemorrhage; SDH: subdural "
           "hematoma; TBI: traumatic brain injury."],
          [1.7, 2.6, 4.9])
    d.save(os.path.join(TAB, "TableS9_overlap_families.docx"))


def table_s10(B):
    cell = lambda x, v: "{} ({:.0f}; {:.0f}-{:.0f})".format(x[v]["k"], x[v]["pct"], *x[v]["ci"])
    T = B["T_final"]
    rows = [["All disagreements", str(T["n"])] + [cell(T, v) for v, _ in BR_V], "By type of disagreement"]
    rows += [["    " + l, str(B["T_by_stratum"][s]["n"])] + [cell(B["T_by_stratum"][s], v) for v, _ in BR_V] for s, l in BR_STRATA]
    d = new_doc(landscape=True)
    table(d, "Table S10. Blinded expert judgment of 100 representative subcategory disagreements between the human annotators "
             "and the language model",
          ["Sample", "n"] + ["%s, n (%%; 95%% CI)" % l for _, l in BR_V], rows,
          ["Disagreements by Annotators 2-4 were sampled at random, stratified by type of disagreement in proportion to "
           "its frequency. For each item, the reviewers saw the merged consultation text and the 2 subcategory codes in "
           "random order, blinded to which code came from the human annotator and which from the model. "
           "95% CIs are Wilson intervals.",
           "Reviewers: 2 board-certified neurosurgeons, Annotator 1 and a neurosurgeon who had not participated in the "
           "annotation; annotations by Annotator 1 were not sampled. The 2 reviewers jointly reviewed all 100 items, and "
           "final judgments were reached by consensus."],
          [2.6, 0.5, 1.55, 1.55, 1.55, 1.55])
    d.save(os.path.join(TAB, "TableS10_blind_review.docx"))


def table_s11(D):
    LV = [("Tam kod", "Exact subcategory code"), ("Örtüşme ailesi", "Overlap family"),
          ("Ana kategori (alt koddan)", "Primary category implied by the subcategory code")]
    m, irr, e = D["levels_main"], D["levels_irr"], D["errors"]
    pp = lambda x: "{:.1f}".format(100 * x)
    rows = ["Agreement by level of resolution"]
    for k, lab in LV:
        i = irr[k]
        rows.append([lab, pp(m[k]["acc"]), pp(i["hh"]), pp(i["hm"]),
                     "{:.1f} ({:.1f} to {:.1f})".format(100 * i["diff"], 100 * i["ci"][0], 100 * i["ci"][1]).replace("-", "−"),
                     "{:.3f}".format(i["light_k"]), "{:.3f}".format(i["hm_k"])])
    n = e["n_wrong"]; c = e["class"]
    rows.append("Type of subcategory disagreement in the main data (n={:,})".format(n))
    for k, lab in (("aynı örtüşme ailesi", "Within the same overlap family"),
                   ("aynı ana kategori, farklı aile", "Between families, same primary category"),
                   ("ana kategori farklı", "Between primary categories")):
        rows.append([lab, "{:,} ({:.1f})".format(c[k], 100 * c[k] / n), "", "", "", "", ""])
    d = new_doc(landscape=True)
    table(d, "Table S11. Subcategory agreement at the level of exact codes, overlap families, and primary categories",
          ["Level", "Main data: model-annotator accuracy, % (disagreements: n, %)",
           "Substudy: annotator-annotator mean accuracy, %", "Substudy: model-annotator mean accuracy, %",
           "Difference, percentage points (95% CI)", "Light κ", "Mean model-annotator κ"], rows,
          ["Overlap families are listed in Table S9. Main data: 1 annotation per event. Substudy: interrater reliability "
           "substudy (239 events, 4 annotators); mean pairwise accuracy and κ over the 6 annotator pairs and the 4 "
           "model-annotator pairs; 95% CIs from percentile bootstrap resampling of events (1000 replicates). Primary "
           "category is derived from the subcategory code, so values differ slightly from the primary category outcome.",
           "Type of disagreement is defined by the subcategory codes; a missing model subcategory counts as a disagreement "
           "between primary categories."],
          [2.3, 1.5, 1.3, 1.3, 1.4, 0.7, 0.9])
    d.save(os.path.join(TAB, "TableS11_family_level.docx"))

# ============================================================ FİGÜRLER
def style():
    plt.rcParams.update({
        "font.family": "Arial", "font.size": 8, "axes.edgecolor": MUTED, "axes.labelcolor": INK2,
        "xtick.color": INK2, "ytick.color": INK2, "axes.linewidth": 0.6, "xtick.major.width": 0.6,
        "ytick.major.width": 0.6, "axes.spines.top": False, "axes.spines.right": False,
        "savefig.facecolor": SURF, "figure.facecolor": SURF})


def save(fig, name):
    for ext, kw in (("png", {}), ("tif", {"pil_kwargs": {"compression": "tiff_lzw"}})):
        fig.savefig(os.path.join(FIG, "%s.%s" % (name, ext)), dpi=300, bbox_inches="tight", **kw)
    plt.close(fig)


def box(ax, x, y, w, h, text, dashed=False, bold_first=True):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.004,rounding_size=0.008",
                                fc="#f6f6f4" if not dashed else SURF, ec=INK2, lw=0.8,
                                ls="--" if dashed else "-"))
    lines = text.split("\n")
    ax.text(x, y, text, ha="center", va="center", fontsize=7.2, color=INK, linespacing=1.35)


def arrow(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=0.8,
                                                                  shrinkA=0, shrinkB=0, mutation_scale=8))


def figure1(K, I, R, S):
    F = R["flow"]
    ex = F["excluded_annotations"]
    tk = K["tasks"]
    dev = S["table1"]["dev_set"]
    fig, ax = plt.subplots(figsize=(7.2, 6.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    L, Rx = 0.33, 0.80
    box(ax, L, 0.935, 0.52, 0.095, "Emergency department neurosurgery consultations, 2019-2025\n"
        "{:,} events · {:,} annotations by 4 annotators\n(blinded to model output)".format(F["events"], F["annotations"]))
    box(ax, 0.80, 0.80, 0.34, 0.09, "Excluded annotations (n={})\nTreatment refusal: {}\nFlagged for exclusion by annotator: {}".format(
        F["excluded_total"], ex.get("tedavi_red", 0), ex.get("disla", 0)))
    box(ax, L, 0.66, 0.52, 0.075, "Scored: {:,} annotations of {:,} events\n"
        "Analyzed: 1 annotation and 1 model output per event".format(F["scored_annotations"], F["scored_events"]))
    arrow(ax, L, 0.8875, L, 0.6975)
    arrow(ax, L, 0.80, 0.63, 0.80)
    txt = ("Events compared, by outcome\n"
           "Primary category: {:,}\nSubcategory: {:,}\nDisposition, determinable: {:,}\nDisposition, all (4 classes): {:,}\n"
           "GCS, presence and value / band: {:,}\nGCS, exact value (score in reference): {:,}\n"
           "Trauma mechanism (trauma in reference): {:,}").format(
        tk["primary"]["n"], tk["subcategory"]["n"], tk["disp_determinable"]["n"], tk["disp_4class"]["n"],
        tk["gcs_band"]["n"], tk["gcs_exact"]["n"], tk["trauma_mechanism"]["n"])
    box(ax, L, 0.40, 0.52, 0.27, txt)
    arrow(ax, L, 0.6225, L, 0.535)
    sens = tk  # noqa
    box(ax, L, 0.12, 0.52, 0.10, "Sensitivity analyses\nExcluding pilot and holdout samples ({:,} events)\n"
        "Validation sample alone ({:,} events)".format(dev.get("pilot", 0) + dev.get("holdout", 0), dev.get("validation", 0)))
    arrow(ax, L, 0.265, L, 0.17)
    nI = I["n_events_total"]
    box(ax, Rx, 0.48, 0.34, 0.15, "Interrater reliability substudy\n{} single-annotator events\n(60 per annotator, "
        "stratified by category)\nRelabeled, blinded, by the other 3\nannotators".format(nI), dashed=True)
    box(ax, Rx, 0.24, 0.34, 0.09, "Analyzed: {} events × 4 annotators\n+ model output\nExcluded: {} (treatment refusal)".format(
        I["n_events_used"], len(I["dropped_exclusion"])), dashed=True)
    arrow(ax, Rx, 0.405, Rx, 0.285)
    arrow(ax, 0.59, 0.66, Rx, 0.555)
    save(fig, "Figure1_flow")


def figure2():
    rows = list(csv.reader(open(os.path.join(OUT, "confusion_primary.csv"), encoding="utf-8")))
    cols = rows[0][1:]
    M = {r[0]: dict(zip(cols, map(int, r[1:]))) for r in rows[1:]}
    order = sorted(M, key=lambda k: -sum(M[k].values()))
    n = len(order)
    cmap = LinearSegmentedColormap.from_list("seq", SEQ)
    fig, ax = plt.subplots(figsize=(7.0, 6.0))
    for i, h in enumerate(order):
        tot = sum(M[h].values())
        for j, m in enumerate(order):
            c = M[h][m]
            share = c / tot
            col = cmap(share ** 0.6)
            ax.add_patch(plt.Rectangle((j, i), 0.96, 0.96, fc=col, ec="none"))
            if c:
                dark = share ** 0.6 > 0.55
                ax.text(j + 0.48, i + 0.40, "{:,}".format(c), ha="center", va="center", fontsize=6.6,
                        color="white" if dark else INK, fontweight="bold" if i == j else "normal")
                ax.text(j + 0.48, i + 0.70, "{:.0f}%".format(100 * share) if share >= 0.005 else "<1%",
                        ha="center", va="center", fontsize=5.4, color="white" if dark else INK2)
    ax.set_xlim(0, n)
    ax.set_ylim(n, 0)
    ax.set_xticks([k + 0.48 for k in range(n)])
    ax.set_xticklabels([PRIM[k] for k in order], rotation=40, ha="right")
    ax.set_yticks([k + 0.48 for k in range(n)])
    ax.set_yticklabels(["{} (n={:,})".format(PRIM[k], sum(M[k].values())) for k in order])
    ax.set_xlabel("Language model")
    ax.set_ylabel("Annotator (reference standard)")
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=matplotlib.colors.PowerNorm(0.6, 0, 1))
    cb = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02)
    cb.set_label("Share of the reference class (row %)", color=INK2)
    cb.set_ticks([0, 0.05, 0.25, 0.5, 1])
    cb.set_ticklabels(["0", "5", "25", "50", "100"])
    cb.outline.set_visible(False)
    save(fig, "Figure2_confusion_primary")


def figure3(S):
    tax = list(csv.DictReader(open(os.path.join(ROOT, "data", "raw", "taxonomy.csv"), encoding="utf-8")))
    s2p = {r["subcategory_code"]: r["primary_code"] for r in tax if r["subcategory_code"]}
    pc = [d for d in S["perclass"]["subcategory"] if d["support_human"] > 0]
    order = ["TRAUMA", "TUMOR", "VASC", "HYDRO", "OTHER", "SPINE_DEG", "PEDS", "INFECT", "FUNC", "PERIPH"]
    fig, axs = plt.subplots(2, 5, figsize=(7.2, 3.9), sharex=True, sharey=True)
    for ax, p in zip(axs.flat, order):
        mine = [d for d in pc if s2p.get(d["class"]) == p]
        ax.scatter([d["support_human"] for d in pc], [d["f1"] for d in pc], s=7, c=GRID, lw=0, zorder=1)
        ax.scatter([d["support_human"] for d in mine], [d["f1"] for d in mine], s=12, c=BLUE, lw=0.4,
                   ec=SURF, zorder=3)
        ax.set_xscale("log")
        ax.set_ylim(-0.03, 1.03)
        ax.axhline(0.9, color=MUTED, lw=0.5, ls=(0, (2, 2)), zorder=0)
        ax.set_title("{} ({} codes)".format(PRIM[p], len(mine)), fontsize=7.2, color=INK, pad=3)
        ax.grid(axis="y", color=GRID, lw=0.4)
        cand = [d for d in mine if d["support_human"] >= 20]
        if cand:
            lo = min(cand, key=lambda d: d["f1"])
            if lo["f1"] < 0.9:
                ax.annotate(lo["class"].split("_", 1)[1] if "_" in lo["class"] else lo["class"],
                            (lo["support_human"], lo["f1"]), xytext=(3, -8), textcoords="offset points",
                            fontsize=5.4, color=INK2)
    for ax in axs[1]:
        ax.set_xlabel("Events (log)", fontsize=7)
    for ax in axs[:, 0]:
        ax.set_ylabel("F1", fontsize=7)
    fig.tight_layout(w_pad=0.6, h_pad=0.8)
    save(fig, "Figure3_subcategory_f1")


def figure4(I):
    tasks = [("primary", "Primary category"), ("subcategory", "Subcategory"),
             ("disp_determinable", "Disposition,\ndeterminable"), ("gcs_exact", "GCS, exact value"),
             ("gcs_band", "GCS severity band"), ("trauma_mechanism", "Trauma mechanism")]
    fig, ax = plt.subplots(figsize=(7.0, 3.8))
    for i, (key, lab) in enumerate(tasks):
        t = I["tasks"][key]
        y = len(tasks) - 1 - i
        for vals, mean, ci, col, off in ((t["hh_pairs"], t["light_hh"], t["ci"]["light_hh"], BLUE, 0.16),
                                         (t["hm_pairs"], t["mean_hm"], t["ci"]["mean_hm"], ORANGE, -0.16)):
            ax.add_patch(plt.Rectangle((ci[0], y + off - 0.07), ci[1] - ci[0], 0.14, fc=col, alpha=0.18, ec="none"))
            ax.scatter(vals, [y + off] * len(vals), s=16, facecolors="none", edgecolors=col, lw=0.9, zorder=3)
            ax.scatter([mean], [y + off], s=34, marker="D", c=col, ec=SURF, lw=0.8, zorder=4)
        d, dc = t["diff"], t["ci"]["diff"]
        ax.text(1.035, y, "{:+.3f} ({:+.3f} to {:+.3f})\nn={}".format(d, dc[0], dc[1], t["n_events"]).replace("+", "")
                .replace("-", "−"), transform=ax.get_yaxis_transform(), va="center", ha="left", fontsize=6.6, color=INK)
    ax.set_yticks(range(len(tasks)))
    ax.set_yticklabels([lab for _, lab in tasks][::-1])
    ax.set_xlim(0.35, 1.0)
    ax.set_xlabel("Cohen κ")
    ax.grid(axis="x", color=GRID, lw=0.4)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.text(1.035, len(tasks) - 0.45, "Difference in mean κ,\nmodel − annotators (95% CI)",
            transform=ax.get_yaxis_transform(), ha="left", va="bottom", fontsize=6.6, color=INK2, fontweight="bold")
    from matplotlib.lines import Line2D
    hnd = [Line2D([], [], ls="", marker="o", mfc="none", mec=BLUE, label="Annotator pair (6)"),
           Line2D([], [], ls="", marker="o", mfc="none", mec=ORANGE, label="Model vs annotator (4)"),
           Line2D([], [], ls="", marker="D", color=INK2, label="Mean (shaded: 95% CI)")]
    ax.legend(handles=hnd, loc="lower left", bbox_to_anchor=(0, 1.01), ncol=3, frameon=False, fontsize=7,
              handletextpad=0.3, columnspacing=1.2)
    save(fig, "Figure4_interrater_kappa")


def main():
    os.makedirs(TAB, exist_ok=True)
    os.makedirs(FIG, exist_ok=True)
    K, I, S, R = J("key_metrics.json"), J("irr240_metrics.json"), J("secondary_metrics.json"), J("results_extras.json")
    table1(S, R)
    table2(K)
    table3(I)
    table_s9(J("subcategory_deep.json"))
    table_s11(J("subcategory_deep.json"))
    B = J("blind_review_metrics.json")
    table_s10(B)
    style()
    figure1(K, I, R, S)
    figure2()
    figure3(S)
    figure4(I)
    print("ok:", sorted(os.listdir(TAB)), sorted(os.listdir(FIG)))


if __name__ == "__main__":
    main()
