#!/usr/bin/env python3
"""Generate the synthetic demonstration dataset (entirely artificial; no study data are read or reproduced).

    python data/synthetic/make_synthetic.py

Only the public taxonomy (config/taxonomy.json) is used, so that codes are valid. All events, labels,
model outputs, ages, years and judgments are drawn from a pseudo-random generator (seed 7). The data are
designed to exercise every branch of the workflow (multiple annotations per event, a missing allocated
annotation, excluded annotations, missing model subcategory, undeterminable disposition, missing GCS,
trauma and nontrauma events, within- and between-family disagreements, a four-annotator substudy,
several model runs). They are NOT designed to resemble the study results.
"""
import csv, json, os, random, sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
TAX = json.load(open(os.path.join(REPO, "config", "taxonomy.json"), encoding="utf-8"))
FAM = json.load(open(os.path.join(REPO, "config", "overlap_families.json"), encoding="utf-8"))["code_to_family"]
R = random.Random(7)
N_EV = 400
ANN = ["A1", "A2", "A3", "A4"]
USER = {"A1": "user_a", "A2": "user_b", "A3": "user_c", "A4": "user_d", "A5": "user_e"}
PRIM = [p["code"] for p in TAX["primary_categories"]]
SUBS = {p["code"]: [s["code"] for s in p["subcategories"]] for p in TAX["primary_categories"]}
W_PRIM = [40, 14, 15, 4, 12, 2, 1, 2, 1, 9]
DISP = ["discharge", "admission", "surgery", "belirlenemez"]
MECH = ["fall", "traffic", "assault", "sport", "work", "gunshot", "other", "unknown"]


def w(path, header, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        x = csv.writer(f); x.writerow(header); x.writerows(rows)


def label():
    p = R.choices(PRIM, W_PRIM)[0]
    s = R.choice(SUBS[p])
    d = R.choices(DISP, [45, 31, 5, 19])[0]
    g = "" if R.random() < 0.2 else str(R.choices([15, 14, 13, 11, 9, 7, 3], [60, 6, 3, 3, 2, 2, 4])[0])
    m = R.choices(MECH, [57, 27, 5, 0.5, 0.5, 1, 6, 3])[0] if p == "TRAUMA" else ""
    return dict(primary_category=p, subcategory=s, confidence=R.choices("HML", [89, 5, 6])[0], disposition=d, gcs=g,
                trauma_mechanism=m)


def perturb(lab, p_prim=0.1, p_sub=0.25):
    """Model-like output: a noisy copy of a label (rates arbitrary, not calibrated to the study)."""
    o = dict(lab)
    if R.random() < p_prim:
        o["primary_category"] = R.choice(PRIM); o["subcategory"] = R.choice(SUBS[o["primary_category"]])
    elif R.random() < p_sub:
        fam = FAM.get(o["subcategory"])
        same = [c for c, f in FAM.items() if f == fam and c != o["subcategory"]] if fam else []
        o["subcategory"] = R.choice(same) if same and R.random() < 0.5 else R.choice(SUBS[o["primary_category"]])
    if R.random() < 0.03:
        o["subcategory"] = ""                                  # missing model subcategory
    if R.random() < 0.2:
        o["disposition"] = R.choice(DISP)
    if R.random() < 0.06:
        o["gcs"] = ""                                          # missing GCS in model output
    o["trauma_mechanism"] = (o["trauma_mechanism"] or "unknown") if o["primary_category"] == "TRAUMA" else ""
    if o["primary_category"] == "TRAUMA" and R.random() < 0.15:
        o["trauma_mechanism"] = R.choice(MECH)
    o["confidence"] = R.choice("HHHHM")
    return o


def main():
    raw = os.path.join(HERE, "raw")
    # taxonomy (public, Multimedia Appendix 2), written in the original CSV layout
    w(os.path.join(raw, "taxonomy.csv"), ["primary_code", "primary_label", "primary_description", "subcategory_code", "subcategory_label"],
      [[p["code"], p["label"], p["description"], "", ""] for p in TAX["primary_categories"]] +
      [[p["code"], "", "", s["code"], s["label"]] for p in TAX["primary_categories"] for s in p["subcategories"]])
    # events
    dev = ["pilot"] * 25 + ["holdout"] * 25 + ["validation"] * 25 + [""] * (N_EV - 75)
    R.shuffle(dev)
    events = []
    for i in range(1, N_EV + 1):
        events.append([i, "SYN%05d" % i, R.choice(range(2019, 2026)), R.randint(0, 95),
                       R.choices(["red", "yellow", "green", "unknown"], [62, 32, 3, 3])[0], R.randint(1, 9), 0, dev[i - 1]])
    alloc = {e[0]: ANN[(e[0] - 1) % 4] for e in events}
    # annotations
    ann, aid, truth = [], 1, {}
    def add(cid, a, lab, excl=""):
        nonlocal aid
        ann.append([aid, cid, "SYN%05d" % cid, a, USER[a], lab["primary_category"], lab["subcategory"], lab["confidence"],
                    "" if lab["disposition"] == "belirlenemez" and R.random() < 0.5 else ("unknown" if lab["disposition"] == "belirlenemez" else lab["disposition"]),
                    lab["disposition"], lab["gcs"], lab["gcs"], lab["trauma_mechanism"], lab["trauma_mechanism"], excl, 0])
        aid += 1
    for e in events[:N_EV - 2]:
        cid = e[0]; lab = label(); truth[cid] = lab
        if cid % 97 == 0:                                       # allocated annotator has no annotation -> earliest rule
            others = [a for a in ANN if a != alloc[cid]]
            add(cid, others[0], lab); add(cid, others[1], perturb(lab, 0.05, 0.2))
            continue
        add(cid, alloc[cid], lab)
        if cid % 23 == 0:                                       # extra annotation by another annotator
            add(cid, R.choice([a for a in ANN if a != alloc[cid]]), perturb(lab, 0.05, 0.2))
        if cid % 61 == 0:                                       # excluded annotation (treatment refusal)
            ann[-1][14] = "tedavi_red"
        if cid % 89 == 0:                                       # excluded annotation (annotator flag)
            add(cid, R.choice(ANN), lab, "disla")
    for e in events[N_EV - 2:]:                                 # events labeled only by an annotator outside the study
        lab = label(); truth[e[0]] = lab; add(e[0], "A5", lab)
    cnt = {}
    for a in ann:
        cnt[a[1]] = cnt.get(a[1], 0) + 1
    for a in ann:
        a[15] = int(cnt[a[1]] > 1)
    for e in events:
        e[6] = cnt.get(e[0], 0)
    w(os.path.join(raw, "events.csv"), ["case_id", "hash_id", "year", "age", "triage_area", "n_notes", "n_annotations", "dev_set"], events)
    w(os.path.join(raw, "annotations.csv"), ["annotation_id", "case_id", "hash_id", "annotator", "annotator_username", "primary_category",
      "subcategory", "confidence", "disposition_raw", "disposition", "gcs_raw", "gcs", "trauma_mechanism_raw", "trauma_mechanism",
      "exclusion_reason", "multi_annotator"], ann)
    # model runs: original + 2 repeats + reasoning (+ Opus on a subsample)
    MH = ["case_id", "hash_id", "primary_category", "subcategory", "confidence", "disposition_raw", "disposition", "gcs",
          "trauma_mechanism_raw", "trauma_mechanism", "reasoning", "stop_reason", "model", "input_tokens", "output_tokens",
          "cache_read_tokens", "cache_creation_tokens"]
    def run(model, ids, p=0.1):
        out = []
        for cid in ids:
            o = perturb(truth[cid], p, 0.3)
            out.append([cid, "SYN%05d" % cid, o["primary_category"], o["subcategory"], o["confidence"],
                        "unknown" if o["disposition"] == "belirlenemez" else o["disposition"], o["disposition"], o["gcs"],
                        o["trauma_mechanism"], o["trauma_mechanism"], "synthetic", "end_turn", model, 900, 150, 3000, 0])
        return out
    ids = [e[0] for e in events]
    w(os.path.join(raw, "model_b4.csv"), MH, run("claude-haiku-5-5", ids))
    os.makedirs(os.path.join(raw, "model_run"), exist_ok=True)
    with open(os.path.join(raw, "model_run", "responses_B4.jsonl"), "w", encoding="utf-8") as f:
        for cid in ids:
            f.write(json.dumps({"custom_id": "e%05d" % cid, "usage": {"input_tokens": 900, "cache_creation_input_tokens": 0,
                                                                    "cache_read_input_tokens": 3000, "output_tokens": 150}}) + "\n")
    for r in ("rep2", "rep3", "thinking"):
        d = os.path.join(HERE, "sensitivity", "runs", r)
        w(os.path.join(d, "model_%s.csv" % r), MH, run("claude-haiku-5-5", ids, 0.08 if r == "thinking" else 0.1))
        tt = {"input_tokens": 900 * N_EV, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 3000 * N_EV,
              "output_tokens": 150 * N_EV * (3 if r == "thinking" else 1), "thinking_tokens": 300 * N_EV if r == "thinking" else 0}
        json.dump({"config": {"run_id": r, "synthetic": True}, "summary": {"n_requests": N_EV, "token_totals": tt, "cost_usd": 0.0,
                   "cost_per_1000_events_usd": 0.0}, "failures": [], "retries": [], "batches": [], "files_sha256": {}},
                  open(os.path.join(d, "manifest.json"), "w", encoding="utf-8"), indent=1)
    # interrater substudy: 40 events labeled by one annotator only, 10 per owner, relabeled by the other 3
    single = {}
    for a in ann:
        single.setdefault(a[1], []).append(a)
    pool = [cid for cid, rs in single.items() if len(rs) == 1 and rs[0][3] in ANN and not rs[0][14]]
    R.shuffle(pool)
    irr, owners = [], {a: 0 for a in ANN}
    for cid in pool:
        o = single[cid][0][3]
        if owners[o] < 10:
            irr.append(cid); owners[o] += 1
    w(os.path.join(raw, "irr240", "irr240_assignment.csv"), ["case_id", "hash_id", "owner", "stratum_category", "raters"],
      [[cid, "SYN%05d" % cid, single[cid][0][3], single[cid][0][5], ";".join(a for a in ANN if a != single[cid][0][3])] for cid in irr])
    lab_rows, k = [], 0
    for cid in irr:
        first = single[cid][0]
        lab_rows.append([cid, "SYN%05d" % cid, first[3], "first_annotation", first[0], "", first[5], first[6], first[7], first[8],
                         first[9], first[10], first[11], first[12], first[13], "", ""])
        for a in ANN:
            if a == first[3]:
                continue
            k += 1
            o = perturb(truth[cid], 0.03, 0.12)
            excl = "tedavi_red" if (cid == irr[0] and a == [x for x in ANN if x != first[3]][0]) else ""
            lab_rows.append([cid, "SYN%05d" % cid, a, "irr240_blind", "", k, o["primary_category"], o["subcategory"], o["confidence"],
                             o["disposition"], o["disposition"], o["gcs"], o["gcs"], o["trauma_mechanism"], o["trauma_mechanism"], excl,
                             "2026-01-01T00:00:00"])
    w(os.path.join(raw, "irr240", "irr240_labels.csv"), ["case_id", "hash_id", "annotator", "source", "annotation_id", "irr_order",
      "primary_category", "subcategory", "confidence", "disposition_raw", "disposition", "gcs_raw", "gcs", "trauma_mechanism_raw",
      "trauma_mechanism", "exclusion_reason", "labeled_at"], lab_rows)
    # blinded review items: synthetic disagreements with synthetic consensus judgments
    model = {r[0]: r for r in run("claude-haiku-5-5", ids)}
    items, n = [], 0
    mrows = list(csv.reader(open(os.path.join(raw, "model_b4.csv"), encoding="utf-8")))[1:]
    mo = {int(r[0]): r for r in mrows}
    for a in ann:
        if a[3] in ("A2", "A3", "A4") and not a[14] and mo[a[1]][3] and mo[a[1]][3] != a[6] and n < 30:
            hs, ms = a[6], mo[a[1]][3]
            st = "aile" if FAM.get(hs) and FAM.get(hs) == FAM.get(ms) else ("ana" if hs.split("_")[0] == ms.split("_")[0] else "capraz")
            n += 1
            fin = R.choices(["both", "human", "model", "neither"], [5, 2, 2, 1])[0]
            ov = int(n <= 10)                                   # synthetic double-read items (exercise the reader-agreement code)
            r1 = fin if ov else ""
            r2 = (fin if R.random() < 0.6 else R.choice(["both", "human", "model"])) if ov else ""
            r2b = fin if ov and r2 != r1 else ""
            items.append(["T%03d" % n, "T", st, a[1], a[0], a[3], hs, ms, R.choice([1, 2]), 1, ov, ov, r1, r2, r2b, "",
                          fin, "joint_review"])
    w(os.path.join(raw, "blind_review", "blind_review_items.csv"), ["item", "sample", "stratum", "case_id", "annotation_id", "annotator",
      "human_sub", "model_sub", "human_is_code", "read_R1", "read_R2", "overlap", "R1_round1", "R2_round1", "R2_round2", "R2_remaining",
      "final", "final_source"], items)
    # Opus subsample: substudy events, blinded-review events, and 60 random scored events
    blind_ids = sorted({int(i[3]) for i in items})
    rest = [cid for cid in ids if cid not in irr and cid not in blind_ids and cid <= N_EV - 2]
    rnd = sorted(R.sample(rest, 60))
    sample = sorted(set(irr) | set(blind_ids) | set(rnd))
    evd = {e[0]: e for e in events}
    d = os.path.join(HERE, "opus")
    w(os.path.join(d, "sample_1000.csv"), ["case_id", "hash_id", "in_irr", "in_blind", "in_random", "dev_set", "n_scored_annotations"],
      [[cid, "SYN%05d" % cid, int(cid in irr), int(cid in blind_ids), int(cid in rnd), evd[cid][7], cnt.get(cid, 0)] for cid in sample])
    w(os.path.join(d, "runs", "opus", "model_opus.csv"), MH, run("claude-opus-5-5", sample, 0.09))
    # minimal annotation database (only the tables and columns read by 00_primary_annotation.py)
    db = os.path.join(HERE, "annotation.db")
    if os.path.exists(db):
        os.remove(db)
    c = sqlite3.connect(db)
    c.execute("create table users (id integer primary key, username text)")
    c.execute("create table cases (id integer primary key, hash_id text)")
    c.execute("create table case_assignments (id integer primary key, case_id integer, user_id integer)")
    c.execute("create table annotations (id integer primary key, created_at text)")
    uid = {u: i for i, u in enumerate(USER.values(), 1)}
    c.executemany("insert into users values (?, ?)", [(i, u) for u, i in uid.items()])
    c.executemany("insert into cases values (?, ?)", [(e[0], e[1]) for e in events])
    c.executemany("insert into case_assignments (case_id, user_id) values (?, ?)", [(e[0], uid[USER[alloc[e[0]]]]) for e in events])
    c.executemany("insert into annotations values (?, ?)", [(a[0], "2026-%02d-%02dT10:00:00" % (1 + a[0] % 12, 1 + a[0] % 28)) for a in ann])
    c.commit(); c.close()
    print("synthetic events", N_EV, "annotations", len(ann), "substudy events", len(irr), "review items", len(items), "opus events", len(sample))


if __name__ == "__main__":
    main()
