# -*- coding: utf-8 -*-
"""Pilot 500: uc kolun isteklerini standart Messages API'ye gonderir (onay 2026-11-11).

    <.venv_ai python> analysis/rerun_pilot_500/05_send.py [A B C]

- Girdi: requests_{A,B,C}.jsonl (degistirilmez)
- Cikti: responses_{arm}.jsonl — her satir {custom_id, ok, stop_reason, content, usage, request_id, error}
- Kaldigi yerden devam eder: basarili custom_id'ler atlanir; hatalilar tekrar denenir.
- Her kolda once tek istek (cache yazar), sonra 4 paralel istek (cache okur).
"""
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import anthropic

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(os.path.dirname(os.path.dirname(HERE)), ".env")
for line in open(ENV, encoding="utf-8"):
    if line.strip().startswith("ANTHROPIC_API_KEY="):
        os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip('"').strip("'")

client = anthropic.Anthropic(max_retries=6, timeout=300)
lock = threading.Lock()
P_IN, P_OUT = 0.10, 0.50


def done_ids(path):
    ok = set()
    if os.path.exists(path):
        for l in open(path, encoding="utf-8"):
            r = json.loads(l)
            if r.get("ok"):
                ok.add(r["custom_id"])
    return ok


def send(req, out):
    rec = {"custom_id": req["custom_id"], "ok": False}
    try:
        m = client.messages.create(**req["params"])
        rec.update(ok=True, stop_reason=m.stop_reason, model=m.model,
                   content=[b.to_dict() for b in m.content], usage=m.usage.to_dict(),
                   request_id=m._request_id)
    except anthropic.APIStatusError as e:
        rec.update(error="%s %s" % (e.status_code, e.message))
    except anthropic.APIConnectionError as e:
        rec.update(error="connection: %s" % e)
    with lock:
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        out.flush()
    return rec


def cost(u):
    return ((u.get("input_tokens", 0) + 1.25 * (u.get("cache_creation_input_tokens") or 0)
             + 0.1 * (u.get("cache_read_input_tokens") or 0)) * P_IN
            + u.get("output_tokens", 0) * P_OUT) / 1e6


def main(arms):
    for arm in arms:
        path = os.path.join(HERE, "responses_%s.jsonl" % arm)
        skip = done_ids(path)
        reqs = [json.loads(l) for l in open(os.path.join(HERE, "requests_%s.jsonl" % arm), encoding="utf-8")]
        todo = [r for r in reqs if r["custom_id"] not in skip]
        print("kol %s: %d istek, %d zaten tamam, %d gonderilecek" % (arm, len(reqs), len(skip), len(todo)), flush=True)
        if not todo:
            continue
        t0 = time.time()
        recs = []
        with open(path, "a", encoding="utf-8") as out:
            recs.append(send(todo[0], out))
            with ThreadPoolExecutor(4) as ex:
                for i, rec in enumerate(ex.map(lambda r: send(r, out), todo[1:]), 2):
                    recs.append(rec)
                    if i % 50 == 0:
                        c = sum(cost(r["usage"]) for r in recs if r["ok"])
                        print("  %s %d/%d  hata %d  $%.3f  %.0fs" % (arm, i, len(todo),
                              sum(not r["ok"] for r in recs), c, time.time() - t0), flush=True)
        ok = [r for r in recs if r["ok"]]
        stops = {}
        for r in ok:
            stops[r["stop_reason"]] = stops.get(r["stop_reason"], 0) + 1
        out_tok = sum(r["usage"]["output_tokens"] for r in ok)
        cr = sum(r["usage"].get("cache_read_input_tokens") or 0 for r in ok)
        print("kol %s bitti: basarili %d, hata %d, stop %s, cikti ort %.0f tok, cache okuma %d tok, $%.3f, %.0fs"
              % (arm, len(ok), len(recs) - len(ok), stops, out_tok / max(len(ok), 1), cr,
                 sum(cost(r["usage"]) for r in ok), time.time() - t0), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["A", "B", "C"])
