"""Single-run course analysis, keyed by exact applied configuration.
Read-only calculations from recorded SimPy events and resource intervals.
"""
from collections import defaultdict
from dataclasses import replace
from statistics import fmean
from math import sqrt,isclose
import hashlib,json,csv,io,zipfile
from model import Config,date_label
from scenarios import Scenario,watch
from expansion import Expansion,watch_expansion
from transport_analysis import transport_ledger
from queue_tables import metrics

STATIONS={'transport':'النقل','prepare':'التهيئة','harvest':'القطف','opening':'فتح البراويز','extractor':'الفرز','packing':'التعبئة','wrapping':'التغليف'}
def expansion_from(r):
    d=r.get('expansion')
    if not d:return None
    return Expansion(**{**d,'scenario':Scenario(**d['scenario'])})
def descriptor(r):
    e=r.get('expansion');c=r['config']
    if e:
        code='TR+' if e['shops']==2 and (e['trucks']>3 or e['extra_crew']) else 'R+' if e['shops']==2 else 'TC+' if e['extra_crew'] else 'T+' if e['trucks']>3 else 'S0'
        return {'kind':'expansion','code':code,'seed':c['seed'],'trucks':c['trucks'],'workers':c['workers'],'shops':e['shops'],'extra_crew':e['extra_crew'],'plan':e}
    if r.get('scenario'):return {'kind':'scenario','code':r['scenario']['decision'],'seed':c['seed'],'trucks':c['trucks'],'workers':c['workers'],'shops':1,'extra_crew':0,'plan':r['scenario']}
    return {'kind':'manual','code':'Manual','seed':c['seed'],'trucks':c['trucks'],'workers':c['workers'],'shops':1,'extra_crew':0,'plan':c}
def run_id(r):
    return hashlib.sha256(json.dumps(descriptor(r),sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:12]
def baseline_run(r):
    e=expansion_from(r)
    if e:return r if e==e.baseline() else watch_expansion(e.baseline(),r['config']['seed'])
    if r.get('scenario'):
        s=Scenario(**r['scenario']);return r if s.decision=='S0' else watch(replace(s,decision='S0'),r['config']['seed'])
    return None

def resource_rows(r):
    c=r['config'];d=descriptor(r);exp=r.get('expansion');extra=d['extra_crew']
    return [
      {'المورد':'الخلايا','العدد':150,'الوحدة':'خلية','الشرح':'ثابتة'},
      {'المورد':'الشاحنات','العدد':c['trucks'],'الوحدة':'شاحنة','الشرح':'تحتاج طاقمًا في كل رحلة'},
      {'المورد':'الفريق المشترك','العدد':c['workers']-extra,'الوحدة':'عامل','الشرح':'يشمل الموسميين إذا كانت S5؛ التوافر حسب التاريخ'},
      {'المورد':'طاقم نقل إضافي دائم','العدد':extra,'الوحدة':'عامل','الشرح':'مخصص للنقل'},
      {'المورد':'التوازي الأقصى النظري للنقل','العدد':min(c['trucks'],c['workers']//2),'الوحدة':'شاحنة','الشرح':'min(trucks, floor(workers/2))؛ قد تقل عند الغياب أو انشغال الفريق'},
      {'المورد':'ماكينة الفرز','العدد':1,'الوحدة':'ماكينة','الشرح':'13 دقيقة لكل دفعة'},
      {'المورد':'نقاط التعبئة','العدد':c['packing_points'],'الوحدة':'نقطة','الشرح':'العمل الفعلي مقيد بالعامل والمنضج'},
      {'المورد':'منضجات العسل','العدد':c['tanks'],'الوحدة':'منضج','الشرح':f"{c['tank_capacity']} كغ لكل منضج"},
      {'المورد':'سعة البراويز','العدد':c['storage_capacity'],'الوحدة':'برواز','الشرح':'سعة التخزين في النموذج'},
      {'المورد':'المتاجر','العدد':d['shops'],'الوحدة':'متجر','الشرح':'طلب مشترك في التوسع' if exp else 'تسليم فقط؛ لا نموذج بيع في الوضع القديم'},
    ]
def probability_rows(r):
    c=r['config'];counts={str(x):0 for x in (4,8,15)}
    complete=all('yield_counts' in h for h in r['harvests'])
    for h in r['harvests']:
        for k,v in h.get('yield_counts',{}).items():counts[k]+=v
    n=sum(counts.values());cum=0;rows=[]
    for x,p in zip((4,8,15),(c['p_low'],c['p_mid'],c['p_high'])):
        start=cum;cum+=p
        rows.append({'X (kg)':x,'P(X)':p,'CDF':cum,'فترة U':f'[{start:.2f}, {cum:.2f})','عدد السحبات':counts[str(x)] if complete else None,'التكرار النسبي':counts[str(x)]/n if complete and n else None})
    mu=sum(x['X (kg)']*x['P(X)'] for x in rows);var=sum((x['X (kg)']-mu)**2*x['P(X)'] for x in rows)
    obs=sum(int(k)*v for k,v in counts.items())/n if complete and n else None
    return rows,{'expected':mu,'variance':var,'sd':sqrt(var),'observed_mean':obs,'n':n if complete else None}

def nominal_servers(r,st):
    c=r['config'];d=descriptor(r);field=c['workers']-d['extra_crew']
    if st=='transport':return c['trucks']
    if st=='extractor':return 1
    if st=='packing':return c['packing_points']
    if st=='opening':return 1 if r.get('scenario') else max(1,c['workers']//3)
    if st=='wrapping':return max(1,field//4)
    if st=='prepare':return field
    if st=='harvest':return max(1,field//min(6,c['workers']))
    return 1
def queue_events(r,station):
    # Request IDs, not entity names: a canceled wrap has a queue entry but no completed task.
    events=[e for e in r['events'] if e['station']==station and e['kind'] in ('QUEUE_ENTER','SERVICE_START','QUEUE_CANCEL')]
    pending={};waits=[];cancelled=0;area=0.;peak=0;n=0
    last=0.;series=[{'minute':0.,'queue':0}]
    for e in events:
        t=e['time'];area+=n*(t-last);last=t;key=e.get('request_id')
        if e['kind']=='QUEUE_ENTER':pending[key]=t;n+=1
        elif key in pending:
            waits.append(t-pending.pop(key));n-=1;cancelled+=e['kind']=='QUEUE_CANCEL'
        peak=max(peak,n)
        # Same-time grant removes request instantly; post-event queue is the right-continuous state.
        if series[-1]['minute']==t:series[-1]['queue']=n
        else:series.append({'minute':t,'queue':n})
    area+=n*(r['end']-last);series.append({'minute':r['end'],'queue':n})
    return {'requests':sum(e['kind']=='QUEUE_ENTER' for e in events),'cancelled':cancelled,'pending':n,'mean_wait_all':fmean(waits) if waits else 0.,'area':area,'queue_calendar':area/r['end'] if r['end'] else 0.,'peak_after_events':max(x['queue'] for x in series),'series':series}
def queue_rows(r):
    out=[]
    for st,label in STATIONS.items():
        n=nominal_servers(r,st);m=metrics(r['tasks'],st,n);q=queue_events(r,st)
        service=sum(x['service'] for x in r['tasks'] if x['station']==st)
        out.append({'station':st,'المحطة':label,'الخوادم الاسمية':n,'الطلبات':q['requests'],'المكتملة':m['n'],'الملغاة':q['cancelled'],
          'متوسط W المكتملة (د)':m['wait'],'متوسط W كل الطلبات المنتهية (د)':q['mean_wait_all'],'متوسط T المكتملة (د)':m['system'],'نسبة انتظار المكتملة (%)':m['wait_prob'],
          'Lq على الدورة':q['queue_calendar'],'أقصى طابور':q['peak_after_events'],'دقائق خدمة':service,
          'انشغال السعة الاسمية (%)':100*service/(r['end']*n) if r['end'] else 0})
    return out
def transport_rows(r):
    ledger=transport_ledger(r)
    return [{'الرحلة':x['entity'],'الشاحنة':x['truck'],'من':x['origin'],'إلى':x['destination'],'الحمولة':x['cargo'],'الكمية':x['quantity'],'الوحدة':x['unit'],
      'A':x['queue_enter'],'B':x['service_start'],'E':x['end'],'W':x['wait'],'S':x['service'],'T':x['system'],'الوصول إلى الوجهة':x['arrive'],'التسليم':x['deliver']} for x in ledger]
def fleet_rows(r):
    rows=[];ledger=transport_ledger(r)
    for k in range(1,r['config']['trucks']+1):
        a=[x for x in ledger if x['truck']==k];busy=sum(x['service'] for x in a)
        rows.append({'الشاحنة':'T'+str(k),'الرحلات':len(a),'دقائق الحجز':busy,'دقائق التقويم غير محجوزة':r['end']-busy,'الانشغال (%)':100*busy/r['end'] if r['end'] else 0})
    return rows
def stage_rows(r):
    ledger=transport_ledger(r)
    groups=[('ترحيل أكتوبر الأول','OCT26'),('ترحيل يناير','JAN-'),('توزيع مارس','MAR-'),('تجميع سبتمبر','SEP-'),('ترحيل أكتوبر النهائي','OCT27')]
    out=[]
    for label,prefix in groups:
        a=[x for x in ledger if x['cargo']=='hives' and x['entity'].startswith(prefix)]
        if not a:continue
        start=min(x['queue_enter'] for x in a);end=max(x['deliver'] for x in a)
        out.append({'المرحلة':label,'الرحلات':len(a),'الخلايا المنقولة':sum(x['quantity'] for x in a),'أول طلب (د)':start,'آخر تسليم (د)':end,'المدة (ساعة)':(end-start)/60,'متوسط الانتظار (د)':fmean(x['wait'] for x in a)})
    return out
def inventory_rows(r):
    s=r['summary'];c=r['config']
    return [{'المعادلة':'البراويز: الرصيد الابتدائي + المضاف = النهائي','طرف 1':c['initial_stock']+s['stored_new'],'طرف 2':s['stored'],'الوحدة':'برواز'},
       {'المعادلة':'البراويز المعالجة = مخزنة جديدة + معاد استخدامها + مغلفة + تالفة','طرف 1':s['frames_processed'],'طرف 2':sum(s[k] for k in ('stored_new','reused','wrapped','damaged')),'الوحدة':'برواز'},
       {'المعادلة':'العسل المحتمل = المقطوف + الفاقد + غير المجموع','طرف 1':s['potential_kg'],'طرف 2':sum(s[k] for k in ('harvested_kg','loss_kg','uncollected_kg')),'الوحدة':'كغ'},
       {'المعادلة':'العسل المقطوف = المفرز','طرف 1':s['harvested_kg'],'طرف 2':s['extracted_kg'],'الوحدة':'كغ'},
       {'المعادلة':'العسل المفرز = المعبأ = المسلّم للمتاجر','طرف 1':s['extracted_kg'],'طرف 2':s['shop_kg'],'الوحدة':'كغ'},
       *([{'المعادلة':'العسل الواصل للمتاجر ضمن الأفق = المباع + الرصيد','طرف 1':s['retail_delivered_kg'],'طرف 2':s['retail_sold_kg']+s['retail_unsold_kg'],'الوحدة':'كغ'},
          {'المعادلة':'الطلب المشترك = المباع + غير الملبّى','طرف 1':s['retail_demand_kg'],'طرف 2':s['retail_sold_kg']+s['retail_unmet_kg'],'الوحدة':'كغ'}] if r.get('retail') else [])]
def retail_rows(r):
    if not r.get('retail'):return [],[]
    ret=r['retail'];stores=[{'المتجر':k,**v} for k,v in ret['by_store'].items()]
    daily=[]
    for i,d in enumerate(ret['days']):
        row={'اليوم':i+1,'وقت الإغلاق':date_label(d['time']),'الطلب':ret['demand_per_day'],'مباع تراكمي':sum(d['sold'].values()),'رصيد':sum(d['stock'].values()),'غير ملبّى تراكمي':d['unmet'],'اختناق بيع تراكمي':d['capacity_unmet']}
        for store in ret['by_store']:
            row[store+' مباع اليوم']=d.get('daily_sold',{}).get(store, d['sold'][store]-(ret['days'][i-1]['sold'][store] if i else 0));row[store+' رصيد']=d['stock'][store]
        daily.append(row)
    return stores,daily
def comparisons(r,baseline):
    if baseline is None:return []
    s=r['summary'];b=baseline['summary']
    labels={'loss_kg':'فاقد العسل (كغ)','damaged':'براويز مصابة','sorting_days':'متوسط تأخر الفرز (يوم)','transport_avg_wait':'انتظار النقل لكل الشحنات (د)','hive_wait_min':'انتظار رحلة الخلايا (د)','march_hours':'توزيع مارس (ساعة)','shop_kg':'العسل المسلّم (كغ)','retail_sold_kg':'المبيعات التجريبية (كغ)','retail_unmet_kg':'طلب غير ملبّى (كغ)','retail_capacity_unmet_kg':'اختناق قدرة البيع (كغ)','retail_unsold_kg':'رصيد المتاجر (كغ)','stored':'البراويز المخزنة','wrapped':'البراويز المغلفة','extractor_avg_wait':'انتظار الفرز (د)','packing_avg_wait':'انتظار التعبئة (د)','added_cost':'التكلفة الإضافية (د.أ)'}
    out=[]
    for k,label in labels.items():
        if k not in s or k not in b:continue
        x,y=s[k],b[k];diff=x-y if x is not None and y is not None else None
        out.append({'metric':k,'المقياس':label,'S0':y,'التشغيل المعتمد':x,'الفرق':diff,'التغير (%)':100*diff/abs(y) if diff is not None and y else None})
    return out
def evidence(r,b=None):
    p,pm=probability_rows(r);ret,daily=retail_rows(r)
    return {'identity':descriptor(r),'run_id':run_id(r),'resources':resource_rows(r),'probability':p,'probability_math':pm,'queue':queue_rows(r),'transport':transport_rows(r),'fleet':fleet_rows(r),'stage_transport':stage_rows(r),'balances':inventory_rows(r),'retail':ret,'retail_daily':daily,'comparison':comparisons(r,b),'summary':r['summary']}
def evidence_zip(r,b=None):
    e=evidence(r,b);out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('active_run.json',json.dumps({'run_id':e['run_id'],'identity':e['identity'],'config':r['config'],'summary':r['summary']},ensure_ascii=False,indent=2))
        for k,rows in {**e,'events':r['events'],'tasks':r['tasks'],'inventory_log':r['inventory'],'harvests':r['harvests'],'routes':r['routes']}.items():
            if not isinstance(rows,list) or not rows:continue
            fields=list(dict.fromkeys(key for row in rows for key in row));buf=io.StringIO();wr=csv.DictWriter(buf,fieldnames=fields);wr.writeheader();wr.writerows(rows)
            z.writestr(k+'.csv',buf.getvalue().encode('utf-8-sig'))
    return out.getvalue()
