# -*- coding: utf-8 -*-
"""Pilot yeniden-calistirma icin 500 olaylik orneklem (4 anotator x 125).

    python analysis/rerun_pilot_500/01_select_sample.py

Kaynak: llm_emergency_notes/data/raw/db/full_annotation_FINAL_4annot_20261023_DEID.db
        (salt okunur; dondurulmus DB'ye yazilmaz)

Kurallar:
  - Anotatorler: A1-A4 (A5'in 3 satiri disarida).
  - Yalniz TEK anotatorlu olaylar -> her olay tek bir anotatore ait, cift sayim yok.
    (IRR'li 154 olay ayri bir alt calisma; pilota alinmadi.)
  - Calisma dislamalari (disla, ttr/tar/tedavi red) disarida — 00_setup ile ayni kural.
  - primary_category bos olan anotasyonlar disarida.
  - Her anotator icinde insan primary_category'sine gore orantili tabakalama
    (en buyuk kalan yontemi), anotatorun kullandigi her kategoriden en az 1 olay.
  - Tohum: 20261111.

Cikti: analysis/rerun_pilot_500/sample_500.csv  (metin YOK; yalniz id + insan etiketleri)
"""
import csv
import importlib.util
import os
import random
import sqlite3
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_PROJECT = os.path.dirname(os.path.dirname(HERE))
DEID_DB = os.environ.get("DEID_DATA_DIR", "deid_data") + r"\data\raw\db\full_annotation_FINAL_4annot_20261023_DEID.db"
OUT = os.path.join(HERE, "sample_500.csv")

ANNOTATORS = ["ann1", "ann2", "ann3", "ann4"]
PER_ANNOTATOR = 125
SEED = 20261111

spec = importlib.util.spec_from_file_location(
    "setup00", os.path.join(SRC_PROJECT, "analysis", "scripts", "00_setup_merged_db.py"))
setup00 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup00)


def allocate(counts, n):
    """Orantili dagitim, en buyuk kalan; her kategoriye en az 1."""
    cats = sorted(counts)
    alloc = {c: 1 for c in cats}
    rest = n - len(cats)
    total = sum(counts.values())
    quotas = {c: rest * counts[c] / total for c in cats}
    for c in cats:
        alloc[c] += int(quotas[c])
    left = n - sum(alloc.values())
    for c in sorted(cats, key=lambda c: -(quotas[c] - int(quotas[c])))[:left]:
        alloc[c] += 1
    for c in cats:  # kategoride yeterli olay yoksa tavan
        alloc[c] = min(alloc[c], counts[c])
    return alloc


def main():
    con = sqlite3.connect("file:%s?mode=ro" % DEID_DB.replace("\\", "/"), uri=True)
    rows = con.execute("""
        SELECT c.id, c.hash_id, u.username, a.id, a.primary_category, a.subcategory,
               a.confidence, a.disposition, a.gcs_score, a.trauma_mechanism, a.notes
        FROM annotations a
        JOIN users u ON u.id = a.user_id
        JOIN cases c ON c.id = a.case_id
        WHERE u.username IN (%s)
          AND a.case_id IN (
              SELECT a2.case_id FROM annotations a2 JOIN users u2 ON u2.id = a2.user_id
              WHERE u2.username IN (%s)
              GROUP BY a2.case_id HAVING COUNT(*) = 1)
        ORDER BY c.id
    """ % ((",".join("?" * 4),) * 2), ANNOTATORS * 2).fetchall()

    pool = defaultdict(lambda: defaultdict(list))
    dropped = Counter()
    for r in rows:
        if not r[4]:
            dropped["bos_kategori"] += 1
            continue
        why = setup00.exclude_reason(r[10])
        if why:
            dropped[why] += 1
            continue
        pool[r[2]][r[4]].append(r)

    rnd = random.Random(SEED)
    picked, report = [], []
    for ann in ANNOTATORS:
        counts = {c: len(v) for c, v in pool[ann].items()}
        alloc = allocate(counts, PER_ANNOTATOR)
        for cat in sorted(alloc):
            picked += rnd.sample(pool[ann][cat], alloc[cat])
        report.append((ann, sum(counts.values()), alloc))

    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "hash_id", "annotator", "annotation_id", "h_primary_category",
                    "h_subcategory", "h_confidence", "h_disposition", "h_gcs_score",
                    "h_trauma_mechanism"])
        for r in picked:
            w.writerow(r[:10])

    print("Dislanan (tek anotatorlu havuzdan):", dict(dropped))
    for ann, n, alloc in report:
        print("%-8s havuz=%5d secilen=%d  %s" % (ann, n, sum(alloc.values()),
              ", ".join("%s:%d" % kv for kv in sorted(alloc.items()))))
    print("Toplam:", len(picked), "olay ->", OUT)
    assert len(picked) == len({r[0] for r in picked}) == 500


if __name__ == "__main__":
    main()
