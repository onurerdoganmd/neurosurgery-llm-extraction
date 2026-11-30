# -*- coding: utf-8 -*-
"""B4 tam koşusunu + anotatör etiketlerini yazı klasörüne veri olarak aktarır (2026-11-11).

    python analysis/rerun_pilot_500/full_12656/export_writing.py

Hedef: <WRITING_DIR>\\data\\raw\\
Kural (kullanıcı 2026-11-11): Şubat 2026 koşusundan HİÇBİR veri aktarılmaz
(cases.ai_* sütunları okunmaz). Not metni aktarılmaz; yalnız yapılandırılmış veri.
Tarih yalnız yıl olarak aktarılır.
"""
import csv
import hashlib
import importlib.util
import json
import os
import shutil
import sqlite3
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.dirname(HERE)
SRC_PROJECT = os.path.dirname(os.path.dirname(PILOT))
DEST = os.environ.get("WRITING_DIR", "llm_notes_haiku55") + r""
RAW = os.path.join(DEST, "data", "raw")
ANN_CODE = {"ann1": "A1", "ann2": "A2", "ann3": "A3", "ann4": "A4", "ann5": "A5"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print("  %-40s %6d satır" % (os.path.relpath(path, DEST), len(rows)))


def main():
    s01 = load("s01", os.path.join(PILOT, "01_select_sample.py"))
    sc = load("sc", os.path.join(PILOT, "06_score.py"))
    cats = load("cats", os.path.join(SRC_PROJECT, "data", "full_annotation_app", "categories.py"))
    con = sqlite3.connect("file:%s?mode=ro" % s01.DEID_DB.replace("\\", "/"), uri=True)

    for d in ("", "model_run"):
        os.makedirs(os.path.join(RAW, d), exist_ok=True)

    # --- örneklem üyelikleri (geliştirme kümeleri)
    member = {}
    for tag, p in (("pilot", "sample_500.csv"), ("holdout", os.path.join("holdout_500", "sample_500.csv")),
                   ("validation", os.path.join("validation_500", "sample_500.csv"))):
        for r in csv.DictReader(open(os.path.join(PILOT, p), encoding="utf-8")):
            member[int(r["case_id"])] = tag

    # --- anotasyonlar
    ann = con.execute("""
        SELECT a.id, c.id, c.hash_id, u.username, a.primary_category, a.subcategory, a.confidence,
               a.disposition, a.gcs_score, a.trauma_mechanism, a.notes
        FROM annotations a JOIN users u ON u.id = a.user_id JOIN cases c ON c.id = a.case_id
        ORDER BY c.id, a.id""").fetchall()
    n_per_case = Counter(r[1] for r in ann)
    arows = []
    for (aid, cid, h, user, prim, sub, conf, disp, gcs, mech, notes) in ann:
        why = s01.setup00.exclude_reason(notes) or ""
        g = sc.norm_gcs(gcs)
        arows.append([aid, cid, h, ANN_CODE[user], user, prim or "", sub or "", conf or "",
                      disp or "", sc.norm_disp(disp), gcs if gcs is not None else "",
                      "" if g is None else g, mech or "",
                      sc.norm_mech(mech) if prim == "TRAUMA" else "",
                      why, int(n_per_case[cid] > 1)])
    write_csv(os.path.join(RAW, "annotations.csv"),
              ["annotation_id", "case_id", "hash_id", "annotator", "annotator_username",
               "primary_category", "subcategory", "confidence", "disposition_raw", "disposition",
               "gcs_raw", "gcs", "trauma_mechanism_raw", "trauma_mechanism",
               "exclusion_reason", "multi_annotator"], arows)

    # --- olaylar (yalnız yıl; ai_* sütunları OKUNMAZ)
    # n_notes: modele ve anotatöre giden birleşik metindeki not sayısı (işlenmiş metin, yoksa ham not;
    # '[sep]' ile bölünmüş boş olmayan parçalar). Önceki projedeki tanımla aynı; metin aktarılmaz.
    ev = con.execute("""SELECT id, hash_id, substr(consultation_date, 1, 4), age, triage_area,
                               full_text_processed_v2, consultation_note
                        FROM cases WHERE id IN (SELECT DISTINCT case_id FROM annotations)
                        ORDER BY id""").fetchall()
    n_notes = lambda v2, cn: len([x for x in (v2 or cn or "").lower().split("[sep]") if x.strip()])
    write_csv(os.path.join(RAW, "events.csv"),
              ["case_id", "hash_id", "year", "age", "triage_area", "n_notes", "n_annotations", "dev_set"],
              [[cid, h, y, age if age is not None else "", tri or "", n_notes(v2, cn), n_per_case[cid],
                member.get(cid, "")]
               for cid, h, y, age, tri, v2, cn in ev])

    # --- model çıktıları (B4)
    resp_path = os.path.join(HERE, "responses_B4.jsonl")
    case_of = {h: cid for cid, h, *_ in ev}
    mrows = []
    for line in open(resp_path, encoding="utf-8"):
        r = json.loads(line)
        h = r["custom_id"].split("_", 1)[1]
        text = "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")
        j = json.loads(text)
        u = r.get("usage", {})
        g = sc.norm_gcs(j.get("gcs"))
        mrows.append([case_of[h], h, j.get("primary_category") or "", j.get("subcategory") or "",
                      j.get("confidence") or "", j.get("disposition") or "", sc.norm_disp(j.get("disposition")),
                      "" if g is None else g, j.get("trauma_mechanism") or "",
                      sc.norm_mech(j.get("trauma_mechanism")) if j.get("primary_category") == "TRAUMA" else "",
                      j.get("reasoning") or "", r.get("stop_reason", ""), r.get("model", ""),
                      u.get("input_tokens", 0), u.get("output_tokens", 0),
                      u.get("cache_read_input_tokens") or 0, u.get("cache_creation_input_tokens") or 0])
    assert len(mrows) == len(ev) == 12656
    write_csv(os.path.join(RAW, "model_b4.csv"),
              ["case_id", "hash_id", "primary_category", "subcategory", "confidence", "disposition_raw",
               "disposition", "gcs", "trauma_mechanism_raw", "trauma_mechanism", "reasoning",
               "stop_reason", "model", "input_tokens", "output_tokens", "cache_read_tokens",
               "cache_creation_tokens"], mrows)
    shutil.copy2(resp_path, os.path.join(RAW, "model_run", "responses_B4.jsonl"))

    # --- taksonomi
    trows = [[p, pl, pd, "", ""] for p, pl, pd in cats.PRIMARY_CATEGORIES]
    trows += [[p, "", "", code, label] for p, subs in cats.SUBCATEGORIES.items() for code, label in subs]
    write_csv(os.path.join(RAW, "taxonomy.csv"),
              ["primary_code", "primary_label", "primary_description", "subcategory_code", "subcategory_label"], trows)

    # --- koşu dosyaları (prompt, şema, parametreler; hasta metni yok)
    req = json.loads(open(os.path.join(HERE, "requests_B4.jsonl"), encoding="utf-8").readline())["params"]
    open(os.path.join(RAW, "model_run", "system_prompt_v4.txt"), "w", encoding="utf-8").write(req["system"][0]["text"])
    b03 = load("b03", os.path.join(PILOT, "03_build_requests.py"))
    open(os.path.join(RAW, "model_run", "user_message_template.txt"), "w", encoding="utf-8").write(b03.V2_USER)
    params = {k: v for k, v in req.items() if k not in ("messages", "system")}
    params["system"] = "<system_prompt_v4.txt, cache_control ephemeral>"
    json.dump(params, open(os.path.join(RAW, "model_run", "request_params.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for f in ("batches.json", "send_log.txt", "deid_check_full.md"):
        shutil.copy2(os.path.join(HERE, f), os.path.join(RAW, "model_run", f))
    for f in ("prompt_v4_rules.md",):
        shutil.copy2(os.path.join(PILOT, f), os.path.join(RAW, "model_run", f))

    # geliştirme raporları (pilot/holdout/validation) aktarılmaz (kullanıcı, 2026-11-11)

    # --- sağlama toplamları
    lines = []
    for root, _, files in os.walk(RAW):
        for f in sorted(files):
            if f == "CHECKSUMS.md5":
                continue
            p = os.path.join(root, f)
            lines.append("%s  %s" % (hashlib.md5(open(p, "rb").read()).hexdigest(),
                                     os.path.relpath(p, RAW).replace("\\", "/")))
    open(os.path.join(RAW, "CHECKSUMS.md5"), "w", encoding="utf-8", newline="\n").write("\n".join(sorted(lines, key=lambda s: s[34:])) + "\n")
    print("CHECKSUMS.md5: %d dosya" % len(lines))


if __name__ == "__main__":
    main()
