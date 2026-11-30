# Reproducibility report

Date: 2026-11-29. Manuscript compared: final version (v7) of the article submitted to JMIR Medical Informatics.

## 1. Scope

The complete statistical workflow of this repository was re-run on the restricted study data. The regenerated outputs were compared with:
- the original analysis outputs, tables and figures, file by file;
- every number in the final manuscript.

**Not re-run:**
- model inference (no API request was made);
- data export from the annotation databases;
- sampling of the prompt-check, substudy, blinded-review and Opus samples;
- de-identification.

These steps are documented in `inference/README.md`.

## 2. Procedure

- **Environment.**
  - Statistical steps: CPython 3.14.0, standard library only, run in isolated mode (`-I`).
  - Steps `05` and `08` (Word tables, figures): CPython 3.13.5 with python-docx 1.1.2, matplotlib 3.10.3, numpy 2.5.4, pillow 13.0.0 and lxml 6.1.3.
  - Windows 11.
- **Isolation.** `run_all.py` built a separate work directory outside the repository and outside the original projects. The study inputs were copied into it and only read. No original file was modified.
- **Inputs.**
  - The structured study files (annotations, model outputs, event characteristics, substudy labels, blinded-review judgments).
  - The frozen annotation database. The reference-selection step uses only its tables `users`, `cases`, `case_assignments` and `annotations`.
  - The output files of the repeat, reasoning and Opus runs.
- **Execution.** The 14 steps ran in the original order and were invoked in several calls into the same work directory. The first call, covering all steps, was stopped by the host operating system during the repeat/reasoning step because of low system memory. That step was then run alone, and the remaining steps were run one by one.
- **Exit status.** Every step finished with exit code 0. The study-size check of the repeat/reasoning analysis (12,549 scored events) was active and passed.
- **Comparison.** Done with internal scripts, outside the repository:
  - SHA-256 of each output file;
  - for JSON, numerical equality with tolerance 10⁻⁹;
  - for CSV, row-order-insensitive comparison;
  - for Word tables, the text of every paragraph and table cell;
  - for figures, pixel comparison.

## 3. Analytical outputs

| Output | Script | Result |
|---|---|---|
| `data/derived/primary_annotation.csv` (12,549 reference annotations) | `00` | identical (SHA-256) |
| `key_metrics.json/.md`, `confusion_primary.csv`, `confusion_disposition.csv`, `per_annotation.csv`, `per_annotation_all.csv` | `01` | identical |
| `irr240_metrics.json/.md` | `02` | identical |
| `secondary_metrics.md`, 5 of 6 `perclass_*.csv` | `03` | identical |
| `perclass_subcategory.csv` | `03` | equal up to row order (see section 5) |
| `secondary_metrics.json` | `03` | equal up to list order (same cause) |
| `results_extras.json/.md` | `04` | identical |
| `subcategory_deep.json/.md`, `subcat_pairs.csv`, `subcat_family_usage.csv` | `06` | identical |
| `blind_review_metrics.json/.md` | `07` | identical |
| `sensitivity_event_level/` (6 files, including the S14 input check) | `analyze_sensitivity_event_level.py` | identical |
| `opus_event_level/opus_results.json/.md` | `analyze_opus_event_level.py` (reconstructed) | no original file was retained. Every Opus value in the manuscript was reproduced (section 4) |
| `irr_extra.txt`, `reasoning_counts.txt`, `opus_extra.txt` | `analysis/supplementary/` (recovered from the session log) | the printed values equal the values in the original session log and in the manuscript |

Overall:
- 29 of 31 compared output files are byte-identical;
- the other 2 contain the same values in a different order.

## 4. Tables and figures

| Item | Result |
|---|---|
| Tables 1–3, Tables S9–S11 (step `05`) | text identical |
| Tables S1, S3–S8, S12–S14 (step `08`) | text identical |
| Table S2 and the combined supplementary file | same 112 rows and values. Rows with equal reference frequency, and the list of 4 codes absent from the reference standard in the footnote, appear in a different order |
| Figures 1, 2 and 4 (PNG and TIFF) | pixel-identical |
| Figure 3 (PNG and TIFF) | same data points, same labels. 78 of 2,499,840 pixels differ, all in one area of 13 × 9 pixels, where overlapping points are drawn in a different order |

## 5. Cause of the order differences

`03_secondary.py` sorts subcategories by reference frequency. Python randomizes string hashing in every process, so subcategories with equal frequency can come out in a different order on each run.

This affects the output in three ways:
- the order of tied rows in Table S2;
- the drawing order of overlapping points in Figure 3;
- no value of any estimate.

The script was not changed. Making the order deterministic would change the original code, and it would still not recover the original order.

## 6. Manuscript numbers

Every number in the paragraphs and tables of the final manuscript was extracted, 1,434 in total. Each was matched against the regenerated outputs, rounded to the precision written.

- **Matched automatically: 1,324.**
- **Bibliographic references: 88** (years, pages, DOIs, PMIDs). Not applicable.
- **Remaining 22, all checked by hand:**

| Values | Source |
|---|---|
| 1,414 vs 1,653; 1,546 vs 1,646; 1,030 vs 869; 409 vs 314 (reasoning run) | `analysis/supplementary/reasoning_counts.py` (re-run, equal) |
| −0.192 (−0.283 to −0.107), n=183; n=192 (≥3-annotator variant) | `analysis/supplementary/irr_extra.py` (re-run, equal) |
| 3,024 requests (23.9%) without thinking tokens | Counted from the run records. The rule is the one in `analysis/historical/build_bundle.py`; the count was rechecked directly: 3,024 of 12,656 |
| 2,819 eligible disagreements (blinded review) | Sum of the 3 sampling pools, 1,377 + 348 + 1,094, in the design output of `inference/.../blind_review.py` |
| 31.3% | 193 of 616, both matched |
| 37,968 requests | 3 runs × 12,656 requests (`config/model_configurations.json`) |
| 16,000 | `max_tokens` of the reasoning run (`config/model_configurations.json`) |
| 125 events per annotator | Sampling design: 500 / 4 |
| 20261112, 20261113, 20261115 | Seeds; see README |
| 3.14 | Python version |
| 09.2025…0891; 6698 | Ethics protocol number; law number |

Every number was accounted for. No value differed from the regenerated outputs.

**Limitation of the method.** Automatic matching checks that a value occurs in an output, not that it is attributed to the correct quantity. Values that occur often (such as small counts) can match by chance. Two further checks were therefore made:
- **Tables 1–3** of the manuscript were compared cell by cell with the regenerated tables. All 78 rows have identical values. In 2 rows, the label was edited in the manuscript: "(3 reference classes)" in place of "(3 classes)" in Table 2, and in place of no qualifier in Table 3.
- **The values of the 3 supplementary scripts** were compared individually.

## 7. Synthetic demonstration

`python run_all.py --synthetic` ran all 14 steps with exit code 0. It produced every table and figure from the synthetic data in `data/synthetic/`. These outputs are not study results.

## 8. Privacy checks of the release (summary)

- **Selection.** Only code, configuration, documentation, synthetic data and 1 aggregate results file (Table S14 input; aggregate κ values that are published) were included.
- **Automated scan.** Every text file of the repository, and of the release archive after it was built, was scanned for:
  - API keys and tokens;
  - absolute local paths and user names;
  - annotator login names and author names;
  - the physician surnames of the de-identification dictionaries;
  - national identity numbers (11 digits);
  - telephone numbers;
  - dates of birth;
  - study event identifiers;
  - provider batch identifiers;
  - clinical text markers.
- **Hits.** Each hit was reviewed. The remaining hits are false positives, such as Turkish examination terms quoted in the published prompt rules.
- **Excluded material.** Clinical notes and derived event-level files, annotation databases, raw API requests and responses, model rationale, batch identifiers, de-identification scripts and internal project documents are not included.

**An automated scan cannot guarantee that no personal or confidential information remains.** The authors should review the archive before any public release.

## 9. What remains non-reproducible

- **Model outputs.** The stored outputs cannot be regenerated. The model is closed, provider-hosted and addressed by an alias, and decoding is stochastic.
- **Upstream steps without included code:**
  - construction of the consultation events (merging of notes before import into the annotation application);
  - the substudy selection script;
  - de-identification (withheld).
- **Reconstructed and recovered scripts.** The event-level Opus script and the 3 supplementary scripts were recovered or reconstructed after their working copies were lost (`audit/CODE_PROVENANCE.md`). Their correctness rests on reproducing the reported values, not on a retained original file.
