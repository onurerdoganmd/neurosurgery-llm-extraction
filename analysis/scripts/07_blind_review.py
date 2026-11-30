# -*- coding: utf-8 -*-
"""Alt kategori uyumsuzluklarının kör uzman okuması — yalnız standart kütüphane (17 Kasım 2026).

    python analysis/scripts/07_blind_review.py

Girdi : data/raw/blind_review/blind_review_items.csv (kaynak: nlp_consultation_note/.../export_blind_review.py; metin yok)
Çıktı : analysis/outputs/blind_review_metrics.md / .json

Tasarım (kilitli karar 16): T = 100 temsili insan–model alt kategori uyumsuzluğu (A2–A4 anotasyonları; hata tipine göre
tabakalı: aile / ana / capraz), P = 94 örüntü maddesi (8 tek yönlü çift). Okuyucu kodların hangisinin insan, hangisinin
model olduğunu bilmeden (Kod 1 / Kod 2, rastgele) karar verdi: insan / model / ikisi de savunulabilir / hiçbiri.
Uzlaşı: 1. tur bağımsız okuma (50 ortak madde) → yönerge R2'ye yeniden açıklandı → R2 uyuşmayan maddeleri kör olarak
yeniden okudu → hâlâ farklı olanlar R1 + R2 ortak kararı.
ORANLAR T'DEN RAPORLANIR; P yalnız örüntü örneği (R1 = Annotator 1, P çiftlerini önceden gördüğü için P'de tam kör değil).
%95 GA: Wilson.
"""
import csv, json, math, os, sys
sys.stdout.reconfigure(encoding="utf-8")
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "data", "raw", "blind_review", "blind_review_items.csv")
OUT = os.path.join(ROOT, "analysis", "outputs")
V = ["both", "human", "model", "neither"]
LAB = {"both": "Both defensible", "human": "Human code only", "model": "Model code only", "neither": "Neither"}
STRATA = {"aile": "Within overlap family", "ana": "Same primary, different family", "capraz": "Different primary category"}

def wilson(k, n, z=1.96):
    if n == 0: return (float("nan"),) * 2
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d
def kappa(pairs):
    n = len(pairs); po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs); pe = sum(ca[c] * cb[c] for c in set(ca) | set(cb)) / n / n
    return po, (po - pe) / (1 - pe) if pe < 1 else float("nan")
def dist(rows):
    n = len(rows); c = Counter(r["final"] for r in rows)
    return {"n": n, **{v: {"k": c[v], "pct": 100 * c[v] / n if n else None, "ci": [100 * x for x in wilson(c[v], n)]} for v in V}}

def main():
    R = list(csv.DictReader(open(SRC, encoding="utf-8")))
    pend = [r["item"] for r in R if r["final_source"] == "pending"]
    T = [r for r in R if r["sample"] == "T"]; P = [r for r in R if r["sample"] == "P"]
    Td = [r for r in T if r["final"]]
    ov = [r for r in R if r["overlap"] == "1"]
    r1 = kappa([(r["R1_round1"], r["R2_round1"]) for r in ov])
    a2f = lambda r: r["R2_round2"] or r["R2_round1"]
    r2 = kappa([(r["R1_round1"], a2f(r)) for r in ov])
    J = {"n_items": len(R), "T": len(T), "P": len(P), "pending": pend,
         "source": dict(Counter(r["final_source"] for r in R)),
         "agreement": {"n_overlap": len(ov), "round1": {"agree": round(r1[0] * len(ov)), "pct": 100 * r1[0], "kappa": r1[1]},
                       "after_reread": {"agree": round(r2[0] * len(ov)), "pct": 100 * r2[0], "kappa": r2[1]},
                       "n_reread": sum(1 for r in ov if r["R2_round2"])},
         "T_final": dist(Td),
         "T_by_stratum": {s: dist([r for r in Td if r["stratum"] == s]) for s in STRATA},
         "T_by_annotator": {a: dist([r for r in Td if r["annotator"] == a]) for a in sorted({r["annotator"] for r in Td})},
         "P_by_pair": {p: dist([r for r in P if r["stratum"] == p and r["final"]]) for p in sorted({r["stratum"] for r in P})}}
    n = len(Td); c = Counter(r["final"] for r in Td)
    J["T_derived"] = {"model_defensible": {"k": c["both"] + c["model"], "ci": [100 * x for x in wilson(c["both"] + c["model"], n)]},
                      "human_defensible": {"k": c["both"] + c["human"], "ci": [100 * x for x in wilson(c["both"] + c["human"], n)]}}
    json.dump(J, open(os.path.join(OUT, "blind_review_metrics.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    f = lambda d, v: "%d (%.0f%%; %.0f–%.0f)" % (d[v]["k"], d[v]["pct"], *d[v]["ci"]) if d["n"] else "—"
    g = lambda d, v: "%d (%.0f%%)" % (d[v]["k"], d[v]["pct"]) if d["n"] else "—"
    L = ["# Alt kategori uyumsuzlukları — kör uzman okuması", "", "Kaynak: `analysis/scripts/07_blind_review.py` · girdi `data/raw/blind_review/blind_review_items.csv` · metin yok.", ""]
    if pend: L += ["> ⚠️ **Bekleyen ortak karar: %d madde (%s)** — T oranları bu maddeler HARİÇ (n=%d). Karar verilince `export_blind_review.py` → `JOINT`." % (len(pend), ", ".join(pend), n), ""]
    a = J["agreement"]
    L += ["## Süreç", "",
          "- %d madde: T %d (temsili uyumsuzluk) + P %d (örüntü). Okuyucular R1 (Annotator 1) ve R2 (anotasyona katılmamış uzman); kör (Kod 1 / Kod 2 rastgele)." % (len(R), len(T), len(P)),
          "- Ortak madde: %d. 1. tur bağımsız uyum: %d/%d (%.0f%%), κ %.2f." % (a["n_overlap"], a["round1"]["agree"], a["n_overlap"], a["round1"]["pct"], a["round1"]["kappa"]),
          "- Yönerge R2'ye yeniden açıklandı; R2 uyuşmayan %d maddeyi kör (R1 kararı gösterilmeden) yeniden okudu → uyum %d/%d (%.0f%%), κ %.2f." % (a["n_reread"], a["after_reread"]["agree"], a["n_overlap"], a["after_reread"]["pct"], a["after_reread"]["kappa"]),
          "- Nihai karar kaynağı: " + ", ".join("%s %d" % kv for kv in sorted(J["source"].items())), "",
          "## ANA SONUÇ — T (temsili uyumsuzluklar), nihai karar · n (%; %95 GA Wilson)", "",
          "| | n | " + " | ".join(LAB[v] for v in V) + " |", "|---|---:|" + "---:|" * len(V),
          "| **Tümü** | %d | " % n + " | ".join(f(J["T_final"], v) for v in V) + " |"]
    for s, sl in STRATA.items():
        d = J["T_by_stratum"][s]; L.append("| %s | %d | " % (sl, d["n"]) + " | ".join(f(d, v) for v in V) + " |")
    md, hd = J["T_derived"]["model_defensible"], J["T_derived"]["human_defensible"]
    L += ["", "- Model kodu savunulabilir (ikisi de + yalnız model): %d/%d (%.0f%%; %.0f–%.0f)" % (md["k"], n, 100 * md["k"] / n, *md["ci"]),
          "- İnsan kodu savunulabilir (ikisi de + yalnız insan): %d/%d (%.0f%%; %.0f–%.0f)" % (hd["k"], n, 100 * hd["k"] / n, *hd["ci"]), "",
          "## T — anotatöre göre", "", "| | n | " + " | ".join(LAB[v] for v in V) + " |", "|---|---:|" + "---:|" * len(V)]
    for an, d in J["T_by_annotator"].items(): L.append("| %s | %d | " % (an, d["n"]) + " | ".join(g(d, v) for v in V) + " |")
    L += ["", "## P — örüntü çiftleri (insan → model; yalnız örnek, oran raporlanmaz)", "", "| çift | n | " + " | ".join(LAB[v] for v in V) + " |", "|---|---:|" + "---:|" * len(V)]
    for p, d in J["P_by_pair"].items(): L.append("| %s | %d | " % (p.replace(">", " → "), d["n"]) + " | ".join(g(d, v) for v in V) + " |")
    L += ["", "Not: P'deki 20 'yalnız R2' maddesi (Annotator 1'in etiketleri) 1. tur R2 kararıyla kaldı (yeniden okunmadı)."]
    open(os.path.join(OUT, "blind_review_metrics.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("\n".join(L))

if __name__ == "__main__":
    main()
