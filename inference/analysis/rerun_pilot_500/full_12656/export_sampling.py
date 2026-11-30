# -*- coding: utf-8 -*-
"""Geliştirme örneklemlerinin (pilot / holdout / validation) seçim tasarımını yazı klasörüne aktarır.

    python analysis/rerun_pilot_500/full_12656/export_sampling.py

Yalnız seçim tasarımı: kurallar, tohumlar, havuz ve seçilen sayılar, üyelik listesi.
Geliştirme koşularının model çıktısı / skor raporu AKTARILMAZ (kullanıcı, 2026-11-11).
Havuzlar 01_select_sample.py / run_holdout.py ile aynı sorgu ve kurallarla yeniden kurulur ve
seçimler tohumla yeniden üretilerek mevcut sample_500.csv dosyalarıyla birebir karşılaştırılır.
"""
import csv
import hashlib
import importlib.util
import os
import random
import sqlite3
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.dirname(HERE)
DEST = os.environ.get("WRITING_DIR", "llm_notes_haiku55") + r""
RAW = os.path.join(DEST, "data", "raw")
OUT = os.path.join(RAW, "sampling")
ANN_CODE = {"ann1": "A1", "ann2": "A2", "ann3": "A3", "ann4": "A4"}
SAMPLES = [("pilot", 20261111, "sample_500.csv", []),
           ("holdout", 20261112, os.path.join("holdout_500", "sample_500.csv"), ["pilot"]),
           ("validation", 20261113, os.path.join("validation_500", "sample_500.csv"), ["pilot", "holdout"])]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    s01 = load("s01", os.path.join(PILOT, "01_select_sample.py"))
    con = sqlite3.connect("file:%s?mode=ro" % s01.DEID_DB.replace("\\", "/"), uri=True)
    rows = con.execute("""
        SELECT c.id, c.hash_id, u.username, a.id, a.primary_category, a.subcategory,
               a.confidence, a.disposition, a.gcs_score, a.trauma_mechanism, a.notes
        FROM annotations a JOIN users u ON u.id = a.user_id JOIN cases c ON c.id = a.case_id
        WHERE u.username IN (%s)
          AND a.case_id IN (
              SELECT a2.case_id FROM annotations a2 JOIN users u2 ON u2.id = a2.user_id
              WHERE u2.username IN (%s) GROUP BY a2.case_id HAVING COUNT(*) = 1)
        ORDER BY c.id""" % ((",".join("?" * 4),) * 2), s01.ANNOTATORS * 2).fetchall()

    os.makedirs(OUT, exist_ok=True)
    chosen, alloc_rows, member_rows, summary = {}, [], [], []
    for name, seed, path, excl in SAMPLES:
        prior = set().union(*[chosen[e] for e in excl]) if excl else set()
        pool = defaultdict(lambda: defaultdict(list))
        dropped = Counter()
        for r in rows:
            if r[0] in prior:
                dropped["onceki_orneklem"] += 1
            elif not r[4]:
                dropped["bos_kategori"] += 1
            elif s01.setup00.exclude_reason(r[10]):
                dropped[s01.setup00.exclude_reason(r[10])] += 1
            else:
                pool[r[2]][r[4]].append(r)
        rnd = random.Random(seed)
        picked = []
        for ann in s01.ANNOTATORS:
            counts = {c: len(v) for c, v in pool[ann].items()}
            alloc = s01.allocate(counts, s01.PER_ANNOTATOR)
            for cat in sorted(alloc):
                picked += rnd.sample(pool[ann][cat], alloc[cat])
                alloc_rows.append([name, seed, ANN_CODE[ann], cat, counts[cat], alloc[cat]])
        # mevcut örneklem dosyasıyla birebir aynı mı
        saved = [(int(r["case_id"]), int(r["annotation_id"]))
                 for r in csv.DictReader(open(os.path.join(PILOT, path), encoding="utf-8"))]
        assert saved == [(r[0], r[3]) for r in picked], name
        ids = {r[0] for r in picked}
        assert len(ids) == 500 and not (ids & prior)
        chosen[name] = ids
        member_rows += [[name, r[0], r[1], ANN_CODE[r[2]], r[3], r[4]] for r in picked]
        summary.append((name, seed, sum(len(v) for a in pool.values() for v in a.values()),
                        dict(dropped), len(prior)))

    def w(fn, header, data):
        with open(os.path.join(OUT, fn), "w", newline="", encoding="utf-8") as f:
            cw = csv.writer(f)
            cw.writerow(header)
            cw.writerows(data)
        print("  sampling/%-24s %5d satır" % (fn, len(data)))

    w("sample_membership.csv", ["sample", "case_id", "hash_id", "annotator", "annotation_id",
                                "stratum_primary_category"], member_rows)
    w("sample_allocation.csv", ["sample", "seed", "annotator", "primary_category",
                                "pool_n", "selected_n"], alloc_rows)

    # özet md
    L = ["# Geliştirme örneklemleri — seçim tasarımı", "",
         "Üretildi: `analysis/rerun_pilot_500/full_12656/export_sampling.py` (kaynak repo). "
         "Seçimler tohumla yeniden üretildi ve kayıtlı örneklem dosyalarıyla birebir eşleşti.", "",
         "## Kurallar (üç örneklemde aynı)", "",
         "- Havuz: dört anotatörden (A1–A4) **yalnız tek anotatörlü** olaylar (çok anotatörlü olaylar alınmadı; çift sayım yok). A5'in satırları dışarıda.",
         "- Dışlananlar: boş ana kategori; çalışma dışlamaları (`disla`, tedavi reddi) — `annotations.csv` → `exclusion_reason` ile aynı kural.",
         "- Önceki örneklem(ler)deki olaylar havuzdan çıkarıldı → üç örneklem **ayrık** (kesişim 0).",
         "- Her anotatörden **125 olay** (4 × 125 = 500).",
         "- Tabakalama: her anotatör içinde **insan ana kategorisine göre orantılı** dağıtım (en büyük kalan yöntemi); "
         "anotatörün havuzunda bulunan **her kategoriden en az 1 olay**, kategoride yeterli olay yoksa havuz sayısı tavan.",
         "- Kategori içinde basit rastgele seçim (`random.Random(tohum).sample`, kategoriler alfabetik sırayla, anotatörler A1→A4).", "",
         "## Örneklemler", "",
         "| Örneklem | Tohum | Havuz dışı bırakılan önceki olay | Uygun havuz (anotasyon) | Seçilen | Dışlanan (havuz kurulurken) |",
         "|---|---|---|---|---|---|"]
    for name, seed, npool, dropped, nprior in summary:
        L.append("| %s | %d | %d | %d | 500 | %s |" % (name, seed, nprior, npool,
                 ", ".join("%s %d" % kv for kv in sorted(dropped.items()))))
    L += ["", "## Kategori başına seçilen (A1/A2/A3/A4 toplamı)", "",
          "| Ana kategori | " + " | ".join(s[0] for s in SAMPLES) + " |", "|---|" + "---|" * len(SAMPLES)]
    tot = defaultdict(Counter)
    for name, _, _, cat, _, sel in alloc_rows:
        tot[cat][name] += sel
    for cat in sorted(tot):
        L.append("| %s | %s |" % (cat, " | ".join(str(tot[cat][s[0]]) for s in SAMPLES)))
    L += ["", "Ayrıntı (anotatör × kategori havuz ve seçilen): `sample_allocation.csv`. "
          "Üyelik: `sample_membership.csv` (aynı bilgi `events.csv` → `dev_set`)."]
    open(os.path.join(OUT, "sampling_design.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("  sampling/sampling_design.md")

    # sağlama toplamları
    lines = []
    for root, _, files in os.walk(RAW):
        for f in sorted(files):
            if f == "CHECKSUMS.md5":
                continue
            p = os.path.join(root, f)
            lines.append("%s  %s" % (hashlib.md5(open(p, "rb").read()).hexdigest(),
                                     os.path.relpath(p, RAW).replace("\\", "/")))
    open(os.path.join(RAW, "CHECKSUMS.md5"), "w", encoding="utf-8", newline="\n").write(
        "\n".join(sorted(lines, key=lambda s: s[34:])) + "\n")
    print("CHECKSUMS.md5: %d dosya" % len(lines))


if __name__ == "__main__":
    main()
