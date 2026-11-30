# -*- coding: utf-8 -*-
"""Pilot 500 skorlama: insan (tek anotator) vs model, kol A/B/C.

    python analysis/rerun_pilot_500/06_score.py

Girdi : sample_500.csv (insan etiketleri), responses_A/B/C.jsonl
Cikti : score_pilot.md   (ozet tablolar, anotator bazinda + havuz, %95 bootstrap GA)
        score_events.csv (olay bazinda insan + 3 kolun normalize degerleri)

Normalizasyon (PLAN.md kararlari):
  disposition : A'nin 9 kodu uygulamanin _DISP_MAP'i ile forma cevrilir
                (queue_router.py:37). unknown + null + bos = "belirlenemez" -> 4 sinif.
  gcs         : bos / 'unknown' / null = yok. Skorlar: (1) var/yok dahil tam esitlik,
                (2) ikisi de dolu olaylarda tam esitlik, (3) siddet bandi 13-15 / 9-12 / 3-8.
  trauma_mech : yalniz insanin TRAUMA dedigi olaylar. A kodlari _MECH_MAP ile cevrilir
                (KESICI_DELICI, DIGER_TRAVMA -> other). bos/null -> unknown.
  subcategory : tam kod esitligi (bos = bos).
"""
import csv
import json
import os
import random
import re
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = [a for a in ["A", "B", "C", "B3"] if os.path.exists(os.path.join(HERE, "responses_%s.jsonl" % a))]
ANNOTATORS = ["ann1", "ann2", "ann3", "ann4"]
N_BOOT = 2000
SAMPLE_NAME = "sample_500.csv"     # tam koşu sarmalayıcısı bu dört adı değiştirir
OUT_MD_NAME = "score_pilot.md"
OUT_CSV_NAME = "score_events.csv"
RESP_DIR = None                     # None -> HERE
SEED = 20261111

DISP_MAP = {
    "TABURCU": "discharge", "TABURCU_POL": "discharge",
    "YATIS_SERVIS": "admission", "YATIS_YBU": "admission",
    "ACIL_CERRAHI": "surgery", "ELEKTIF_CERRAHI": "surgery",
    "EXITUS": "unknown", "SEVK": "unknown", "KONS": "unknown",
}
MECH_MAP = {
    "DUSME": "fall", "TRAFIK": "traffic", "DARP": "assault",
    "ATES_SILAHI": "gunshot", "KESICI_DELICI": "other", "DIGER_TRAVMA": "other",
}
FORM_DISP = {"discharge", "admission", "surgery"}
FORM_MECH = {"fall", "traffic", "assault", "sport", "work", "gunshot", "other"}


# ---------------------------------------------------------------- normalizasyon
def norm_disp(v):
    v = (v or "").strip()
    v = DISP_MAP.get(v, v)
    return v if v in FORM_DISP else "belirlenemez"


def norm_gcs(v):
    if v is None:
        return None
    s = str(v).strip()
    if not s or s.lower() in ("unknown", "null", "none"):
        return None
    try:
        g = int(float(s))
    except ValueError:
        return None
    return g if 3 <= g <= 15 else None


def gcs_band(g):
    if g is None:
        return "yok"
    return "13-15" if g >= 13 else ("9-12" if g >= 9 else "3-8")


def norm_mech(v):
    v = (v or "").strip()
    v = MECH_MAP.get(v, v)
    return v if v in FORM_MECH else "unknown"


def parse_text(t):
    t = t.strip()
    m = re.search(r"\{.*\}", t, re.S)
    return json.loads(m.group(0)) if m else None


def load_arm(arm):
    out, bad = {}, []
    for line in open(os.path.join(RESP_DIR or HERE, "responses_%s.jsonl" % arm), encoding="utf-8"):
        r = json.loads(line)
        hid = r["custom_id"].split("_", 1)[1]
        text = "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")
        try:
            j = parse_text(text)
        except json.JSONDecodeError:
            j = None
        if j is None:
            bad.append(hid)
            j = {}
        out[hid] = {
            "primary": (j.get("primary_category") or "").strip(),
            "sub": (j.get("subcategory") or "").strip(),
            "conf": (j.get("confidence") or "").strip(),
            "disp": norm_disp(j.get("disposition")),
            "gcs": norm_gcs(j.get("gcs")),
            "mech": norm_mech(j.get("trauma_mechanism")),
        }
    return out, bad


# ---------------------------------------------------------------- metrikler
def acc(pairs):
    return sum(h == m for h, m in pairs) / len(pairs) if pairs else float("nan")


def kappa(pairs):
    n = len(pairs)
    if not n:
        return float("nan")
    po = acc(pairs)
    ch, cm = Counter(h for h, _ in pairs), Counter(m for _, m in pairs)
    pe = sum(ch[k] * cm.get(k, 0) for k in ch) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def macro_f1(pairs):
    """Insan etiketinde gorulen siniflar uzerinden makro F1."""
    classes = sorted({h for h, _ in pairs})
    f1s = []
    for c in classes:
        tp = sum(h == c and m == c for h, m in pairs)
        fp = sum(h != c and m == c for h, m in pairs)
        fn = sum(h == c and m != c for h, m in pairs)
        f1s.append(2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0)
    return sum(f1s) / len(f1s) if f1s else float("nan")


def boot_ci(pairs, fn, rnd):
    n = len(pairs)
    if n < 2:
        return (float("nan"), float("nan"))
    vals = sorted(fn([pairs[rnd.randrange(n)] for _ in range(n)]) for _ in range(N_BOOT))
    vals = [v for v in vals if v == v]
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def fmt(x):
    return "—" if x != x else "%.3f" % x


# ---------------------------------------------------------------- ana
def main():
    human = list(csv.DictReader(open(os.path.join(HERE, SAMPLE_NAME), encoding="utf-8")))
    for r in human:
        r["h_disp"] = norm_disp(r["h_disposition"])
        r["h_gcs"] = norm_gcs(r["h_gcs_score"])
        r["h_mech"] = norm_mech(r["h_trauma_mechanism"])

    model, bad = {}, {}
    for arm in ARMS:
        model[arm], bad[arm] = load_arm(arm)
        missing = [r["hash_id"] for r in human if r["hash_id"] not in model[arm]]
        assert not missing, (arm, missing[:5])

    # alan tanimlari: (ad, olay filtresi, insan degeri, model degeri, metrikler)
    fields = [
        ("Ana kategori", lambda r: True, lambda r: r["h_primary_category"],
         lambda m: m["primary"], ("acc", "kappa", "f1")),
        ("Alt kategori (tam kod)", lambda r: True, lambda r: r["h_subcategory"],
         lambda m: m["sub"], ("acc",)),
        ("Disposition (4 sınıf)", lambda r: True, lambda r: r["h_disp"],
         lambda m: m["disp"], ("acc", "kappa", "f1")),
        ("Disposition (insan belirlenebilir)", lambda r: r["h_disp"] != "belirlenemez",
         lambda r: r["h_disp"], lambda m: m["disp"], ("acc", "kappa", "f1")),
        ("GCS var/yok + tam eşitlik", lambda r: True, lambda r: r["h_gcs"],
         lambda m: m["gcs"], ("acc",)),
        ("GCS tam eşitlik (insan dolu)", lambda r: r["h_gcs"] is not None,
         lambda r: r["h_gcs"], lambda m: m["gcs"], ("acc",)),
        ("GCS bandı (13-15/9-12/3-8/yok)", lambda r: True, lambda r: gcs_band(r["h_gcs"]),
         lambda m: gcs_band(m["gcs"]), ("acc", "kappa")),
        ("Travma mekanizması (insan TRAUMA)", lambda r: r["h_primary_category"] == "TRAUMA",
         lambda r: r["h_mech"], lambda m: m["mech"], ("acc", "kappa", "f1")),
    ]
    metric_fn = {"acc": acc, "kappa": kappa, "f1": macro_f1}
    metric_lbl = {"acc": "Doğruluk", "kappa": "κ", "f1": "Makro F1"}

    rnd = random.Random(SEED)
    L = []
    L.append("# Pilot 500 — skorlama (insan vs Haiku 5.5)\n")
    L.append("Üretildi: `06_score.py`. Kollar: A = v1 prompt, thinking kapalı · "
             "B = v2 + şema, thinking kapalı · C = v2 + şema, adaptive medium · "
             "B3 = v3 kuralları (kategori kural 4/6, disposition gözlem=admission), B ayarlarıyla. "
             "Havuz satırlarında köşeli parantez %%95 bootstrap GA (%d tekrar, satır = anotasyon düzeyinde).\n" % N_BOOT)
    L.append("JSON ayrıştırma hatası: " + ", ".join("%s %d" % (a, len(bad[a])) for a in ARMS) + "\n")

    for name, filt, hv, mv, metrics in fields:
        sub = [r for r in human if filt(r)]
        L.append("\n## %s (n=%d)\n" % (name, len(sub)))
        head = "| Anotatör | n | " + " | ".join("%s %s" % (metric_lbl[k], a) for k in metrics for a in ARMS) + " |"
        L.append(head)
        L.append("|" + "---|" * (2 + len(metrics) * len(ARMS)))
        for ann in ANNOTATORS + ["HAVUZ"]:
            rows = sub if ann == "HAVUZ" else [r for r in sub if r["annotator"] == ann]
            cells = []
            for k in metrics:
                for a in ARMS:
                    pairs = [(hv(r), mv(model[a][r["hash_id"]])) for r in rows]
                    v = metric_fn[k](pairs)
                    if ann == "HAVUZ":
                        lo, hi = boot_ci(pairs, metric_fn[k], rnd)
                        cells.append("**%s** [%s–%s]" % (fmt(v), fmt(lo), fmt(hi)))
                    else:
                        cells.append(fmt(v))
            L.append("| %s | %d | %s |" % (ann, len(rows), " | ".join(cells)))

    # dagilimlar
    L.append("\n## Dağılımlar (havuz, n=%d)\n" % len(human))
    for name, hget, mget in [
        ("Disposition", lambda r: r["h_disp"], lambda m: m["disp"]),
        ("GCS bandı", lambda r: gcs_band(r["h_gcs"]), lambda m: gcs_band(m["gcs"])),
        ("Güven", lambda r: r["h_confidence"] or "—", lambda m: m["conf"] or "—"),
    ]:
        hc = Counter(hget(r) for r in human)
        mc = {a: Counter(mget(model[a][r["hash_id"]]) for r in human) for a in ARMS}
        keys = sorted(set(hc).union(*mc.values()))
        L.append("**%s**\n" % name)
        L.append("| Değer | İnsan | " + " | ".join(ARMS) + " |\n|" + "---|" * (2 + len(ARMS)))
        for k in keys:
            L.append("| %s | %d | %s |" % (k, hc[k], " | ".join(str(mc[a][k]) for a in ARMS)))
        L.append("")

    # ana kategori karisiklik: en sik uyumsuzluklar
    L.append("## Ana kategoride en sık uyumsuzluklar (insan → model)\n")
    L.append("| Kol | İlk 8 çift |\n|---|---|")
    for a in ARMS:
        c = Counter((r["h_primary_category"], model[a][r["hash_id"]]["primary"]) for r in human
                    if r["h_primary_category"] != model[a][r["hash_id"]]["primary"])
        L.append("| %s | %s |" % (a, ", ".join("%s→%s %d" % (h, m, n) for (h, m), n in c.most_common(8))))

    out_md = os.path.join(HERE, OUT_MD_NAME)
    open(out_md, "w", encoding="utf-8").write("\n".join(L) + "\n")

    out_csv = os.path.join(HERE, OUT_CSV_NAME)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        cols = ["primary", "sub", "conf", "disp", "gcs", "mech"]
        w.writerow(["case_id", "hash_id", "annotator", "h_primary", "h_sub", "h_conf", "h_disp",
                    "h_gcs", "h_mech"] + ["%s_%s" % (a, c) for a in ARMS for c in cols])
        for r in human:
            w.writerow([r["case_id"], r["hash_id"], r["annotator"], r["h_primary_category"],
                        r["h_subcategory"], r["h_confidence"], r["h_disp"],
                        "" if r["h_gcs"] is None else r["h_gcs"], r["h_mech"]] +
                       ["" if model[a][r["hash_id"]][c] is None else model[a][r["hash_id"]][c]
                        for a in ARMS for c in cols])
    print("Yazildi:", out_md, out_csv)
    print("JSON hatasi:", {a: len(bad[a]) for a in ARMS})


if __name__ == "__main__":
    main()
