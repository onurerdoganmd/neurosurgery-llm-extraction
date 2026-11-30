#!/usr/bin/env python3
"""DEMONSTRATION ONLY: write the S14 input file (s7_substudy_from_bundle_20261122.csv format) from substudy_by_run.csv.

In the study, Table S14 was formatted from the 3-decimal substudy table of the 2026-11-22 sensitivity bundle
(data/aggregate/s7_substudy_from_bundle_20261122.csv), checked against the event-level substudy_by_run.csv.
Synthetic data have no such bundle, so run_all.py --synthetic builds an equivalent file with this helper.
It is never used for the study data.

    python analysis/tools/make_s7_demo.py <substudy_by_run.csv> <output.csv>
"""
import ast, csv, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
src08 = open(os.path.join(os.path.dirname(HERE), "scripts", "08_supplementary_tables.py"), encoding="utf-8").read()
node = next(n for n in ast.parse(src08).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "S7NAME")
LABEL = {v: k for k, v in ast.literal_eval(node.value).items()}


def main(inp, out):
    rows = list(csv.DictReader(open(inp, encoding="utf-8")))
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Run", "Outcome", "n events", "Mean model–annotator κ", "95% CI", "Light κ (annotators)", "95% CI",
                    "Difference (model − Light)", "95% CI"])
        for r in rows:
            if r["task"] not in LABEL:
                continue
            w.writerow([r["run"], LABEL[r["task"]], r["n_events"], "%.3f" % float(r["mean_model_annotator_kappa"]), "NA",
                        "%.3f" % float(r["light_kappa_annotators"]), "NA", "%.3f" % float(r["diff_model_minus_light"]),
                        "%.3f to %.3f" % (float(r["diff_ci_lo"]), float(r["diff_ci_hi"]))])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
