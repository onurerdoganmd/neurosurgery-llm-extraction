# RECONSTRUCTED FILE (see audit/CODE_PROVENANCE.md).
# Counts reported in the Results (Repeat and Reasoning Runs): use of the other primary category, undeterminable
# and surgery dispositions, admission->surgery, and annotator-trauma events not classified as trauma, for the
# original and the reasoning run, on the 12,549 reference annotations (per_annotation.csv of 01_metrics.py).
# Recorded in the analysis session log of 2026-11-25. Changes: this header; the 2 local input paths and the
# thinking-run path replaced by STUDY_WORK_DIR / SENSITIVITY_DATA_DIR; "import os" added for that.
import csv, os
rows=list(csv.DictReader(open(os.path.join(os.environ['STUDY_WORK_DIR'], 'analysis', 'outputs', 'per_annotation.csv'),encoding='utf-8')))
th={r['hash_id']:r for r in csv.DictReader(open(os.path.join(os.environ['SENSITIVITY_DATA_DIR'], 'runs', 'thinking', 'model_thinking.csv'),encoding='utf-8'))}
an={a['annotation_id']:a['hash_id'] for a in csv.DictReader(open(os.path.join(os.environ['STUDY_WORK_DIR'], 'data', 'raw', 'annotations.csv'),encoding='utf-8'))}
def d(x): return 'belirlenemez' if x in ('','unknown') else x
T=[th[an[r['annotation_id']]] for r in rows]
print('orig OTHER',sum(r['m_primary']=='OTHER' for r in rows),'think',sum(t['primary_category']=='OTHER' for t in T),'human',sum(r['h_primary']=='OTHER' for r in rows))
print('orig und',sum(r['m_disp']=='belirlenemez' for r in rows),'think',sum(d(t['disposition'])=='belirlenemez' for t in T),'human',sum(r['h_disp']=='belirlenemez' for r in rows))
print('orig surg',sum(r['m_disp']=='surgery' for r in rows),'think',sum(t['disposition']=='surgery' for t in T),'human',sum(r['h_disp']=='surgery' for r in rows))
print('adm->surg orig',sum(r['h_disp']=='admission' and r['m_disp']=='surgery' for r in rows),'think',sum(r['h_disp']=='admission' and t['disposition']=='surgery' for r,t in zip(rows,T)))
print('trauma not trauma orig',sum(r['h_primary']=='TRAUMA' and r['m_primary']!='TRAUMA' for r in rows),'think',sum(r['h_primary']=='TRAUMA' and t['primary_category']!='TRAUMA' for r,t in zip(rows,T)))
print('think disp values',set(t['disposition'] for t in T))
