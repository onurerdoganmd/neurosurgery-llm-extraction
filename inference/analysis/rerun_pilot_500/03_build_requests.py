# -*- coding: utf-8 -*-
"""Pilot 500 icin uc kolun istek dosyalarini uretir (API'ye GONDERMEZ).

    python analysis/rerun_pilot_500/03_build_requests.py

Kollar (karar 2026-11-11):
  A  v1 prompt (Subat, degismeden), thinking kapali, max_tokens 500, sema yok
  B  v2 prompt (form kodlari) + JSON semasi, thinking kapali, max_tokens 1000
  C  v2 prompt + JSON semasi, adaptive thinking, effort medium, max_tokens 8000
Hepsi: claude-haiku-5-5, system prompt cache_control (ephemeral), DEID metin + tarih maskesi.

Ciktilar (bu klasor):
  prompt_v2.txt        v1 taksonomisi (metin olarak kopya) + prompt_v2_rules.md
  schema_v2.json       structured outputs semasi
  requests_A.jsonl / requests_B.jsonl / requests_C.jsonl   {custom_id, params}
"""
import csv
import importlib.util
import json
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_PROJECT = os.path.dirname(os.path.dirname(HERE))
DEID_DB = os.environ.get("DEID_DATA_DIR", "deid_data") + r"\data\raw\db\full_annotation_FINAL_4annot_20261023_DEID.db"
V1_PROMPT = os.environ.get("DEID_DATA_DIR", "deid_data") + r"\data\raw\ai_pipeline\system_prompt.txt"
MODEL = "claude-haiku-5-5"

V1_USER = """Classify this neurosurgery ED consultation note.

Patient age: {age}
Triage area: {triage_area}

--- REQUEST NOTE (from emergency physician) ---
{request_note}

--- NEUROSURGERY CONSULTATION NOTE ---
{consultation_note}

Return ONLY the JSON object."""

V2_USER = """Extract the annotation fields for this neurosurgery ED consultation event.

Patient age: {age}
Triage area: {triage_area}

--- REQUEST NOTE (from emergency physician) ---
{request_note}

--- NEUROSURGERY CONSULTATION NOTE ---
{consultation_note}"""

V2_INTRO = """You are a neurosurgery clinical data extraction specialist. You analyze emergency department (ED) consultation notes written in Turkish by neurosurgeons. These are notes written AFTER a neurosurgeon evaluates a patient in the ED upon request from the emergency physician.

Your task is to fill in the same annotation form that expert human annotators filled in for each consultation event: primary category, subcategory, confidence, disposition, GCS score and trauma mechanism.

"""


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


dd = load("dd", os.path.join(HERE, "deid_dates.py"))
cats = load("cats", os.path.join(SRC_PROJECT, "data", "full_annotation_app", "categories.py"))


def build_v2(rules_file="prompt_v2_rules.md"):
    v1 = open(V1_PROMPT, encoding="utf-8").read()
    a, b = v1.index("## Primary Categories"), v1.index("## GCS Score")
    taxonomy = v1[a:b].rstrip() + "\n\n"
    rules = open(os.path.join(HERE, rules_file), encoding="utf-8").read()
    prompt = V2_INTRO + taxonomy + rules
    sub_codes = [code for v in cats.SUBCATEGORIES.values() for code, _ in v]
    assert len(sub_codes) == 115 and all(c in taxonomy for c in sub_codes)

    def nullable(enum, typ="string"):
        return {"anyOf": [{"type": typ, "enum": enum}, {"type": "null"}]}

    schema = {
        "type": "object",
        "properties": {
            "reasoning": {"type": "string"},
            "primary_category": {"type": "string", "enum": list(cats.PRIMARY_CODES)},
            "subcategory": nullable(sub_codes),
            "confidence": {"type": "string", "enum": ["H", "M", "L"]},
            "disposition": nullable(["discharge", "admission", "surgery", "unknown"]),
            "gcs": nullable(list(range(3, 16)), "integer"),
            "trauma_mechanism": nullable(["fall", "traffic", "assault", "sport", "work",
                                          "gunshot", "other", "unknown"]),
        },
        "required": ["reasoning", "primary_category", "subcategory", "confidence",
                     "disposition", "gcs", "trauma_mechanism"],
        "additionalProperties": False,
    }
    return v1, prompt, schema


def main():
    v1, v2, schema = build_v2()
    open(os.path.join(HERE, "prompt_v2.txt"), "w", encoding="utf-8").write(v2)
    json.dump(schema, open(os.path.join(HERE, "schema_v2.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    ids = [int(r["case_id"]) for r in csv.DictReader(open(os.path.join(HERE, "sample_500.csv"), encoding="utf-8"))]
    con = sqlite3.connect("file:%s?mode=ro" % DEID_DB.replace("\\", "/"), uri=True)
    rows = {r[0]: r for r in con.execute(
        "SELECT id, hash_id, age, triage_area, request_note, full_text_processed_v2, consultation_note "
        "FROM cases WHERE id IN (%s)" % ",".join(map(str, ids)))}

    def sys_block(text):
        return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]

    arms = {
        "A": dict(system=sys_block(v1), user=V1_USER, max_tokens=500,
                  extra={"thinking": {"type": "disabled"}}),
        "B": dict(system=sys_block(v2), user=V2_USER, max_tokens=1000,
                  extra={"thinking": {"type": "disabled"},
                         "output_config": {"format": {"type": "json_schema", "schema": schema}}}),
        "C": dict(system=sys_block(v2), user=V2_USER, max_tokens=8000,
                  extra={"thinking": {"type": "adaptive"},
                         "output_config": {"effort": "medium",
                                           "format": {"type": "json_schema", "schema": schema}}}),
    }
    chars = {}
    for arm, cfg in arms.items():
        path = os.path.join(HERE, "requests_%s.jsonl" % arm)
        total = 0
        with open(path, "w", encoding="utf-8") as f:
            for cid in ids:
                _, h, age, tri, req, v2txt, cons = rows[cid]
                req_m, _ = dd.mask_dates(req or "N/A")
                txt_m, _ = dd.mask_dates(v2txt or cons or "No text")
                msg = cfg["user"].format(age=age or "Unknown", triage_area=tri or "Unknown",
                                         request_note=req_m, consultation_note=txt_m)
                total += len(msg)
                params = {"model": MODEL, "max_tokens": cfg["max_tokens"], "system": cfg["system"],
                          "messages": [{"role": "user", "content": msg}]}
                params.update(cfg["extra"])
                f.write(json.dumps({"custom_id": "%s_%s" % (arm, h), "params": params},
                                   ensure_ascii=False) + "\n")
        chars[arm] = (len(cfg["system"][0]["text"]), total)
        print("kol %s: %d istek -> %s | system %d karakter, kullanici toplam %d karakter"
              % (arm, len(ids), os.path.basename(path), chars[arm][0], total))


if __name__ == "__main__":
    main()
