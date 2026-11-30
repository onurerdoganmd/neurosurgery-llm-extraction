# data/

| Folder | Contents | Shared |
|---|---|---|
| `synthetic/` | An entirely synthetic demonstration dataset and its generator (`make_synthetic.py`, seed 7) | Yes |
| `aggregate/` | `s7_substudy_from_bundle_20261122.csv`: aggregate substudy results by run (published as Table S14), used as an input of `08_supplementary_tables.py` | Yes |
| *(study data)* | Annotations, model outputs, events, substudy labels, review judgments, annotation database | **No**: restricted |

## Study data

The study data are not included. The consultation notes contain health data protected under Turkish data protection law (Law No. 6698), and the ethics approval does not permit sharing them.

The derived analytical files are also not included, even though they hold only categorical variables. They are derived from patient records and are treated as restricted until institutional and ethical permission for sharing is confirmed. The expected files and their columns are described in `DATA_DICTIONARY.md`.

## Synthetic data

The synthetic data are generated from the public taxonomy and a pseudo-random generator. No study record was read to create them.

They include examples of:
- events with more than 1 annotation;
- an event without an annotation by the allocated annotator;
- excluded annotations;
- events labeled only by an annotator outside the study;
- missing model subcategories;
- undeterminable dispositions;
- missing GCS scores;
- trauma and nontrauma events;
- within-family and between-family subcategory disagreements;
- a 40-event, 4-annotator substudy;
- 4 model runs and an Opus subsample;
- blinded-review items.

The data are not designed to resemble the study results. Every output produced from them is a demonstration result only.

To regenerate the synthetic data:

```
python data/synthetic/make_synthetic.py
```
