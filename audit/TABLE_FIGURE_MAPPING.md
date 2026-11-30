# Table and figure mapping

Each manuscript table and figure is mapped to the script that formats it, the script that computes its values, and the inputs those scripts read. Script paths are relative to the repository. The input files are described in `data/DATA_DICTIONARY.md`. The verification status of each item is in `REPRODUCIBILITY_REPORT.md`.

Abbreviations of intermediate outputs (all in `analysis/outputs/` of the work directory):

| Abbreviation | Output file | Produced by |
|---|---|---|
| K | `key_metrics.json` | `01_metrics.py` |
| I | `irr240_metrics.json` | `02_irr240.py` |
| S | `secondary_metrics.json`, `perclass_*.csv` | `03_secondary.py` |
| E | `results_extras.json` | `04_results_extras.py` |
| D | `subcategory_deep.json` | `06_subcategory_deep.py` |
| B | `blind_review_metrics.json` | `07_blind_review.py` |
| SE | `sensitivity_event_level/*.csv` | `analysis/sensitivity/analyze_sensitivity_event_level.py` |

`00_primary_annotation.py` writes `data/derived/primary_annotation.csv`, the single reference annotation per event. Every other step depends on it.

## Main manuscript

| Item | Content | Formatted by | Values computed by (outputs) | Raw inputs |
|---|---|---|---|---|
| Table 1 | Characteristics of the scored events and the reference standard | `05_tables_figures.py` → `table1` | `03_secondary.py` (S) | events, annotations, reference selection |
| Table 2 | Agreement between model and annotators (8 outcomes) | `05` → `table2` | `01_metrics.py` (K) | annotations, model_b4, events |
| Table 3 | Interrater substudy: Fleiss κ, Light κ, model–annotator κ, difference, unanimity | `05` → `table3` | `02_irr240.py` (I), including the unanimity column | irr240_labels, irr240_assignment, model_b4 |
| Figure 1 | Study flow | `05` → `figure1` | K, I, S (flow counts cross-checked with E, `04_results_extras.py`) | annotations, events |
| Figure 2 | Confusion matrix, primary category | `05` → `figure2` | `01_metrics.py` (`confusion_primary.csv`) | as Table 2 |
| Figure 3 | Per-class F1 of 101 subcategories | `05` → `figure3` | `03_secondary.py` (`perclass_subcategory.csv`) | as Table 2, taxonomy |
| Figure 4 | Pairwise κ, substudy | `05` → `figure4` | `02_irr240.py` (I) | as Table 3 |

## Multimedia Appendix 3 (Tables S1–S14)

| Table | Content | Formatted by | Values computed by | Raw inputs |
|---|---|---|---|---|
| S1 | Per-class P/R/F1, primary category | `08_supplementary_tables.py` → `S1` | `03_secondary.py` (`perclass_primary.csv`) | as Table 2 |
| S2 | Per-class, subcategory | `08` → `S2` | `03` (`perclass_subcategory.csv`) | as Table 2, taxonomy |
| S3 | Per-class, disposition (determinable; 4 classes) | `08` → `S3` | `03` (`perclass_disp_*.csv`) | as Table 2 |
| S4 | Per-class, trauma mechanism | `08` → `S4` | `03` (`perclass_trauma_mechanism.csv`) | as Table 2 |
| S5 | Per-class, GCS severity band | `08` → `S5` | `03` (`perclass_gcs_band.csv`) | as Table 2 |
| S6 | Agreement by annotator | `08` → `S6` | `01` (K) | as Table 2 |
| S7 | Agreement by year and triage area | `08` → `S7` | `03` (S) | as Table 2, events |
| S8 | Pilot and holdout excluded; validation sample only | `08` → `S8` | `01` (K: development events excluded), `03` (S: validation sample) | as Table 2, events.dev_set |
| S9 | Overlap families (21) | `05` → `table_s9` | `06_subcategory_deep.py` (D; `FAMILIES`) | taxonomy |
| S10 | Blinded expert review | `05` → `table_s10` | `07_blind_review.py` (B) | blind_review_items |
| S11 | Exact-code, family and primary-level agreement, main data and substudy | `05` → `table_s11` | `06` (D) | as Tables 2 and 3 |
| S12 | Run-to-run variability (identical output, Fleiss κ across runs; agreement per run) | `08` → `S12` | Recomputed unrounded inside `08` (`run_to_run`, `exact`). Consistent with SE `run_to_run_agreement.csv`, `main_outcomes_by_run.csv` | model files of original, rep2, rep3; annotations |
| S13 | Reasoning vs original (paired differences, bootstrap seed 20261123) | `08` → `S13` | SE `thinking_vs_original.csv`; point estimates recomputed in `08` (`exact`) | model files of original and thinking runs |
| S14 | Substudy by run (4 runs) | `08` → `S14` | `data/aggregate/s7_substudy_from_bundle_20261122.csv` (bundle of 2026-11-22, `analysis/historical/build_bundle.py`), checked against SE `substudy_by_run.csv` (tolerance 0.0006) | as Table 3, model files |
| Combined | `MultimediaAppendix3_S1-S14.docx`: all 14 tables in 1 file | `08` → `main` | — | — |

*The combined document was renamed from the earlier appendix number (4) to Multimedia Appendix 3 on 2026-11-29.*

## Results text without a table

| Manuscript section | Values computed by |
|---|---|
| Study Sample (counts, notes, ages, annotators, categories) | K, S, E |
| Primary category, subcategory, disposition, GCS, trauma mechanism paragraphs | K, S, D, E |
| Blinded Expert Review | B |
| Comparison With Expert Interrater Agreement | I, D. The variant including events in which at least 3 annotators met the condition, and the relabeling-annotator comparison (κ 0.733 vs 0.783): `analysis/supplementary/irr_extra.py` → `irr_extra.txt` |
| Stratified and Sensitivity Analyses | K, S |
| Repeat and Reasoning Runs (including the substudy by run) | SE; `08`. Category and disposition counts of the reasoning run (1,414 vs 1,653 and the following counts): `analysis/supplementary/reasoning_counts.py` → `reasoning_counts.txt`. Requests without thinking tokens (3,024; 23.9%): computed from the run records by `analysis/historical/build_bundle.py` (not re-run; checked directly). Output-token ratio 2.6: SE `tokens_cost_by_run.csv` (6,861,171 / 2,645,379) |
| Secondary Comparison With a Larger Model | `analysis/opus/analyze_opus_event_level.py` → `opus_event_level/opus_results.json` and `.md`. Admissions classified as surgery (36 vs 17 of 173) and the sensitivity analysis without the 38 validation-sample events: `analysis/supplementary/opus_extra.py` → `opus_extra.txt` |
| Output Handling (132 empty subcategories, 16 subcategories outside the predicted primary category) | S |

## Multimedia Appendices 2 and 4

| Item | Source in this repository |
|---|---|
| Multimedia Appendix 2, taxonomy | `config/taxonomy.json` (from `taxonomy.csv`) |
| Multimedia Appendix 4, system prompt | `config/system_prompt.txt`. sha256 of the UTF-8 text with LF line endings = `19b98630…`, the value recorded in every run configuration |
| Multimedia Appendix 4, output schema | `config/output_schema.json`. Canonical sha256 `96bded24…` = run configurations |
