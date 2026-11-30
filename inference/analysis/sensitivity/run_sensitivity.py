# -*- coding: utf-8 -*-
"""Reproducibility and thinking-mode sensitivity runs for the Haiku 5.5 extraction study (2026-11-22).

Runs (config in data/raw/sensitivity/runs/<run_id>/config.json):
  rep2, rep3      original B4 configuration, unchanged request bodies
  thinking        original body, except thinking {"type": "adaptive"} and max_tokens 16000
  pilot_thinking  thinking configuration on 100 validation-sample events (seed 20261122)

The original request builder (holdout_500/run_holdout.py build(), via full_12656/run_full.py's
procedure) and the original parsing rules (06_score.py parse_text + norm_* ; export_writing.py
model_b4.csv columns) are loaded and reused, not reimplemented.

Data protection (KVKK): custom_id is an opaque sequential index (e00001 ...). The index -> hash_id
map is kept locally in data/raw/sensitivity/event_index.csv. All data lives under data/raw/
(gitignored). This script never prints note text.

Local (stdlib python):
    python analysis/sensitivity/run_sensitivity.py build            # configs + requests + validation
    python analysis/sensitivity/run_sensitivity.py prove_parser     # rebuilds model_b4.csv from original responses
    python analysis/sensitivity/run_sensitivity.py parse <run_id>   # -> model_<run_id>.csv (original format)
API (.venv_ai python; each step needs user approval):
    <venv> ... original_meta                # free: timestamps of the 4 original batches
    <venv> ... submit <run_id>              # refuses if batches.json exists
    <venv> ... status <run_id> | wait <run_id>
    <venv> ... fetch <run_id>               # raw results unchanged + per-request records
    <venv> ... retry <run_id>               # errored/expired only, identical request, once
    <venv> ... manifest <run_id>
"""
import csv
import datetime as dt
import hashlib
import importlib.util
import json
import os
import random
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
PILOT = os.path.join(PROJECT, "analysis", "rerun_pilot_500")
ORIG = os.path.join(PILOT, "full_12656")
ORIG_REQ = os.path.join(ORIG, "requests_B4.jsonl")
ORIG_RESP = os.path.join(ORIG, "responses_B4.jsonl")
WRITING_RAW = os.environ.get("WRITING_DIR", "llm_notes_haiku55") + r"\data\raw"
DATA = os.path.join(PROJECT, "data", "raw", "sensitivity")
RUNS = os.path.join(DATA, "runs")
INDEX = os.path.join(DATA, "event_index.csv")
CHUNK = 3200                                 # same split as the original run
BATCH_MAX_REQ, BATCH_MAX_BYTES = 100_000, 256 * 1024 * 1024
MAX_OUTPUT = 128_000                         # Haiku 5.5 max_tokens (docs, 2026-11-22)
# Batch prices $/MTok, Haiku 5.5 prompts <=100K (docs 2026-11-22): input 0.05, output 0.25;
# cache write 5m = 1.25x input, cache read = 0.1x input
P_IN, P_OUT, CW, CR = 0.05, 0.25, 1.25, 0.10
TODAY = "2026-11-22"

RUN_DEFS = {
    "rep2": dict(thinking={"type": "disabled"}, max_tokens=1000, events="all"),
    "rep3": dict(thinking={"type": "disabled"}, max_tokens=1000, events="all"),
    "thinking": dict(thinking={"type": "adaptive"}, max_tokens=16000, events="all"),
    "pilot_thinking": dict(thinking={"type": "adaptive"}, max_tokens=16000, events="pilot100"),
}
PILOT_SEED, PILOT_N = 20261122, 100
CID = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode("utf-8")).hexdigest()


def canon(o):
    return json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def rdir(run_id):
    return os.path.join(RUNS, run_id)


def jsonl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8")]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- build (no API)
def rebuild_original(tmp):
    """Original builder, exactly as run_full.py build() calls it, written to tmp (not to full_12656)."""
    rh = load("rh", os.path.join(PILOT, "holdout_500", "run_holdout.py"))
    b03 = load("b03", os.path.join(PILOT, "03_build_requests.py"))
    # run_validation.templates() without its side effect of rewriting prompt_v4.txt
    _, v4, schema = b03.build_v2("prompt_v4_rules.md")
    assert json.load(open(os.path.join(PILOT, "schema_v2.json"), encoding="utf-8")) == schema
    p = json.loads(open(os.path.join(PILOT, "requests_B3.jsonl"), encoding="utf-8").readline())["params"]
    p["system"][0]["text"] = v4
    rh.HERE, rh.ARMS, rh.TEMPLATES = tmp, ["B4"], {"B4": p}
    shutil.copyfile(os.path.join(ORIG, "sample_full.csv"), os.path.join(tmp, "sample_500.csv"))
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        rh.build()
    out = os.path.join(tmp, "requests_B4.jsonl")
    same = open(out, "rb").read() == open(ORIG_REQ, "rb").read()
    assert same, "rebuilt requests differ from the original requests_B4.jsonl"
    return jsonl(out)


def hashes(rows):
    p = rows[0]["params"]
    ev = [r["custom_id"].split("_", 1)[1] for r in rows]
    return {
        "system_prompt_sha256": sha(p["system"][0]["text"]),
        "schema_sha256_canonical": sha(canon(p["output_config"]["format"]["schema"])),
        "event_set_sha256": sha("\n".join(sorted(ev))),
        "original_requests_file_sha256": sha(open(ORIG_REQ, "rb").read()),
    }


def build():
    os.makedirs(RUNS, exist_ok=True)
    tmp = os.path.join(DATA, "_rebuild_tmp")
    os.makedirs(tmp, exist_ok=True)
    orig = rebuild_original(tmp)
    shutil.rmtree(tmp)
    print("original requests rebuilt from DB: byte-identical (%d requests)" % len(orig))
    H = hashes(orig)
    hids = [r["custom_id"].split("_", 1)[1] for r in orig]
    assert len(hids) == len(set(hids)) == 12656

    # opaque custom_id, local map only
    index = [("e%05d" % (i + 1), h) for i, h in enumerate(hids)]
    with open(INDEX, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["custom_id", "hash_id"])
        w.writerows(index)
    cid_of = {h: c for c, h in index}

    val = [r["hash_id"] for r in csv.DictReader(open(os.path.join(PILOT, "validation_500", "sample_500.csv"), encoding="utf-8"))]
    pilot = set(random.Random(PILOT_SEED).sample(val, PILOT_N))

    user_hash = {}
    for r in orig:
        user_hash[r["custom_id"].split("_", 1)[1]] = sha(r["params"]["messages"][0]["content"])

    for run_id, d in RUN_DEFS.items():
        os.makedirs(rdir(run_id), exist_ok=True)
        rows = []
        for r in orig:
            h = r["custom_id"].split("_", 1)[1]
            if d["events"] == "pilot100" and h not in pilot:
                continue
            params = json.loads(json.dumps(r["params"]))
            params["thinking"] = d["thinking"]
            params["max_tokens"] = d["max_tokens"]
            rows.append({"custom_id": cid_of[h], "params": params})
        ev = sorted(dict(index)[x["custom_id"]] for x in rows)
        cfg = {
            "run_id": run_id, "date": TODAY, "model": rows[0]["params"]["model"],
            "thinking": d["thinking"], "thinking_on": d["thinking"]["type"] != "disabled",
            "effort": None, "max_tokens": d["max_tokens"], "temperature": None,
            "prompt_caching": rows[0]["params"]["system"][0]["cache_control"],
            "system_prompt_sha256": H["system_prompt_sha256"],
            "schema_sha256_canonical": H["schema_sha256_canonical"],
            "event_set": d["events"], "n_events": len(rows),
            "event_set_sha256": sha("\n".join(ev)),
            "original_event_set_sha256": H["event_set_sha256"],
            "custom_id_scheme": "opaque sequential index e00001..e12656 in original request order; map in event_index.csv (local only)",
            "pilot_seed": PILOT_SEED if d["events"] == "pilot100" else None,
            "chunk_size": CHUNK, "api": "Message Batches", "sdk": "anthropic 2.3.0 (API version 2026-10-21)",
        }
        json.dump(cfg, open(os.path.join(rdir(run_id), "config.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        write_jsonl(os.path.join(rdir(run_id), "requests.jsonl"), rows)
        validate(run_id, orig, cid_of, user_hash)
    with open(os.path.join(DATA, "input_hashes.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["custom_id", "hash_id", "user_message_sha256"])
        w.writerows((c, h, user_hash[h]) for c, h in index)
    json.dump(H, open(os.path.join(DATA, "original_hashes.json"), "w"), indent=1)
    print("hashes:", json.dumps(H, indent=1))


def chunks(rows):
    return [rows[i:i + CHUNK] for i in range(0, len(rows), CHUNK)]


def validate(run_id, orig, cid_of, user_hash):
    cfg = json.load(open(os.path.join(rdir(run_id), "config.json"), encoding="utf-8"))
    rows = jsonl(os.path.join(rdir(run_id), "requests.jsonl"))
    by_cid = {cid_of[r["custom_id"].split("_", 1)[1]]: r for r in orig}
    allowed = set() if not cfg["thinking_on"] else {"thinking", "max_tokens"}
    cids = [r["custom_id"] for r in rows]
    assert len(cids) == len(set(cids)) == cfg["n_events"], "custom_id count/uniqueness"
    assert all(CID.match(c) for c in cids), "custom_id pattern"
    assert set(cids) <= set(by_cid), "custom_id not in event index"
    if cfg["event_set"] == "all":
        assert len(rows) == 12656 and cfg["event_set_sha256"] == cfg["original_event_set_sha256"]
    for r in rows:
        assert set(r) == {"custom_id", "params"}
        p, o = r["params"], by_cid[r["custom_id"]]["params"]
        assert set(p) == set(o) == {"model", "max_tokens", "system", "messages", "thinking", "output_config"}
        diff = {k for k in p if canon(p[k]) != canon(o[k])}
        assert diff == allowed or (not allowed and not diff), (r["custom_id"], diff)
        if not allowed:
            assert json.dumps(p, ensure_ascii=False) == json.dumps(o, ensure_ascii=False), "body not byte-identical"
        else:
            q = dict(p); q.update({k: o[k] for k in allowed})
            assert json.dumps(q, ensure_ascii=False) == json.dumps(o, ensure_ascii=False)
        assert isinstance(p["max_tokens"], int) and 1 <= p["max_tokens"] <= MAX_OUTPUT
        assert p["thinking"] in ({"type": "disabled"}, {"type": "adaptive"})
        assert "temperature" not in p and "top_p" not in p and "top_k" not in p
        assert len(p["messages"]) == 1 and p["messages"][0]["role"] == "user" and isinstance(p["messages"][0]["content"], str)
        assert sha(p["system"][0]["text"]) == cfg["system_prompt_sha256"]
        assert sha(canon(p["output_config"]["format"]["schema"])) == cfg["schema_sha256_canonical"]
        assert sha(p["messages"][0]["content"]) == user_hash[dict_index()[r["custom_id"]]]
    parts = chunks(rows)
    sizes = [sum(len(json.dumps(x, ensure_ascii=False).encode("utf-8")) for x in c) for c in parts]
    assert all(len(c) <= BATCH_MAX_REQ for c in parts) and all(s < BATCH_MAX_BYTES for s in sizes)
    print("%-15s %5d requests valid | diff vs original: %s | %d batch(es), max %.1f MB"
          % (run_id, len(rows), sorted(allowed) or "none (byte-identical bodies)", len(parts), max(sizes) / 1e6))


_IDX = None


def dict_index():
    global _IDX
    if _IDX is None:
        _IDX = {r["custom_id"]: r["hash_id"] for r in csv.DictReader(open(INDEX, encoding="utf-8"))}
    return _IDX


# ---------------------------------------------------------------- parsing (original rules)
MODEL_HEADER = ["case_id", "hash_id", "primary_category", "subcategory", "confidence", "disposition_raw",
                "disposition", "gcs", "trauma_mechanism_raw", "trauma_mechanism", "reasoning",
                "stop_reason", "model", "input_tokens", "output_tokens", "cache_read_tokens",
                "cache_creation_tokens"]


def model_rows(records, hash_of):
    """export_writing.py's model_b4.csv block, with 06_score.py's rule for unparseable output
    (parse_text; on failure every field is missing). Returns (rows, unparseable custom_ids)."""
    sc = load("sc", os.path.join(PILOT, "06_score.py"))
    case_of = {r["hash_id"]: r["case_id"] for r in csv.DictReader(open(os.path.join(WRITING_RAW, "events.csv"), encoding="utf-8"))}
    rows, bad = [], []
    for r in records:
        h = hash_of(r["custom_id"])
        text = "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")
        try:
            j = sc.parse_text(text)
        except json.JSONDecodeError:
            j = None
        if not isinstance(j, dict):
            bad.append(r["custom_id"])
            j = {}
        u = r.get("usage", {}) or {}
        g = sc.norm_gcs(j.get("gcs"))
        rows.append([case_of[h], h, j.get("primary_category") or "", j.get("subcategory") or "",
                     j.get("confidence") or "", j.get("disposition") or "", sc.norm_disp(j.get("disposition")),
                     "" if g is None else g, j.get("trauma_mechanism") or "",
                     sc.norm_mech(j.get("trauma_mechanism")) if j.get("primary_category") == "TRAUMA" else "",
                     j.get("reasoning") or "", r.get("stop_reason", ""), r.get("model", ""),
                     u.get("input_tokens", 0), u.get("output_tokens", 0),
                     u.get("cache_read_input_tokens") or 0, u.get("cache_creation_input_tokens") or 0])
    return rows, bad


def write_model_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:   # same writer settings as export_writing.py
        w = csv.writer(f)
        w.writerow(MODEL_HEADER)
        w.writerows(rows)


def prove_parser():
    rows, bad = model_rows(jsonl(ORIG_RESP), lambda c: c.split("_", 1)[1])
    out = os.path.join(DATA, "_model_b4_rebuilt.csv")
    write_model_csv(out, rows)
    same = open(out, "rb").read() == open(os.path.join(WRITING_RAW, "model_b4.csv"), "rb").read()
    print("parser rebuilt model_b4.csv from original responses: byte-identical =", same, "| unparseable:", len(bad))
    os.remove(out)
    assert same


def parse(run_id):
    d = rdir(run_id)
    recs = {r["custom_id"]: r for r in jsonl(os.path.join(d, "records.jsonl"))}
    order = [r["custom_id"] for r in jsonl(os.path.join(d, "requests.jsonl"))]
    assert set(recs) == set(order), "records do not cover all requests"
    rows, bad = model_rows([recs[c] for c in order], lambda c: dict_index()[c])
    write_model_csv(os.path.join(d, "model_%s.csv" % run_id), rows)
    json.dump({"unparseable_custom_ids": bad}, open(os.path.join(d, "parse_report.json"), "w"), indent=1)
    print("%s: %d rows -> model_%s.csv | unparseable (all fields missing): %d" % (run_id, len(rows), run_id, len(bad)))


# ---------------------------------------------------------------- API
def client():
    import anthropic
    for line in open(os.path.join(PROJECT, ".env"), encoding="utf-8"):
        if line.strip().startswith("ANTHROPIC_API_KEY="):
            os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip('"').strip("'")
    return anthropic.Anthropic(max_retries=6, timeout=600)


def iso(x):
    return x.isoformat() if hasattr(x, "isoformat") else x


def original_meta():
    c = client()
    out = []
    for e in json.load(open(os.path.join(ORIG, "batches.json"))):
        b = c.messages.batches.retrieve(e["id"])
        out.append({"id": b.id, "n": e["n"], "processing_status": b.processing_status,
                    "created_at": iso(b.created_at), "ended_at": iso(b.ended_at), "expires_at": iso(b.expires_at),
                    "request_counts": b.request_counts.to_dict()})
    json.dump(out, open(os.path.join(DATA, "original_batches_meta.json"), "w"), indent=1)
    for o in out:
        print(o["id"], o["created_at"], "->", o["ended_at"], o["request_counts"])


def submit(run_id, rows=None, tag="batches"):
    path = os.path.join(rdir(run_id), "%s.json" % tag)
    if os.path.exists(path):
        print(path, "exists; not resubmitting")
        return
    c = client()
    rows = rows if rows is not None else jsonl(os.path.join(rdir(run_id), "requests.jsonl"))
    ids = []
    for part in chunks(rows):
        b = c.messages.batches.create(requests=part)
        ids.append({"id": b.id, "n": len(part), "first": part[0]["custom_id"], "created_at": iso(b.created_at)})
        json.dump(ids, open(path, "w"), indent=1)
        print("batch %s: %d requests (%s)" % (b.id, len(part), b.processing_status), flush=True)


def status(run_id, tag="batches", quiet=False):
    c = client()
    done = True
    for e in json.load(open(os.path.join(rdir(run_id), "%s.json" % tag))):
        b = c.messages.batches.retrieve(e["id"])
        rc = b.request_counts
        if not quiet:
            print("%s %s processing %d succeeded %d errored %d canceled %d expired %d" % (
                e["id"], b.processing_status, rc.processing, rc.succeeded, rc.errored, rc.canceled, rc.expired), flush=True)
        done &= b.processing_status == "ended"
    return done


def wait(run_id, tag="batches"):
    t0 = time.time()
    while not status(run_id, tag):
        print("-- %.0f min" % ((time.time() - t0) / 60), flush=True)
        time.sleep(60)
    print("ALL ENDED")


def fetch(run_id, tag="batches"):
    """Raw results unchanged (results_raw*.jsonl) + one record per request (records.jsonl)."""
    c = client()
    d = rdir(run_id)
    suffix = "" if tag == "batches" else "_" + tag
    meta, recs = [], []
    with open(os.path.join(d, "results_raw%s.jsonl" % suffix), "w", encoding="utf-8", newline="\n") as raw:
        for e in json.load(open(os.path.join(d, "%s.json" % tag))):
            b = c.messages.batches.retrieve(e["id"])
            meta.append({"id": b.id, "created_at": iso(b.created_at), "ended_at": iso(b.ended_at),
                         "request_counts": b.request_counts.to_dict()})
            fetched_at = dt.datetime.now(dt.timezone.utc).isoformat()
            for r in c.messages.batches.results(e["id"]):
                raw.write(r.to_json(indent=None) + "\n")
                rec = {"custom_id": r.custom_id, "batch_id": b.id, "result_type": r.result.type,
                       "ok": r.result.type == "succeeded", "batch_created_at": iso(b.created_at),
                       "batch_ended_at": iso(b.ended_at), "fetched_at": fetched_at, "attempt": tag}
                if rec["ok"]:
                    m = r.result.message
                    rec.update(message_id=m.id, model=m.model, stop_reason=m.stop_reason,
                               content=[x.to_dict() for x in m.content], usage=m.usage.to_dict())
                else:
                    rec["error"] = r.result.to_dict()
                recs.append(rec)
    json.dump(meta, open(os.path.join(d, "%s_meta.json" % tag), "w"), indent=1)
    rpath = os.path.join(d, "records.jsonl")
    if tag == "batches":
        write_jsonl(rpath, recs)
    else:   # retry: replace only the retried requests, keep the first attempt in records_attempt1.jsonl
        old = jsonl(rpath)
        if not os.path.exists(os.path.join(d, "records_attempt1.jsonl")):
            shutil.copyfile(rpath, os.path.join(d, "records_attempt1.jsonl"))
        new = {r["custom_id"]: r for r in recs}
        write_jsonl(rpath, [new.get(r["custom_id"], r) for r in old])
    summarize(run_id)


def retry(run_id):
    d = rdir(run_id)
    if os.path.exists(os.path.join(d, "retry1.json")):
        print("retry already submitted once; no further retries")
        return
    recs = jsonl(os.path.join(d, "records.jsonl"))
    todo = {r["custom_id"] for r in recs if r["result_type"] in ("errored", "expired")}
    if not todo:
        print("nothing to retry")
        return
    rows = [r for r in jsonl(os.path.join(d, "requests.jsonl")) if r["custom_id"] in todo]
    write_jsonl(os.path.join(d, "retries.jsonl"), [{"custom_id": r["custom_id"],
                "first_result": next(x["result_type"] for x in recs if x["custom_id"] == r["custom_id"]),
                "submitted_at": dt.datetime.now(dt.timezone.utc).isoformat()} for r in rows])
    submit(run_id, rows, tag="retry1")


def cost(u):
    return ((u.get("input_tokens", 0) + CW * (u.get("cache_creation_input_tokens") or 0)
             + CR * (u.get("cache_read_input_tokens") or 0)) * P_IN + u.get("output_tokens", 0) * P_OUT) / 1e6


def summarize(run_id, write=False):
    d = rdir(run_id)
    recs = jsonl(os.path.join(d, "records.jsonl"))
    att = [recs]
    if os.path.exists(os.path.join(d, "records_attempt1.jsonl")):
        att = [jsonl(os.path.join(d, "records_attempt1.jsonl")), [r for r in recs if r.get("attempt") != "batches"]]
    from collections import Counter
    ok = [r for r in recs if r["ok"]]
    stops = Counter(r["stop_reason"] for r in ok)
    types = Counter(r["result_type"] for r in recs)
    models = Counter(r["model"] for r in ok)
    tot = Counter()
    billed = 0.0
    for a in att:                       # every billed attempt counts toward cost
        for r in a:
            if r["ok"]:
                u = r["usage"]
                billed += cost(u)
                for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
                    tot[k] += u.get(k) or 0
                tot["thinking_tokens"] += (u.get("output_tokens_details") or {}).get("thinking_tokens", 0) or 0

    def q(v):
        v = sorted(v)
        n = len(v)
        return {"median": v[n // 2], "q1": v[n // 4], "q3": v[(3 * n) // 4], "max": v[-1]} if v else None

    s = {"n_requests": len(recs), "result_types": dict(types), "stop_reasons": dict(stops),
         "models_returned": dict(models), "token_totals": dict(tot), "cost_usd": round(billed, 4),
         "cost_per_1000_events_usd": round(1000 * billed / len(recs), 4),
         "output_tokens": q([r["usage"]["output_tokens"] for r in ok]),
         "thinking_tokens": q([(r["usage"].get("output_tokens_details") or {}).get("thinking_tokens", 0) or 0 for r in ok]),
         "text_tokens_est": q([r["usage"]["output_tokens"] - ((r["usage"].get("output_tokens_details") or {}).get("thinking_tokens", 0) or 0) for r in ok])}
    meta = json.load(open(os.path.join(d, "batches_meta.json")))
    s["batch_wallclock_min"] = [round((dt.datetime.fromisoformat(m["ended_at"]) - dt.datetime.fromisoformat(m["created_at"])).total_seconds() / 60, 1) for m in meta if m["ended_at"]]
    print(json.dumps(s, indent=1))
    return s


def manifest(run_id):
    d = rdir(run_id)
    cfg = json.load(open(os.path.join(d, "config.json"), encoding="utf-8"))
    s = summarize(run_id)
    pr = json.load(open(os.path.join(d, "parse_report.json")))
    recs = jsonl(os.path.join(d, "records.jsonl"))
    m = {"config": cfg, "summary": s,
         "failures": {"not_succeeded": [r["custom_id"] for r in recs if not r["ok"]],
                      "max_tokens": [r["custom_id"] for r in recs if r["ok"] and r["stop_reason"] == "max_tokens"],
                      "refusal": [r["custom_id"] for r in recs if r["ok"] and r["stop_reason"] == "refusal"],
                      "unparseable_json": pr["unparseable_custom_ids"]},
         "retries": jsonl(os.path.join(d, "retries.jsonl")) if os.path.exists(os.path.join(d, "retries.jsonl")) else [],
         "batches": json.load(open(os.path.join(d, "batches_meta.json"))),
         "files_sha256": {f: sha(open(os.path.join(d, f), "rb").read()) for f in sorted(os.listdir(d))
                          if f.endswith((".jsonl", ".csv")) and os.path.isfile(os.path.join(d, f))}}
    json.dump(m, open(os.path.join(d, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("manifest ->", os.path.join(d, "manifest.json"))


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    {"build": build, "prove_parser": prove_parser, "parse": parse, "original_meta": original_meta,
     "submit": submit, "status": status, "wait": wait, "fetch": fetch, "retry": retry,
     "summary": summarize, "manifest": manifest}[cmd](*args)
