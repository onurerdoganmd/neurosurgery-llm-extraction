# -*- coding: utf-8 -*-
"""Tam kosu: B4 (v4 kurallari) ile anotasyonlu 12.656 olayin tamami, Batch API. Karar 2026-11-11.

Kapsam: DEID DB'de en az bir anotasyonu olan tum olaylar (dislamalar dahil gonderilir,
skorlamada ayrilir). Istek parametreleri validation_500'deki B4 ile birebir ayni.

    python full_12656/run_full.py select    # olay listesi -> sample_full.csv
    python full_12656/run_full.py deid      # de-id katı kontrol -> deid_check_full.md
    python full_12656/run_full.py build     # -> requests_B4.jsonl
    <.venv_ai python> full_12656/run_full.py submit   # parcalara bolup Batch'e gonderir -> batches.json
    <.venv_ai python> full_12656/run_full.py wait     # hepsi bitene kadar 60 sn arayla yoklar
    <.venv_ai python> full_12656/run_full.py fetch    # sonuclar -> responses_B4.jsonl (+ ozet)

submit ikinci kez calistirilirsa batches.json varken yeniden GONDERMEZ.
"""
import csv
import importlib.util
import json
import os
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.dirname(HERE)
CHUNK = 3200                       # parca basina istek (256 MB batch sinirinin altinda kalmak icin)
BATCHES = os.path.join(HERE, "batches.json")
P_IN, P_OUT, BATCH_DISC = 0.10, 0.50, 0.5


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def select():
    rh = load("rh", os.path.join(PILOT, "holdout_500", "run_holdout.py"))
    s01 = load("s01", os.path.join(PILOT, "01_select_sample.py"))
    con = sqlite3.connect("file:%s?mode=ro" % s01.DEID_DB.replace("\\", "/"), uri=True)
    rows = con.execute("SELECT c.id, c.hash_id FROM cases c WHERE c.id IN "
                       "(SELECT DISTINCT case_id FROM annotations) ORDER BY c.id").fetchall()
    assert len(rows) == len({r[1] for r in rows}) == 12656, len(rows)
    with open(os.path.join(HERE, "sample_full.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "hash_id"])
        w.writerows(rows)
    print("%d olay -> sample_full.csv" % len(rows))


def deid():
    m = load("d02", os.path.join(PILOT, "02_deid_check.py"))
    m.SAMPLE = os.path.join(HERE, "sample_full.csv")
    m.OUT_MD = os.path.join(HERE, "deid_check_full.md")
    m.OUT_CSV = os.path.join(HERE, "deid_suspects_full.csv")
    m.main()


def build():
    rv = load("rv", os.path.join(PILOT, "validation_500", "run_validation.py"))
    rh = rv.rh
    rh.HERE = HERE
    rh.ARMS = ["B4"]
    rh.TEMPLATES = rv.templates()
    # rh.build sample_500.csv okur -> tam listeyi o adla gecici olarak gosteriyoruz
    src = os.path.join(HERE, "sample_full.csv")
    tmp = os.path.join(HERE, "sample_500.csv")
    open(tmp, "w", encoding="utf-8").write(open(src, encoding="utf-8").read())
    try:
        rh.build()
    finally:
        os.remove(tmp)
    # B4 parametreleri validation ile ayni mi
    a = json.loads(open(os.path.join(HERE, "requests_B4.jsonl"), encoding="utf-8").readline())["params"]
    b = json.loads(open(os.path.join(PILOT, "validation_500", "requests_B4.jsonl"), encoding="utf-8").readline())["params"]
    assert {k: v for k, v in a.items() if k != "messages"} == {k: v for k, v in b.items() if k != "messages"}
    print("parametreler validation B4 ile ayni")


def client():
    import anthropic
    env = os.path.join(os.path.dirname(os.path.dirname(PILOT)), ".env")
    for line in open(env, encoding="utf-8"):
        if line.strip().startswith("ANTHROPIC_API_KEY="):
            os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip('"').strip("'")
    return anthropic.Anthropic(max_retries=6, timeout=600)


def submit():
    if os.path.exists(BATCHES):
        print("batches.json zaten var, yeniden gonderilmiyor:", open(BATCHES).read())
        return
    c = client()
    reqs = [json.loads(l) for l in open(os.path.join(HERE, "requests_B4.jsonl"), encoding="utf-8")]
    ids = []
    for i in range(0, len(reqs), CHUNK):
        part = reqs[i:i + CHUNK]
        b = c.messages.batches.create(requests=part)
        ids.append({"id": b.id, "n": len(part), "first": part[0]["custom_id"]})
        json.dump(ids, open(BATCHES, "w"), indent=1)
        print("batch %s: %d istek gonderildi (%s)" % (b.id, len(part), b.processing_status), flush=True)
    print("toplam %d istek, %d batch" % (len(reqs), len(ids)))


def status(c, quiet=False):
    done = True
    for e in json.load(open(BATCHES)):
        b = c.messages.batches.retrieve(e["id"])
        rc = b.request_counts
        if not quiet:
            print("%s %s  islem %d  basarili %d  hata %d  iptal %d  suresi dolan %d" % (
                e["id"], b.processing_status, rc.processing, rc.succeeded, rc.errored,
                rc.canceled, rc.expired), flush=True)
        done &= b.processing_status == "ended"
    return done


def wait():
    c = client()
    t0 = time.time()
    while not status(c):
        print("-- %.0f dk" % ((time.time() - t0) / 60), flush=True)
        time.sleep(60)
    print("HEPSI BITTI")


def fetch():
    c = client()
    out = os.path.join(HERE, "responses_B4.jsonl")
    n, ok, cost, stops, errs = 0, 0, 0.0, {}, {}
    with open(out, "w", encoding="utf-8") as f:
        for e in json.load(open(BATCHES)):
            for r in c.messages.batches.results(e["id"]):
                rec = {"custom_id": r.custom_id, "ok": r.result.type == "succeeded"}
                if rec["ok"]:
                    m = r.result.message
                    u = m.usage.to_dict()
                    rec.update(stop_reason=m.stop_reason, model=m.model,
                               content=[b.to_dict() for b in m.content], usage=u)
                    ok += 1
                    stops[m.stop_reason] = stops.get(m.stop_reason, 0) + 1
                    cost += ((u.get("input_tokens", 0) + 1.25 * (u.get("cache_creation_input_tokens") or 0)
                              + 0.1 * (u.get("cache_read_input_tokens") or 0)) * P_IN
                             + u.get("output_tokens", 0) * P_OUT) / 1e6 * BATCH_DISC
                else:
                    rec["error"] = r.result.type
                    if r.result.type == "errored":
                        rec["error"] += ": %s" % getattr(r.result, "error", "")
                    errs[r.result.type] = errs.get(r.result.type, 0) + 1
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n += 1
    msg = "fetch: %d sonuc, basarili %d, hata %s, stop %s, tahmini maliyet $%.2f" % (n, ok, errs, stops, cost)
    print(msg)
    open(os.path.join(HERE, "send_log.txt"), "a", encoding="utf-8").write(msg + "\n")


if __name__ == "__main__":
    {"select": select, "deid": deid, "build": build, "submit": submit,
     "wait": wait, "fetch": fetch, "status": lambda: status(client())}[sys.argv[1]]()
