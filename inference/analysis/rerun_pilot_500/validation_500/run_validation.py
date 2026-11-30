# -*- coding: utf-8 -*-
"""Ucuncu bagimsiz orneklem (validation 500): A (Subat v1) vs B4 (v4 kurallari). Karar 2026-11-11.

B4 = B3 + GCS kurali duzeltmesi (prompt_v4_rules.md): skor yalniz acikca yaziliysa;
"bilinc acik / koopere oryante" -> null (v2'deki "-> 15" karari geri alindi, holdout sonrasi).
Holdout bu karar icin kullanildigindan dogrulama pilot ve holdout disindaki 500 olayda yapilir.

    python validation_500/run_validation.py select | deid | build | score | paired
    <.venv_ai python> validation_500/run_validation.py send

Adimlar ve kurallar holdout_500/run_holdout.py ile ayni; tohum 20261113,
pilot + holdout olaylari haric.
"""
import csv
import importlib.util
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.dirname(HERE)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


rh = load("rh", os.path.join(PILOT, "holdout_500", "run_holdout.py"))
rh.HERE = HERE
rh.SEED = 20261113
rh.ARMS = ["A", "B4"]
rh.EXCLUDE_SAMPLES = [os.path.join(PILOT, "sample_500.csv"),
                      os.path.join(PILOT, "holdout_500", "sample_500.csv")]


def templates():
    b03 = load("b03", os.path.join(PILOT, "03_build_requests.py"))
    _, v4, schema = b03.build_v2("prompt_v4_rules.md")
    assert json.load(open(os.path.join(PILOT, "schema_v2.json"), encoding="utf-8")) == schema
    open(os.path.join(PILOT, "prompt_v4.txt"), "w", encoding="utf-8").write(v4)
    p = json.loads(open(os.path.join(PILOT, "requests_B3.jsonl"), encoding="utf-8").readline())["params"]
    p["system"][0]["text"] = v4
    return {"B4": p}


def paired(a="A", b="B4"):
    rows = list(csv.DictReader(open(os.path.join(HERE, "score_events.csv"), encoding="utf-8")))

    def band(g):
        if g == "":
            return "yok"
        g = int(g)
        return "13-15" if g >= 13 else ("9-12" if g >= 9 else "3-8")

    fields = [
        ("Ana kategori", lambda r: True, "h_primary", "primary", None),
        ("Alt kategori", lambda r: True, "h_sub", "sub", None),
        ("Disposition 4 sınıf", lambda r: True, "h_disp", "disp", None),
        ("Disposition (insan belirlenebilir)", lambda r: r["h_disp"] != "belirlenemez", "h_disp", "disp", None),
        ("GCS var/yok + eşitlik", lambda r: True, "h_gcs", "gcs", None),
        ("GCS tam eşitlik (insan dolu)", lambda r: r["h_gcs"] != "", "h_gcs", "gcs", None),
        ("GCS bandı", lambda r: True, "h_gcs", "gcs", band),
        ("Travma mekanizması", lambda r: r["h_primary"] == "TRAUMA", "h_mech", "mech", None),
    ]
    rnd = random.Random(1)
    L = ["# Validation 500 — eşleştirilmiş karşılaştırma %s − %s\n" % (b, a),
         "GA: olay düzeyinde eşleştirilmiş bootstrap (2000), p: kesin McNemar.\n",
         "| Alan | n | %s | %s | %s − %s | %%95 GA | %s doğru / %s yanlış | %s doğru / %s yanlış | McNemar p |"
         % (a, b, b, a, b, a, a, b),
         "|---|---|---|---|---|---|---|---|---|"]
    for name, f, h, m, tr in fields:
        t = tr or (lambda x: x)
        s = [r for r in rows if f(r)]
        ca = [t(r["%s_%s" % (a, m)]) == t(r[h]) for r in s]
        cb = [t(r["%s_%s" % (b, m)]) == t(r[h]) for r in s]
        d = [int(y) - int(x) for x, y in zip(ca, cb)]
        nb, nc = d.count(1), d.count(-1)
        n = nb + nc
        p = min(1.0, 2 * sum(math.comb(n, i) for i in range(min(nb, nc) + 1)) / 2 ** n) if n else 1.0
        bs = sorted(sum(d[rnd.randrange(len(d))] for _ in d) / len(d) for _ in range(2000))
        L.append("| %s | %d | %.3f | %.3f | %+.3f | %+.3f – %+.3f | %d | %d | %.4f |" % (
            name, len(s), sum(ca) / len(s), sum(cb) / len(s), sum(d) / len(d), bs[50], bs[1949], nb, nc, p))
    out = os.path.join(HERE, "paired_%s_vs_%s.md" % (a, b))
    open(out, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "build":
        rh.TEMPLATES = templates()
    if cmd == "paired":
        paired()
    else:
        {"select": rh.select, "deid": rh.deid, "build": rh.build, "send": rh.send, "score": rh.score}[cmd]()
