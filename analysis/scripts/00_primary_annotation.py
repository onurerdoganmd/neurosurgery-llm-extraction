# -*- coding: utf-8 -*-
"""Olay başına tek (birincil) anotasyon seçimi — olay düzeyinde analiz için.

    python analysis/scripts/00_primary_annotation.py

Girdi : data/raw/annotations.csv; kaynak depodaki dondurulmuş anotasyon DB'si (yalnız okuma;
        case_assignments = olayın rastgele atandığı anotatör)
Çıktı : data/derived/primary_annotation.csv  (annotation_id, case_id, rule)

Kural: skorlanan anotasyonlar (A1–A4, dışlama yok, ana kategori dolu) arasından
  1) olayın atandığı anotatörün anotasyonu ("allocated");
  2) yoksa en erken oluşturulan skorlanan anotasyon ("earliest").
Atama tablosundaki bir kullanıcı adı Annotator 3'ün eski kullanıcı adıdır (aynı atama, DB birleştirmesinde yeniden adlandırıldı);
eşleme yerel olarak ANNOTATOR_ALIAS_JSON ortam değişkeniyle verilir.
"""
import csv
import json
import os
import sqlite3
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB = os.environ.get("ANNOTATION_DB", os.path.join(ROOT, "data", "restricted", "annotation.db"))  # frozen annotation DB (restricted)
ALIAS = json.loads(os.environ.get("ANNOTATOR_ALIAS_JSON", "{}"))  # {"old_username": "username"}; supplied locally, not shared


def main():
    c = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    users = {i: n for i, n in c.execute("select id, username from users")}
    case_hash = {i: h for i, h in c.execute("select id, hash_id from cases")}
    owner = {case_hash[cid]: ALIAS.get(users[uid], users[uid])
             for cid, uid in c.execute("select case_id, user_id from case_assignments")}
    created = {str(i): t for i, t in c.execute("select id, created_at from annotations")}
    ann = list(csv.DictReader(open(os.path.join(ROOT, "data", "raw", "annotations.csv"), encoding="utf-8")))
    scored = [a for a in ann if a["annotator"] in ("A1", "A2", "A3", "A4")
              and not a["exclusion_reason"] and a["primary_category"]]
    by = defaultdict(list)
    for a in scored:
        by[a["case_id"]].append(a)
    out, rules = [], Counter()
    for cid, rs in by.items():
        own = [a for a in rs if a["annotator_username"] == owner.get(a["hash_id"])]
        if own:
            pick, rule = own[0], "allocated"
        else:
            pick, rule = min(rs, key=lambda a: created[a["annotation_id"]]), "earliest"
        rules[(rule, len(rs) > 1)] += 1
        out.append({"annotation_id": pick["annotation_id"], "case_id": cid, "rule": rule})
    out.sort(key=lambda r: int(r["case_id"]))
    p = os.path.join(ROOT, "data", "derived", "primary_annotation.csv")
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["annotation_id", "case_id", "rule"])
        w.writeheader()
        w.writerows(out)
    print("events", len(out), "| rule (rule, multi):", dict(rules))


if __name__ == "__main__":
    main()
