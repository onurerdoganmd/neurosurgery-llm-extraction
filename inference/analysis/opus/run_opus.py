# -*- coding: utf-8 -*-
"""Claude Opus 5.5 on 1000 consultation events — secondary analysis for the Haiku 5.5 extraction paper (2026-11-23).

User decisions (2026-11-23): effort medium; sample = IRR-240 events (239) + blinded-review events (100)
+ stratified random events (rest, to 1000); spending cap $30; ethics approval covers the same DEID texts.

Request bodies = the original B4 bodies (requests_B4.jsonl, byte-identical system prompt, schema and user
messages), except: model claude-opus-5-5, thinking {"type": "adaptive"} (Opus 5.5 cannot disable thinking),
output_config.effort "medium", max_tokens 16000. custom_id = the opaque index of the sensitivity runs
(data/raw/sensitivity/event_index.csv; local only). Parsing = the original rules (run_sensitivity.model_rows).

Local (no API):
    python analysis/opus/run_opus.py select     # -> data/raw/opus/sample_1000.csv + selection_report.md
    python analysis/opus/run_opus.py build      # -> runs/opus_pilot50/, runs/opus/ requests + config, validated
API (.venv_ai python; each step needs user approval):
    <venv> analysis/opus/run_opus.py submit opus_pilot50 | status | wait | fetch   (pilot, Batch API)
    <venv> analysis/opus/run_opus.py project            # cost projection for 1000 from the pilot; checks the cap
    <venv> analysis/opus/run_opus.py submit opus        # refuses unless the pilot projection <= CAP
    python analysis/opus/run_opus.py parse <run_id>     # -> model_<run_id>.csv (original model_b4.csv format)
This script never prints note text.
"""
import csv, json, os, random, sys
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
SENS = os.path.join(PROJECT, "analysis", "sensitivity", "run_sensitivity.py")
import importlib.util
_s = importlib.util.spec_from_file_location("rs", SENS); rs = importlib.util.module_from_spec(_s); _s.loader.exec_module(rs)

W = rs.WRITING_RAW
DATA = os.path.join(PROJECT, "data", "raw", "opus")
rs.RUNS = os.path.join(DATA, "runs")            # rs.rdir/submit/fetch/summarize now use the Opus folder
MODEL, EFFORT, MAX_TOK = "claude-opus-5-5", "medium", 16000
# Batch prices $/MTok, Claude Opus 5.5 (claude-api skill table, cached 2026-11-03): input 4, output 20, cache read 0.20;
# Batch API = 50%. Cache write 5m = 1.25x input; cache read = 0.05x input.
rs.P_IN, rs.P_OUT, rs.CW, rs.CR = 2.0, 10.0, 1.25, 0.05
CAP_USD = 30.0
SEED, PILOT_SEED, PILOT_N, N_TOTAL = 20261125, 20261126, 50, 1000
DEV = {"pilot", "holdout"}
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig")))


# ---------------------------------------------------------------- select (no API)
def select():
    ev = {r["case_id"]: r for r in rd(os.path.join(W, "events.csv"))}
    ann = [a for a in rd(os.path.join(W, "annotations.csv"))
           if a["annotator"] in ("A1", "A2", "A3", "A4") and not a["exclusion_reason"] and a["primary_category"]]
    scored = defaultdict(list)
    for a in ann: scored[a["case_id"]].append(a)
    assert len(scored) == 12549, len(scored)                       # 01_metrics scored set
    # IRR-240: 02_irr240 rule (drop events with any flagged label)
    lab = rd(os.path.join(W, "irr240", "irr240_labels.csv"))
    flagged = {r["case_id"] for r in lab if r["exclusion_reason"]}
    irr = sorted({r["case_id"] for r in rd(os.path.join(W, "irr240", "irr240_assignment.csv"))} - flagged, key=int)
    assert len(irr) == 239, len(irr)
    blind = sorted({r["case_id"] for r in rd(os.path.join(W, "blind_review", "blind_review_items.csv")) if r["sample"] == "T"}, key=int)
    assert len(blind) == 100, len(blind)
    purposive = set(irr) | set(blind)
    n_rand = N_TOTAL - len(purposive)
    # random component: scored events, not used for prompt development, not purposive; stratified by primary
    # category of the event's first annotation (lowest annotation_id), proportional allocation (largest remainder)
    pool = [c for c in scored if ev[c]["dev_set"] not in DEV and c not in purposive]
    cat = {c: min(scored[c], key=lambda a: int(a["annotation_id"]))["primary_category"] for c in pool}
    strata = defaultdict(list)
    for c in sorted(pool, key=int): strata[cat[c]].append(c)
    quota = {k: n_rand * len(v) / len(pool) for k, v in strata.items()}
    alloc = {k: int(q) for k, q in quota.items()}
    for k in sorted(quota, key=lambda k: (-(quota[k] - alloc[k]), k))[: n_rand - sum(alloc.values())]: alloc[k] += 1
    rnd = random.Random(SEED); rand = []
    for k in sorted(strata): rand += rnd.sample(strata[k], alloc[k])
    rows = []
    for c in sorted(purposive | set(rand), key=int):
        rows.append({"case_id": c, "hash_id": ev[c]["hash_id"], "in_irr": int(c in irr), "in_blind": int(c in blind),
                     "in_random": int(c in rand), "dev_set": ev[c]["dev_set"], "n_scored_annotations": len(scored.get(c, []))})
    assert len(rows) == N_TOTAL
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "sample_1000.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    L = ["# Opus 1000 — sample selection (%s)" % "2026-11-23", "", "`run_opus.py select`; no note text.", "",
         "| component | events |", "|---|---:|",
         "| IRR-240 (02_irr240 rule) | %d |" % len(irr), "| Blinded-review main sample (T) events | %d |" % len(blind),
         "| IRR ∩ blinded review | %d |" % len(set(irr) & set(blind)),
         "| Random, stratified (seed %d) | %d |" % (SEED, len(rand)), "| **Total** | **%d** |" % len(rows), "",
         "- Random pool: scored events (12,549) − pilot/holdout (prompt development) − purposive events = %d" % len(pool),
         "- Purposive events in dev sets: " + ", ".join("%s %d" % kv for kv in sorted(Counter(ev[c]["dev_set"] or "none" for c in purposive).items())),
         "- Purposive events outside the scored set: %d" % sum(c not in scored for c in purposive),
         "- Scored annotations in the sample: %d (random component %d)" % (sum(len(scored.get(c, [])) for c in [r["case_id"] for r in rows]), sum(len(scored[c]) for c in rand)), "",
         "| stratum (primary, first annotation) | pool | random sample |", "|---|---:|---:|"]
    for k in sorted(strata): L.append("| %s | %d | %d |" % (k, len(strata[k]), alloc[k]))
    open(os.path.join(DATA, "selection_report.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("\n".join(L))


# ---------------------------------------------------------------- build (no API)
def build():
    sample = rd(os.path.join(DATA, "sample_1000.csv"))
    cid_of = {h: c for c, h in rs.dict_index().items()}
    user_hash = {r["hash_id"]: r["user_message_sha256"] for r in rd(os.path.join(rs.DATA, "input_hashes.csv"))}
    orig = {r["custom_id"].split("_", 1)[1]: r for r in rs.jsonl(rs.ORIG_REQ)}
    H = json.load(open(os.path.join(rs.DATA, "original_hashes.json")))
    assert rs.sha(open(rs.ORIG_REQ, "rb").read()) == H["original_requests_file_sha256"], "requests_B4.jsonl changed"
    rows = []
    for s in sample:
        o = orig[s["hash_id"]]["params"]
        p = json.loads(json.dumps(o))
        p["model"] = MODEL; p["max_tokens"] = MAX_TOK; p["thinking"] = {"type": "adaptive"}
        p["output_config"] = {**o["output_config"], "effort": EFFORT}
        assert set(p) == set(o) and p["system"] == o["system"] and p["messages"] == o["messages"]
        assert p["output_config"]["format"] == o["output_config"]["format"]
        assert rs.sha(p["messages"][0]["content"]) == user_hash[s["hash_id"]]
        rows.append({"custom_id": cid_of[s["hash_id"]], "params": p})
    pr = random.Random(PILOT_SEED).sample(sorted(r["custom_id"] for r in rows), PILOT_N)
    for run_id, rr in (("opus", rows), ("opus_pilot50", [r for r in rows if r["custom_id"] in set(pr)])):
        d = rs.rdir(run_id); os.makedirs(d, exist_ok=True)
        if os.path.exists(os.path.join(d, "batches.json")):
            print(run_id, "already submitted; requests not rewritten"); continue
        rs.write_jsonl(os.path.join(d, "requests.jsonl"), rr)
        cfg = {"run_id": run_id, "built": "2026-11-23", "model": MODEL, "effort": EFFORT, "thinking": {"type": "adaptive"},
               "max_tokens": MAX_TOK, "n_events": len(rr), "api": "Message Batches",
               "differences_from_original_B4": ["model", "thinking", "output_config.effort", "max_tokens"],
               "system_prompt_sha256": rs.sha(rr[0]["params"]["system"][0]["text"]),
               "requests_sha256": rs.sha(open(os.path.join(d, "requests.jsonl"), "rb").read()),
               "pilot_seed": PILOT_SEED if run_id == "opus_pilot50" else None, "cap_usd": CAP_USD,
               "prices_batch_usd_per_mtok": {"input": rs.P_IN, "output": rs.P_OUT, "cache_write_x": rs.CW, "cache_read_x": rs.CR}}
        json.dump(cfg, open(os.path.join(d, "config.json"), "w", encoding="utf-8"), indent=1)
        print("%s: %d requests, %.1f MB" % (run_id, len(rr), os.path.getsize(os.path.join(d, "requests.jsonl")) / 1e6))
    assert cfg["system_prompt_sha256"] == H["system_prompt_sha256"]
    # pre-pilot estimate from the original Haiku usage of the same events (same prompt; Opus tokenizer may differ)
    m = {r["hash_id"]: r for r in rd(os.path.join(W, "model_b4.csv"))}
    u = [m[s["hash_id"]] for s in sample]
    inp = sum(int(x["input_tokens"]) for x in u); crd = sum(int(x["cache_read_tokens"]) for x in u)
    for label, think in (("thinking 500 tok/event", 500), ("thinking 1500 tok/event", 1500)):
        for cache in (True, False):
            out = sum(int(x["output_tokens"]) for x in u) + think * len(u)
            c = ((inp + (crd * rs.CR if cache else crd)) * rs.P_IN + out * rs.P_OUT) / 1e6
            print("estimate (%s, cache %s): $%.2f; x1.35 tokenizer: $%.2f" % (label, "hit" if cache else "miss", c, c * 1.35))


# ---------------------------------------------------------------- API wrappers
def project():
    s = rs.summarize("opus_pilot50")
    per = s["cost_usd"] / s["n_requests"]
    proj = per * N_TOTAL
    out = {"pilot_cost_usd": s["cost_usd"], "per_event_usd": round(per, 5), "projected_1000_usd": round(proj, 2),
           "cap_usd": CAP_USD, "within_cap": proj <= CAP_USD, "stop_reasons": s["stop_reasons"], "result_types": s["result_types"]}
    json.dump(out, open(os.path.join(DATA, "projection.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


def submit(run_id):
    if run_id == "opus":
        pj = os.path.join(DATA, "projection.json")
        assert os.path.exists(pj), "run the pilot and `project` first"
        p = json.load(open(pj)); assert p["within_cap"], "projected cost %.2f exceeds cap %.2f" % (p["projected_1000_usd"], CAP_USD)
    rs.submit(run_id)


if __name__ == "__main__":
    cmd, arg = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)
    {"select": select, "build": build, "project": project,
     "submit": lambda: submit(arg), "status": lambda: rs.status(arg), "wait": lambda: rs.wait(arg),
     "fetch": lambda: rs.fetch(arg), "parse": lambda: rs.parse(arg), "summary": lambda: rs.summarize(arg)}[cmd]()
