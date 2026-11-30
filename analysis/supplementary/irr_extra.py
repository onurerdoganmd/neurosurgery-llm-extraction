# RECONSTRUCTED FILE (see audit/CODE_PROVENANCE.md).
# Additional interrater-substudy analyses reported in the Results (Interrater Reliability Substudy):
#   1) events in which at least 3 (instead of all 4) annotators met the condition of a restricted outcome;
#   2) disposition agreement among the 3 relabeling annotators vs with the original annotator.
# The working copy (2026-11-23) was kept in a temporary folder that no longer exists. This text is the
# script exactly as recorded in the analysis session log; only this header was added.
# Usage: python irr_extra.py <work_dir>   (work_dir = folder with the original project layout; run_all.py passes it)
# It imports the functions and the seed of analysis/scripts/02_irr240.py from <work_dir>.
import csv, os, random, sys, importlib.util
from collections import Counter, defaultdict
from itertools import combinations
ROOT = sys.argv[1]
spec = importlib.util.spec_from_file_location("irr", os.path.join(ROOT, "analysis/scripts/02_irr240.py"))
I = importlib.util.module_from_spec(spec); spec.loader.exec_module(I)
HUM, disp, cohen, fleiss = I.HUM, I.disp, I.cohen, I.fleiss
labels = I.read("irr240", "irr240_labels.csv")
assign = {r["case_id"]: r for r in I.read("irr240", "irr240_assignment.csv")}
model = {r["hash_id"]: r for r in I.read("model_b4.csv")}
by_ev, hash_of = defaultdict(dict), {}
for r in labels:
    by_ev[r["case_id"]][r["annotator"]] = r; hash_of[r["case_id"]] = r["hash_id"]
dropped = {e for e, d in by_ev.items() if any(x["exclusion_reason"] for x in d.values())}
events = sorted((e for e in by_ev if e not in dropped and hash_of[e] in model and set(by_ev[e]) == set(HUM)), key=int)
print("events", len(events))
def M(e): mm = model[hash_of[e]]; return dict(mm, disposition=disp(mm["disposition"]))

# ---- 1) >=3 annotators meet the condition (all 4 labels kept as recorded)
R = [("disp_determinable", lambda r: disp(r["disposition"]) != "belirlenemez", lambda r: disp(r["disposition"])),
     ("gcs_exact", lambda r: r["gcs"] != "", lambda r: r["gcs"]),
     ("trauma_mechanism", lambda r: r["primary_category"] == "TRAUMA", lambda r: r["trauma_mechanism"] or "unknown")]
def boot(ev, fn, rnd):
    v = []
    for _ in range(I.N_BOOT):
        bs = [ev[rnd.randrange(len(ev))] for _ in ev]; x = fn(bs)
        if x == x: v.append(x)
    v.sort(); return v[int(.025*len(v))], v[int(.975*len(v))-1]
for key, filt, val in R:
    for thr in (4, 3):
        ev = [e for e in events if sum(filt(by_ev[e][a]) for a in HUM) >= thr]
        def s(evs):
            hh = [cohen([val(by_ev[e][a]) for e in evs], [val(by_ev[e][b]) for e in evs]) for a, b in combinations(HUM, 2)]
            hm = [cohen([val(by_ev[e][a]) for e in evs], [val(M(e)) for e in evs]) for a in HUM]
            return sum(hh)/6, sum(hm)/4
        hh, hm = s(ev); rnd = random.Random(I.SEED)
        lo, hi = boot(ev, lambda b: (lambda t: t[1]-t[0])(s(b)), rnd)
        fl = fleiss([[val(by_ev[e][a]) for a in HUM] for e in ev])
        print("%-18s >=%d n=%3d  HH %.3f  MH %.3f  diff %.3f (%.3f to %.3f)  Fleiss %.3f" % (key, thr, len(ev), hh, hm, hm-hh, lo, hi, fl))

# ---- 2) relabelers among themselves vs with original annotator (role-based, pooled pairs)
for name, filt in [("determinable (all 4)", lambda e: all(disp(by_ev[e][a]["disposition"]) != "belirlenemez" for a in HUM)),
                   ("4-class, all", lambda e: True)]:
    ev = [e for e in events if filt(e)]
    def pairs(evs):
        rr, orr = [], []
        for e in evs:
            o = assign[e]["owner"]; rel = [a for a in HUM if a != o]
            L = {a: disp(by_ev[e][a]["disposition"]) for a in HUM}
            rr += [(L[a], L[b]) for a, b in combinations(rel, 2)]
            orr += [(L[o], L[a]) for a in rel]
        k = lambda p: cohen([x for x, _ in p], [y for _, y in p])
        acc = lambda p: sum(x == y for x, y in p)/len(p)
        return k(rr), k(orr), acc(rr), acc(orr)
    krr, kor, arr, aor = pairs(ev); rnd = random.Random(I.SEED)
    lo, hi = boot(ev, lambda b: (lambda t: t[0]-t[1])(pairs(b)), rnd)
    print("DISP %-22s n=%d  relabel-relabel κ %.3f (%.1f%%)  original-relabel κ %.3f (%.1f%%)  diff RR-OR %.3f (%.3f to %.3f)" % (name, len(ev), krr, 100*arr, kor, 100*aor, krr-kor, lo, hi))
# raw 7-class use by relabelers
raw = Counter(by_ev[e][a]["disposition_raw"] for e in events for a in HUM if a != assign[e]["owner"])
print("relabel raw:", raw.most_common())
own = Counter(by_ev[e][assign[e]["owner"]]["disposition_raw"] for e in events); print("owner raw:", own.most_common())
