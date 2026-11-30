# Large Language Model–Based Information Extraction From Turkish Emergency Neurosurgery Notes: Reproducibility Repository

This is the analysis code and documentation for the article *Large Language Model–Based Information Extraction From Turkish Emergency Neurosurgery Notes: An Agreement Study With Human Interrater Benchmarking*, submitted to JMIR Medical Informatics. It accompanies Multimedia Appendix 5.

> **Status.** Repository: <https://github.com/onurerdoganmd/neurosurgery-llm-extraction>. Pending: the archive DOI (`[ZENODO_DOI_PLACEHOLDER]`).

## 1. Overview

An off-the-shelf large language model, Claude Haiku 5.5 (Anthropic), completed a structured annotation form for 12,549 emergency department neurosurgery consultation events:
- primary diagnostic category (10 classes);
- diagnostic subcategory (115 codes);
- disposition;
- Glasgow Coma Scale (GCS) score;
- trauma mechanism.

The notes were in Turkish and were not translated. The model was used zero-shot, with structured output. Its agreement with 4 neurosurgery annotators was compared with the agreement among the annotators on a 239-event substudy. Subcategory disagreements were examined in a blinded expert review.

Secondary analyses cover:
- 2 identical repeat runs;
- a run with reasoning enabled;
- an exploratory comparison with Claude Opus 5.5 on a prespecified 1000-event subsample.

## 2. Scientific objectives

1. To measure model–annotator agreement for each field.
2. To compare model–annotator agreement with annotator–annotator agreement on the same events.
3. To characterize subcategory disagreements in a blinded expert review.

## 3. Repository contents

| Path | Contents |
|---|---|
| `run_all.py` | Runs the statistical workflow; never calls a model API |
| `analysis/scripts/00–08` | The analysis scripts used for the manuscript, with original names and minimal portability changes |
| `analysis/sensitivity/` | Event-level analysis of the repeat and reasoning runs |
| `analysis/opus/` | Event-level analysis of the Opus comparison (reconstructed; see `audit/CODE_PROVENANCE.md`) |
| `analysis/supplementary/` | 3 short scripts that print values reported only in the Results text (≥3-annotator substudy variant and relabeler agreement; reasoning-run category counts; 2 Opus values). Reconstructed; see `audit/CODE_PROVENANCE.md` |
| `analysis/historical/` | Superseded annotation-level scripts kept for the provenance of the Table S14 input. Not run |
| `analysis/tools/` | Helper for the synthetic demonstration only |
| `inference/` | Data preparation, request building, Batch API submission and output parsing. Not run; see `inference/README.md` |
| `config/` | System prompt, output schema, taxonomy, overlap families, model run configurations |
| `data/` | Data dictionary, synthetic demonstration data, aggregate input of Table S14 |
| `audit/` | Provenance, reproducibility, consistency and mapping reports |
| `manuscript/` | Multimedia Appendix 5 (Markdown and Word) |

## 4. Analytical workflow

```
annotation DB + annotations ─► 00 reference annotation per event ─► 01 main agreement (Table 2)
                                                                   ├► 02 interrater substudy (Table 3, Figure 4)
                                                                   │    └► supplementary/irr_extra.py (Results text)
                                                                   ├► 03 descriptives, per-class, strata, sensitivity (Table 1, S1–S8)
                                                                   ├► 04 flow counts (Figure 1)
                                                                   ├► 06 overlap families (S9, S11)
blinded-review judgments ───────────────────────────────────────► 07 blinded review (S10)
repeat/reasoning outputs ──► sensitivity/analyze_sensitivity_event_level.py (S12–S14 inputs)
                             supplementary/reasoning_counts.py (Results text)
Opus outputs ──────────────► opus/analyze_opus_event_level.py (Opus results)
                             supplementary/opus_extra.py (Results text)
                              05 Tables 1–3, S9–S11, Figures 1–4  ·  08 Tables S1–S8, S12–S14
```

The full mapping is in `audit/TABLE_FIGURE_MAPPING.md`.

## 5. Software requirements

- **Statistical steps.** Python standard library only. Verified with CPython 3.14.0. The manuscript states Python 3.14.
- **Tables and figures.** `05` and `08` need python-docx 1.1.2, matplotlib 3.10.3 and numpy 2.5.4 (`requirements.txt`). These steps were verified with CPython 3.13.5.
- **Inference scripts.** They need the `anthropic` SDK. Version 2.3.0 is recorded in the run configuration files. These scripts are not needed for the analysis.

## 6. Installation

```
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 7. Data access restrictions

The clinical notes and all files derived from patient records are **not included and are not publicly available**:
- consultation notes;
- annotations;
- model outputs;
- event identifiers;
- the annotation database.

They are health data protected under Turkish data protection law (Law No. 6698), and the ethics approval (Marmara University School of Medicine Ethics Committee, protocol 09.2025.25-0891) does not permit sharing them. Even derived categorical files are treated as restricted until institutional and ethical permission is confirmed.

## 8. Input data structure

`data/DATA_DICTIONARY.md` describes every input file and its columns, keys, allowed values, missing-value conventions and eligibility rules.

## 9. Synthetic demonstration

```
python data/synthetic/make_synthetic.py      # optional; the generated files are included
python run_all.py --synthetic                # outputs in outputs/synthetic_demo/
```

The synthetic data exercise every step of the workflow. They do not resemble the study data, and their outputs are demonstration results only.

## 10. Full reproduction (restricted data required)

```
python run_all.py --data-dir /restricted/data --output-dir /restricted/outputs
```

`--annotation-db`, `--alias-json`, `--sensitivity-dir` and `--opus-dir` override individual locations. `--steps 00,01,...` runs a subset.

The runner builds a work directory with the folder layout of the original analysis project, copies the scripts and the inputs into it, and runs the steps in their original order:

00 → 01 → 02 → irr_extra → 03 → 04 → 06 → 07 → sensitivity → reasoning_counts → opus → opus_extra → 05 → 08

The 3 supplementary steps only print their results; the runner saves the printout to `work/analysis/outputs/<step>.txt`.

Write the outputs **outside** the repository. They contain event-level rows.

## 11. Tables and figures

Tables 1–3, Tables S9–S11 and Figures 1–4 (PNG and TIFF, 300 dpi) are written by step `05`. Tables S1–S8 and S12–S14, and the combined Multimedia Appendix 3 file, are written by step `08`. Both steps write to `<output-dir>/tables` and `<output-dir>/figures`.

## 12. Statistical methodology (summary)

- **Unit of analysis.** The consultation event. Each event has 1 reference annotation: the allocated annotator's annotation, or the earliest scored annotation for the 25 events without one.
- **Metrics.** Accuracy, Cohen κ, macro-averaged F1 (over classes present in the reference), and per-class precision, recall and F1.
- **Confidence intervals.** Percentile bootstrap resampling of events, 1000 replicates.
- **Substudy.**
  - Fleiss κ for the 4 annotators.
  - Light κ (mean pairwise Cohen κ of the 6 annotator pairs) compared with the mean model–annotator κ over the 4 annotators.
  - Restricted outcomes use only events in which all 4 annotators meet the condition.
  - Also reported: unanimity analyses (`02`), a variant including events in which at least 3 annotators meet the condition, and disposition agreement among the 3 relabeling annotators vs with the original annotator (`supplementary/irr_extra.py`).
- **Overlap families.** 21 families, defined post hoc from the taxonomy before the confusion matrix was inspected. These analyses are exploratory.
- **Blinded review.** Proportions of consensus judgments with Wilson 95% CIs.
- **Repeat runs.** Identical output across 3 runs and Fleiss κ across runs.
- **Reasoning run.** Paired event-level bootstrap.
- **Opus comparison.** Paired event-level bootstrap with 2000 replicates; the 3 sample components are analyzed separately.
- No hypothesis tests.

## 13. Model inference configuration

`config/model_configurations.json` lists every run. The values come from the run configuration files and the batch metadata.

| Run | Model | Thinking | Effort | max_tokens | Date (UTC) |
|---|---|---|---|---|---|
| Original | claude-haiku-5-5 | disabled | — | 1000 | 2026-11-11 |
| Repeat 1, Repeat 2 | claude-haiku-5-5 | disabled | — | 1000 | 2026-11-22 |
| Reasoning | claude-haiku-5-5 | adaptive | default | 16000 | 2026-11-22 |
| Opus | claude-opus-5-5 | adaptive | medium | 16000 | 2026-11-24 |

All runs used the Message Batches API, structured output (JSON schema), an ephemeral cached system prompt (sha256 `19b98630…`) and the provider-default temperature.

## 14. Random seeds

| Purpose | Seed |
|---|---|
| Main and substudy bootstrap | 20261111 |
| Repeat/reasoning bootstrap; Opus bootstrap | 20261123 |
| Prompt-check samples (pilot, holdout, validation) | 20261111, 20261112, 20261113 |
| Interrater substudy selection | 20261026 |
| Blinded-review sample | 20261115 |
| Reasoning pilot | 20261122 |
| Opus random component | 20261125 |
| Opus pilot | 20261126 |

## 15. Privacy

The repository contains no clinical text, no event identifiers and no credentials.
- Annotator login names were replaced by pseudonyms.
- The de-identification scripts are withheld: they contain dictionaries of physician names.
- `.gitignore` blocks databases, JSONL files, batch files and `.env`.
- The release was checked with an automated pattern scan and by manual review (summary in `audit/REPRODUCIBILITY_REPORT.md`, section 6). An automated scan does not guarantee anonymization.

## 16. Reproducibility limitations

- The statistical workflow was re-run on the restricted study data in a separate work directory. Its outputs were compared with the original outputs; see `audit/REPRODUCIBILITY_REPORT.md`.
- Inference was not re-run. A closed, provider-hosted model accessed by alias may change or be retired, and decoding is stochastic: 3 identical runs gave the same subcategory for 74.2% of events. New inference runs are therefore not expected to reproduce the stored outputs exactly.
- Some upstream steps are not included:
  - construction of consultation events;
  - selection of the substudy events;
  - de-identification.

  See `inference/README.md`.

## 17. Code availability

Code: <https://github.com/onurerdoganmd/neurosurgery-llm-extraction>; archived version: `[ZENODO_DOI_PLACEHOLDER]`. A suggested statement for the manuscript is in `manuscript/Multimedia_Appendix_5.md`.

## 18. Citation

Please cite the article (citation to be added on publication) and the archived release `[ZENODO_DOI_PLACEHOLDER]`.

## 19. License

Source code (`*.py`) is released under the MIT License. All other content (documentation, configuration, data dictionary, synthetic and aggregate data, manuscript files) is released under CC BY 4.0. See `LICENSE`. The licenses do not cover the restricted clinical data, which are not included.
