# Code provenance

Every repository file that comes from the original project is listed with its source, its SHA-256 checksum before and after the copy, and the nature of any change. Source roots are written as `<WRITING>` (analysis project) and `<NLP>` (source repository); local paths are not disclosed. A change is applied only by replacing an asserted original text, so no change can apply silently.

**Policy.** No statistical method, outcome definition, denominator, exclusion, sampling rule or seed was changed. The changes are:
- path handling (environment variables);
- removal of personal names;
- one integrity check made configurable;
- in one reconstructed file, the event-level filter that was used for the manuscript;
- 3 short scripts recovered verbatim from the analysis session log (headers and paths only).

## Copied files

| Repository file | Source | SHA-256 source | SHA-256 repository | Modified | Changes | Manuscript | Verification |
|---|---|---|---|---|---|---|---|
| `analysis/scripts/00_primary_annotation.py` | `<WRITING>/analysis/scripts/00_primary_annotation.py` | `41951053d2fca806…` | `abf405c9ac338b74…` | yes | absolute path -> environment variable; annotator user names -> local configuration; annotator user names removed; json import needed for ALIAS configuration | Methods: Statistical Analysis (12,549 events; 151 multi-annotated; 25 earliest-rule events) | Re-run on study data: all outputs identical (sha256) |
| `analysis/scripts/01_metrics.py` | `<WRITING>/analysis/scripts/01_metrics.py` | `87446bcd6947b3c0…` | `6e9bc3bc6ad0edc0…` | yes | annotator user name removed from a comment | Results; Table 2; key_metrics | Re-run on study data: all outputs identical (sha256) |
| `analysis/scripts/02_irr240.py` | `<WRITING>/analysis/scripts/02_irr240.py` | `0a9a0e3876184f50…` | `0a9a0e3876184f50…` | no | — | Table 3; Figure 4; Results: Comparison With Expert Interrater Agreement | Re-run on study data: all outputs identical (sha256) |
| `analysis/scripts/03_secondary.py` | `<WRITING>/analysis/scripts/03_secondary.py` | `d92059661c2bd900…` | `d92059661c2bd900…` | no | — | Table 1; Tables S1-S8; Results: Stratified and Sensitivity Analyses | Re-run on study data: identical, except perclass_subcategory.csv and secondary_metrics.json, which are equal up to the order of rows with tied frequency |
| `analysis/scripts/04_results_extras.py` | `<WRITING>/analysis/scripts/04_results_extras.py` | `d7289fdc31709255…` | `d7289fdc31709255…` | no | — | Figure 1; Results text | Re-run on study data: all outputs identical (sha256) |
| `analysis/scripts/05_tables_figures.py` | `<WRITING>/analysis/scripts/05_tables_figures.py` | `5075860dcc42fe1c…` | `5075860dcc42fe1c…` | no | source and copy edited on 2026-11-29 at the authors' request: footnote of Table S10 aligned with the Methods text; no value changed | Tables 1-3; Tables S9-S11; Figures 1-4 | Re-run: tables text-identical; 6 of 8 figure files pixel-identical; Figure 3 differs in 78 pixels (drawing order of overlapping points, tie order) |
| `analysis/scripts/06_subcategory_deep.py` | `<WRITING>/analysis/scripts/06_subcategory_deep.py` | `18bfe900413eb920…` | `18bfe900413eb920…` | no | — | Results: Diagnostic Subcategory; Table S9; Table S11 | Re-run on study data: all outputs identical (sha256) |
| `analysis/scripts/07_blind_review.py` | `<WRITING>/analysis/scripts/07_blind_review.py` | `1b0b0df4c54d5d36…` | `1b0b0df4c54d5d36…` | no | — | Results: Blinded Expert Review; Table S10 | Re-run on study data: all outputs identical (sha256) |
| `analysis/scripts/08_supplementary_tables.py` | `<WRITING>/analysis/scripts/08_supplementary_tables.py` | `068cde9ff0ac21cd…` | `3594dc9f70fe4610…` | yes | absolute path -> environment variable; source and copy edited on 2026-11-29 at the authors' request: footnote of Table S8 aligned with the Methods text, combined file renamed to Multimedia Appendix 3; no value changed | Tables S1-S8, S12-S14 (Multimedia Appendix 3) | Re-run: tables text-identical except Table S2 (and the combined file), equal up to the order of tied rows |
| `analysis/sensitivity/analyze_sensitivity_event_level.py` | `<NLP>/analysis/sensitivity/analyze_sensitivity_event_level.py` | `815d8524dec36d6d…` | `2ca2184fe6e3675b…` | yes | absolute path -> environment variable; path -> environment variable; path -> environment variable (token counts of the original run); temporary mirror moved out of the input folder; study-count assertion made configurable (EXPECTED_EVENTS, set to 12549 by run_all.py for study data) | Results: Repeat and Reasoning Runs; Tables S12-S14 | Re-run on study data: 6 output files identical (sha256) |
| `inference/analysis/rerun_pilot_500/full_12656/run_full.py` | `<NLP>/analysis/rerun_pilot_500/full_12656/run_full.py` | `df9db240dbd4a039…` | `df9db240dbd4a039…` | no | — | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/01_select_sample.py` | `<NLP>/analysis/rerun_pilot_500/01_select_sample.py` | `1a2b605904b6aadc…` | `08a2f02903cdd855…` | yes | absolute paths -> environment variables; annotator user names -> pseudonyms; annotator user names removed from comments | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/03_build_requests.py` | `<NLP>/analysis/rerun_pilot_500/03_build_requests.py` | `a4448bb6ea80ef26…` | `939669e565fe1715…` | yes | absolute paths -> environment variables | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/05_send.py` | `<NLP>/analysis/rerun_pilot_500/05_send.py` | `c37e70d71acf7ea3…` | `c37e70d71acf7ea3…` | no | — | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/06_score.py` | `<NLP>/analysis/rerun_pilot_500/06_score.py` | `2190f3bf84ac881d…` | `9d1190496dbd8c13…` | yes | annotator user names -> pseudonyms | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/holdout_500/run_holdout.py` | `<NLP>/analysis/rerun_pilot_500/holdout_500/run_holdout.py` | `c62459e2ad749ed3…` | `c62459e2ad749ed3…` | no | — | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/validation_500/run_validation.py` | `<NLP>/analysis/rerun_pilot_500/validation_500/run_validation.py` | `756684fe7a839a6c…` | `756684fe7a839a6c…` | no | — | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/schema_v2.json` | `<NLP>/analysis/rerun_pilot_500/schema_v2.json` | `dcfdba7c793e13c7…` | `dcfdba7c793e13c7…` | no | — | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/prompt_v4_rules.md` | `<NLP>/analysis/rerun_pilot_500/prompt_v4_rules.md` | `db77fcc15fe0a552…` | `db77fcc15fe0a552…` | no | — | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/full_12656/export_writing.py` | `<NLP>/analysis/rerun_pilot_500/full_12656/export_writing.py` | `7407bfe10c6efb24…` | `52b9a8a768247ce2…` | yes | absolute paths -> environment variables; annotator user names -> pseudonyms; annotator user names removed from comments | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/full_12656/export_irr240.py` | `<NLP>/analysis/rerun_pilot_500/full_12656/export_irr240.py` | `80703dd7fcb5cc2e…` | `26c192fdb8e45901…` | yes | absolute paths -> environment variables; annotator user names -> pseudonyms | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/full_12656/export_sampling.py` | `<NLP>/analysis/rerun_pilot_500/full_12656/export_sampling.py` | `77af6ea1f5d922b6…` | `4760b58523249caf…` | yes | absolute paths -> environment variables; annotator user names -> pseudonyms | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/full_12656/blind_review.py` | `<NLP>/analysis/rerun_pilot_500/full_12656/blind_review.py` | `3ecf358b761e79c0…` | `ca3e265f6d1341d5…` | yes | absolute paths -> environment variables | — | not executed (documentation) |
| `inference/analysis/rerun_pilot_500/full_12656/export_blind_review.py` | `<NLP>/analysis/rerun_pilot_500/full_12656/export_blind_review.py` | `9dc5a32a3f2cabf6…` | `d8e8ae433b3f9436…` | yes | absolute paths -> environment variables | — | not executed (documentation) |
| `inference/analysis/sensitivity/run_sensitivity.py` | `<NLP>/analysis/sensitivity/run_sensitivity.py` | `54f26c5c465710bb…` | `7b8c096aaccbee80…` | yes | absolute paths -> environment variables | — | not executed (documentation) |
| `inference/analysis/opus/run_opus.py` | `<NLP>/analysis/opus/run_opus.py` | `a001326479ea0dc1…` | `a001326479ea0dc1…` | no | — | — | not executed (documentation) |
| `inference/analysis/scripts/00_setup_merged_db.py` | `<NLP>/analysis/scripts/00_setup_merged_db.py` | `dcbaaca2a4861130…` | `ecf235b4d1343b37…` | yes | annotator user names removed from comments | — | not executed (documentation) |
| `inference/data/full_annotation_app/categories.py` | `<NLP>/data/full_annotation_app/categories.py` | `6b8fe908a688b2dc…` | `6b8fe908a688b2dc…` | no | — | — | not executed (documentation) |
| `analysis/historical/analyze_sensitivity.py` | `<NLP>/analysis/sensitivity/analyze_sensitivity.py` | `61987e5f5b3d99dc…` | `f774d0a91ff7177f…` | yes | absolute paths -> environment variables | Provenance of Table S14 input file | not executed (documentation) |
| `analysis/historical/build_bundle.py` | `<NLP>/analysis/sensitivity/build_bundle.py` | `46bde76108fa8d17…` | `46bde76108fa8d17…` | no | — | Provenance of Table S14 input file | not executed (documentation) |
| `analysis/opus/analyze_opus_event_level.py` | `<NLP>/analysis/opus/analyze_opus.py` | `cbe77f3714ff1f07…` | `e74922df35380f65…` | yes | event-level reference filter (PRIM) as applied on 2026-11-25; absolute paths -> environment variables; header comment | Results: Secondary Comparison With a Larger Model | Re-run on study data: every Opus value in the manuscript reproduced (original output file not retained) |

Full 64-character checksums are in the table below.

| Repository file | SHA-256 source | SHA-256 repository |
|---|---|---|
| `analysis/scripts/00_primary_annotation.py` | `41951053d2fca8068fd0f127336c501b8f1076504b0550138039b9b897589875` | `abf405c9ac338b74a0225525e453ca5411fcff539bf479087868abcea93137f2` |
| `analysis/scripts/01_metrics.py` | `87446bcd6947b3c035c41e1273484f89cb391fbd058c07ad1688a83f07faa1e5` | `6e9bc3bc6ad0edc00a6edbce331786616dc894a8e01400d0966a2b9cdadc365d` |
| `analysis/scripts/02_irr240.py` | `0a9a0e3876184f504ea6e9887e0aa8001d8652c9936fb55c24c2deab067269d7` | `0a9a0e3876184f504ea6e9887e0aa8001d8652c9936fb55c24c2deab067269d7` |
| `analysis/scripts/03_secondary.py` | `d92059661c2bd90049f0dddb43502e092a4892867c70fd90435a6d1154d1d772` | `d92059661c2bd90049f0dddb43502e092a4892867c70fd90435a6d1154d1d772` |
| `analysis/scripts/04_results_extras.py` | `d7289fdc317092558bcf7e327061337a1a9bb1ca7ff921336e34bd08db38b7a1` | `d7289fdc317092558bcf7e327061337a1a9bb1ca7ff921336e34bd08db38b7a1` |
| `analysis/scripts/05_tables_figures.py` | `5075860dcc42fe1cf63d9d6d1650f9333e213692d271e57109b24e4b7f2439c5` | `5075860dcc42fe1cf63d9d6d1650f9333e213692d271e57109b24e4b7f2439c5` |
| `analysis/scripts/06_subcategory_deep.py` | `18bfe900413eb920790a80f37d4ecd739338448b369e12cc4ca5af44b1d9fa15` | `18bfe900413eb920790a80f37d4ecd739338448b369e12cc4ca5af44b1d9fa15` |
| `analysis/scripts/07_blind_review.py` | `1b0b0df4c54d5d36df554f7f595ef5b9f0a8b73a586079934710468517de70dc` | `1b0b0df4c54d5d36df554f7f595ef5b9f0a8b73a586079934710468517de70dc` |
| `analysis/scripts/08_supplementary_tables.py` | `068cde9ff0ac21cde68beb5733188fdacb49eaeab63253d410814a9853486611` | `3594dc9f70fe46101ebe693f067f585c72dcd186a033280bd4e5d1999b27f151` |
| `analysis/sensitivity/analyze_sensitivity_event_level.py` | `815d8524dec36d6dbb6b2fe9dd1f83f1a0628f80d3bd94f79e4447a3157299bd` | `2ca2184fe6e3675bfbc0dbd880180ada76560cd3b8666250013cdd82d6db7d2f` |
| `inference/analysis/rerun_pilot_500/full_12656/run_full.py` | `df9db240dbd4a039b667da8e7c9a6a4f3aa6190f26e32d8be693d73b9686b108` | `df9db240dbd4a039b667da8e7c9a6a4f3aa6190f26e32d8be693d73b9686b108` |
| `inference/analysis/rerun_pilot_500/01_select_sample.py` | `1a2b605904b6aadcd675d19e9b4f12d1a4b9b98277e98f07adbae5d1e8a39594` | `08a2f02903cdd85527c21cb0ffbdf9dcb55a6ecc599c057b872092ad9856e482` |
| `inference/analysis/rerun_pilot_500/03_build_requests.py` | `a4448bb6ea80ef2639208547b2f39e33345678d8aae15c2ab16c6aa7ee52f5a3` | `939669e565fe171525869487c80444b2b693b0b5d038edc63bcb98b129c93681` |
| `inference/analysis/rerun_pilot_500/05_send.py` | `c37e70d71acf7ea33ec78038cb031a17d46d1861bb7d2ed5443c72a558277286` | `c37e70d71acf7ea33ec78038cb031a17d46d1861bb7d2ed5443c72a558277286` |
| `inference/analysis/rerun_pilot_500/06_score.py` | `2190f3bf84ac881d11a02b6b0f8516080e4915e04243902a49c01ef2dc850bbf` | `9d1190496dbd8c131e828f0b81ca01786a9933590009f95a7a323be0a7e837e7` |
| `inference/analysis/rerun_pilot_500/holdout_500/run_holdout.py` | `c62459e2ad749ed37437cdb3d0cf885a61064e72c706b5ae3afcdee24da5fd01` | `c62459e2ad749ed37437cdb3d0cf885a61064e72c706b5ae3afcdee24da5fd01` |
| `inference/analysis/rerun_pilot_500/validation_500/run_validation.py` | `756684fe7a839a6c383a04eee68bdf69598182d0f7e9b0e8257158ac3dcebf98` | `756684fe7a839a6c383a04eee68bdf69598182d0f7e9b0e8257158ac3dcebf98` |
| `inference/analysis/rerun_pilot_500/schema_v2.json` | `dcfdba7c793e13c75f49ead104797a830bc86471c40f9ed233897ef3420fb8be` | `dcfdba7c793e13c75f49ead104797a830bc86471c40f9ed233897ef3420fb8be` |
| `inference/analysis/rerun_pilot_500/prompt_v4_rules.md` | `db77fcc15fe0a55248d4729da48067f6ec287e34501e22c78a9c03f74d1802f7` | `db77fcc15fe0a55248d4729da48067f6ec287e34501e22c78a9c03f74d1802f7` |
| `inference/analysis/rerun_pilot_500/full_12656/export_writing.py` | `7407bfe10c6efb24702067e06b868252f9062dfde6ad8990f7198db568e82bf8` | `52b9a8a768247ce2e0c1576b74b8a20adefaae5187bbe6ec32fe7c57700e2f6d` |
| `inference/analysis/rerun_pilot_500/full_12656/export_irr240.py` | `80703dd7fcb5cc2e2d7e06781bae43555be78362770d2e56499a521a5a0e8a89` | `26c192fdb8e4590196903a6512dac2e2ac67baf0733d803e7350a3a34df3d4b9` |
| `inference/analysis/rerun_pilot_500/full_12656/export_sampling.py` | `77af6ea1f5d922b60acd57351aba7a9ded71d81aed940e7816f8d25d2de86c65` | `4760b58523249caf50d4d91a9646e5ba6ac3117b1d2e73d12136c46cfee4da45` |
| `inference/analysis/rerun_pilot_500/full_12656/blind_review.py` | `3ecf358b761e79c0ce57db2da43c238aa172fa2c925413119fa9d8b9f9834948` | `ca3e265f6d1341d5ceb3565dbe1c0043944f180279aa2e000198a71df92d3e6e` |
| `inference/analysis/rerun_pilot_500/full_12656/export_blind_review.py` | `9dc5a32a3f2cabf6ffa60c7042a142a8055e1cfece131c30161d7800ee802b88` | `d8e8ae433b3f94365921fef8e8e353d9d3eb14fa8afade3e3a32d4329b2e76f0` |
| `inference/analysis/sensitivity/run_sensitivity.py` | `54f26c5c465710bb5cb9f16b477f5ca14bf724a931879f94cf5d338b6150b011` | `7b8c096aaccbee80ac4ff11402b5363e2f7d8ff6c2cdb9e9e6d1d05b638bf7c7` |
| `inference/analysis/opus/run_opus.py` | `a001326479ea0dc1dcf3d7cf5f2f1aa9e4f3061856c43ad1a6087b6083fdb346` | `a001326479ea0dc1dcf3d7cf5f2f1aa9e4f3061856c43ad1a6087b6083fdb346` |
| `inference/analysis/scripts/00_setup_merged_db.py` | `dcbaaca2a4861130e5cf509d5b911034215981f38812cfbcb69255a5bf9d44f2` | `ecf235b4d1343b3777e4a03819a8425af805835b5b537a2da1aa45d475b477ab` |
| `inference/data/full_annotation_app/categories.py` | `6b8fe908a688b2dcbf3fe584af951aa66509e02dde4f08203ce4fb29d5a6ee62` | `6b8fe908a688b2dcbf3fe584af951aa66509e02dde4f08203ce4fb29d5a6ee62` |
| `analysis/historical/analyze_sensitivity.py` | `61987e5f5b3d99dcdb1c587a9d30b28f41c4dfd429502bd82bd899a77f225270` | `f774d0a91ff7177fee79d688536de913ead05bceaf09606a5cd6333e38aa184e` |
| `analysis/historical/build_bundle.py` | `46bde76108fa8d17e9c273bcabc17ae44afa557ca91e1f3ce8d61be3f8bb2028` | `46bde76108fa8d17e9c273bcabc17ae44afa557ca91e1f3ce8d61be3f8bb2028` |
| `analysis/opus/analyze_opus_event_level.py` | `cbe77f3714ff1f07cb2c2b756c127ef635fcb798403e454d9cbfdade894ff31b` | `e74922df35380f658833829946a1895d773c80792bb66b9729b48460a5f7c49f` |

## Files created for the repository

| File | Purpose | SHA-256 |
|---|---|---|
| `run_all.py` | Unified runner: builds the original folder layout in a work directory and runs the scripts in their original order; no API calls | `da22d6bbfdfe1334a472085f5b16c88ca8989fd46e5eb46d14cd1a28e6056d89` |
| `analysis/tools/make_s7_demo.py` | Synthetic mode only: writes the S14 input file from substudy_by_run.csv | `bab688d2b1a879ecb8cbab95eb82360586f0abd7c06b6a28b771cca48c41128d` |
| `data/synthetic/make_synthetic.py` | Generator of the synthetic demonstration data (seed 7) | `531193bb0c560457df3b609dec3beda4a0a1197312caf9415cceef73ddb3bb31` |
| `config/system_prompt.txt` | System prompt v4: text of the original file with LF line endings (sha256 = value in all run configurations) | `19b98630491e0022932246502afeee929498efcff1640711a95e57e6c90d6a90` |
| `config/output_schema.json` | Copy of schema_v2.json (byte-identical) | `dcfdba7c793e13c75f49ead104797a830bc86471c40f9ed233897ef3420fb8be` |
| `config/taxonomy.json` | Converted from taxonomy.csv (10 + 115 codes) | `aca3b9bb09e848d4faa8ae3c16b4de2060940d38f0f3699d3312be0c0d131ddc` |
| `config/overlap_families.json` | FAMILIES parsed from 06_subcategory_deep.py without execution | `e7c74cb6938cf03f53c00a85f026305698bffbc063f67811adc53ee83e1e0ecb` |
| `config/model_configurations.json` | From request_params.json, run config.json files and batch metadata (prices and batch IDs omitted) | `f8b552e875f7b97a82518f52cf9acfd41dcbeea0ef5a2aecb7fa7ff1f81ac0a4` |
| `data/aggregate/s7_substudy_from_bundle_20261122.csv` | Aggregate S14 input copied from the analysis outputs (byte-identical) | `95b73095e7bd21d644e6b34625aaf2cf9cc61ebade4dbb1189bbd2e7639aad14` |

## Short scripts recovered from the analysis session log

Three groups of values in the Results text were computed by short scripts run during the analysis sessions and kept only in temporary folders that no longer exist. Their text was recovered verbatim from the session log. Each was re-run on the study data and reproduced every reported value exactly.

| File | Run on | SHA-256 of the recorded text | Changes | Reported values | SHA-256 repository |
|---|---|---|---|---|---|
| `analysis/supplementary/irr_extra.py` | 2026-11-23 | `71ee1d364376eae1…` | header only | ≥3-annotator variant and relabeling-annotator comparison (Results, Interrater Reliability Substudy) | `55f58a3dd1876487…` |
| `analysis/supplementary/reasoning_counts.py` | 2026-11-25 | `af06ae3c67bb6436…` | header; 3 local paths replaced by environment variables; `import os` | category and disposition counts of the reasoning run (Results, Repeat and Reasoning Runs) | `600e7711e19d5e7e…` |
| `analysis/supplementary/opus_extra.py` | 2026-11-25 | `132a920bbab917ac…` | header; 5 local paths replaced by environment variables; `import os` | admissions classified as surgery; sensitivity analysis without the 38 validation-sample events (Results, Secondary Comparison) | `f91bb0c0d0f10201…` |

## Reconstructed file

`analysis/opus/analyze_opus_event_level.py` produced the Opus results reported in the manuscript on 2026-11-25. Its working copy was kept in a temporary folder that no longer exists, so it was reconstructed from `<NLP>/analysis/opus/analyze_opus.py` by applying exactly the change recorded in the analysis session of 2026-11-25. That change restricts the random component to the reference annotation of each event (`annotation_id in PRIM`, from `data/derived/primary_annotation.csv`). Only paths were changed in addition. The reconstruction was validated by re-running it on the study data: every Opus value in the manuscript was reproduced (REPRODUCIBILITY_REPORT, MANUSCRIPT_CONSISTENCY_REPORT). The output files of the original working copy were not retained, so a file-level comparison was not possible.

## Not included (with reason)

- **De-identification scripts:** withheld (personal names), as stated in the manuscript.
- **Blinded-review form and round scripts, preliminary review scripts, earlier project-phase scripts, cost estimate, prompt arm B3:** not needed for any reported value or not reported.
- **Annotation-level Opus analysis and external-reviewer export:** superseded or not reported.
