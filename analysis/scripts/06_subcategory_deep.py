# -*- coding: utf-8 -*-
"""Alt kategori uyumsuzluğunun ayrıntılı analizi — yalnız standart kütüphane. (ÖN ANALİZ, 12 Kasım 2026)

    python analysis/scripts/06_subcategory_deep.py

Soru (kullanıcı): alt kategori uyumsuzluğu, taksonomide örtüşen / ayırt edilmesi zaten zor kodlarda mı yoğunlaşıyor?

Girdi : analysis/outputs/per_annotation.csv (01_metrics.py; skorlanan anotasyonlar), data/raw/taxonomy.csv,
        data/raw/irr240/irr240_labels.csv, data/raw/model_b4.csv
Çıktı : analysis/outputs/subcategory_deep.md / .json, subcat_pairs.csv, subcat_family_usage.csv

Yöntem
  - ÖRTÜŞME AİLELERİ (FAMILY) verilerden değil, taksonomi etiketlerinden ÖNCEDEN tanımlandı: aynı klinik tabloyu farklı
    eksenlerden (ağırlık / lezyon tipi / yer / etiyoloji / sayı / histoloji / zaman) kodlayan, birbirini dışlamayan
    kardeş kodlar bir ailede. Aile dışında kalan kod kendi başına bir ailedir. Ana kategoriyi aşan yalnız iki birleşme var:
    HYDRO_CONG = PEDS_HYDRO_CONG (aynı tanı iki ana kategoride) ve HYDRO_SHUNT_INF ~ INFECT_DEVICE.
  - Üç çözünürlük: tam kod · aile · ana kategori. Aynı eşleme insan–insan ve model–insan için uygulanır.
  - İnsan–insan referansı: (i) IRR-240 (239 olay, 4 insan; 02_irr240.py ile aynı olay kümesi), (ii) ana veride çok anotatörlü olaylar.
  - Ampirik belirsizlik: insanların birbirleriyle karıştırdığı kod çiftleri (IRR-240 + çok anotatörlü olaylar) → modelin
    hatalarının ne kadarı bu çiftlere düşüyor.
  - Yön asimetrisi: insan x → model y ile insan y → model x sayılarının oranı; güçlü asimetri rastgele belirsizlikten çok
    sistematik bir kodlama tercihine işaret eder.
  - %95 GA: IRR-240'ta olay düzeyinde bootstrap, 1000 tekrar, tohum 20261111.
"""
import csv
import importlib.util
import json
import os
import random
from collections import Counter, defaultdict
from itertools import combinations

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace(".py", "").lstrip("0123456789_"), os.path.join(HERE, name))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


M1 = load("01_metrics.py")
M2 = load("02_irr240.py")
RAW, OUT, SEED, N_BOOT = M1.RAW, M1.OUT, M1.SEED, M1.N_BOOT
HUM = ["A1", "A2", "A3", "A4"]

FAMILIES = {  # aile: (eksen açıklaması, kodlar)
    "TRAUMA_CRANIAL": ("ağırlık (TBI hafif/orta/ağır) × lezyon tipi (SDH/EDH/SAH/kontüzyon/kırık) × SDH zamanı",
                       ["TRAUMA_TBI_MILD", "TRAUMA_TBI_MOD", "TRAUMA_TBI_SEV", "TRAUMA_SDH_ACUTE", "TRAUMA_SDH_SUBACUTE",
                        "TRAUMA_SDH_CHRONIC", "TRAUMA_EDH", "TRAUMA_SAH", "TRAUMA_CONTUSION", "TRAUMA_SKULL",
                        "TRAUMA_PENETRATING"]),
    "TRAUMA_SPINAL": ("seviye (servikal/torakal/lomber) × kord yaralanması",
                      ["TRAUMA_SPINE_CERV", "TRAUMA_SPINE_THOR", "TRAUMA_SPINE_LUMB", "TRAUMA_SCI"]),
    "VASC_SAH_ANEUR": ("anevrizma durumu", ["VASC_SAH_ANEUR", "VASC_SAH_NONANEUR", "VASC_ANEUR_UNRUPT"]),
    "VASC_ICH": ("etiyoloji (hipertansif) × yer (lober/infratentoryal)",
                 ["VASC_ICH_HYPERT", "VASC_ICH_LOBAR", "VASC_ICH_INFRATENT"]),
    "VASC_MALFORMATION": ("malformasyon tipi (görüntüleme/anjiyo)", ["VASC_AVM", "VASC_DAVF", "VASC_CAVERNOMA"]),
    "VASC_ISCHEMIC": ("damar/etiyoloji", ["VASC_STROKE_LVO", "VASC_STROKE_OTHER", "VASC_MOYA", "VASC_DISSECTION"]),
    "TUMOR_META_BRAIN": ("lezyon sayısı", ["TUMOR_META_SINGLE", "TUMOR_META_MULT"]),
    "TUMOR_PRIMARY_INTRACRANIAL": ("histoloji/derece (patoloji gerekir) × yer (kafa tabanı/intraventriküler) × yaş (pediatrik)",
                                   ["TUMOR_GLIOMA_LG", "TUMOR_GLIOMA_HG", "TUMOR_GBM", "TUMOR_MENING", "TUMOR_PITUIT",
                                    "TUMOR_SCHWAN", "TUMOR_SKULL_BASE", "TUMOR_INTRAVENT", "TUMOR_PEDIATRIC"]),
    "TUMOR_SPINAL": ("primer/metastaz", ["TUMOR_META_SPINE", "TUMOR_SPINE_PRIM"]),
    "SPINE_DEG_CERV": ("disk × darlık × miyelopati", ["SPINE_CERV_DISC", "SPINE_CERV_STEN", "SPINE_CERV_MYEL"]),
    "SPINE_DEG_THORACOLUMBAR": ("disk × darlık × kayma × instabilite × faset × komşu segment",
                                ["SPINE_LUMB_DISC", "SPINE_LUMB_STEN", "SPINE_FORAM_STEN", "SPINE_SPONDY", "SPINE_THOR_DISC",
                                 "SPINE_INSTAB", "SPINE_FACET", "SPINE_ADJACENT"]),
    "HYDRO_TYPE": ("zaman (akut) × mekanizma (obstrüktif/komünikan) × NPH × konjenital (PEDS_HYDRO_CONG ile aynı tanı)",
                   ["HYDRO_NPH", "HYDRO_OBSTRUCT", "HYDRO_COMM", "HYDRO_ACUTE", "HYDRO_CONG", "PEDS_HYDRO_CONG"]),
    "CSF_DEVICE": ("şant/ETV komplikasyonu tipi (INFECT_DEVICE ile örtüşür)",
                   ["HYDRO_SHUNT_MAL", "HYDRO_SHUNT_INF", "HYDRO_ETV_FAIL", "HYDRO_SLIT_VENT", "INFECT_DEVICE"]),
    "INFECT_CRANIAL": ("yer × etken", ["INFECT_ABSCESS_BRAIN", "INFECT_ABSCESS_EPID_CRAN", "INFECT_EMPYEMA",
                                       "INFECT_MENING_BACT", "INFECT_MENING_OTHER", "INFECT_VENTRIC", "INFECT_ENCEPH"]),
    "INFECT_SPINAL": ("abse × diskit", ["INFECT_ABSCESS_EPID_SPIN", "INFECT_DISCITIS"]),
    "FUNC_FACIAL_PAIN": ("TN tipi (ağrı paterni)", ["FUNC_TN1", "FUNC_TN2", "FUNC_TN_SYMP", "FUNC_TN_NEUROPATH", "FUNC_GPN"]),
    "PEDS_CRANIO": ("sütür", ["PEDS_CRANIO_SAGI", "PEDS_CRANIO_CORON", "PEDS_CRANIO_METOP", "PEDS_CRANIO_LAMB",
                              "PEDS_CRANIO_SYND"]),
    "PEDS_DYSRAPHISM": ("disrafizm tipi", ["PEDS_MMC", "PEDS_TETHER", "PEDS_LIPOMA"]),
    "PERIPH_ENTRAPMENT": ("sinir", ["PERIPH_CTS", "PERIPH_CUBITAL", "PERIPH_GUYON", "PERIPH_TARSAL", "PERIPH_MERALGIA",
                                    "PERIPH_PERONEAL"]),
    "PERIPH_INJURY": ("ağırlık × pleksus", ["PERIPH_TRAUMA_MILD", "PERIPH_TRAUMA_SEV", "PERIPH_BRACHIAL"]),
    "OTHER_RESIDUAL": ("kalıntı/işlevsel kodlar (cerrahi dışı / normal / belirsiz / nöroloji / kontrol / ikinci görüş)",
                       ["OTHER_NONSURG", "OTHER_NORMAL", "OTHER_UNCLEAR", "OTHER_NEURO_ONLY", "OTHER_FOLLOWUP",
                        "OTHER_SECOND_OPIN"]),
}
FAM = {c: f for f, (_, cs) in FAMILIES.items() for c in cs}
fam = lambda c: FAM.get(c, c)
PRIM = {}


def prim(c):
    return PRIM.get(c, c.split("_")[0] if c else c)


LEVELS = [("Tam kod", lambda c: c), ("Örtüşme ailesi", fam), ("Ana kategori (alt koddan)", prim)]


def pct(x):
    return "—" if x != x else "%.1f" % (100 * x)


def upair(a, b):
    return tuple(sorted((a, b)))


def main():
    for r in M1.read("taxonomy.csv"):
        if r["subcategory_code"]:
            PRIM[r["subcategory_code"]] = r["primary_code"]
    codes = set(PRIM)
    assert set(FAM) <= codes, set(FAM) - codes
    rows = list(csv.DictReader(open(os.path.join(OUT, "per_annotation.csv"), encoding="utf-8")))
    P = [(r["h_sub"], r["m_sub"] or "(boş)", r) for r in rows]
    n = len(P)
    J = {"n": n, "families": {f: {"axis": a, "codes": cs} for f, (a, cs) in FAMILIES.items()}}
    md = ["# Alt kategori uyumsuzluğu — ayrıntılı analiz (ÖN ANALİZ)\n",
          "Üretildi: `analysis/scripts/06_subcategory_deep.py`. Olay başına 1 anotasyon: %d olay. "
          "Örtüşme aileleri taksonomi etiketlerinden **önceden** tanımlandı (tanım tablosu en sonda)." % n, ""]

    # ---------- 1. Hata ayrışımı
    wrong = [(h, m, r) for h, m, r in P if h != m]
    cls = Counter()
    for h, m, _ in wrong:
        if prim(h) != prim(m) and fam(h) != fam(m):
            cls["ana kategori farklı"] += 1
        elif fam(h) == fam(m):
            cls["aynı örtüşme ailesi"] += 1
        else:
            cls["aynı ana kategori, farklı aile"] += 1
    resid = sum(1 for h, m, _ in wrong if "OTHER_RESIDUAL" in (fam(h), fam(m)))
    J["errors"] = {"n_wrong": len(wrong), "class": dict(cls), "involving_other_residual": resid}
    md += ["## 1. Model–insan alt kategori uyumsuzluklarının ayrışımı", "",
           "| Uyumsuzluk tipi | n | % uyumsuzluk | % tüm anotasyon |", "|---|---:|---:|---:|"]
    for k in ("aynı örtüşme ailesi", "aynı ana kategori, farklı aile", "ana kategori farklı"):
        md.append("| %s | %d | %s | %s |" % (k, cls[k], pct(cls[k] / len(wrong)), pct(cls[k] / n)))
    md += ["| **Toplam** | %d | 100 | %s |" % (len(wrong), pct(len(wrong) / n)), "",
           "- OTHER kalıntı kodlarından birini içeren uyumsuzluk: %d (%s%%)" % (resid, pct(resid / len(wrong))), ""]

    # ---------- 2. Üç çözünürlükte model doğruluğu (ana veri) + çok anotatörlü olaylarda insan–insan
    md += ["## 2. Çözünürlüğe göre doğruluk", "", "### 2a. Ana veri (model–insan, anotasyon düzeyi)", "",
           "| Çözünürlük | Doğruluk % | Ana kategori doğruyken koşullu % |", "|---|---:|---:|"]
    J["levels_main"] = {}
    pc = [(h, m) for h, m, _ in P if prim(h) == prim(m)]
    for name, f in LEVELS:
        a = sum(f(h) == f(m) for h, m, _ in P) / n
        c = sum(f(h) == f(m) for h, m in pc) / len(pc)
        J["levels_main"][name] = {"acc": a, "acc_given_primary": c}
        md.append("| %s | %s | %s |" % (name, pct(a), pct(c)))
    # çok anotatörlü olaylar
    by_case = defaultdict(list)   # tüm skorlanan anotasyonlar (per_annotation_all.csv; 01 olay düzeyine geçti)
    for r in csv.DictReader(open(os.path.join(OUT, "per_annotation_all.csv"), encoding="utf-8")):
        by_case[r["case_id"]].append((r["annotator"], r["h_sub"], r["m_sub"] or "(boş)"))
    multi = {c: v for c, v in by_case.items() if len(v) > 1}
    md += ["", "### 2b. Ana verideki çok anotatörlü olaylar (%d olay) — insan–insan vs model–insan" % len(multi), "",
           "| Çözünürlük | İnsan–insan çifti % (n çift) | Model–insan % (n anotasyon) | Fark (puan) |", "|---|---|---|---:|"]
    J["levels_multi"] = {}
    for name, f in LEVELS:
        hh = [f(a[1]) == f(b[1]) for v in multi.values() for a, b in combinations(v, 2)]
        hm = [f(x[1]) == f(x[2]) for v in multi.values() for x in v]
        J["levels_multi"][name] = {"hh": sum(hh) / len(hh), "n_hh": len(hh), "hm": sum(hm) / len(hm), "n_hm": len(hm)}
        md.append("| %s | %s (%d) | %s (%d) | %+.1f |" % (name, pct(sum(hh) / len(hh)), len(hh), pct(sum(hm) / len(hm)),
                                                         len(hm), 100 * (sum(hm) / len(hm) - sum(hh) / len(hh))))

    # ---------- 3. IRR-240 üç çözünürlükte
    labels = M1.read("irr240/irr240_labels.csv")
    model = {r["hash_id"]: r["subcategory"] for r in M1.read("model_b4.csv")}
    ev = defaultdict(dict)
    hsh = {}
    for r in labels:
        ev[r["case_id"]][r["annotator"]] = r
        hsh[r["case_id"]] = r["hash_id"]
    events = sorted(e for e, d in ev.items() if set(d) == set(HUM) and hsh[e] in model
                    and not any(x["exclusion_reason"] for x in d.values()))
    H = {e: {a: ev[e][a]["subcategory"] for a in HUM} for e in events}
    MM = {e: model[hsh[e]] for e in events}

    def irr_stats(evs, f):
        hh = sum(f(H[e][a]) == f(H[e][b]) for e in evs for a, b in combinations(HUM, 2)) / (6 * len(evs))
        hm = sum(f(H[e][a]) == f(MM[e]) for e in evs for a in HUM) / (4 * len(evs))
        k_hh = sum(M2.cohen([f(H[e][a]) for e in evs], [f(H[e][b]) for e in evs]) for a, b in combinations(HUM, 2)) / 6
        k_hm = sum(M2.cohen([f(H[e][a]) for e in evs], [f(MM[e]) for e in evs]) for a in HUM) / 4
        return hh, hm, k_hh, k_hm

    rnd = random.Random(SEED)
    md += ["", "### 2c. IRR-240 (%d olay, 4 insan) — insan–insan vs model–insan" % len(events), "",
           "| Çözünürlük | İnsan–insan ort. doğruluk % | Model–insan ort. doğruluk % | Fark (puan) %95 GA | "
           "Light κ | Model–insan ort. κ |", "|---|---:|---:|---|---:|---:|"]
    J["levels_irr"] = {}
    for name, f in LEVELS:
        hh, hm, khh, khm = irr_stats(events, f)
        bs = []
        for _ in range(N_BOOT):
            s = [events[rnd.randrange(len(events))] for _ in events]
            a = sum(f(H[e][x]) == f(H[e][y]) for e in s for x, y in combinations(HUM, 2)) / (6 * len(s))
            b = sum(f(H[e][x]) == f(MM[e]) for e in s for x in HUM) / (4 * len(s))
            bs.append(b - a)
        bs.sort()
        ci = (bs[int(.025 * N_BOOT)], bs[int(.975 * N_BOOT) - 1])
        J["levels_irr"][name] = {"hh": hh, "hm": hm, "diff": hm - hh, "ci": ci, "light_k": khh, "hm_k": khm}
        md.append("| %s | %s | %s | %+.1f (%+.1f – %+.1f) | %.3f | %.3f |" % (
            name, pct(hh), pct(hm), 100 * (hm - hh), 100 * ci[0], 100 * ci[1], khh, khm))

    # IRR: insan uyuşmazlıklarının ayrışımı vs model uyuşmazlıkları (aynı olaylar)
    def decomp(pairs):
        c = Counter()
        for h, m in pairs:
            if h == m:
                continue
            c["aile" if fam(h) == fam(m) else ("ana" if prim(h) == prim(m) else "çapraz")] += 1
        t = sum(c.values())
        return c, t
    ch, th = decomp([(H[e][a], H[e][b]) for e in events for a, b in combinations(HUM, 2)])
    cm, tm = decomp([(H[e][a], MM[e]) for e in events for a in HUM])
    J["irr_decomp"] = {"human": dict(ch), "model": dict(cm)}
    md += ["", "IRR-240'ta uyumsuzlukların tipi (aynı olaylar):", "",
           "| Tip | İnsan–insan çiftleri (%d uyumsuz / %d) | Model–insan (%d uyumsuz / %d) |" % (th, 6 * len(events), tm, 4 * len(events)),
           "|---|---:|---:|"]
    for k, lab in (("aile", "aynı örtüşme ailesi"), ("ana", "aynı ana kategori, farklı aile"), ("çapraz", "ana kategori farklı")):
        md.append("| %s | %d (%s%%) | %d (%s%%) |" % (lab, ch[k], pct(ch[k] / th) if th else "—", cm[k], pct(cm[k] / tm)))

    # IRR: zorluk tabakası — insan uzlaşısına göre model
    md += ["", "### 2d. IRR-240: insan uzlaşı düzeyine göre model (tam kod)", "",
           "| 4 insanın tam kod uzlaşısı | olay | Model–insan ort. doğruluk % | Model ≥1 insanla aynı % | "
           "Bırak-birini: insan ≥1 diğer insanla aynı % |", "|---|---:|---:|---:|---:|"]
    J["irr_strata"] = {}
    for lab, cond in (("4/4", lambda k: k == 4), ("3/4", lambda k: k == 3), ("2/4 veya daha az", lambda k: k <= 2)):
        evs = [e for e in events if cond(Counter(H[e].values()).most_common(1)[0][1])]
        if not evs:
            continue
        hm = sum(H[e][a] == MM[e] for e in evs for a in HUM) / (4 * len(evs))
        # adil karşılaştırma: model ile her bir insan, ikisi de "diğer 3 insanla" karşılaştırılır
        any_m = sum(MM[e] in [H[e][b] for b in HUM if b != a] for e in evs for a in HUM) / (4 * len(evs))
        any_h = sum(H[e][a] in [H[e][b] for b in HUM if b != a] for e in evs for a in HUM) / (4 * len(evs))
        J["irr_strata"][lab] = {"n": len(evs), "hm": hm, "model_any3": any_m, "human_any3": any_h}
        md.append("| %s | %d | %s | %s | %s |" % (lab, len(evs), pct(hm), pct(any_m), pct(any_h)))
    md += ["", "_Son iki sütun aynı ölçüt: her olayda 4 insandan biri bırakılır; model ve bırakılan insan, kalan 3 insandan "
           "en az biriyle aynı kodu verdi mi._", ""]

    # ---------- 4. Ampirik belirsizlik: insanların karıştırdığı çiftler
    hconf = Counter()
    for e in events:
        for a, b in combinations(HUM, 2):
            if H[e][a] != H[e][b]:
                hconf[upair(H[e][a], H[e][b])] += 1
    for v in multi.values():
        for a, b in combinations(v, 2):
            if a[1] != b[1]:
                hconf[upair(a[1], b[1])] += 1
    in_h = sum(1 for h, m, _ in wrong if upair(h, m) in hconf)
    in_h_wf = sum(1 for h, m, _ in wrong if upair(h, m) in hconf and fam(h) == fam(m))
    J["human_confusable"] = {"n_pairs": len(hconf), "model_errors_on_human_pairs": in_h}
    md += ["## 3. Model hataları insanların da karıştırdığı çiftlerde mi?", "",
           "- İnsanların birbirleriyle en az bir kez karıştırdığı farklı kod çifti (IRR-240 + çok anotatörlü olaylar): **%d**"
           % len(hconf),
           "- Ana verideki %d model uyumsuzluğunun bu çiftlere düşen kısmı: **%d (%s%%)**; bunların aynı aile içinde olanı %d"
           % (len(wrong), in_h, pct(in_h / len(wrong)), in_h_wf),
           "- Sınırlılık: insan karışıklık kümesi küçük örneklemden (239 + %d olay) çıkarıldı; nadir çiftler eksik kalır." % len(multi), ""]

    # ---------- 5. En sık çiftler, yön asimetrisi, insan karşılığı
    dirc = Counter((h, m) for h, m, _ in wrong)
    pairc = Counter(upair(h, m) for h, m, _ in wrong)
    hsupport = Counter(h for h, _, _ in P)
    md += ["## 4. En sık 25 uyumsuz kod çifti (yönsüz) — asimetri ve insan karşılığı", "",
           "| Kod A | Kod B | Toplam | İnsan A → model B | İnsan B → model A | Baskın yön payı % | Aynı aile | "
           "İnsan–insan karışıklığı (n) |", "|---|---|---:|---:|---:|---:|:---:|---:|"]
    prow = []
    for (a, b), t in pairc.most_common(25):
        ab, ba = dirc[(a, b)], dirc[(b, a)]
        if ba > ab:
            a, b, ab, ba = b, a, ba, ab
        same = "✓" if fam(a) == fam(b) else ("ana" if prim(a) == prim(b) else "—")
        md.append("| %s | %s | %d | %d | %d | %s | %s | %d |" % (a, b, t, ab, ba, pct(ab / t), same, hconf[upair(a, b)]))
    for (a, b), t in pairc.most_common():
        prow.append([a, b, t, dirc[(a, b)], dirc[(b, a)], fam(a) == fam(b), prim(a) == prim(b), hconf[upair(a, b)],
                     hsupport[a], hsupport[b]])
    top25 = sum(t for _, t in pairc.most_common(25))
    md += ["", "- En sık 25 çift tüm uyumsuzlukların %s%%'i (%d / %d)." % (pct(top25 / len(wrong)), top25, len(wrong)),
           "- **Baskın yön payı** ≥%80 olan çiftler, modelin rastgele kararsızlıktan çok **tutarlı bir kodlama tercihine** sahip "
           "olduğunu gösterir (ör. bir lezyon kodu yerine ağırlık kodu seçmek).", ""]

    # ---------- 6. Anotatörlerin kodlama alışkanlığı (aile içi kod payları)
    md += ["## 5. Aile içinde kod kullanım payları: anotatörler arası ve model", "",
           "Aynı aileye düşen anotasyonlarda (insan ailesine göre) hangi kodun seçildiği. Anotatörler arası büyük fark, "
           "kodun kişisel alışkanlıkla seçildiğine işaret eder (olgu karışımı anotatörler arasında tam aynı değildir; dikkatli yorumlanmalı).", ""]
    urows = []
    J["family_usage"] = {}
    for f, (axis, cs) in FAMILIES.items():
        sub = [(h, m, r["annotator"]) for h, m, r in P if fam(h) == f]
        if len(sub) < 150:
            continue
        tot_h = Counter(h for h, _, _ in sub)
        top = [c for c, _ in tot_h.most_common(5)]
        md += ["**%s** (n=%d; eksen: %s)" % (f, len(sub), axis), "",
               "| Kod | " + " | ".join(HUM) + " | Model (aynı anotasyonlar) |", "|---|" + "---:|" * 5]
        byA = {a: Counter(h for h, _, x in sub if x == a) for a in HUM}
        nA = {a: sum(byA[a].values()) for a in HUM}
        mC = Counter(m for _, m, _ in sub)
        uf = {}
        for c in top:
            md.append("| %s | %s | %s |" % (c, " | ".join(pct(byA[a][c] / nA[a]) if nA[a] else "—" for a in HUM),
                                           pct(mC[c] / len(sub))))
            uf[c] = {"by_annotator": {a: (byA[a][c] / nA[a]) if nA[a] else None for a in HUM}, "model": mC[c] / len(sub)}
            urows.append([f, c] + [byA[a][c] for a in HUM] + [mC[c], len(sub)])
        md.append("| (n) | %s | %d |" % (" | ".join(str(nA[a]) for a in HUM), len(sub)))
        # aile içi doğruluk (insan bu aileden kod verdiğinde)
        fin = [(h, m) for h, m, _ in sub if fam(m) == f]
        md += ["", "Model aynı ailede kaldı: %s%% · aile içinde tam kod uyumu: %s%%" % (
            pct(len(fin) / len(sub)), pct(sum(h == m for h, m in fin) / len(fin)) if fin else "—"), ""]
        J["family_usage"][f] = {"n": len(sub), "codes": uf, "model_in_family": len(fin) / len(sub),
                                "exact_within_family": (sum(h == m for h, m in fin) / len(fin)) if fin else None}

    # ---------- 7. Aile tanımları
    md += ["## Ek: örtüşme aileleri (önceden tanımlı)", "", "| Aile | Örtüşen eksen | Kodlar |", "|---|---|---|"]
    for f, (axis, cs) in FAMILIES.items():
        md.append("| %s | %s | %s |" % (f, axis, ", ".join(cs)))
    md.append("\nAile dışında kalan kodlar (kendi başına aile): %s" % ", ".join(sorted(codes - set(FAM))))

    with open(os.path.join(OUT, "subcat_pairs.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["code_a", "code_b", "n_total", "n_human_a_model_b", "n_human_b_model_a", "same_family",
                    "same_primary", "n_human_human_confusion", "human_support_a", "human_support_b"])
        w.writerows(prow)
    with open(os.path.join(OUT, "subcat_family_usage.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["family", "code"] + ["n_" + a for a in HUM] + ["n_model", "n_family_annotations"])
        w.writerows(urows)
    open(os.path.join(OUT, "subcategory_deep.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md) + "\n")
    json.dump(J, open(os.path.join(OUT, "subcategory_deep.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(md))


if __name__ == "__main__":
    main()
