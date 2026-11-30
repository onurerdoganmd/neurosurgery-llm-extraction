# -*- coding: utf-8 -*-
"""IRR-240 insan uyumu alt çalışmasını yazı klasörüne veri olarak aktarır (2026-11-11).

    python analysis/rerun_pilot_500/full_12656/export_irr240.py

Kaynak (yalnız İNSAN etiketleri; salt okunur):
  ../llm_emergency_notes/data/processed/irr240_assignment.csv     240 olay, sahip + 3 değerlendirici
  ../llm_emergency_notes/analysis/outputs/irr240/returned/*.csv   720 kör etiket (anotatör başına 180)
  llm_notes_haiku55/data/raw/annotations.csv                      sahibin ilk anotasyonu (240)
Model çıktısı, açık sayfalar, uyumsuzluk yeniden değerlendirmesi ve anotatör serbest notları AKTARILMAZ
(nottan yalnız dışlama nedeni türetilir).

Hedef: llm_notes_haiku55/data/raw/irr240/{irr240_assignment.csv, irr240_labels.csv}; CHECKSUMS.md5 yenilenir.
"""
import csv
import glob
import hashlib
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.dirname(HERE)
OLD = os.environ.get("DEID_DATA_DIR", "deid_data") + r""
DEST = os.environ.get("WRITING_DIR", "llm_notes_haiku55") + r""
RAW = os.path.join(DEST, "data", "raw")
OUT = os.path.join(RAW, "irr240")
CODE = {"ann1": "A1", "ann2": "A2", "ann3": "A3", "ann4": "A4"}
# IRR formu 7 sınıf -> çalışmanın 4 sınıfı (KONS/SEVK/EXITUS/belirlenemez -> belirlenemez; B4 kuralıyla aynı)
DISP4 = {"discharge": "discharge", "admission": "admission", "surgery": "surgery",
         "consultation": "belirlenemez", "transfer": "belirlenemez", "death": "belirlenemez",
         "undeterminable": "belirlenemez", "": "belirlenemez"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    sc = load("sc", os.path.join(PILOT, "06_score.py"))
    s01 = load("s01", os.path.join(PILOT, "01_select_sample.py"))
    os.makedirs(OUT, exist_ok=True)

    events = {r["case_id"]: r["hash_id"] for r in csv.DictReader(open(os.path.join(RAW, "events.csv"), encoding="utf-8"))}
    first = {(r["case_id"], r["annotator_username"]): r
             for r in csv.DictReader(open(os.path.join(RAW, "annotations.csv"), encoding="utf-8"))}
    assign = list(csv.DictReader(open(os.path.join(OLD, "data", "processed", "irr240_assignment.csv"), encoding="utf-8-sig")))
    assert len(assign) == 240 and all(events.get(r["case_id"]) == r["hash_id"] for r in assign)

    with open(os.path.join(OUT, "irr240_assignment.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "hash_id", "owner", "stratum_category", "raters"])
        for r in assign:
            w.writerow([r["case_id"], r["hash_id"], CODE[r["kaynak_anotator"]], r["kategori_tabaka"],
                        ";".join(CODE[x] for x in r["degerlendirecekler"].split(";"))])

    rows = []
    for r in assign:   # sahibin ilk anotasyonu (ana veri, form 4 sınıf)
        a = first[(r["case_id"], r["kaynak_anotator"])]
        assert not a["exclusion_reason"]
        rows.append([r["case_id"], r["hash_id"], a["annotator"], "first_annotation", a["annotation_id"], "",
                     a["primary_category"], a["subcategory"], a["confidence"], a["disposition_raw"], a["disposition"],
                     a["gcs_raw"], a["gcs"], a["trauma_mechanism_raw"], a["trauma_mechanism"], a["exclusion_reason"], ""])
    expected = {(r["case_id"], x) for r in assign for x in r["degerlendirecekler"].split(";")}
    seen = set()
    for path in sorted(glob.glob(os.path.join(OLD, "analysis", "outputs", "irr240", "returned", "irr240_*.csv"))):
        for r in csv.DictReader(open(path, encoding="utf-8-sig")):
            key = (r["case_id"], r["anotator"])
            assert key in expected and key not in seen and r["tamamlandi"] == "1", key
            seen.add(key)
            g = sc.norm_gcs(r["gcs_score"])
            rows.append([r["case_id"], r["hash_id"], CODE[r["anotator"]], "irr240_blind", "", r["sira"],
                         r["primary_category"], r["subcategory"], r["confidence"], r["disposition"],
                         DISP4[r["disposition"]], r["gcs_score"], "" if g is None else g, r["trauma_mechanism"],
                         sc.norm_mech(r["trauma_mechanism"]) if r["primary_category"] == "TRAUMA" else "",
                         s01.setup00.exclude_reason(r["notlar"]) or "", r["zaman"]])
    assert seen == expected and len(rows) == 960

    with open(os.path.join(OUT, "irr240_labels.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "hash_id", "annotator", "source", "annotation_id", "irr_order",
                    "primary_category", "subcategory", "confidence", "disposition_raw", "disposition",
                    "gcs_raw", "gcs", "trauma_mechanism_raw", "trauma_mechanism", "exclusion_reason", "labeled_at"])
        w.writerows(sorted(rows, key=lambda x: (int(x[0]), x[2])))
    print("irr240_assignment.csv 240 satır, irr240_labels.csv %d satır (ilk 240 + kör 720)" % len(rows))

    lines = []
    for root, _, files in os.walk(RAW):
        for f in sorted(files):
            if f != "CHECKSUMS.md5":
                p = os.path.join(root, f)
                lines.append("%s  %s" % (hashlib.md5(open(p, "rb").read()).hexdigest(),
                                         os.path.relpath(p, RAW).replace("\\", "/")))
    open(os.path.join(RAW, "CHECKSUMS.md5"), "w", encoding="utf-8", newline="\n").write("\n".join(sorted(lines, key=lambda s: s[34:])) + "\n")
    print("CHECKSUMS.md5: %d dosya" % len(lines))


if __name__ == "__main__":
    main()
