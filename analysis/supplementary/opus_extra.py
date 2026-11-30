# RECONSTRUCTED FILE (see audit/CODE_PROVENANCE.md).
# Opus comparison, random component, two values reported in the Results (Secondary Comparison) that the main
# Opus script does not print: accuracies after excluding the 38 validation-sample events (sensitivity analysis),
# and the number of reference admissions classified as surgery by Opus and by Haiku.
# Recorded in the analysis session log of 2026-11-25. Changes: this header; local paths replaced by
# STUDY_WORK_DIR / OPUS_DATA_DIR ("import os" added for that). Accuracies only; no bootstrap.
import csv,importlib.util,os
WK=os.environ['STUDY_WORK_DIR']; OP=os.environ['OPUS_DATA_DIR']
s=importlib.util.spec_from_file_location('m',os.path.join(WK, 'analysis', 'scripts', '01_metrics.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
W=os.path.join(WK, 'data', 'raw') + os.sep
rd=lambda p: list(csv.DictReader(open(p,encoding='utf-8-sig')))
prim={r['annotation_id'] for r in rd(os.path.join(WK, 'data', 'derived', 'primary_annotation.csv'))}
S={r['case_id']:r for r in rd(os.path.join(OP, 'sample_1000.csv'))}
ev={r['case_id']:r for r in rd(W+'events.csv')}
MOD={'opus':{r['hash_id']:r for r in rd(os.path.join(OP, 'runs', 'opus', 'model_opus.csv'))},'haiku':{r['hash_id']:r for r in rd(W+'model_b4.csv')}}
ann=[a for a in rd(W+'annotations.csv') if a['annotation_id'] in prim and a['case_id'] in S and S[a['case_id']]['in_random']=='1']
def row(a,k):
    mm=MOD[k][a['hash_id']]
    return {"h_primary":a["primary_category"],"h_sub":a["subcategory"],"h_disp":a["disposition"],"h_gcs":a["gcs"],"h_mech":a["trauma_mechanism"],"m_primary":mm["primary_category"],"m_sub":mm["subcategory"],"m_disp":mm["disposition"],"m_gcs":mm["gcs"],"m_mech":mm["trauma_mechanism"]}
for drop in (False,True):
    A=[a for a in ann if not (drop and ev[a['case_id']]['dev_set']=='validation')]
    print('drop' if drop else 'all',len(A))
    for name,key,flt,hv,mv,mets in m.TASKS:
        o=[row(a,'opus') for a in A]; h=[row(a,'haiku') for a in A]
        po=[(hv(r),mv(r)) for r in o if flt(r)]; ph=[(hv(r),mv(r)) for r in h if flt(r)]
        print(' ',key,len(po),'%.1f %.1f %+.1f'%(100*m.acc(po),100*m.acc(ph),100*(m.acc(po)-m.acc(ph))))
o=[row(a,'opus') for a in ann]; h=[row(a,'haiku') for a in ann]
na=sum(r['h_disp']=='admission' for r in o)
print('adm',na,'opus->surg',sum(r['h_disp']=='admission' and r['m_disp']=='surgery' for r in o),'haiku->surg',sum(r['h_disp']=='admission' and r['m_disp']=='surgery' for r in h))
