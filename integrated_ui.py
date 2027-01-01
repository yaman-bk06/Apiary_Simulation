"""Project-wide applied run, all views consume one recorded result."""
from dataclasses import replace
import pandas as pd
import streamlit as st
import plotly.express as px
from analysis_core import *
from expansion import compare_expansions
from expansion_ui import results

def frame(rows,key=None):
    st.dataframe(pd.DataFrame(rows).round(4),hide_index=True,width='stretch',key=key)

def active_context(r):
    rid=run_id(r)
    if st.session_state.get('integrated_id')!=rid:
        b=baseline_run(r)
        st.session_state.integrated_id=rid
        st.session_state.integrated_baseline=b
        st.session_state.integrated_data=evidence(r,b)
    return st.session_state.integrated_data,st.session_state.integrated_baseline

def controls(r):
    p=expansion_from(r) or (Expansion(scenario=replace(Scenario(**r['scenario']),decision='S0')) if r.get('scenario') else Expansion())
    with st.expander('خطة المشروع بالكامل · تغيير الموارد',expanded=True):
        st.caption('اعتماد الخطة يعيد تشغيل جميع الحسابات والجداول والمشهد من نفس سجل الأحداث.')
        with st.form('global_'+run_id(r)):
            t=st.selectbox('الشاحنات المعتمدة',[3,4,5],index=p.trucks-3)
            c=st.selectbox('عمال النقل الإضافيون',[0,2,4],index=p.extra_crew//2)
            shops=st.selectbox('عدد المتاجر',[1,2],index=p.shops-1)
            sd=st.number_input('بذرة التشغيل المعتمد',0,1000000,int(r['config']['seed']))
            submit=st.form_submit_button('اعتماد الخطة على المشروع بالكامل',type='primary',width='stretch')
        if submit:
            st.session_state.expansion_requested=(replace(p,trucks=t,extra_crew=c,shops=shops),int(sd))
            st.rerun()
        st.caption('تغيير الطلب والطقس والكلفة من مختبر اتخاذ القرار أو Scenario. اعتماد التوسع يستخدم سياسة S0.')

def header(r,e):
    d=e['identity']
    st.success(f"التشغيل المعتمد: {d['code']}  |  Seed {d['seed']}  |  {d['trucks']} شاحنات · {d['workers']} عمال · {d['shops']} متجر  |  ID {e['run_id']}")
    st.caption('هذا المعرّف مشترك بين الفصول والمشهد وملفات التصدير. الإحصاءات هنا لتشغيل واحد، ما لم يُذكر عدد التكرارات.')

def comparison(e,keys=None):
    rows=[x for x in e['comparison'] if keys is None or x['metric'] in keys]
    if rows:
        st.subheader('الأثر مقارنةً بـ S0 — نفس الظروف والبذرة')
        frame([{k:v for k,v in x.items() if k!='metric'} for x in rows])
        st.caption('الفرق = التشغيل المعتمد − S0؛ لا تُغيّر المعادلات مدخلاتها المصطنعة لتوليد تحسن.')

def queue_section(r,e,b):
    st.subheader('مؤشرات الطوابير من التشغيل المعتمد')
    frame(e['queue'])
    st.latex(r'W_i=B_i-A_i,\quad S_i=E_i-B_i,\quad T_i=E_i-A_i')
    q=next(x for x in e['queue'] if x['station']=='transport')
    st.write(f"متوسط انتظار النقل = مجموع W ÷ {q['المكتملة']} رحلة = {q['متوسط W المكتملة (د)']:.2f} دقيقة.")
    st.latex(r'L_q=\frac{\int_0^H Q(t)\,dt}{H},\quad U=\frac{\sum S_i}{cH}\times100')
    v=queue_events(r,'transport')
    st.write(f"Lq للنقل = {v['area']:.1f} ÷ {r['end']:.1f} = {v['queue_calendar']:.5f}؛ الانشغال = {q['دقائق خدمة']:.1f} ÷ ({q['الخوادم الاسمية']} × {r['end']:.1f}) × 100 = {q['انشغال السعة الاسمية (%)']:.4f}%.")
    st.caption('H زمن الدورة الكامل. الطابور يشمل الطلبات الملغاة، وعدد الخوادم اسمي؛ العمال والوردية والتخزين قد تقيد الخدمة.')
    st.subheader('مدة كل مرحلة لنقل الخلايا')
    frame(e['stage_transport'])
    st.subheader('انشغال الشاحنات الفعلي')
    frame(e['fleet'])
    if b is not None:
        base={x['station']:x for x in queue_rows(b)}
        frame([{'المحطة':x['المحطة'],'W S0 (د)':base[x['station']]['متوسط W المكتملة (د)'],'W المعتمد (د)':x['متوسط W المكتملة (د)'],'فرق W (د)':x['متوسط W المكتملة (د)']-base[x['station']]['متوسط W المكتملة (د)'],'Lq S0':base[x['station']]['Lq على الدورة'],'Lq المعتمد':x['Lq على الدورة']} for x in e['queue']])
    comparison(e,['hive_wait_min','march_hours','transport_avg_wait','extractor_avg_wait','packing_avg_wait','sorting_days'])

def inventory_section(r,e):
    st.subheader('معادلات توازن المخزون لهذا التشغيل')
    rows=[{**x,'الفرق':x['طرف 1']-x['طرف 2'],'الحالة':'PASS' if abs(x['طرف 1']-x['طرف 2'])<1e-6 else 'FAIL'} for x in e['balances']]
    frame(rows)
    if e['retail']:
        st.subheader('توزيع مخزون العسل والمبيعات على المتاجر')
        frame(e['retail'])
        s=r['summary'];p=r['retail']
        st.write(f"الطلب المشترك = {p['demand_per_day']} × {len(p['days'])} يوم = {s['retail_demand_kg']:.1f} كغ. المباع {s['retail_sold_kg']:.1f} + الطلب غير الملبّى {s['retail_unmet_kg']:.1f} كغ.")
        df=pd.DataFrame(e['retail_daily'])
        st.plotly_chart(px.line(df,x='اليوم',y=['مباع تراكمي','رصيد','غير ملبّى تراكمي'],title='المخزون والمبيعات الفعلية في نموذج الطلب'),width='stretch')
        frame(e['retail_daily'])
        st.caption('الرصيد اليومي عند 18:00؛ الرصيد النهائي يشمل أي تسليم قبل نهاية الأفق. الطلب والقدرة افتراضات قابلة للتعديل.')
    comparison(e,['stored','wrapped','damaged','shop_kg','retail_sold_kg','retail_unmet_kg','retail_unsold_kg','retail_capacity_unmet_kg'])

def experiment_section(r,e,b):
    comparison(e)
    p=expansion_from(r)
    if p:
        with st.expander('تكرار التشغيل المعتمد على نفس الشروط'):
            n=st.selectbox('عدد التكرارات لكل خطة',[1,10,30,100,300],index=1,key='integrated_n')
            k=(e['run_id'],n)
            if st.button('قارن الخطة المعتمدة مع S0'):
                bar=st.progress(0)
                name=e['identity']['code']
                plans=[('S0',p.baseline())]+([(name,p)] if p!=p.baseline() else [])
                out=compare_expansions(plans,r['config']['seed'],n,lambda a,z:bar.progress(a/z))
                st.session_state.integrated_reps=(k,out);bar.empty()
            saved=st.session_state.get('integrated_reps')
            if saved and saved[0]==k:results(*saved[1],n,r['config']['seed'])
            elif saved:st.caption('تغيرت الخطة أو التكرارات؛ أعد تشغيل المقارنة.')
    else:st.info('لتكرار S0–S5 استخدم Scenario؛ ولتجارب التوسع اعتمد خطة من الشريط الجانبي.')
    st.download_button('تنزيل كل حسابات التشغيل وجداول الأحداث ZIP',evidence_zip(r,b),'active_run_'+e['run_id']+'.zip','application/zip',key='active_zip')
