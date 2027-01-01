"""Build standalone interactive laboratory using the saved paired experiments and real 3D replays.
No in-browser pseudo-simulation: selections retrieve precomputed SimPy data.
"""
import base64,csv,gzip,json
from pathlib import Path
from dataclasses import replace
from expansion import Expansion,watch_expansion
from analysis_core import evidence
from scenarios import Scenario
from visualization_3d import build_html
from report_source import REPORT,TABLES
BASE=Path(__file__).parent
names={'S0':'الوضع الحالي','T+':'شاحنة إضافية','TC+':'شاحنة وعاملان للنقل','R+':'متجر ثانٍ','TR+':'شاحنة وعاملان ومتجر'}
metrics={
 'march_hours':'توزيع مارس (ساعة)','hive_wait_min':'انتظار نقل الخلايا (دقيقة)','october_hours':'ترحيل أكتوبر (ساعة)','january_hours':'ترحيل يناير (ساعة)',
 'retail_sold_kg':'المبيعات التجريبية (كغ)','retail_unmet_kg':'الطلب غير الملبّى (كغ)','retail_capacity_unmet_kg':'اختناق قدرة البيع (كغ)','retail_unsold_kg':'رصيد العسل المتبقي (كغ)','loss_kg':'فاقد العسل (كغ)','damaged':'براويز مصابة','sorting_days':'تأخر الفرز (يوم)','added_cost':'كلفة إضافية (د.أ)'}
def loadcsv(name):
    with (BASE/'data'/name).open(encoding='utf-8-sig') as f:
        return [{k:(v if k=='plan' else float(v) if v else None) for k,v in row.items()} for row in csv.DictReader(f)]
def build():
    meta=json.loads((BASE/'data'/'expansion_example_assumptions.json').read_text())
    rows=loadcsv('expansion_example_summary.csv')
    videos={};details={};baseline=None
    for name,opts in meta['plans']:
        opts={**opts,'scenario':Scenario(**opts['scenario'])}
        p=Expansion(**opts)
        r=watch_expansion(p,meta['base_seed'])
        if name=='S0':baseline=r
        details[name]=evidence(r,baseline)
        videos[name]=base64.b64encode(gzip.compress(build_html(r).encode('utf-8'),compresslevel=6)).decode()
        print('Replay',name,flush=True)
    payload={'names':names,'metrics':metrics,'summary':rows,'count':meta['replications'],'seed':meta['base_seed'],
        'replays':videos,'details':details,'report':base64.b64encode((REPORT/'bee_project_full_report.docx').read_bytes()).decode(),
        'queue':TABLES[6],'distribution':TABLES[4],'decisions':TABLES[9]}
    code=(BASE/'visualization'/'offline_lab_template.html').read_text(encoding='utf-8')
    (BASE/'offline_lab.html').write_text(code.replace('/* PAYLOAD */ null',json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')),encoding='utf-8')
if __name__=='__main__':build()
