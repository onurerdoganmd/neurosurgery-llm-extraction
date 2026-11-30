# -*- coding: utf-8 -*-
"""Results metni için türetilmiş sayımlar — yalnız standart kütüphane.

    python analysis/scripts/04_results_extras.py

Girdi : data/raw/annotations.csv, analysis/outputs/per_annotation.csv (01 çıktısı)
Çıktı : analysis/outputs/results_extras.md / .json

İçerik: akış şeması sayıları (A5 hariç taban; kilitli karar 4), uyumsuzluk yönleri (ana kategori, disposition,
GCS var/yok, travma mekanizması). Oranların paydası her satırda yazılıdır.
"""
import csv
import json
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RAW, OUT = os.path.join(ROOT, "data", "raw"), os.path.join(ROOT, "analysis", "outputs")
HUM = ("A1", "A2", "A3", "A4")


def read(path):
    return list(csv.DictReader(open(path, encoding="utf-8")))


def frac(a, b):
    return "%d/%d (%.1f%%)" % (a, b, 100 * a / b) if b else "%d/0" % a


def main():
    ann = [r for r in read(os.path.join(RAW, "annotations.csv")) if r["annotator"] in HUM]
    rows = read(os.path.join(OUT, "per_annotation.csv"))
    J, md = {}, ["# Results için türetilmiş sayımlar\n", "Üretildi: `analysis/scripts/04_results_extras.py`.\n"]

    # ---- akış (A5 hariç taban)
    ev_all = {r["case_id"] for r in ann}
    excl = Counter(r["exclusion_reason"] or ("bos_kategori" if not r["primary_category"] else "") for r in ann)
    excl.pop("", None)
    ev_scored = {r["case_id"] for r in rows}
    n_scored_all = len(read(os.path.join(OUT, "per_annotation_all.csv")))   # 01: per_annotation = 1/olay
    J["flow"] = {"annotations": len(ann), "events": len(ev_all), "excluded_annotations": dict(excl),
                 "excluded_total": sum(excl.values()), "scored_annotations": n_scored_all, "analysis_rows": len(rows),
                 "scored_events": len(ev_scored), "events_without_scored_annotation": len(ev_all - ev_scored)}
    md += ["## Akış (4 anotatör)\n",
           "- Anotasyon %d · olay %d" % (len(ann), len(ev_all)),
           "- Dışlanan anotasyon %d: %s" % (sum(excl.values()), ", ".join("%s %d" % kv for kv in excl.items())),
           "- Skorlanan anotasyon %d · olay %d · skorlanan anotasyonu kalmayan olay %d" % (
               n_scored_all, len(ev_scored), len(ev_all - ev_scored)),
           "- Analiz: olay başına 1 anotasyon → %d olay (aşağıdaki tüm sayımlar bu birimde)" % len(rows), ""]

    # ---- ana kategori
    dis = [r for r in rows if r["h_primary"] != r["m_primary"]]
    to_other = [r for r in dis if r["m_primary"] == "OTHER"]
    from_other = [r for r in dis if r["h_primary"] == "OTHER"]
    J["primary"] = {"n": len(rows), "disagreements": len(dis), "model_other": len(to_other),
                    "human_other": len(from_other)}
    md += ["## Ana kategori uyumsuzlukları\n",
           "- Uyumsuzluk: %s" % frac(len(dis), len(rows)),
           "- Modelin OTHER dediği (insan başka kategori): %s uyumsuzluk" % frac(len(to_other), len(dis)),
           "- İnsanın OTHER dediği (model başka kategori): %s uyumsuzluk" % frac(len(from_other), len(dis)), ""]

    # ---- disposition
    det = [r for r in rows if r["h_disp"] != "belirlenemez"]
    det_dis = [r for r in det if r["h_disp"] != r["m_disp"]]
    det_m_und = [r for r in det if r["m_disp"] == "belirlenemez"]
    hu = [r for r in rows if r["h_disp"] == "belirlenemez"]
    hu_m = Counter(r["m_disp"] for r in hu)
    dir_det = Counter((r["h_disp"], r["m_disp"]) for r in det_dis)
    J["disposition"] = {"determinable": len(det), "det_disagreements": len(det_dis), "det_model_undeterminable": len(det_m_und),
                        "det_pairs": [[a, b, n] for (a, b), n in dir_det.most_common()],
                        "human_undeterminable": len(hu), "human_und_model": dict(hu_m)}
    hc = Counter(r["h_disp"] for r in det)
    md += ["## Disposition\n",
           "- İnsan belirlenebilir: uyumsuzluk %s; modelin belirlenemez dediği %s" % (
               frac(len(det_dis), len(det)), frac(len(det_m_und), len(det))),
           "- Yön (insan → model; insan sınıfı payda): " + "; ".join(
               "%s→%s %s" % (a, b, frac(n, hc[a])) for (a, b), n in dir_det.most_common()),
           "- İnsan belirlenemez (n=%d) → model: %s" % (len(hu), "; ".join(
               "%s %s" % (k, frac(v, len(hu))) for k, v in hu_m.most_common())), ""]

    # ---- GCS
    h_yes = [r for r in rows if r["h_gcs"] != ""]
    h_no = [r for r in rows if r["h_gcs"] == ""]
    both = [r for r in h_yes if r["m_gcs"] != ""]
    J["gcs"] = {"human_scored": len(h_yes), "human_scored_model_none": sum(r["m_gcs"] == "" for r in h_yes),
                "human_none": len(h_no), "human_none_model_scored": sum(r["m_gcs"] != "" for r in h_no),
                "both_scored": len(both), "both_scored_agree": sum(r["h_gcs"] == r["m_gcs"] for r in both)}
    g = J["gcs"]
    md += ["## GCS\n",
           "- İnsan skor girmiş: %d · model skor yok: %s" % (g["human_scored"], frac(g["human_scored_model_none"], g["human_scored"])),
           "- İnsan skor yok: %d · model skor vermiş: %s" % (g["human_none"], frac(g["human_none_model_scored"], g["human_none"])),
           "- İkisi de skor vermiş: %d · tam değer aynı: %s" % (g["both_scored"], frac(g["both_scored_agree"], g["both_scored"])), ""]

    # ---- travma mekanizması
    tr = [r for r in rows if r["h_primary"] == "TRAUMA"]
    hm = lambda r: r["h_mech"] or "unknown"
    mm = lambda r: r["m_mech"] or "unknown"
    known = [r for r in tr if hm(r) != "unknown"]
    J["mechanism"] = {"n": len(tr), "model_not_trauma": sum(r["m_primary"] != "TRAUMA" for r in tr),
                      "human_known": len(known), "human_known_model_unknown": sum(mm(r) == "unknown" for r in known),
                      "pairs": [[a, b, n] for (a, b), n in Counter((hm(r), mm(r)) for r in tr if hm(r) != mm(r)).most_common(10)]}
    m = J["mechanism"]
    md += ["## Travma mekanizması\n",
           "- İnsan TRAUMA: %d · model TRAUMA dememiş: %s" % (m["n"], frac(m["model_not_trauma"], m["n"])),
           "- İnsan mekanizma belirtmiş: %d · model unknown: %s" % (m["human_known"], frac(m["human_known_model_unknown"], m["human_known"])),
           "- En sık 10 uyumsuzluk: " + "; ".join("%s→%s %d" % tuple(p) for p in m["pairs"]), ""]

    open(os.path.join(OUT, "results_extras.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    json.dump(J, open(os.path.join(OUT, "results_extras.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(md))


if __name__ == "__main__":
    main()
