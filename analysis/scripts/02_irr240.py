# -*- coding: utf-8 -*-
"""IRR-240: insan–insan uyumu ve aynı olaylarda model–insan uyumu — yalnız standart kütüphane.

    python analysis/scripts/02_irr240.py

Girdi : data/raw/irr240/irr240_labels.csv, irr240_assignment.csv, data/raw/model_b4.csv
Çıktı : analysis/outputs/irr240_metrics.md / .json

ÖN ANALİZ (yöntem kullanıcıyla henüz kesinleşmedi). Varsayılanlar:
  - Bir etiketi dışlama notlu (exclusion_reason dolu) olan olay tümüyle çıkarılır (4 etiket şartı).
  - Görev filtreleri olay düzeyinde: filtreli görevlerde (disposition belirlenebilir, GCS dolu, TRAUMA)
    olay yalnız 4 insanın HEPSİ filtreyi sağlıyorsa girer; model aynı olaylarda değerlendirilir.
  - Fleiss κ (4 insan); 6 insan çifti Cohen κ ortalaması (Light κ) vs model–insan 4 çift ortalaması.
  - %95 GA: OLAY düzeyinde yüzdelik bootstrap, 1000 tekrar, tohum 20261111.
  - Ek: 4 insanın oybirliği ettiği olaylarda model doğruluğu; insan çoğunluğuna (≥3/4) göre model doğruluğu.
"""
import csv
import json
import os
import random
from collections import Counter, defaultdict
from itertools import combinations

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "analysis", "outputs")
HUM = ["A1", "A2", "A3", "A4"]
N_BOOT = 1000
SEED = 20261111


def read(*p):
    return list(csv.DictReader(open(os.path.join(RAW, *p), encoding="utf-8")))


def band(g):
    if g == "":
        return "yok"
    g = int(g)
    return "13-15" if g >= 13 else ("9-12" if g >= 9 else "3-8")


def disp(x):
    return x if x in ("discharge", "admission", "surgery") else "belirlenemez"


# ad, anahtar, olay filtresi (her etikete uygulanır, 4 insanın hepsi sağlamalı), değer fonksiyonu
TASKS = [
    ("Ana kategori (10 sınıf)", "primary", lambda r: True, lambda r: r["primary_category"]),
    ("Alt kategori (tam kod)", "subcategory", lambda r: True, lambda r: r["subcategory"]),
    ("Disposition — insan belirlenebilir (ANA)", "disp_determinable",
     lambda r: disp(r["disposition"]) != "belirlenemez", lambda r: disp(r["disposition"])),
    ("Disposition — 4 sınıf, tümü", "disp_4class", lambda r: True, lambda r: disp(r["disposition"])),
    ("GCS — var/yok + tam değer", "gcs_presence_exact", lambda r: True, lambda r: r["gcs"]),
    ("GCS — tam değer (4 insan dolu)", "gcs_exact", lambda r: r["gcs"] != "", lambda r: r["gcs"]),
    ("GCS — bant", "gcs_band", lambda r: True, lambda r: band(r["gcs"])),
    ("Travma mekanizması (4 insan TRAUMA)", "trauma_mechanism",
     lambda r: r["primary_category"] == "TRAUMA", lambda r: r["trauma_mechanism"] or "unknown"),
]


def cohen(a, b):
    n = len(a)
    if not n:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def fleiss(items):
    """items: her olay için 4 etiketin listesi."""
    n, k = len(items), len(items[0])
    tot = Counter()
    P = 0.0
    for it in items:
        c = Counter(it)
        tot.update(c)
        P += (sum(v * v for v in c.values()) - k) / (k * (k - 1))
    P /= n
    pe = sum((v / (n * k)) ** 2 for v in tot.values())
    return (P - pe) / (1 - pe) if pe < 1 else float("nan")


def stats(ev, H, M):
    """ev: olay listesi; H[e][a] insan etiketi, M[e] model etiketi."""
    hh = [cohen([H[e][a] for e in ev], [H[e][b] for e in ev]) for a, b in combinations(HUM, 2)]
    hm = [cohen([H[e][a] for e in ev], [M[e] for e in ev]) for a in HUM]
    hh_acc = [sum(H[e][a] == H[e][b] for e in ev) / len(ev) for a, b in combinations(HUM, 2)]
    hm_acc = [sum(H[e][a] == M[e] for e in ev) / len(ev) for a in HUM]
    unan = [e for e in ev if len(set(H[e].values())) == 1]
    maj = []
    for e in ev:
        v, c = Counter(H[e].values()).most_common(1)[0]
        if c >= 3:
            maj.append(M[e] == v)
    return {
        "fleiss": fleiss([[H[e][a] for a in HUM] for e in ev]),
        "light_hh": sum(hh) / 6, "mean_hm": sum(hm) / 4, "diff": sum(hm) / 4 - sum(hh) / 6,
        "hh_pairs": hh, "hm_pairs": hm,
        "acc_hh": sum(hh_acc) / 6, "acc_hm": sum(hm_acc) / 4,
        "n_unanimous": len(unan),
        "model_acc_unanimous": (sum(M[e] == H[e]["A1"] for e in unan) / len(unan)) if unan else float("nan"),
        "n_majority": len(maj), "model_acc_majority": (sum(maj) / len(maj)) if maj else float("nan"),
    }


def f3(x):
    return "—" if x != x else "%.3f" % x


def pct(x):
    return "—" if x != x else "%%%.1f" % (100 * x)


def main():
    labels = read("irr240", "irr240_labels.csv")
    assign = {r["case_id"]: r for r in read("irr240", "irr240_assignment.csv")}
    model = {r["hash_id"]: r for r in read("model_b4.csv")}

    by_ev = defaultdict(dict)
    hash_of = {}
    for r in labels:
        by_ev[r["case_id"]][r["annotator"]] = r
        hash_of[r["case_id"]] = r["hash_id"]
    dropped = sorted(e for e, d in by_ev.items() if any(x["exclusion_reason"] for x in d.values()))
    missing_model = sorted(e for e in by_ev if hash_of[e] not in model)
    events = sorted((e for e in by_ev if e not in dropped and e not in missing_model
                     and set(by_ev[e]) == set(HUM)), key=int)

    def mval(e, key):
        mm = model[hash_of[e]]
        mm = dict(mm, disposition=disp(mm["disposition"]))
        return mm

    rnd = random.Random(SEED)
    J = {"n_events_total": len(by_ev), "dropped_exclusion": dropped, "missing_model": missing_model,
         "n_events_used": len(events), "tasks": {}}
    J["stratum"] = dict(Counter(assign[e]["stratum_category"] for e in events))
    J["owner"] = dict(Counter(assign[e]["owner"] for e in events))

    md = ["# IRR-240 — insan–insan ve aynı olaylarda model–insan uyumu (ÖN ANALİZ)\n",
          "Üretildi: `analysis/scripts/02_irr240.py`. 4 insan etiketi (sahibin ilk anotasyonu + 3 kör) + B4. "
          "%%95 GA: olay düzeyinde bootstrap, %d tekrar, tohum %d. Yöntem kullanıcıyla kesinleşmedi.\n" % (N_BOOT, SEED),
          "- Olay: %d · dışlama notlu etiket nedeniyle çıkarılan: %d (%s) · model çıktısı eksik: %d · kullanılan: **%d**"
          % (len(by_ev), len(dropped), ", ".join(dropped) or "—", len(missing_model), len(events)),
          "- Tabaka (ana kategori): " + ", ".join("%s %d" % kv for kv in sorted(J["stratum"].items())), "",
          "| Görev | olay | Fleiss κ (4 insan) | İnsan–insan ort. κ (Light) | Model–insan ort. κ | Fark (M−İ) %95 GA | "
          "İnsan–insan ort. doğruluk | Model–insan ort. doğruluk |",
          "|---|---:|---|---|---|---|---|---|"]
    detail = []
    for name, key, filt, val in TASKS:
        ev = [e for e in events if all(filt(by_ev[e][a]) for a in HUM)]
        H = {e: {a: val(by_ev[e][a]) for a in HUM} for e in ev}
        M = {e: val(mval(e, key)) for e in ev}
        s = stats(ev, H, M)
        boots = defaultdict(list)
        for _ in range(N_BOOT):
            bs = [ev[rnd.randrange(len(ev))] for _ in ev]
            # bootstrap kopyalarında aynı olay tekrar edebilir: H/M sözlükleri olay kimliğine göre okunur
            Hb = {i: H[e] for i, e in enumerate(bs)}
            Mb = {i: M[e] for i, e in enumerate(bs)}
            sb = stats(list(range(len(bs))), Hb, Mb)
            for k in ("fleiss", "light_hh", "mean_hm", "diff"):
                if sb[k] == sb[k]:
                    boots[k].append(sb[k])
        cis = {}
        for k, v in boots.items():
            v.sort()
            cis[k] = (v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1])
        s["ci"] = cis
        s["n_events"] = len(ev)
        J["tasks"][key] = s
        c = lambda k: "%s (%s–%s)" % (f3(s[k]), f3(cis[k][0]), f3(cis[k][1]))
        md.append("| %s | %d | %s | %s | %s | %s | %s | %s |" % (
            name, len(ev), c("fleiss"), c("light_hh"), c("mean_hm"), c("diff"), pct(s["acc_hh"]), pct(s["acc_hm"])))
        detail.append("| %s | %s–%s | %s–%s | %d · %s | %d · %s |" % (
            name, f3(min(s["hh_pairs"])), f3(max(s["hh_pairs"])), f3(min(s["hm_pairs"])), f3(max(s["hm_pairs"])),
            s["n_unanimous"], pct(s["model_acc_unanimous"]), s["n_majority"], pct(s["model_acc_majority"])))

    md += ["", "## Çift aralıkları ve uzlaşı olaylarında model", "",
           "| Görev | İnsan çifti κ aralığı | Model–insan κ aralığı | 4/4 oybirliği olay · model doğruluğu | "
           "≥3/4 çoğunluk olay · model doğruluğu |", "|---|---|---|---|---|"] + detail

    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "irr240_metrics.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    json.dump(J, open(os.path.join(OUT, "irr240_metrics.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(md))


if __name__ == "__main__":
    main()
