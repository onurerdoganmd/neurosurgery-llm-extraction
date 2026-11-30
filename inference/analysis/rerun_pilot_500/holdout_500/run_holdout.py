# -*- coding: utf-8 -*-
"""Bagimsiz dogrulama (holdout) 500: A (Subat v1) vs B3 (v3 kurallari). Karar 2026-11-11.

Pilotta B3 kurallari pilotun hatalarindan turetildi; burada pilotta HIC kullanilmamis
500 olayda karsilastirilir. Prompt / parametreler pilottaki requests_A / requests_B3 ile
birebir aynidir (sablon olarak oradan kopyalanir); yalniz kullanici mesaji degisir.

    python holdout_500/run_holdout.py select    # 1) orneklem  -> sample_500.csv
    python holdout_500/run_holdout.py deid      # 2) de-id     -> deid_check_500.md
    python holdout_500/run_holdout.py build     # 3) istekler  -> requests_A/B3.jsonl
    <.venv_ai python> holdout_500/run_holdout.py send   # 4) API -> responses_A/B3.jsonl
    python holdout_500/run_holdout.py score     # 5) skor      -> score_pilot.md, score_events.csv

Orneklem kurali 01_select_sample.py ile ayni (4 anotator x 125, tek anotatorlu, dislamalar
haric, kategoriye gore orantili), ek olarak pilot 500'deki olaylar haric; tohum 20261112.
"""
import csv
import importlib.util
import json
import os
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.dirname(HERE)
SEED = 20261112
ARMS = ["A", "B3"]
LONGNUM = re.compile(r"(?<!\d)\d{7,}(?!\d)")
EXCLUDE_SAMPLES = [os.path.join(PILOT, "sample_500.csv")]   # bu orneklemlerdeki olaylar secilmez
TEMPLATES = None   # {kol: params}; None -> pilotun requests_{kol}.jsonl ilk satiri


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def select():
    s01 = load("s01", os.path.join(PILOT, "01_select_sample.py"))
    pilot_ids = {int(r["case_id"]) for p in EXCLUDE_SAMPLES
                 for r in csv.DictReader(open(p, encoding="utf-8"))}
    con = sqlite3.connect("file:%s?mode=ro" % s01.DEID_DB.replace("\\", "/"), uri=True)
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
    """ % ((",".join("?" * 4),) * 2), s01.ANNOTATORS * 2).fetchall()

    pool = defaultdict(lambda: defaultdict(list))
    dropped = Counter()
    for r in rows:
        if r[0] in pilot_ids:
            dropped["pilotta"] += 1
            continue
        if not r[4]:
            dropped["bos_kategori"] += 1
            continue
        why = s01.setup00.exclude_reason(r[10])
        if why:
            dropped[why] += 1
            continue
        pool[r[2]][r[4]].append(r)

    rnd = random.Random(SEED)
    picked = []
    for ann in s01.ANNOTATORS:
        counts = {c: len(v) for c, v in pool[ann].items()}
        alloc = s01.allocate(counts, s01.PER_ANNOTATOR)
        for cat in sorted(alloc):
            picked += rnd.sample(pool[ann][cat], alloc[cat])
        print("%-8s havuz=%5d secilen=%d" % (ann, sum(counts.values()), sum(alloc.values())))

    with open(os.path.join(HERE, "sample_500.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "hash_id", "annotator", "annotation_id", "h_primary_category",
                    "h_subcategory", "h_confidence", "h_disposition", "h_gcs_score",
                    "h_trauma_mechanism"])
        for r in picked:
            w.writerow(r[:10])
    ids = {r[0] for r in picked}
    assert len(picked) == len(ids) == 500 and not (ids & pilot_ids)
    print("Dislanan:", dict(dropped))
    print("Toplam 500, pilotla kesisim 0 ->", os.path.join(HERE, "sample_500.csv"))


def deid():
    m = load("d02", os.path.join(PILOT, "02_deid_check.py"))
    m.SAMPLE = os.path.join(HERE, "sample_500.csv")
    m.OUT_MD = os.path.join(HERE, "deid_check_500.md")
    m.OUT_CSV = os.path.join(HERE, "deid_suspects_500.csv")
    m.main()


def build():
    b03 = load("b03", os.path.join(PILOT, "03_build_requests.py"))
    tmpl = dict(TEMPLATES or {})
    for arm in ARMS:
        if arm not in tmpl:
            r = json.loads(open(os.path.join(PILOT, "requests_%s.jsonl" % arm), encoding="utf-8").readline())
            tmpl[arm] = r["params"]
    user_tmpl = {arm: (b03.V1_USER if arm == "A" else b03.V2_USER) for arm in ARMS}
    ids = [int(r["case_id"]) for r in csv.DictReader(open(os.path.join(HERE, "sample_500.csv"), encoding="utf-8"))]
    con = sqlite3.connect("file:%s?mode=ro" % b03.DEID_DB.replace("\\", "/"), uri=True)
    rows = {r[0]: r for r in con.execute(
        "SELECT id, hash_id, age, triage_area, request_note, full_text_processed_v2, consultation_note "
        "FROM cases WHERE id IN (%s)" % ",".join(map(str, ids)))}
    assert len(rows) == len(ids)
    for arm in ARMS:
        with open(os.path.join(HERE, "requests_%s.jsonl" % arm), "w", encoding="utf-8") as f:
            for cid in ids:
                _, h, age, tri, req, v2txt, cons = rows[cid]
                req_m, _ = b03.dd.mask_dates(req or "N/A")
                txt_m, _ = b03.dd.mask_dates(v2txt or cons or "No text")
                # de-id geniş ağ: istem notunda 8 haneli kimliği belirsiz sayı -> [NO] (karar 2026-11-11)
                req_m, txt_m = (LONGNUM.sub("[NO]", s) for s in (req_m, txt_m))
                msg = user_tmpl[arm].format(age=age or "Unknown", triage_area=tri or "Unknown",
                                            request_note=req_m, consultation_note=txt_m)
                params = json.loads(json.dumps(tmpl[arm]))
                params["messages"] = [{"role": "user", "content": msg}]
                f.write(json.dumps({"custom_id": "%s_%s" % (arm, h), "params": params},
                                   ensure_ascii=False) + "\n")
        print("kol %s: %d istek -> requests_%s.jsonl" % (arm, len(ids), arm))


def send():
    m = load("s05", os.path.join(PILOT, "05_send.py"))
    m.HERE = HERE
    m.main(ARMS)


def score():
    m = load("s06", os.path.join(PILOT, "06_score.py"))
    m.HERE = HERE
    m.ARMS = ARMS
    m.main()


if __name__ == "__main__":
    {"select": select, "deid": deid, "build": build, "send": send, "score": score}[sys.argv[1]]()
