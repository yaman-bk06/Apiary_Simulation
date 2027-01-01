"""Streamlit side panel. No comparison output is rendered on the main canvas."""
from dataclasses import asdict
import csv,io,os
import streamlit as st
from scenarios import Scenario, DECISIONS, compare, watch, METRICS

def toggle():
    st.session_state.panel_open=not st.session_state.get('panel_open',False)

def request_watch(plan,seed,page):
    st.session_state.requested_watch=(plan,seed)
    st.session_state.page=page

def open_panel(scene_page):
    ss=st.session_state
    if not ss.get('panel_open',False):return
    with st.sidebar.container(key='scenario_drawer',border=True):
        st.subheader('سيناريو التشغيل')
        st.caption('اختَر قرارًا واحدًا. المقارنة مع S0 تستخدم الشروط نفسها. البذرة 46 مثال لطقس يناير الشديد عند تفعيل C4.')
        defaults=ss.get('saved_choices',Scenario())
        decision=st.radio('Decision',list(DECISIONS),index=list(DECISIONS).index(defaults.decision),
            format_func=lambda k:k+' · '+DECISIONS[k],key='decision')
        labels={'random':'عشوائي · 20% / 60% / 20%','poor':'ضعيف · 4 كغ / 4 براويز','normal':'عادي · 8 كغ / 6 براويز','abundant':'وفير · 15 كغ / 7 براويز'}
        y=st.selectbox('C1 · إنتاج الخلية',list(labels),index=list(labels).index(defaults.yield_mode),format_func=labels.get,key='yield_mode')
        days=['0','2','4','7','random']
        w=st.selectbox('C2 · أيام دافئة من 20/9 إلى 15/10',days,index=days.index(defaults.warm),format_func=lambda x:'عشوائي بالتساوي' if x=='random' else x,key='warm')
        incident=st.toggle('C3 · عطل أو غياب في 10% من أيام طلب النقل',value=defaults.incidents,key='incident')
        winter=st.toggle('C4 · أمطار وثلوج يناير باحتمال 1/7',value=defaults.winter,key='winter')
        sd=int(st.number_input('بذرة البداية',0,1000000,ss.get('saved_seed',42),1,key='scenario_seed'))
        point,seasonal=defaults.point_cost,defaults.seasonal_cost
        if decision=='S3':
            point=st.number_input('كلفة النقطة الإضافية بالدينار',min_value=0.,value=point,key='point',placeholder='غير محددة')
            st.caption('النقطة الثالثة لا تضيف عاملًا. قد تبقى غير مستخدمة بسبب توزيع S0.')
        if decision=='S5':
            seasonal=st.number_input('أجر العامل الواحد لكل الفترات الموسمية بالدينار',min_value=0.,value=seasonal,key='seasonal',placeholder='غير محدد')
        plan=Scenario(decision,y,w,incident,winter,point,seasonal)
        ss.saved_choices=plan;ss.saved_seed=sd
        st.button('Watch one run',help='تشغيل دورة وعرض سجلها في المشهد الثلاثي الأبعاد',key='watch_scenario',type='primary',width='stretch',on_click=request_watch,args=(plan,sd,scene_page))
        run=st.button('Run 300 times',key='compare_300',width='stretch')
        if ss.get('requested_watch'):
            choice,base_seed=ss.pop('requested_watch')
            with st.spinner('تشغيل SimPy…'):
                result=watch(choice,base_seed)
            ss.r=result
            ss.boot={'scenarioStart':True}
            ss.watching=(choice,base_seed)
        if ss.get('watching')==(plan,sd):
            out=ss.r['summary']
            st.success(f"{decision} · {ss.r['config']['warm_days']} أيام دافئة · يناير "+('شديد' if out['severe_january'] else 'عادي'))
        if run:
            bar=st.progress(0,text='0 / 300')
            def advance(n,total):bar.progress(n/total,text=f'{n} / {total} · {decision} و S0')
            workers=min(4,max(1,(os.cpu_count() or 2)-1))
            try:
                values,raw=compare(plan,sd,advance,workers)
            except (OSError,RuntimeError) as exc:
                st.caption('تعذّر التشغيل المتوازي. جارٍ حساب التجارب بالتتابع.')
                values,raw=compare(plan,sd,advance,1)
            ss.comparison=(plan,sd,values,raw)
            bar.empty()
        saved=ss.get('comparison')
        if saved and saved[:2]==(plan,sd):
            _,_,values,raw=saved
            st.markdown('**متوسط 300 تشغيل لكل خطة**')
            def fmt(v):return '—' if v is None else f'{v:,.2f}'
            headers=['الخطة','فاقد العسل<br>كغ','عثّ<br>برواز','تأخر الفرز<br>يوم','إضافي<br>د.أ']
            body=''
            for name,row in zip(['S0',decision],values):
                body+='<tr><th>'+name+'</th>'+''.join('<td>'+fmt(row[k])+'</td>' for k in METRICS)+'</tr>'
            st.markdown('<div style="overflow-x:auto"><table class="scenario-result" dir="rtl"><thead><tr>'+''.join('<th>'+x+'</th>' for x in headers)+'</tr></thead><tbody>'+body+'</tbody></table></div>',unsafe_allow_html=True)
            st.caption(f'البذور {sd} – {sd+299} مشتركة. التأخر متوسط المدة من القطف حتى انتهاء الفرز لكل برواز، ثم المتوسط بين التشغيلات.')
            if decision=='S0':st.caption('اختير خط الأساس نفسه، لذلك يظهر الصفان بالقيم ذاتها.')
            if plan.price() is None:st.warning('— تعني أن السعر لم يُدخل. لا يُحسب السعر المجهول صفرًا.')
            stream=io.StringIO();wr=csv.writer(stream)
            wr.writerow(['seed',*asdict(plan)]+[prefix+k for prefix in ('S0_','selected_') for k in METRICS])
            for seed,left,right in raw:wr.writerow([seed,*asdict(plan).values(),*left,*right])
            st.download_button('CSV · تفاصيل التشغيلات',stream.getvalue().encode('utf-8-sig'),decision+'_300.csv','text/csv',key='download_pairs')
        elif saved:st.caption('تغيّرت الخيارات. شغّل المقارنة مجددًا لعرض متوسطاتها.')
        with st.expander('كيف تُطبّق الشروط؟'):
            st.write('تستخدم اللوحة إعدادات التقرير المستقلة عن التعديلات اليدوية. التوزيع العشوائي للإنتاج لكل خلية وموسم، والأيام الدافئة سحب متساوٍ من الخيارات الأربع للدورة. أقل من أربعة أيام يعني تخطي القطف وفاقد 50% وفق النسخة السابقة.')
            st.write('S1 يحجز 15–17 حزيران للحقل وبقية الشهر للمستودع. S2 يفتح بعاملين بزمن الدقيقتين نفسه. النقل يستخدم عاملين من الفريق المشترك، والتغليف يستعير أربعة. S5 يضيف عاملين خلال حزيران وفترات الطيون فقط.')
            st.write('تفعيل C4 يتيح الاحتمال. لا يفرض حدوث العاصفة. C3 يُسحب مرة لكل يوم طلب نقل، بالتساوي بين النوعين عند وقوع الخلل.')
