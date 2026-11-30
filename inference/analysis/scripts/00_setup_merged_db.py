# -*- coding: utf-8 -*-
"""Birlestirilmis master DB'den analiz veritabanini kurar.

Yaptigi:
  1. Master DB'yi (Annotator 2 verisi birlestirilmis hali) analysis/data/analysis.db olarak kopyalar.
  2. Eski analiz DB'sindeki `gold_labels` ve `gold_subcat` tablolarini tasir —
     bunlar Annotator 1'in disposition kurtarma + KOR MANUEL REVIEW sonuclarini icerir
     (70 manuel karar). annotation_id'ler birlesme sonrasi degismedigi icin
     dogrudan tasinabilir; script bunu calisma aninda dogrular.

Eski analiz DB'si (`onur_analysis.db`) silinmez, dokunulmaz.

Kullanim:
    python analysis/scripts/00_setup_merged_db.py
    python analysis/scripts/00_setup_merged_db.py --force   # mevcut analysis.db'yi yenile
"""
import argparse
import os
import re
import shutil
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = os.path.dirname(ROOT)
MASTER = os.path.join(PROJECT, "data", "full_annotation_app", "full_annotation.db")
OLD = os.path.join(ROOT, "data", "onur_analysis.db")
NEW = os.path.join(ROOT, "data", "analysis.db")

CARRY = ["gold_labels", "gold_subcat"]

# serbest not kodu -> calisma disi (study_exclusions tablosu; 13 ve 14 kullanir)
#   disla      : Annotator 1'in acik dislama kodu (gold tablolarinda da excluded=1)
#   ttr / tar / '... tedavi red|ret ...' : (tetkik) tedavi reddi — hasta tedaviyi
#                kabul etmedi, sonlanim degerlendirilemez (tum anotatorler)
TR = {u"ı": "i", u"İ": "i", u"ş": "s", u"ğ": "g", u"ü": "u", u"ö": "o", u"ç": "c"}
EXCLUDE_RULES = [("disla", re.compile(r"^disla$")),
                 ("tedavi_red", re.compile(r"^(ttr|tar)$|tedavi re[dt]\b"))]


def exclude_reason(note):
    s = u"".join(TR.get(c, c) for c in (note or "").strip().lower())
    for reason, rx in EXCLUDE_RULES:
        if rx.search(s):
            return reason
    return None


def ro(p):
    con = sqlite3.connect("file:%s?mode=ro" % p.replace("\\", "/"), uri=True)
    con.row_factory = sqlite3.Row
    return con


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(MASTER):
        sys.exit("Master DB yok: %s" % MASTER)
    if os.path.exists(NEW) and not args.force:
        sys.exit("analysis.db zaten var. Yenilemek icin --force "
                 "(DIKKAT: tasinan manuel review kararlari yeniden kopyalanir).")

    print("Master  : %s" % MASTER)
    print("Hedef   : %s" % NEW)

    # --- kopyala ---
    shutil.copy2(MASTER, NEW)
    con = sqlite3.connect(NEW)
    con.row_factory = sqlite3.Row
    print("\n[1] Master kopyalandi (%d MB)" % (os.path.getsize(NEW) // 1024 // 1024))

    for r in con.execute("SELECT u.username, COUNT(a.id) n FROM users u "
                         "LEFT JOIN annotations a ON a.user_id=u.id "
                         "GROUP BY 1 HAVING n>0 ORDER BY n DESC"):
        print("      %-10s %6d" % (r[0], r[1]))

    # --- eski gold tablolarini tasi ---
    if not os.path.exists(OLD):
        print("\n[2] Eski analiz DB'si yok — gold tablolari tasinmadi.")
        con.close()
        return

    old = ro(OLD)
    have = {r[0] for r in old.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}

    # annotation_id butunlugu: eski gold_labels'daki her id yeni DB'de olmali
    new_ids = {r[0] for r in con.execute("SELECT id FROM annotations")}
    print("\n[2] Gold tablolari tasiniyor")
    for t in CARRY:
        if t not in have:
            print("      %-14s eski DB'de yok, atlandi" % t)
            continue
        rows = old.execute("SELECT * FROM %s" % t).fetchall()
        if not rows:
            print("      %-14s bos, atlandi" % t)
            continue
        ids = {r["annotation_id"] for r in rows}
        missing = ids - new_ids
        if missing:
            sys.exit("!! %s: %d annotation_id yeni DB'de yok (or. %s). "
                     "Birlesme id'leri kaydirmis olabilir — DURDURULDU."
                     % (t, len(missing), sorted(missing)[:5]))

        ddl = old.execute("SELECT sql FROM sqlite_master WHERE name=?", (t,)).fetchone()[0]
        con.execute("DROP TABLE IF EXISTS %s" % t)
        con.execute(ddl)
        cols = rows[0].keys()
        con.executemany(
            "INSERT INTO %s (%s) VALUES (%s)" % (t, ", ".join(cols), ", ".join("?" * len(cols))),
            [tuple(r) for r in rows])
        print("      %-14s %d satir tasindi" % (t, len(rows)))

    con.commit()

    # dogrulama
    try:
        man = con.execute("SELECT COUNT(*) FROM gold_labels "
                          "WHERE gold_source='manual'").fetchone()[0]
        print("\n[3] Korunan kor manuel review karari: %d" % man)
    except sqlite3.OperationalError:
        pass

    # calisma disi kayitlar: serbest not kodu ile, tum anotatorlerde
    con.execute("DROP TABLE IF EXISTS study_exclusions")
    con.execute("CREATE TABLE study_exclusions (annotation_id INTEGER PRIMARY KEY, "
                "username TEXT, note TEXT, reason TEXT)")
    for r in con.execute("SELECT a.id, u.username, a.notes FROM annotations a "
                         "JOIN users u ON u.id = a.user_id WHERE a.notes IS NOT NULL").fetchall():
        reason = exclude_reason(r["notes"])
        if reason:
            con.execute("INSERT INTO study_exclusions VALUES (?,?,?,?)",
                        (r["id"], r["username"], r["notes"], reason))
    print("\n[4] Calisma disi (not kodu):")
    for r in con.execute("SELECT username, reason, COUNT(*) FROM study_exclusions "
                         "GROUP BY 1, 2 ORDER BY 1"):
        print("      %-10s %-12s %d" % tuple(r))
    con.commit()

    con.execute("CREATE INDEX IF NOT EXISTS idx_ann_user ON annotations(user_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_ann_case ON annotations(case_id)")
    con.commit()
    con.close()
    old.close()
    print("\nHazir: %s" % NEW)


if __name__ == "__main__":
    main()
