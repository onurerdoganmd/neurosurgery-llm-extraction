# Multimedia Appendix 5. Analysis Code and Reproducibility Guide

## A. Code availability

The analysis code is provided as a reproducibility repository:

- Repository: https://github.com/onurerdoganmd/neurosurgery-llm-extraction
- Archived release: `[ZENODO_DOI_PLACEHOLDER]`

The repository contains:
- the scripts that produced every result, table and figure of the article;
- the model inference code;
- the system prompt, output schema, diagnostic taxonomy and overlap-family definitions in machine-readable form;
- a data dictionary;
- an entirely synthetic demonstration dataset;
- reports on code provenance, reproducibility and manuscript consistency.

The de-identification scripts are withheld because they contain dictionaries of physician names. Code is released under the MIT License and all other content under CC BY 4.0.

## B. Computational environment

| Component | Environment |
|---|---|
| Statistical analysis (agreement metrics, bootstrap, substudy, overlap families, blinded review, repeat and reasoning runs, Opus comparison) | Python 3.14.0, standard library only |
| Tables (Word) and figures (PNG and TIFF, 300 dpi) | Python 3.13.5 with python-docx 1.1.2, matplotlib 3.10.3, numpy 2.5.4 |
| Model inference (not needed for the analysis) | anthropic Python SDK 2.3.0 (API version 2026-10-21); Anthropic Message Batches API |

## C. Repository organization

| Folder | Contents |
|---|---|
| `analysis/scripts/` | The 9 analysis scripts used for the article (00–08), with their original names and logic. Only machine-specific paths and annotator login names were changed |
| `analysis/sensitivity/`, `analysis/opus/` | Event-level analyses of the repeat and reasoning runs and of the Claude Opus 5.5 comparison |
| `analysis/supplementary/` | 3 short scripts for values reported only in the Results text |
| `inference/` | Data export, sampling, request construction, Batch API submission and output parsing. Documentation only; not run |
| `config/` | System prompt (Multimedia Appendix 4), JSON output schema, taxonomy (Multimedia Appendix 2), 21 overlap families, model run configurations |
| `data/` | Data dictionary, synthetic demonstration data, the aggregate input of Table S14 |
| `audit/` | Code provenance with SHA-256 checksums, reproducibility report, manuscript consistency report, table and figure mapping |
| `run_all.py` | Runs the statistical workflow in the original order; makes no API calls |

## D. Analysis-to-output mapping

| Analytical component | Script | Article output |
|---|---|---|
| Reference annotation per event (allocated annotator, otherwise earliest scored annotation) | `00_primary_annotation.py` | Statistical Analysis; Figure 1 |
| Main agreement (accuracy, Cohen κ, macro F1, event-level bootstrap) | `01_metrics.py` | Table 2; Figure 2; Results |
| Interrater substudy (Fleiss κ, Light κ, mean model–annotator κ) | `02_irr240.py` | Table 3; Figure 4 |
| Descriptives, per-class, stratified and sensitivity analyses | `03_secondary.py` | Table 1; Tables S1–S8; Figure 3 |
| Study flow and directions of disagreement | `04_results_extras.py` | Figure 1; Results |
| Overlap families and hierarchical disagreement types (exploratory) | `06_subcategory_deep.py` | Tables S9 and S11; Results |
| Blinded expert review (Wilson 95% CIs) | `07_blind_review.py` | Table S10; Results |
| Repeat and reasoning runs | `analyze_sensitivity_event_level.py` | Tables S12–S14; Results |
| Claude Opus 5.5 comparison | `analyze_opus_event_level.py` | Results: Secondary Comparison |
| Substudy variant with at least 3 annotators meeting the condition; relabeling-annotator comparison | `irr_extra.py` | Results: Interrater Reliability Substudy |
| Category and disposition counts of the reasoning run | `reasoning_counts.py` | Results: Repeat and Reasoning Runs |
| Opus: admissions classified as surgery; exclusion of the validation-sample events | `opus_extra.py` | Results: Secondary Comparison |
| Formatting of tables and figures | `05_tables_figures.py`, `08_supplementary_tables.py` | Tables 1–3, S1–S14; Figures 1–4 |

## E. Reproduction instructions

```
pip install -r requirements.txt

# demonstration on synthetic data (no restricted data needed)
python run_all.py --synthetic

# full statistical workflow (restricted study data required; write outputs outside the repository)
python run_all.py --data-dir /restricted/data --output-dir /restricted/outputs
```

The scripts run in the original order:

00 → 01 → 02 → substudy extras → 03 → 04 → 06 → 07 → repeat/reasoning analysis → reasoning counts → Opus analysis → Opus extras → 05 → 08

The random seeds are fixed in the code:

| Purpose | Seed |
|---|---|
| Main and substudy bootstrap (1000 replicates) | 20261111 |
| Repeat/reasoning bootstrap (1000 replicates); Opus bootstrap (2000 replicates) | 20261123 |
| Prompt-check samples | 20261111, 20261112, 20261113 |
| Substudy selection | 20261026 |
| Blinded-review sample | 20261115 |
| Opus random component | 20261125 |

## F. Data availability and restrictions

The consultation notes are not included. They contain health data protected under Turkish data protection law (Law No. 6698), and the ethics approval does not permit sharing.

The derived analytical files are also not included:
- the human annotations;
- the model outputs;
- the event characteristics;
- the substudy labels;
- the blinded-review judgments;
- the annotation database.

They are derived from patient records and are restricted until institutional and ethical permission for sharing is confirmed. Their structure is documented in the data dictionary.

The synthetic dataset is generated from the public taxonomy with a fixed pseudo-random seed. It has 400 events, a 40-event 4-annotator substudy, 4 model runs, an Opus subsample and 30 review items. It exercises every step of the workflow, including:
- multiple annotations per event;
- a missing allocated annotation;
- excluded annotations;
- missing model subcategories;
- undeterminable dispositions;
- missing GCS scores.

It is not designed to resemble the study data. Its outputs are demonstration results only.

## G. Reproducibility considerations

- **Statistical analysis.** Given the stored model outputs and the fixed seeds, every estimate of the statistical analysis is deterministic. The complete workflow was re-run on the restricted study data in a separate work directory and compared with the original outputs; see the repository's reproducibility report. All 14 steps ran without error. 29 of 31 output files were byte-identical, and the other 2 contained the same values in a different order: subcategories with equal frequency are ordered by Python's per-process string hashing. All tables had identical text except the order of tied rows in Table S2. All figures were pixel-identical except 78 pixels of Figure 3, where overlapping points were drawn in a different order. Every number in the manuscript was traced to a regenerated output, a run configuration value or a design constant.
- **Reconstructed code.** The working copies of 4 short analysis scripts were lost after use:
  - the event-level Opus analysis;
  - the 3 scripts for values reported only in the text.

  They were reconstructed or recovered verbatim from the analysis session records, and they reproduced every reported value. The repository's code provenance report documents them.
- **Historical inference runs.** These cannot be reproduced exactly. The model is closed and provider-hosted, and it is addressed by an alias; the API reports only the alias, so the underlying version of each historical run cannot be verified. Run dates, configurations and request counts are documented instead:
  - Claude Haiku 5.5: November 11, 2026;
  - repeat and reasoning runs: November 22, 2026;
  - Claude Opus 5.5: November 24, 2026.
- **Model stochasticity.** Decoding is stochastic even with identical requests. In this study, 3 byte-identical runs gave the same subcategory for 74.2% of events, although aggregate agreement varied by at most 0.9 percentage points.
- **Provider changes.** Changes to the model behind an alias, to the provider infrastructure, to structured-output behavior, or retirement of the model may change future outputs or make the configuration unavailable. Outputs intended for reuse should therefore be stored with the model identifier and prompt version rather than regenerated.
- **Steps not included.** Some upstream steps are documented but not included as executable code:
  - de-identification (withheld);
  - the merging of consultation notes into events, which was done before the notes were imported into the annotation application;
  - the selection script of the 240 substudy events (seed 20261026).

## Suggested Code Availability statement for the main manuscript

> The analysis code, model inference configuration, system prompt, output schema, taxonomy and overlap-family definitions, a data dictionary and a synthetic demonstration dataset are available at https://github.com/onurerdoganmd/neurosurgery-llm-extraction and archived at [ZENODO_DOI_PLACEHOLDER] (Multimedia Appendix 5). De-identification scripts are withheld because they contain personal names. The clinical data are not publicly available.
