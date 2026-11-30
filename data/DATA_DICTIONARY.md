# Data dictionary

This file describes the input files read by the statistical workflow (`run_all.py`). The study files themselves are **restricted** and are not part of this repository. They are derived from patient records: even the categorical columns are not shared until institutional and ethical permission is confirmed. The synthetic files in `data/synthetic/` follow the same layout.

## Conventions

- Encoding is UTF-8 and the delimiter is a comma. Each file has a header row.
- **Empty cell.** An empty cell means "not recorded".
- **Disposition normalization.** In the normalized `disposition` column, `belirlenemez` (Turkish for "undeterminable") stands for a form value of `unknown` or an empty value.
- **Code sets.**
  - Primary category: the 10 codes in `config/taxonomy.json` (TRAUMA, VASC, TUMOR, SPINE_DEG, HYDRO, INFECT, FUNC, PEDS, PERIPH, OTHER).
  - Subcategory: the 115 codes in `config/taxonomy.json`.
  - Trauma mechanism: `fall`, `traffic`, `assault`, `sport`, `work`, `gunshot`, `other`, `unknown`.
  - GCS: integer 3–15.
- **Join key.** `case_id` (integer) identifies a consultation event and joins all files. `hash_id` is the study's pseudonymous event identifier. Like all event identifiers it is restricted.

## Directory layout expected by `run_all.py --data-dir`

```
raw/annotations.csv                     raw/model_b4.csv                raw/events.csv          raw/taxonomy.csv
raw/irr240/irr240_labels.csv            raw/irr240/irr240_assignment.csv
raw/blind_review/blind_review_items.csv raw/model_run/responses_B4.jsonl
annotation.db                           annotator_alias.json (optional)
sensitivity/runs/{rep2,rep3,thinking}/model_<run>.csv and manifest.json
opus/sample_1000.csv                    opus/runs/opus/model_opus.csv   (opus/runs/opus/summary.json optional)
aggregate/s7_substudy_from_bundle_20261122.csv  (optional; the repository copy in data/aggregate/ is used otherwise)
```

## raw/annotations.csv: human annotations (one row per annotation)

| Column | Type | Values and meaning |
|---|---|---|
| `annotation_id` | integer, **primary key** | Same value as `annotations.id` in `annotation.db` |
| `case_id` | integer, FK → events | Consultation event |
| `hash_id` | text | Study event identifier |
| `annotator` | text | `A1`–`A4` study annotators. `A5` is an annotator who was not part of the study; their rows are never scored |
| `annotator_username` | text | Login name in the annotation application. Compared with `case_assignments` to find the allocated annotator (restricted) |
| `primary_category`, `subcategory` | code | Empty means missing. An empty primary category excludes the annotation from scoring |
| `confidence` | `H`/`M`/`L` | Annotator confidence. Described only; not used as an agreement metric |
| `disposition_raw` | text | Form value: `discharge`, `admission`, `surgery`, `unknown`, empty |
| `disposition` | text | Normalized: `discharge`, `admission`, `surgery`, `belirlenemez` |
| `gcs_raw`, `gcs` | integer 3–15 or empty | Score recorded only when explicitly written. Empty means no score |
| `trauma_mechanism_raw`, `trauma_mechanism` | code or empty | Raw and normalized mechanism. In events the annotator labeled as trauma, an empty value is analyzed as `unknown` |
| `exclusion_reason` | text | Empty = eligible. `tedavi_red` = treatment refusal (excluded). `disla` = flagged for exclusion by the annotator (excluded) |
| `multi_annotator` | 0/1 | The event has more than 1 annotation |

**Scoring eligibility.** An annotation is scored only if all 3 conditions hold:
- the annotator is `A1`–`A4`;
- `exclusion_reason` is empty;
- `primary_category` is not empty.

**Reference annotation.** `00_primary_annotation.py` selects 1 scored annotation per event:
- the annotation of the allocated annotator, if one exists;
- otherwise the earliest scored annotation, ordered by `annotations.created_at` in the database.

The result is written to `data/derived/primary_annotation.csv` with columns `annotation_id`, `case_id` and `rule` (`allocated`/`earliest`).

## raw/model_b4.csv and sensitivity/runs/<run>/model_<run>.csv and opus/runs/opus/model_opus.csv: parsed model output (one row per event)

| Column | Type | Values and meaning |
|---|---|---|
| `case_id` (**primary key**), `hash_id` | | Event |
| `primary_category`, `subcategory`, `confidence` | code | Empty subcategory = model returned none |
| `disposition_raw`, `disposition` | text | Normalized as above. A missing or `unknown` value becomes `belirlenemez` |
| `gcs` | integer or empty | Empty = no score |
| `trauma_mechanism_raw`, `trauma_mechanism` | code or empty | Kept only when the model's primary category is TRAUMA; otherwise empty (analyzed as `unknown`) |
| `reasoning` | text | The model's free-text rationale. Restricted: it may quote the clinical note. Never read by the statistical scripts |
| `stop_reason`, `model` | text | API metadata |
| `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_creation_tokens` | integer | API usage |

An unparseable response would have every field empty and would stay in every denominator. The study had none.

## raw/events.csv: consultation events (one row per event sent to the model)

| Column | Type | Values and meaning |
|---|---|---|
| `case_id` (**primary key**), `hash_id` | | Event |
| `year` | integer | 2019–2025 |
| `age` | integer | Years |
| `triage_area` | text | `red`, `yellow`, `green`, `unknown` |
| `n_notes` | integer | Number of non-empty consultation notes in the merged text (delimiter `[sep]`) |
| `n_annotations` | integer | Number of annotations of the event |
| `dev_set` | text | `pilot`, `holdout`, `validation` (prompt specification check samples) or empty |

## raw/taxonomy.csv: diagnostic taxonomy (public, Multimedia Appendix 2)

`primary_code`, `primary_label`, `primary_description`, `subcategory_code`, `subcategory_label`. There are 10 primary rows, in which the subcategory columns are empty, and 115 subcategory rows. A machine-readable copy is in `config/taxonomy.json`.

## raw/irr240/irr240_assignment.csv: interrater substudy design (one row per substudy event)

| Column | Type | Values and meaning |
|---|---|---|
| `case_id` (**primary key**), `hash_id` | | Event |
| `owner` | `A1`–`A4` | Annotator of the original label |
| `stratum_category` | code | Primary category used for stratification |
| `raters` | text | The 3 relabeling annotators, joined by `;` |

## raw/irr240/irr240_labels.csv: substudy labels (4 rows per event)

**Primary key:** (`case_id`, `annotator`).

| Column | Values and meaning |
|---|---|
| `source` | `first_annotation` = the owner's label from the main data; `irr240_blind` = blinded relabel |
| `annotation_id` | Set only for `first_annotation` rows |
| `irr_order` | Presentation order on the relabeling form |
| `labeled_at` | Time of relabeling |
| Label columns | As in `annotations.csv` |
| `disposition_raw` | Values of the 7-class relabeling form (`consultation`, `transfer`, `undeterminable` and others) are mapped to `belirlenemez` in `disposition` |

**Substudy eligibility.** An event with any label flagged `tedavi_red` is excluded from the substudy. Restricted outcomes (determinable disposition, recorded GCS, trauma mechanism) include an event only when all 4 annotators meet the condition (see `02_irr240.py`).

## raw/blind_review/blind_review_items.csv: blinded expert review (one row per item)

| Column | Values and meaning |
|---|---|
| `item` (**primary key**) | Item number |
| `sample` | `T` = 100 representative disagreements (the reported sample); `P` = pattern items (descriptive only) |
| `stratum` | For `T`: `aile` = within family, `ana` = between families in the same primary category, `capraz` = between primary categories |
| `case_id`, `annotation_id`, `annotator` | Source of the human code |
| `human_sub`, `model_sub` | The 2 codes |
| `human_is_code` | Position (1 or 2) at which the human code was shown |
| `read_R1`, `read_R2`, `overlap` | Reading design flags |
| `R1_round1`, `R2_round1`, `R2_round2`, `R2_remaining` | Recorded reader judgments of the reading process. They are not reported in the manuscript. The workflow does not analyze them beyond the code already present in `07_blind_review.py` (see `audit/MANUSCRIPT_CONSISTENCY_REPORT.md`) |
| `final` | Consensus judgment: `both`, `human`, `model`, `neither`. **The reported outcome** |
| `final_source` | How the final judgment was reached |

## annotation.db: annotation database (restricted)

`00_primary_annotation.py` reads only these tables and columns:
- `users(id, username)`
- `cases(id, hash_id)`
- `case_assignments(case_id, user_id)`
- `annotations(id, created_at)`

It opens the database read-only. The study database also contains clinical text. A minimal extract with only these columns is sufficient and is preferable for any controlled sharing.

`annotator_alias.json` holds an optional mapping `{"old_username": "username"}`. It covers an annotator whose login name changed when the databases were merged.

## raw/model_run/responses_B4.jsonl: original API responses (restricted)

One JSON object per request. The sensitivity script reads only the `usage` object (`input_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `output_tokens`) to summarize token counts. The response text is not read.

## sensitivity/runs/<run>/manifest.json

The sensitivity script reads these fields:
- `summary.n_requests`
- `summary.token_totals` (`input_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `output_tokens`, `thinking_tokens`)
- `summary.cost_usd` and `summary.cost_per_1000_events_usd`
- `retries` (a list)

## opus/sample_1000.csv: Opus subsample (one row per event)

| Column | Values and meaning |
|---|---|
| `case_id` (**primary key**), `hash_id` | Event |
| `in_irr`, `in_blind`, `in_random` | 0/1 component membership. In the study there are 239 IRR events, 100 blinded-review events and 662 random events; 1 event is in both the IRR and blinded-review components |
| `dev_set` | As in `events.csv` |
| `n_scored_annotations` | Number of scored annotations |

## aggregate/s7_substudy_from_bundle_20261122.csv: input of Table S14 (aggregate, included)

This is the 3-decimal substudy table of the 2026-11-22 sensitivity bundle, produced by `analysis/historical/build_bundle.py`. It contains only aggregate results, which are published in Table S14. `08_supplementary_tables.py` checks it against the event-level `substudy_by_run.csv` (tolerance 0.0006).
