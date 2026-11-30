# inference/: model runs and data preparation (documentation only)

This folder holds the code that prepared the study data, built the API requests, ran the models and parsed their output. It is provided for transparency and is **not run** by `run_all.py`.

Running any `submit` step sends clinical text to the model provider and incurs cost. Such a run requires ethics approval and de-identified input, and it would not reproduce the historical outputs exactly.

The folder layout mirrors the original project, because the scripts load each other by relative path. Only these changes were made:
- absolute paths were replaced by environment variables;
- annotator login names were replaced by pseudonyms (`ann1`–`ann5`, `ann3_alias`);
- comments naming annotators were reworded.

See `audit/CODE_PROVENANCE.md`.

## Contents

| Path | Role |
|---|---|
| `analysis/rerun_pilot_500/full_12656/run_full.py` | Primary Claude Haiku 5.5 run: `select`, `deid`, `build`, `submit`, `wait`, `fetch` (Message Batches API, November 11, 2026) |
| `analysis/rerun_pilot_500/01_select_sample.py` | Event set and prompt-check samples: 3 × 500 events, 125 per annotator, proportional by primary category, seeds 20261111–20261113 |
| `analysis/rerun_pilot_500/03_build_requests.py` | Builds the system prompt (taxonomy section plus `prompt_v4_rules.md`), the JSON schema and the request bodies |
| `analysis/rerun_pilot_500/05_send.py` | Synchronous Messages API sender used for the prompt-check samples |
| `analysis/rerun_pilot_500/06_score.py` | Output parsing and normalization rules shared by all runs |
| `analysis/rerun_pilot_500/holdout_500/`, `validation_500/` | Prompt-check runs. Also modules reused by the full run |
| `analysis/rerun_pilot_500/schema_v2.json` | Output schema. Identical to `config/output_schema.json` and to the schema of every run |
| `analysis/rerun_pilot_500/prompt_v4_rules.md` | Final rule section of system prompt v4 |
| `analysis/rerun_pilot_500/full_12656/export_*.py` | Export of the structured study files (annotations, model output, events, taxonomy, substudy, sampling design, review judgments) used by `analysis/` |
| `analysis/rerun_pilot_500/full_12656/blind_review.py` | Blinded-review sample (T = 100, proportional to disagreement type, seed 20261115), drawn from the annotation-level disagreement pool of Annotators 2–4 |
| `analysis/sensitivity/run_sensitivity.py` | Repeat runs (rep2, rep3) and reasoning run (adaptive thinking, max_tokens 16000), November 22, 2026. Builds byte-identical request bodies and validates them against the original |
| `analysis/opus/run_opus.py` | Opus sample (239 IRR + 100 blinded-review + 662 random events, seed 20261125) and run (adaptive thinking, effort medium, max_tokens 16000), November 24, 2026 |
| `analysis/scripts/00_setup_merged_db.py` | Annotation database merge helper |
| `data/full_annotation_app/categories.py` | Taxonomy constants used to build the prompt and the schema |

The run parameters are summarized in `config/model_configurations.json`, which takes them from the run configuration files and the batch metadata.

## Not included

- **De-identification scripts.** They are withheld, as stated in the manuscript (Multimedia Appendix 5). They contain dictionaries of physician names. `run_full.py`, `run_holdout.py` and `03_build_requests.py` import these modules, so those scripts cannot run from this copy:
  - the strict check of the exact request text (`02_deid_check.py`);
  - the date masking (`deid_dates.py`);
  - the database-level de-identification (`02_deidentify.py`, `patient_deid.py`, `03_verify_deid.py`).

  The manuscript describes the method: names, identity and telephone numbers, dates and numbers of 7 or more digits were replaced with placeholder tags, and an automated check ran on the exact text sent.
- **Version-1 prompt file.** `03_build_requests.py` copies the taxonomy section of the system prompt from a file of an earlier, separate project. The final system prompt is complete in `config/system_prompt.txt` (Multimedia Appendix 4).
- **Construction of consultation events.** The source annotation database already contained the merged consultation text of each event: the notes of a visit were joined chronologically with the `[sep]` delimiter. The code that performed this merge before import into the annotation application was not located in the analysis project.
- **Selection of the 240 interrater substudy events.** The selection (60 events per annotator, stratified by primary category, at least 2 per category, seed 20261026) was done by a script in an earlier, separate project and is not included. Its output is the substudy design file described in `data/DATA_DICTIONARY.md`.
- **Request and response files, batch identifiers, reader workbooks and any file that contains clinical text.**

## Running (only with approval, de-identified data and an API key in `.env`)

```
pip install -r inference/requirements-inference.txt
python inference/analysis/sensitivity/run_sensitivity.py build      # local; validates request bodies
python inference/analysis/sensitivity/run_sensitivity.py parse rep2 # local; parses fetched results
```

The model is a closed, provider-hosted model that is accessed by alias. New runs may differ from the historical outputs because of:
- stochastic decoding (3 identical runs gave the same output for 74.2% of events for the subcategory);
- changes to the provider infrastructure or the model behind the alias;
- model retirement.

The statistical results are reproduced from the stored outputs, not by re-running inference.
