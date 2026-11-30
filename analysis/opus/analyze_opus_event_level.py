# -*- coding: utf-8 -*-
# EVENT-LEVEL variant of analyze_opus.py (2026-11-25): the random component uses the single reference annotation
# per event (data/derived/primary_annotation.csv). Reconstructed for this repository from analyze_opus.py and the
# patch recorded in the analysis session of 2026-11-25 (the working copy was in a temporary folder that no longer exists).
"""Analyses A, B, C of analysis/opus/ANALYSIS_PLAN.md (frozen 2026-11-23) — standard library only.

    python analysis/opus/analyze_opus.py

Inputs : data/raw/opus/runs/opus/model_opus.csv (run_opus.py parse opus), data/raw/opus/sample_1000.csv,
         writing folder data/raw (annotations, events, model_b4.csv, irr240, blind_review_items.csv),
         data/raw/sensitivity/runs/{rep2,rep3,thinking}/model_*.csv
Task definitions are loaded from the writing folder scripts (01_metrics.TASKS, 02_irr240.TASKS/stats), not rewritten.
Output : data/raw/opus/outputs/opus_results.md + .json  (no note text)
"""
import csv, json, os, random, sys
from collections import Counter, defaultdict
from itertools import combinations
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); PROJECT = os.path.dirname(os.path.dirname(HERE))
WS = os.environ["STUDY_WORK_DIR"]; W = os.path.join(WS, "data", "raw")
DATA = os.environ["OPUS_DATA_DIR"]; SENS = os.environ["SENSITIVITY_RUNS_DIR"]
OUT = os.environ.get("OPUS_OUTPUT_DIR", os.path.join(WS, "analysis", "outputs", "opus_event_level")); NB, SEED = 2000, 20261123
import importlib.util
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
M01 = load("m01", os.path.join(WS, "analysis", "scripts", "01_metrics.py"))
M02 = load("m02", os.path.join(WS, "analysis", "scripts", "02_irr240.py"))
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig")))
PRIM = {r["annotation_id"] for r in rd(os.path.join(WS, "data", "derived", "primary_annotation.csv"))}
MODELS = {"opus": os.path.join(DATA, "runs", "opus", "model_opus.csv"), "haiku": os.path.join(W, "model_b4.csv"),
          "rep2": os.path.join(SENS, "rep2", "model_rep2.csv"), "rep3": os.path.join(SENS, "rep3", "model_rep3.csv"),
          "thinking": os.path.join(SENS, "thinking", "model_thinking.csv")}
MOD = {k: {r["hash_id"]: r for r in rd(p)} for k, p in MODELS.items()}
sample = rd(os.path.join(DATA, "sample_1000.csv")); S = {r["case_id"]: r for r in sample}
ev = {r["case_id"]: r for r in rd(os.path.join(W, "events.csv"))}
DEV = {"pilot", "holdout"}
J, L = {}, ["# Opus 5.5 vs Haiku 5.5 — analyses A, B, C (plan frozen 2026-11-23)", "",
            "`analysis/opus/analyze_opus.py`; event-level percentile bootstrap, %d replicates, seed %d. No note text." % (NB, SEED), ""]
def pct(x): return "%.1f" % (100 * x)
def ci(v):
    v = sorted(x for x in v if x == x); return v[int(.025 * len(v))], v[int(.975 * len(v)) - 1]

# ---------------------------------------------------------------- A. random component
ann = [a for a in rd(os.path.join(W, "annotations.csv")) if a["annotator"] in M01.ANNOTATORS and not a["exclusion_reason"]
       and a["primary_category"] and a["case_id"] in S and S[a["case_id"]]["in_random"] == "1"
       and a["annotation_id"] in PRIM]
def row(a, k):
    mm = MOD[k][a["hash_id"]]
    return {"h_primary": a["primary_category"], "h_sub": a["subcategory"], "h_disp": a["disposition"], "h_gcs": a["gcs"],
            "h_mech": a["trauma_mechanism"], "m_primary": mm["primary_category"], "m_sub": mm["subcategory"],
            "m_disp": mm["disposition"], "m_gcs": mm["gcs"], "m_mech": mm["trauma_mechanism"]}
R = {k: [row(a, k) for a in ann] for k in MODELS}
evs = sorted({a["case_id"] for a in ann}, key=int); idx = defaultdict(list)
for i, a in enumerate(ann): idx[a["case_id"]].append(i)
L += ["## A. Random component (%d events, %d scored annotations)" % (len(evs), len(ann)), "",
      "| outcome | n | Opus acc | Haiku acc | Δ acc (95% CI) | Opus κ | Haiku κ | Δ κ (95% CI) | Opus✓Haiku✗ / Opus✗Haiku✓ | Haiku 3-run acc range | Haiku thinking acc |",
      "|---|---:|---|---|---|---|---|---|---|---|---|"]
J["A"] = {}
rnd = random.Random(SEED)
boot_ev = [[evs[rnd.randrange(len(evs))] for _ in evs] for _ in range(NB)]
for name, key, filt, hv, mv, mets in M01.TASKS:
    sel = [i for i, r in enumerate(R["opus"]) if filt(r)]
    pr = {k: [(hv(R[k][i]), mv(R[k][i])) for i in sel] for k in MODELS}
    acc = {k: M01.acc(v) for k, v in pr.items()}; kap = {k: M01.kappa(v) for k, v in pr.items()} if "kappa" in mets else {}
    pos = defaultdict(list)
    for j, i in enumerate(sel): pos[ann[i]["case_id"]].append(j)
    da, dk = [], []
    for b in boot_ev:
        jj = [j for e in b for j in pos.get(e, [])]
        if not jj: continue
        po, ph = [pr["opus"][j] for j in jj], [pr["haiku"][j] for j in jj]
        da.append(M01.acc(po) - M01.acc(ph))
        if kap: dk.append(M01.kappa(po) - M01.kappa(ph))
    oh = sum(o[0] == o[1] and h[0] != h[1] for o, h in zip(pr["opus"], pr["haiku"]))
    ho = sum(o[0] != o[1] and h[0] == h[1] for o, h in zip(pr["opus"], pr["haiku"]))
    rng = [acc[k] for k in ("haiku", "rep2", "rep3")]
    J["A"][key] = {"n": len(sel), "acc": acc, "kappa": kap, "d_acc": acc["opus"] - acc["haiku"], "d_acc_ci": ci(da),
                   "d_kappa": (kap["opus"] - kap["haiku"]) if kap else None, "d_kappa_ci": ci(dk) if kap else None,
                   "opus_only_right": oh, "haiku_only_right": ho}
    a0, a1 = ci(da)
    ks = ("%.3f | %.3f | %+.3f (%+.3f to %+.3f)" % (kap["opus"], kap["haiku"], kap["opus"] - kap["haiku"], *ci(dk))) if kap else "— | — | —"
    L.append("| %s | %d | %s | %s | %+.1f (%+.1f to %+.1f) | %s | %d / %d | %s–%s | %s |" % (
        name, len(sel), pct(acc["opus"]), pct(acc["haiku"]), 100 * (acc["opus"] - acc["haiku"]), 100 * a0, 100 * a1, ks,
        oh, ho, pct(min(rng)), pct(max(rng)), pct(acc["thinking"])))
L.append("")

# ---------------------------------------------------------------- B. IRR events
def irr(exclude_dev=False):
    labels = M02.read("irr240", "irr240_labels.csv")
    by_ev, hash_of = defaultdict(dict), {}
    for r in labels: by_ev[r["case_id"]][r["annotator"]] = r; hash_of[r["case_id"]] = r["hash_id"]
    dropped = {e for e, d in by_ev.items() if any(x["exclusion_reason"] for x in d.values())}
    events = sorted((e for e in by_ev if e not in dropped and set(by_ev[e]) == set(M02.HUM)
                     and not (exclude_dev and ev[e]["dev_set"] in DEV)), key=int)
    out = {}
    for name, key, filt, val in M02.TASKS:
        evl = [e for e in events if all(filt(by_ev[e][a]) for a in M02.HUM)]
        H = {e: {a: val(by_ev[e][a]) for a in M02.HUM} for e in evl}
        Mx = {k: {e: val(dict(MOD[k][hash_of[e]], disposition=M02.disp(MOD[k][hash_of[e]]["disposition"]))) for e in evl} for k in ("opus", "haiku")}
        so, sh = M02.stats(evl, H, Mx["opus"]), M02.stats(evl, H, Mx["haiku"])
        rnd2 = random.Random(SEED); b1, b2 = [], []
        for _ in range(NB):
            bs = [evl[rnd2.randrange(len(evl))] for _ in evl]
            Hb = {i: H[e] for i, e in enumerate(bs)}; ii = list(range(len(bs)))
            o = M02.stats(ii, Hb, {i: Mx["opus"][e] for i, e in enumerate(bs)})
            h = M02.stats(ii, Hb, {i: Mx["haiku"][e] for i, e in enumerate(bs)})
            if o["mean_hm"] == o["mean_hm"] and o["light_hh"] == o["light_hh"]: b1.append(o["mean_hm"] - o["light_hh"])
            if o["mean_hm"] == o["mean_hm"] and h["mean_hm"] == h["mean_hm"]: b2.append(o["mean_hm"] - h["mean_hm"])
        out[key] = {"name": name, "n": len(evl), "light_hh": so["light_hh"], "opus_hm": so["mean_hm"], "haiku_hm": sh["mean_hm"],
                    "opus_minus_hh": so["mean_hm"] - so["light_hh"], "opus_minus_hh_ci": ci(b1),
                    "opus_minus_haiku": so["mean_hm"] - sh["mean_hm"], "opus_minus_haiku_ci": ci(b2),
                    "haiku_minus_hh": sh["mean_hm"] - so["light_hh"]}
    return out
def irr_table(B, title):
    L.extend(["## " + title, "", "| outcome | events | annotator–annotator κ | Opus–annotator κ | Haiku–annotator κ | Opus − annotators (95% CI) | Haiku − annotators | Opus − Haiku (95% CI) |",
              "|---|---:|---|---|---|---|---|---|"])
    for k, x in B.items():
        if k == "disp_4class" or k == "gcs_presence_exact": continue
        L.append("| %s | %d | %.3f | %.3f | %.3f | %+.3f (%+.3f to %+.3f) | %+.3f | %+.3f (%+.3f to %+.3f) |" % (
            x["name"], x["n"], x["light_hh"], x["opus_hm"], x["haiku_hm"], x["opus_minus_hh"], *x["opus_minus_hh_ci"],
            x["haiku_minus_hh"], x["opus_minus_haiku"], *x["opus_minus_haiku_ci"]))
    L.append("")
J["B"] = irr(); irr_table(J["B"], "B. IRR events — model vs annotator agreement (02_irr240 rules)")

# ---------------------------------------------------------------- C. blinded review items
def blind(exclude_dev=False):
    items = [r for r in rd(os.path.join(W, "blind_review", "blind_review_items.csv")) if r["sample"] == "T"
             and not (exclude_dev and ev[r["case_id"]]["dev_set"] in DEV)]
    res = []
    for r in items:
        nz = lambda x: "" if x.startswith("(bo") else x     # "(boş)" = no subcategory returned
        o = MOD["opus"][ev[r["case_id"]]["hash_id"]]["subcategory"]
        if o == nz(r["human_sub"]): ch, ok = "annotator code", r["final"] in ("both", "human")
        elif o == nz(r["model_sub"]): ch, ok = "Haiku code", r["final"] in ("both", "model")
        else: ch, ok = "other code", None
        res.append((r["stratum"], ch, ok))
    return res
def blind_table(res, title):
    n = len(res); c = Counter(ch for _, ch, _ in res)
    L.extend(["## " + title, "", "| Opus chose | n | judged defensible | judged not supported |", "|---|---:|---:|---:|"])
    for ch in ("annotator code", "Haiku code", "other code"):
        sub = [ok for _, x, ok in res if x == ch]
        L.append("| %s | %d | %s | %s |" % (ch, len(sub), sum(1 for o in sub if o) if ch != "other code" else "not reviewed",
                                            sum(1 for o in sub if o is False) if ch != "other code" else "not reviewed"))
    L.append("| total | %d | %d | %d |" % (n, sum(1 for *_, o in res if o), sum(1 for *_, o in res if o is False)))
    L.append(""); L.append("By disagreement type (Opus chose annotator / Haiku / other; defensible):")
    for s in ("aile", "ana", "capraz"):
        sub = [x for x in res if x[0] == s]; cc = Counter(x[1] for x in sub)
        L.append("- %s (n=%d): annotator %d, Haiku %d, other %d; defensible %d" % (s, len(sub), cc["annotator code"], cc["Haiku code"], cc["other code"], sum(1 for x in sub if x[2])))
    L.append("")
    return {"n": n, "choice": dict(c), "defensible": sum(1 for *_, o in res if o), "not_supported": sum(1 for *_, o in res if o is False)}
J["C"] = blind_table(blind(), "C. Blinded-review disagreements (n=100) — which code Opus chose")

# ---------------------------------------------------------------- sensitivity (plan): B and C without pilot/holdout events
J["B_nodev"] = irr(True); irr_table(J["B_nodev"], "Sensitivity — B without pilot/holdout events")
J["C_nodev"] = blind_table(blind(True), "Sensitivity — C without pilot/holdout events")

# ---------------------------------------------------------------- operational
ops = json.load(open(os.path.join(DATA, "runs", "opus", "summary.json"))) if os.path.exists(os.path.join(DATA, "runs", "opus", "summary.json")) else None
hs = [MOD["haiku"][r["hash_id"]] for r in sample]
hcost = sum((int(x["input_tokens"]) + 1.25 * int(x["cache_creation_tokens"]) + 0.1 * int(x["cache_read_tokens"])) * 0.05 + int(x["output_tokens"]) * 0.25 for x in hs) / 1e6
J["haiku_cost_same_1000_usd"] = round(hcost, 4)
L += ["## Operational", "", "- Haiku B4 cost of the same 1000 events (batch prices): $%.3f" % hcost, "- Opus: see run summary (`run_opus.py summary opus`).", ""]
os.makedirs(OUT, exist_ok=True)
json.dump(J, open(os.path.join(OUT, "opus_results.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
open(os.path.join(OUT, "opus_results.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
print("\n".join(L))
