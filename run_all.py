#!/usr/bin/env python3
"""Run the statistical workflow of the study (no model inference, no network access).

    python run_all.py --synthetic
    python run_all.py --data-dir /path/to/restricted_data --output-dir /path/outside/repository

The analysis scripts are run as they were written for the study. They expect the folder layout
of the original analysis project (data/raw, data/derived, analysis/outputs, manuscript/tables,
manuscript/figures). This runner therefore builds a work directory with that layout inside the
output directory, copies the analysis scripts and the required input files into it, and runs the
scripts in their original order. Inputs are only read; nothing is sent to any external service.

Expected layout of --data-dir (see data/DATA_DICTIONARY.md):

    raw/annotations.csv, raw/model_b4.csv, raw/events.csv, raw/taxonomy.csv
    raw/irr240/irr240_labels.csv, raw/irr240/irr240_assignment.csv
    raw/blind_review/blind_review_items.csv
    raw/model_run/responses_B4.jsonl          token counts of the original run (usage fields only)
    annotation.db                             SQLite tables users, cases, case_assignments, annotations
    annotator_alias.json                      optional {"old_username": "username"}
    sensitivity/runs/<run>/model_<run>.csv and manifest.json, for run in rep2, rep3, thinking
    opus/sample_1000.csv, opus/runs/opus/model_opus.csv (opus/runs/opus/summary.json optional)
    aggregate/s7_substudy_from_bundle_20261122.csv   optional; defaults to data/aggregate/ in this repository
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.abspath(__file__))
RAW_FILES = ["annotations.csv", "model_b4.csv", "events.csv", "taxonomy.csv",
             os.path.join("irr240", "irr240_labels.csv"), os.path.join("irr240", "irr240_assignment.csv"),
             os.path.join("blind_review", "blind_review_items.csv")]
STEPS = ["00", "01", "02", "irr_extra", "03", "04", "06", "07", "sensitivity", "reasoning_counts", "opus", "opus_extra", "05", "08"]
# printed-only analyses (analysis/supplementary/): their standard output is saved to analysis/outputs/<step>.txt
PRINTED = {"irr_extra": "irr_extra.py", "reasoning_counts": "reasoning_counts.py", "opus_extra": "opus_extra.py"}
SCRIPT = {"00": "00_primary_annotation.py", "01": "01_metrics.py", "02": "02_irr240.py", "03": "03_secondary.py",
          "04": "04_results_extras.py", "05": "05_tables_figures.py", "06": "06_subcategory_deep.py",
          "07": "07_blind_review.py", "08": "08_supplementary_tables.py"}


def need(path, what):
    if not os.path.exists(path):
        sys.exit("missing input (%s): %s" % (what, path))
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--synthetic", action="store_true", help="run on the synthetic demonstration data in data/synthetic/")
    g.add_argument("--data-dir", help="folder with the restricted study data (layout above)")
    ap.add_argument("--output-dir", help="output folder (default: outputs/synthetic_demo or outputs/study)")
    ap.add_argument("--steps", default=",".join(STEPS), help="comma-separated subset of: " + ",".join(STEPS))
    ap.add_argument("--python", default=sys.executable, help="Python interpreter for the scripts")
    ap.add_argument("--annotation-db", help="override: annotation database (default <data-dir>/annotation.db)")
    ap.add_argument("--alias-json", help="override: annotator alias file (default <data-dir>/annotator_alias.json)")
    ap.add_argument("--sensitivity-dir", help="override: repeat/reasoning run folder (default <data-dir>/sensitivity)")
    ap.add_argument("--opus-dir", help="override: Opus run folder (default <data-dir>/opus)")
    a = ap.parse_args()

    data = os.path.join(REPO, "data", "synthetic") if a.synthetic else os.path.abspath(a.data_dir)
    out = os.path.abspath(a.output_dir or os.path.join(REPO, "outputs", "synthetic_demo" if a.synthetic else "study"))
    work = os.path.join(out, "work")
    steps = [s.strip() for s in a.steps.split(",") if s.strip()]
    for s in steps:
        if s not in STEPS:
            sys.exit("unknown step: " + s)

    raw_in = os.path.join(data, "raw")
    for f in RAW_FILES:
        need(os.path.join(raw_in, f), "raw input")
    s7 = os.path.join(data, "aggregate", "s7_substudy_from_bundle_20261122.csv")
    if not os.path.exists(s7):
        s7 = os.path.join(REPO, "data", "aggregate", "s7_substudy_from_bundle_20261122.csv")

    # work directory with the original project layout
    if os.path.exists(work) and "00" in steps:
        shutil.rmtree(work)
    for d in (("data", "raw", "irr240"), ("data", "raw", "blind_review"), ("data", "derived"), ("analysis", "outputs"),
              ("manuscript", "tables", "supplementary"), ("manuscript", "figures")):
        os.makedirs(os.path.join(work, *d), exist_ok=True)
    shutil.copytree(os.path.join(REPO, "analysis", "scripts"), os.path.join(work, "analysis", "scripts"), dirs_exist_ok=True)
    for f in RAW_FILES:
        shutil.copy2(os.path.join(raw_in, f), os.path.join(work, "data", "raw", f))

    sens = os.path.abspath(a.sensitivity_dir or os.path.join(data, "sensitivity"))
    env = dict(os.environ)
    env.update({
        "PYTHONIOENCODING": "utf-8",
        "STUDY_WORK_DIR": work,
        "ANNOTATION_DB": need(os.path.abspath(a.annotation_db or os.path.join(data, "annotation.db")), "annotation database"),
        "SENSITIVITY_DATA_DIR": sens,
        "SENSITIVITY_RUNS_DIR": os.path.join(sens, "runs"),
        "ORIGINAL_RESPONSES_JSONL": os.path.join(raw_in, "model_run", "responses_B4.jsonl"),
        "OPUS_DATA_DIR": os.path.abspath(a.opus_dir or os.path.join(data, "opus")),
        "OPUS_OUTPUT_DIR": os.path.join(work, "analysis", "outputs", "opus_event_level"),
        "MPLBACKEND": "Agg",
    })
    if not a.synthetic:
        env["EXPECTED_EVENTS"] = "12549"   # integrity check of the original sensitivity script (study data only)
    alias = a.alias_json or os.path.join(data, "annotator_alias.json")
    env["ANNOTATOR_ALIAS_JSON"] = open(alias, encoding="utf-8").read() if os.path.exists(alias) else "{}"

    log = []
    for s in STEPS:
        if s not in steps:
            continue
        if s == "sensitivity":
            cmd = [a.python, os.path.join(REPO, "analysis", "sensitivity", "analyze_sensitivity_event_level.py")]
            os.makedirs(os.path.join(work, "analysis", "outputs", "sensitivity_event_level"), exist_ok=True)
        elif s == "opus":
            cmd = [a.python, os.path.join(REPO, "analysis", "opus", "analyze_opus_event_level.py")]
        elif s in PRINTED:
            cmd = [a.python, os.path.join(REPO, "analysis", "supplementary", PRINTED[s])] + ([work] if s == "irr_extra" else [])
        else:
            sdir = os.path.join(work, "analysis", "outputs", "sensitivity_event_level")
            if s == "08" and a.synthetic:   # demonstration only: S14 input built from the synthetic substudy_by_run.csv
                subprocess.run([a.python, os.path.join(REPO, "analysis", "tools", "make_s7_demo.py"),
                                os.path.join(sdir, "substudy_by_run.csv"),
                                os.path.join(sdir, "s7_substudy_from_bundle_20261122.csv")], check=True, env=env)
            elif s == "08":   # S14 input: 3-decimal substudy table of the 2026-11-22 bundle (see audit/CODE_PROVENANCE.md)
                shutil.copy2(need(s7, "S14 input"), sdir)
            cmd = [a.python, os.path.join(work, "analysis", "scripts", SCRIPT[s])]
        t0 = time.time()
        p = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        log.append({"step": s, "cmd": os.path.basename(cmd[1]), "returncode": p.returncode, "seconds": round(time.time() - t0, 1),
                    "stdout_tail": p.stdout[-1500:], "stderr_tail": p.stderr[-3000:]})
        if s in PRINTED:
            open(os.path.join(work, "analysis", "outputs", s + ".txt"), "w", encoding="utf-8").write(p.stdout)
        print("[%s] %s -> exit %d (%.1f s)" % (s, os.path.basename(cmd[1]), p.returncode, time.time() - t0))
        if p.returncode != 0:
            print(p.stderr[-3000:])
            break
    json.dump({"synthetic": a.synthetic, "steps": log, "python": a.python}, open(os.path.join(out, "run_log.json"), "w", encoding="utf-8"),
              indent=1, ensure_ascii=False)
    for sub in ("tables", "figures"):
        src = os.path.join(work, "manuscript", sub)
        if os.path.exists(src):
            shutil.copytree(src, os.path.join(out, sub), dirs_exist_ok=True)
    if a.synthetic:
        open(os.path.join(out, "DEMONSTRATION_ONLY.txt"), "w", encoding="utf-8").write(
            "These outputs were produced from entirely synthetic data. They are demonstration results only and do not\n"
            "reproduce, approximate or represent the results of the study.\n")
    sys.exit(0 if all(x["returncode"] == 0 for x in log) else 1)


if __name__ == "__main__":
    main()
