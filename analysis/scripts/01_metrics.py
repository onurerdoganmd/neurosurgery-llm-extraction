# -*- coding: utf-8 -*-
"""Tüm ana sayılar: insan anotasyonu vs Claude Haiku 5.5 (B4) — yalnız standart kütüphane.

    python analysis/scripts/01_metrics.py

Girdi : data/raw/annotations.csv, data/raw/model_b4.csv, data/raw/events.csv
Çıktı : analysis/outputs/key_metrics.md   (taslaktaki her sayının tek kaynağı)
        analysis/outputs/key_metrics.json
        analysis/outputs/confusion_primary.csv, confusion_disposition.csv
        analysis/outputs/per_annotation.csv (anotasyon bazında insan + model, normalize)

Kurallar (CLAUDE.md "Kilitli kararlar"):
  - Birim: olay (2026-11-25 revizyonu). Olay başına tek anotasyon: olayın atandığı anotatörünki,
    yoksa en erken skorlanan (data/derived/primary_annotation.csv; 00_primary_annotation.py).
    Çok anotatörlü olayların tüm anotasyonları yalnız insan–insan bölümünde ve per_annotation_all.csv'de.
  - Dışarıda: A5 (3 satır), exclusion_reason dolu olanlar, boş primary_category.
  - Disposition 4 sınıf: discharge / admission / surgery / belirlenemez (unknown + boş).
    ANA ölçüt: insanın belirlenebilir dediği anotasyonlar. 4 sınıf tümü: ikincil.
  - GCS: boş/unknown = yok. Travma mekanizması: yalnız insanın TRAUMA dediği anotasyonlar.
  - %95 GA: olay düzeyinde yüzdelik bootstrap (olay başına 1 anotasyon), 1000 tekrar, tohum 20261111.
  - Duyarlılık: geliştirme (pilot + holdout) olayları hariç küme.
"""
import csv
import json
import os
import random
import statistics
from collections import Counter, defaultdict
from itertools import combinations

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "analysis", "outputs")
ANNOTATORS = ["A1", "A2", "A3", "A4"]
N_BOOT = 1000
SEED = 20261111
P_IN, P_OUT, BATCH = 0.10, 0.50, 0.5   # $/1M token, Batch indirimi


def read(name):
    return list(csv.DictReader(open(os.path.join(RAW, name), encoding="utf-8")))


# ---------------------------------------------------------------- metrikler
def acc(p):
    return sum(h == m for h, m in p) / len(p) if p else float("nan")


def kappa(p):
    n = len(p)
    if not n:
        return float("nan")
    po = acc(p)
    ch, cm = Counter(h for h, _ in p), Counter(m for _, m in p)
    pe = sum(ch[k] * cm.get(k, 0) for k in ch) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def macro_f1(p):
    """Insan etiketinde görülen sınıflar üzerinden makro F1 (tek geçiş)."""
    tp, hc, mc = Counter(), Counter(), Counter()
    for h, m in p:
        hc[h] += 1
        mc[m] += 1
        if h == m:
            tp[h] += 1
    f = [2 * tp[c] / (hc[c] + mc[c]) for c in hc]   # 2TP/(2TP+FP+FN) = 2TP/(|insan c|+|model c|)
    return sum(f) / len(f) if f else float("nan")


FN = {"acc": acc, "kappa": kappa, "f1": macro_f1}


def ci(p, fn, rnd):
    n = len(p)
    v = sorted(fn([p[rnd.randrange(n)] for _ in range(n)]) for _ in range(N_BOOT))
    return v[int(0.025 * N_BOOT)], v[int(0.975 * N_BOOT) - 1]


def band(g):
    if g == "":
        return "yok"
    g = int(g)
    return "13-15" if g >= 13 else ("9-12" if g >= 9 else "3-8")


TASKS = [  # ad, anahtar, filtre, insan, model, metrikler
    ("Ana kategori (10 sınıf)", "primary", lambda r: True,
     lambda r: r["h_primary"], lambda r: r["m_primary"], ("acc", "kappa", "f1")),
    ("Alt kategori (tam kod)", "subcategory", lambda r: True,
     lambda r: r["h_sub"], lambda r: r["m_sub"], ("acc", "kappa", "f1")),
    ("Disposition — insan belirlenebilir (ANA)", "disp_determinable", lambda r: r["h_disp"] != "belirlenemez",
     lambda r: r["h_disp"], lambda r: r["m_disp"], ("acc", "kappa", "f1")),
    ("Disposition — 4 sınıf, tümü (ikincil)", "disp_4class", lambda r: True,
     lambda r: r["h_disp"], lambda r: r["m_disp"], ("acc", "kappa", "f1")),
    ("GCS — var/yok + tam değer", "gcs_presence_exact", lambda r: True,
     lambda r: r["h_gcs"], lambda r: r["m_gcs"], ("acc",)),
    ("GCS — tam değer (insan dolu)", "gcs_exact", lambda r: r["h_gcs"] != "",
     lambda r: r["h_gcs"], lambda r: r["m_gcs"], ("acc", "kappa")),
    ("GCS — bant (13-15/9-12/3-8/yok)", "gcs_band", lambda r: True,
     lambda r: band(r["h_gcs"]), lambda r: band(r["m_gcs"]), ("acc", "kappa", "f1")),
    ("Travma mekanizması (insan TRAUMA)", "trauma_mechanism", lambda r: r["h_primary"] == "TRAUMA",
     lambda r: r["h_mech"] or "unknown", lambda r: r["m_mech"] or "unknown", ("acc", "kappa", "f1")),
]


def f3(x):
    return "—" if x != x else "%.3f" % x


def pct(x):
    return "—" if x != x else "%%%.1f" % (100 * x)


# ---------------------------------------------------------------- ana
def main():
    os.makedirs(OUT, exist_ok=True)
    ann, model, events = read("annotations.csv"), read("model_b4.csv"), read("events.csv")
    m = {r["hash_id"]: r for r in model}
    dev = {r["case_id"]: r["dev_set"] for r in events}

    excl = Counter()
    rows = []
    for a in ann:
        if a["annotator"] not in ANNOTATORS:
            excl["annotator_%s" % a["annotator"]] += 1
            continue
        if a["exclusion_reason"]:
            excl[a["exclusion_reason"]] += 1
            continue
        if not a["primary_category"]:
            excl["bos_kategori"] += 1
            continue
        mm = m[a["hash_id"]]
        rows.append({
            "annotation_id": a["annotation_id"], "case_id": a["case_id"], "annotator": a["annotator"],
            "multi": a["multi_annotator"], "dev_set": dev[a["case_id"]], "h_conf": a["confidence"],
            "h_primary": a["primary_category"], "h_sub": a["subcategory"], "h_disp": a["disposition"],
            "h_gcs": a["gcs"], "h_mech": a["trauma_mechanism"],
            "m_primary": mm["primary_category"], "m_sub": mm["subcategory"], "m_disp": mm["disposition"],
            "m_gcs": mm["gcs"], "m_mech": mm["trauma_mechanism"], "m_conf": mm["confidence"],
        })

    rows_all = rows
    prim = {r["annotation_id"] for r in csv.DictReader(
        open(os.path.join(ROOT, "data", "derived", "primary_annotation.csv"), encoding="utf-8"))}
    rows = [r for r in rows_all if r["annotation_id"] in prim]
    assert len(rows) == len({r["case_id"] for r in rows_all}) == len(prim)
    for fn_, rr in (("per_annotation.csv", rows), ("per_annotation_all.csv", rows_all)):
        with open(os.path.join(OUT, fn_), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rr[0]))
            w.writeheader()
            w.writerows(rr)

    rnd = random.Random(SEED)
    J = {"n": {}, "exclusions": dict(excl), "tasks": {}, "sensitivity_untuned": {}, "per_annotator": {}}
    n_ev = Counter(r["case_id"] for r in rows_all)
    J["n"] = {"annotations_total": len(ann), "annotations_scored": len(rows_all), "events_scored": len(n_ev),
              "analysis_rows": len(rows),
              "events_multi_annotator": sum(v > 1 for v in n_ev.values()),
              "events_total": len(events), "model_outputs": len(model)}

    L = ["# Key metrics — Claude Haiku 5.5 (B4) vs insan anotasyonu\n",
         "Üretildi: `analysis/scripts/01_metrics.py` (`data/raw/` + `data/derived/primary_annotation.csv`). "
         "Birim: olay (olay başına 1 anotasyon). %%95 GA: olay düzeyinde bootstrap, %d tekrar, tohum %d.\n" % (N_BOOT, SEED),
         "## Örneklem\n",
         "- Anotasyon (toplam): %d · skorlanan: **%d** · olay: **%d** (çok anotatörlü olay %d)" % (
             len(ann), len(rows_all), len(n_ev), J["n"]["events_multi_annotator"]),
         "- Analiz birimi: olay başına 1 anotasyon → **%d** satır" % len(rows),
         "- Dışlanan anotasyon: %s" % ", ".join("%s %d" % kv for kv in sorted(excl.items())),
         "- Model çıktısı: %d olay (anotasyonu olan tüm olaylar; dışlananlar dahil gönderildi)" % len(model)]

    # olay başına not sayısı (events.csv n_notes: birleşik metindeki '[sep]' parçaları)
    def note_stats(ids):
        nn = [int(r["n_notes"]) for r in events if r["case_id"] in ids]
        q1, _, q3 = statistics.quantiles(nn, n=4, method="inclusive")
        return {"events": len(nn), "notes": sum(nn), "median": statistics.median(nn), "q1": q1, "q3": q3,
                "min": min(nn), "max": max(nn), "events_gt1": sum(k > 1 for k in nn), "events_0": nn.count(0)}
    J["notes"] = {"scored": note_stats(set(n_ev)), "all": note_stats({r["case_id"] for r in events})}
    for lab, k in (("skorlanan olaylar", "scored"), ("tüm olaylar", "all")):
        s = J["notes"][k]
        L.append("- Not sayısı (%s): %d olay · **%d not** · olay başına medyan %g (IQR %g–%g; aralık %d–%d) · "
                 ">1 not %d olay · metinsiz %d olay" % (lab, s["events"], s["notes"], s["median"], s["q1"], s["q3"],
                                                        s["min"], s["max"], s["events_gt1"], s["events_0"]))
    L.append("")

    # ana tablo
    L += ["## Ana sonuçlar (havuz)\n",
          "| Görev | n | Doğruluk (%95 GA) | κ (%95 GA) | Makro F1 (%95 GA) |", "|---|---:|---|---|---|"]
    for name, key, flt, hv, mv, mets in TASKS:
        sub = [r for r in rows if flt(r)]
        pairs = [(hv(r), mv(r)) for r in sub]
        res = {"n": len(pairs)}
        cells = []
        for k in ("acc", "kappa", "f1"):
            if k in mets:
                v = FN[k](pairs)
                lo, hi = ci(pairs, FN[k], rnd)
                res[k], res[k + "_ci"] = v, [lo, hi]
                cells.append("%s (%s–%s)" % (pct(v) if k == "acc" else f3(v),
                                              pct(lo) if k == "acc" else f3(lo), pct(hi) if k == "acc" else f3(hi)))
            else:
                cells.append("—")
        J["tasks"][key] = res
        L.append("| %s | %d | %s |" % (name, len(pairs), " | ".join(cells)))

    # anotatör bazında
    L += ["\n## Anotatör bazında (doğruluk / κ)\n",
          "| Görev | " + " | ".join("%s n · doğruluk · κ" % a for a in ANNOTATORS) + " |",
          "|---|" + "---|" * len(ANNOTATORS)]
    for name, key, flt, hv, mv, mets in TASKS:
        cells = []
        for a in ANNOTATORS:
            pairs = [(hv(r), mv(r)) for r in rows if r["annotator"] == a and flt(r)]
            J["per_annotator"].setdefault(key, {})[a] = {"n": len(pairs), "acc": acc(pairs), "kappa": kappa(pairs)}
            cells.append("%d · %s · %s" % (len(pairs), pct(acc(pairs)), f3(kappa(pairs))))
        L.append("| %s | %s |" % (name, " | ".join(cells)))

    # duyarlılık: geliştirme olayları hariç
    L += ["\n## Duyarlılık: geliştirme olayları hariç (pilot + holdout; B4 kuralları bunlardan türetildi)\n",
          "| Görev | n | Doğruluk | κ |", "|---|---:|---|---|"]
    for name, key, flt, hv, mv, mets in TASKS:
        pairs = [(hv(r), mv(r)) for r in rows if flt(r) and r["dev_set"] not in ("pilot", "holdout")]
        J["sensitivity_untuned"][key] = {"n": len(pairs), "acc": acc(pairs), "kappa": kappa(pairs)}
        L.append("| %s | %d | %s | %s |" % (name, len(pairs), pct(acc(pairs)), f3(kappa(pairs))))

    # insan güven düzeyine göre
    L += ["\n## İnsan güven düzeyine göre (ana kategori / alt kategori doğruluğu)\n",
          "| İnsan güveni | n | Ana kategori | Alt kategori |", "|---|---:|---|---|"]
    J["by_human_confidence"] = {}
    for c in ("H", "M", "L"):
        s = [r for r in rows if r["h_conf"] == c]
        pa = acc([(r["h_primary"], r["m_primary"]) for r in s])
        ps = acc([(r["h_sub"], r["m_sub"]) for r in s])
        J["by_human_confidence"][c] = {"n": len(s), "primary_acc": pa, "sub_acc": ps}
        L.append("| %s | %d | %s | %s |" % (c, len(s), pct(pa), pct(ps)))

    # insan-insan (çok anotatörlü olaylar, tüm çiftler)
    by_case = defaultdict(list)
    for r in rows_all:
        by_case[r["case_id"]].append(r)
    L += ["\n## İnsan–insan uyumu (çok anotatörlü olaylar, tüm anotatör çiftleri)\n",
          "| Görev | çift | İnsan–insan doğruluk · κ | Aynı olaylarda insan–model doğruluk · κ |", "|---|---:|---|---|"]
    J["human_human"] = {}
    for name, key, flt, hv, mv, mets in TASKS:
        hh, hm = [], []
        for cid, rs in by_case.items():
            if len(rs) < 2:
                continue
            for x, y in combinations(rs, 2):
                if flt(x) and flt(y):
                    hh.append((hv(x), hv(y)))
            hm += [(hv(r), mv(r)) for r in rs if flt(r)]
        J["human_human"][key] = {"pairs": len(hh), "acc": acc(hh), "kappa": kappa(hh),
                                 "hm_n": len(hm), "hm_acc": acc(hm), "hm_kappa": kappa(hm)}
        L.append("| %s | %d | %s · %s | %s · %s |" % (name, len(hh), pct(acc(hh)), f3(kappa(hh)),
                                                      pct(acc(hm)), f3(kappa(hm))))

    # dağılımlar
    L.append("\n## Dağılımlar (olay başına 1 anotasyon)\n")
    J["distributions"] = {}
    for name, hk, mk, tr in (("Ana kategori", "h_primary", "m_primary", None),
                             ("Disposition", "h_disp", "m_disp", None),
                             ("GCS bandı", "h_gcs", "m_gcs", band),
                             ("Güven", "h_conf", "m_conf", None)):
        t = tr or (lambda x: x)
        hc, mc = Counter(t(r[hk]) for r in rows), Counter(t(r[mk]) for r in rows)
        J["distributions"][name] = {"human": dict(hc), "model": dict(mc)}
        L += ["**%s**\n" % name, "| Değer | İnsan | Model |", "|---|---:|---:|"]
        L += ["| %s | %d | %d |" % (k or "(boş)", hc[k], mc[k]) for k in sorted(set(hc) | set(mc))]
        L.append("")

    # karışıklık matrisleri
    for fname, hk, mk, flt in (("confusion_primary.csv", "h_primary", "m_primary", lambda r: True),
                               ("confusion_disposition.csv", "h_disp", "m_disp", lambda r: True)):
        s = [r for r in rows if flt(r)]
        labs = sorted({r[hk] for r in s} | {r[mk] for r in s})
        c = Counter((r[hk], r[mk]) for r in s)
        with open(os.path.join(OUT, fname), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["insan \\ model"] + labs)
            for h in labs:
                w.writerow([h] + [c[(h, mm_)] for mm_ in labs])
    top = Counter((r["h_primary"], r["m_primary"]) for r in rows if r["h_primary"] != r["m_primary"]).most_common(10)
    J["top_primary_errors"] = [[h, mm_, n] for (h, mm_), n in top]
    L += ["## Ana kategoride en sık 10 uyumsuzluk (insan → model)\n",
          ", ".join("%s→%s %d" % (h, mm_, n) for (h, mm_), n in top), ""]

    # koşu / maliyet
    tok = {k: sum(int(r[k]) for r in model) for k in
           ("input_tokens", "output_tokens", "cache_read_tokens", "cache_creation_tokens")}
    cost = ((tok["input_tokens"] + 1.25 * tok["cache_creation_tokens"] + 0.1 * tok["cache_read_tokens"]) * P_IN
            + tok["output_tokens"] * P_OUT) / 1e6 * BATCH
    stops = Counter(r["stop_reason"] for r in model)
    J["run"] = {"model": sorted({r["model"] for r in model}), "stop_reasons": dict(stops), "tokens": tok,
                "estimated_cost_usd": cost, "mean_output_tokens": tok["output_tokens"] / len(model)}
    L += ["## Koşu\n",
          "- Model: %s · stop_reason: %s" % (", ".join(J["run"]["model"]), dict(stops)),
          "- Token: girdi %d · cache okuma %d · cache yazma %d · çıktı %d (olay başına ort. %.0f)" % (
              tok["input_tokens"], tok["cache_read_tokens"], tok["cache_creation_tokens"],
              tok["output_tokens"], tok["output_tokens"] / len(model)),
          "- Tahmini maliyet (Batch, liste fiyatı): $%.2f" % cost, ""]

    open(os.path.join(OUT, "key_metrics.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    json.dump(J, open(os.path.join(OUT, "key_metrics.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Yazıldı: analysis/outputs/key_metrics.md, key_metrics.json, confusion_*.csv, per_annotation.csv")


if __name__ == "__main__":
    main()
