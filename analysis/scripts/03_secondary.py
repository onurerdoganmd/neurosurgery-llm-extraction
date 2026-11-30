# -*- coding: utf-8 -*-
"""Table 1 tanımlayıcıları + ikincil analizler — yalnız standart kütüphane.

    python analysis/scripts/03_secondary.py

Girdi : analysis/outputs/per_annotation.csv (01_metrics.py çıktısı; dışlamalar ve normalizasyon orada),
        data/raw/events.csv, data/raw/taxonomy.csv, data/raw/irr240/irr240_labels.csv, data/raw/model_b4.csv
Çıktı : analysis/outputs/secondary_metrics.md / .json
        analysis/outputs/perclass_<görev>.csv (precision/recall/F1/destek)

Kurallar: 01_metrics.py ile aynı görev tanımları ve metrikler (o modülden içe aktarılır).
  - %95 GA: olay düzeyinde bootstrap (olay başına 1 anotasyon; 01_metrics.py), 1000 tekrar, tohum 20261111 (her bölüm için ayrı Random(SEED)).
  - IRR ek analizleri 02_irr240.py ile aynı olay kümesi ve kurallar (kilitli karar 14).
"""
import csv
import importlib.util
import json
import os
import random
import statistics
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace(".py", "").lstrip("0123456789_"), os.path.join(HERE, name))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


M1 = load("01_metrics.py")
M2 = load("02_irr240.py")
ROOT, RAW, OUT = M1.ROOT, M1.RAW, M1.OUT
SEED, N_BOOT = M1.SEED, M1.N_BOOT
f3, pct = M1.f3, M1.pct


def pairs(rows, task):
    _, _, filt, hf, mf, _ = task
    return [(hf(r), mf(r)) for r in rows if filt(r)]


def perclass(p):
    tp, hc, mc = Counter(), Counter(), Counter()
    for h, m in p:
        hc[h] += 1
        mc[m] += 1
        tp[h] += h == m
    out = []
    for c in sorted(set(hc) | set(mc), key=lambda c: -hc[c]):
        prec = tp[c] / mc[c] if mc[c] else float("nan")
        rec = tp[c] / hc[c] if hc[c] else float("nan")
        f1 = 2 * tp[c] / (hc[c] + mc[c]) if hc[c] + mc[c] else float("nan")
        out.append({"class": c, "support_human": hc[c], "n_model": mc[c], "tp": tp[c],
                    "precision": prec, "recall": rec, "f1": f1})
    return out


def summary(p, rnd, metrics=("acc", "kappa", "f1")):
    d = {"n": len(p)}
    for k in metrics:
        d[k] = M1.FN[k](p)
        d[k + "_ci"] = M1.ci(p, M1.FN[k], rnd) if len(p) > 1 else (float("nan"), float("nan"))
    return d


def fmt(d, k):
    if k not in d:
        return "—"
    lo, hi = d[k + "_ci"]
    if k == "acc":
        return "%s (%s–%s)" % (pct(d[k]), pct(lo), pct(hi))
    return "%s (%s–%s)" % (f3(d[k]), f3(lo), f3(hi))


def main():
    rows = list(csv.DictReader(open(os.path.join(OUT, "per_annotation.csv"), encoding="utf-8")))
    events = {r["case_id"]: r for r in M1.read("events.csv")}
    tax = M1.read("taxonomy.csv")
    sub2prim = {r["subcategory_code"]: r["primary_code"] for r in tax if r["subcategory_code"]}
    for r in rows:
        e = events[r["case_id"]]
        r["year"], r["triage"], r["age"] = e["year"], e["triage_area"], e["age"]
    J = {}
    md = ["# İkincil analizler ve Table 1 tanımlayıcıları\n",
          "Üretildi: `analysis/scripts/03_secondary.py` (girdi: `per_annotation.csv` + `data/raw/`). "
          "Görev tanımları `01_metrics.py` ile aynı. %%95 GA: olay düzeyinde bootstrap (olay başına 1 anotasyon), %d tekrar, tohum %d.\n"
          % (N_BOOT, SEED)]

    # ------------------------------------------------------------ 1. Table 1
    ev_ids = sorted({r["case_id"] for r in rows}, key=int)
    ev = [events[i] for i in ev_ids]
    ages = sorted(int(e["age"]) for e in ev if e["age"] != "")
    q = statistics.quantiles(ages, n=4, method="inclusive")
    nn = sorted(int(e["n_notes"]) for e in ev)
    qn = statistics.quantiles(nn, n=4, method="inclusive")
    T1 = {
        "events": len(ev), "annotations": len(rows),
        "age": {"n": len(ages), "median": statistics.median(ages), "q1": q[0], "q3": q[2], "min": ages[0],
                "max": ages[-1], "lt18": sum(a < 18 for a in ages), "ge65": sum(a >= 65 for a in ages)},
        "notes": {"total": sum(nn), "median": statistics.median(nn), "q1": qn[0], "q3": qn[2],
                  "gt1": sum(n > 1 for n in nn), "zero": sum(n == 0 for n in nn)},
        "year": dict(sorted(Counter(e["year"] for e in ev).items())),
        "triage": dict(Counter(e["triage_area"] for e in ev).most_common()),
        "dev_set": dict(Counter(e["dev_set"] or "none" for e in ev).most_common()),
        "annotator": dict(sorted(Counter(r["annotator"] for r in rows).items())),
        "multi_events": sum(v > 1 for v in Counter(r["case_id"] for r in csv.DictReader(
            open(os.path.join(OUT, "per_annotation_all.csv"), encoding="utf-8"))).values()),
        "h_primary": dict(Counter(r["h_primary"] for r in rows).most_common()),
        "h_conf": dict(Counter(r["h_conf"] for r in rows).most_common()),
        "h_disp": dict(Counter(r["h_disp"] for r in rows).most_common()),
        "h_gcs_band": dict(Counter(M1.band(r["h_gcs"]) for r in rows).most_common()),
        "h_mech_trauma": dict(Counter(r["h_mech"] or "unknown" for r in rows if r["h_primary"] == "TRAUMA").most_common()),
    }
    J["table1"] = T1
    nE, nA = len(ev), len(rows)
    cnt = lambda c, n: "%d (%.1f%%)" % (c, 100 * c / n)
    md += ["## 1. Table 1 tanımlayıcıları (skorlanan olaylar / anotasyonlar)\n",
           "**Olay düzeyi (n=%d)**\n" % nE,
           "- Yaş: medyan %s (IQR %s–%s; aralık %d–%d) · <18 yaş %s · ≥65 yaş %s" % (
               T1["age"]["median"], q[0], q[2], ages[0], ages[-1], cnt(T1["age"]["lt18"], nE), cnt(T1["age"]["ge65"], nE)),
           "- Not: toplam %d · olay başına medyan %s (IQR %s–%s) · >1 not %s · metinsiz %d" % (
               T1["notes"]["total"], T1["notes"]["median"], qn[0], qn[2], cnt(T1["notes"]["gt1"], nE), T1["notes"]["zero"]),
           "- Yıl: " + " · ".join("%s %s" % (k, cnt(v, nE)) for k, v in T1["year"].items()),
           "- Triaj alanı: " + " · ".join("%s %s" % (k, cnt(v, nE)) for k, v in T1["triage"].items()),
           "- Geliştirme kümesi: " + " · ".join("%s %s" % (k, cnt(v, nE)) for k, v in T1["dev_set"].items()),
           "- Çok anotatörlü olay: %d" % T1["multi_events"], "",
           "**Anotasyon düzeyi (n=%d)**\n" % nA,
           "- Anotatör: " + " · ".join("%s %s" % (k, cnt(v, nA)) for k, v in T1["annotator"].items()),
           "- İnsan ana kategori: " + " · ".join("%s %s" % (k, cnt(v, nA)) for k, v in T1["h_primary"].items()),
           "- İnsan güveni: " + " · ".join("%s %s" % (k, cnt(v, nA)) for k, v in T1["h_conf"].items()),
           "- İnsan disposition: " + " · ".join("%s %s" % (k, cnt(v, nA)) for k, v in T1["h_disp"].items()),
           "- İnsan GCS bandı: " + " · ".join("%s %s" % (k, cnt(v, nA)) for k, v in T1["h_gcs_band"].items()),
           "- Travma mekanizması (insan TRAUMA, n=%d): " % T1["h_primary"].get("TRAUMA", 0)
           + " · ".join("%s %s" % (k, cnt(v, T1["h_primary"]["TRAUMA"])) for k, v in T1["h_mech_trauma"].items()), ""]

    # ------------------------------------------------------------ 2. Sınıf bazında
    md += ["## 2. Sınıf bazında precision / recall / F1\n",
           "Tam tablolar: `perclass_<görev>.csv`. Aşağıda özet.\n"]
    J["perclass"] = {}
    for key in ("primary", "subcategory", "disp_determinable", "disp_4class", "gcs_band", "trauma_mechanism"):
        task = next(t for t in M1.TASKS if t[1] == key)
        pc = perclass(pairs(rows, task))
        J["perclass"][key] = pc
        with open(os.path.join(OUT, "perclass_%s.csv" % key), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(pc[0]))
            w.writeheader()
            for d in pc:
                w.writerow({k: ("%.4f" % v if isinstance(v, float) else v) for k, v in d.items()})
        if key == "subcategory":
            present = [d for d in pc if d["support_human"] > 0]
            ge20 = [d for d in present if d["support_human"] >= 20]
            md += ["**%s** — insanda görülen %d / taksonomide %d kod; model kullandığı %d kod; insanda olmayıp modelin "
                   "kullandığı %d kod." % (task[0], len(present), len(sub2prim), sum(d["n_model"] > 0 for d in pc),
                                           sum(d["support_human"] == 0 for d in pc)),
                   "- F1 ≥0.90: %d kod · F1 <0.50: %d kod (insanda görülen kodlar arasında)" % (
                       sum(d["f1"] >= 0.9 for d in present), sum(d["f1"] < 0.5 for d in present)),
                   "- Destek ≥20 olan %d kodda en düşük 8 F1: " % len(ge20)
                   + "; ".join("%s %.3f (n=%d)" % (d["class"], d["f1"], d["support_human"])
                               for d in sorted(ge20, key=lambda d: d["f1"])[:8]), ""]
        else:
            md += ["**%s**\n" % task[0], "| Sınıf | İnsan n | Model n | Precision | Recall | F1 |", "|---|---:|---:|---|---|---|"]
            md += ["| %s | %d | %d | %s | %s | %s |" % (d["class"], d["support_human"], d["n_model"], f3(d["precision"]),
                                                     f3(d["recall"]), f3(d["f1"])) for d in pc]
            md.append("")

    # ------------------------------------------------------------ 3. Alt kategori hataları
    sub_err = [r for r in rows if r["h_sub"] != r["m_sub"]]
    same_prim = [r for r in sub_err if r["h_primary"] == r["m_primary"]]
    top = Counter((r["h_sub"], r["m_sub"]) for r in same_prim).most_common(10)
    J["subcategory_errors"] = {"n_errors": len(sub_err), "within_primary": len(same_prim),
                               "top_within": [[a, b, n] for (a, b), n in top]}
    md += ["## 3. Alt kategori uyumsuzlukları\n",
           "- Alt kategori uyumsuzluğu: %d · bunların doğru ana kategori içinde kalanı: %d (%s)" % (
               len(sub_err), len(same_prim), pct(len(same_prim) / len(sub_err))),
           "- Ana kategori içinde en sık 10 (insan → model): " + "; ".join("%s→%s %d" % (a, b, n) for (a, b), n in top), ""]

    # ------------------------------------------------------------ 4. Validation-only + tabakalar
    def task_table(title, groups, note=""):
        md.extend(["## %s\n" % title] + ([note, ""] if note else []))
        md.append("| Görev | " + " | ".join("%s (n)" % g for g in groups) + " |")
        md.append("|---|" + "---|" * len(groups))
        res = {}
        for task in M1.TASKS:
            cells = []
            for g, sub in groups.items():
                p = pairs(sub, task)
                rnd = random.Random(SEED)
                d = summary(p, rnd, ("acc", "kappa")) if p else {"n": 0}
                res.setdefault(task[1], {})[g] = d
                if task[1] == "gcs_presence_exact":
                    cells.append("%s · — (%d)" % (fmt(d, "acc"), d["n"]) if p else "—")
                else:
                    cells.append("%s · κ %s (%d)" % (pct(d["acc"]), f3(d["kappa"]), d["n"]) if p else "—")
            md.append("| %s | %s |" % (task[0], " | ".join(cells)))
        md.append("")
        return res

    val = [r for r in rows if r["dev_set"] == "validation"]
    md += ["## 4. Validation kümesi (temiz test kümesi; prompt revizyonunda kullanılmadı)\n",
           "| Görev | n | Doğruluk (%95 GA) | κ (%95 GA) | Makro F1 (%95 GA) |", "|---|---:|---|---|---|"]
    J["validation"] = {}
    for task in M1.TASKS:
        p = pairs(val, task)
        d = summary(p, random.Random(SEED), task[5])
        J["validation"][task[1]] = d
        md.append("| %s | %d | %s | %s | %s |" % (task[0], d["n"], fmt(d, "acc"), fmt(d, "kappa"), fmt(d, "f1")))
    md.append("")

    J["by_year"] = task_table("5. Yıla göre (doğruluk · κ (n))",
                              {y: [r for r in rows if r["year"] == y] for y in sorted({r["year"] for r in rows})})
    J["by_triage"] = task_table("6. Triaj alanına göre (doğruluk · κ (n))",
                                {t: [r for r in rows if r["triage"] == t] for t in ("red", "yellow", "green", "unknown")})
    J["by_confidence"] = task_table(
        "7. İnsan güvenine göre, tüm görevler (doğruluk · κ (n))",
        {"H": [r for r in rows if r["h_conf"] == "H"], "M": [r for r in rows if r["h_conf"] == "M"],
         "L": [r for r in rows if r["h_conf"] == "L"], "M+L": [r for r in rows if r["h_conf"] in ("M", "L")]},
        "Keşif amaçlı (kilitli karar 8). İnsan güveni tanı etiketi içindir.")

    # ------------------------------------------------------------ 8. IRR ek analizleri
    labels = M1.read(os.path.join("irr240", "irr240_labels.csv"))
    model = {r["hash_id"]: r for r in M1.read("model_b4.csv")}
    by_ev, hash_of = defaultdict(dict), {}
    for r in labels:
        by_ev[r["case_id"]][r["annotator"]] = r
        hash_of[r["case_id"]] = r["hash_id"]
    irr_ev = sorted((e for e, d in by_ev.items() if not any(x["exclusion_reason"] for x in d.values())
                     and set(d) == set(M2.HUM) and hash_of[e] in model), key=int)
    md += ["## 8. IRR-240 ek analizleri (n=%d olay; kurallar `02_irr240.py`)\n" % len(irr_ev),
           "**Bir anotatör çıkarılınca Fleiss κ (3 insan)**\n",
           "| Görev | Tümü (4) | −A1 | −A2 | −A3 | −A4 | Aralık |", "|---|---|---|---|---|---|---|"]
    J["irr_loo"], J["irr_unanimous_errors"] = {}, {}
    for name, key, filt, val_fn in M2.TASKS:
        evs = [e for e in irr_ev if all(filt(by_ev[e][a]) for a in M2.HUM)]
        full = M2.fleiss([[val_fn(by_ev[e][a]) for a in M2.HUM] for e in evs])
        loo = {}
        for drop in M2.HUM:
            keep = [a for a in M2.HUM if a != drop]
            loo[drop] = M2.fleiss([[val_fn(by_ev[e][a]) for a in keep] for e in evs])
        J["irr_loo"][key] = {"n": len(evs), "all": full, "loo": loo}
        md.append("| %s (n=%d) | %s | %s | %s–%s |" % (name, len(evs), f3(full), " | ".join(f3(loo[a]) for a in M2.HUM),
                                                      f3(min(loo.values())), f3(max(loo.values()))))
    md += ["", "**4/4 uzman oybirliği olaylarında model hataları**\n"]
    for name, key, filt, val_fn in M2.TASKS:
        if key not in ("primary", "subcategory", "disp_determinable", "trauma_mechanism"):
            continue
        evs = [e for e in irr_ev if all(filt(by_ev[e][a]) for a in M2.HUM)]
        un = [e for e in evs if len({val_fn(by_ev[e][a]) for a in M2.HUM}) == 1]
        mm = lambda e: val_fn(dict(model[hash_of[e]], disposition=M2.disp(model[hash_of[e]]["disposition"])))
        err = Counter((val_fn(by_ev[e]["A1"]), mm(e)) for e in un if mm(e) != val_fn(by_ev[e]["A1"]))
        J["irr_unanimous_errors"][key] = {"n_unanimous": len(un), "n_errors": sum(err.values()),
                                          "pairs": [[a, b, n] for (a, b), n in err.most_common()]}
        md.append("- %s: oybirliği %d olay, model hatası %d → %s" % (
            name, len(un), sum(err.values()), "; ".join("%s→%s %d" % (a, b, n) for (a, b), n in err.most_common(8))))
    md.append("")

    open(os.path.join(OUT, "secondary_metrics.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    json.dump(J, open(os.path.join(OUT, "secondary_metrics.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(md))


if __name__ == "__main__":
    main()
