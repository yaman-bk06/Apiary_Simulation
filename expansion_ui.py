"""Interactive decision laboratory for fleet and retail expansion."""
from dataclasses import replace
import os,json
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from expansion import Expansion, compare_expansions, watch_expansion
from scenarios import Scenario
from report_source import REPORT, TABLES, report_queue

NAMES={'S0':'S0 · الوضع الحالي','T+':'T+ · زيادة الشاحنات فقط','TC+':'TC+ · شاحنات مع طواقم إضافية','R+':'R+ · متجر ثانٍ','TR+':'TR+ · شاحنات وطواقم ومتجر'}
LABELS={'hive_wait_min':'انتظار رحلة الخلايا (دقيقة)','october_hours':'ترحيل أكتوبر (ساعة)','march_hours':'توزيع مارس (ساعة)','january_hours':'ترحيل يناير (ساعة)',
'march_same_shift':'نسبة إنجاز توزيع مارس خلال 12 ساعة','truck_busy_hours':'ساعات انشغال الشاحنات (المجموع)','truck_util_calendar':'استغلال الأسطول من التقويم (%)',
'loss_kg':'فاقد العسل (كغ)','damaged':'براويز مصابة','sorting_days':'تأخر الفرز (يوم)','shop_kg':'العسل المسلّم للمتاجر (كغ)',
'retail_sold_kg':'المبيعات التجريبية (كغ)','retail_unsold_kg':'رصيد المتاجر غير المباع (كغ)','retail_unmet_kg':'طلب غير ملبّى (كغ)',
'retail_stock_unmet_kg':'طلب غير ملبّى بسبب نقص المخزون (كغ)','retail_capacity_unmet_kg':'طلب غير ملبّى رغم وجود مخزون (كغ)',
'retail_fill_pct':'نسبة تلبية الطلب (%)','retail_capacity_days':'أيام اختناق قدرة البيع','added_cost':'كلفة إضافية للدورة (د.أ)'}
def request_expansion(plan,seed,page):
    st.session_state.expansion_requested=(plan,seed)
    if page is not None:st.session_state.page=page

def show_report():
    st.title('التقرير المرجعي · فصول المادة')
    st.caption('الملف الأصلي المرفق محفوظ داخل المشروع دون تعديل. الأمثلة التعليمية منفصلة عن تصديق النموذج الميداني.')
    st.download_button('تنزيل التقرير الأصلي DOCX',(REPORT/'bee_project_full_report.docx').read_bytes(),'bee_project_full_report.docx','application/vnd.openxmlformats-officedocument.wordprocessingml.document')
    labels=['التقويم السنوي','المسافات المصرح بها','Chapter 1 · مكونات النظام','Chapter 2 · المتغيرات العشوائية','Chapter 2 · توزيع عسل الدفعة','Chapter 3 · المحطات والخوادم','Chapter 3 · الجدول المرفق (20 دفعة)','Chapter 3 · الحالات الإنتاجية من التقرير','Chapter 4 · سياسة المخزون','قرارات S0–S5','ظروف C1–C4']
    for i,label in enumerate(labels):
        with st.expander(label,expanded=i==6):
            if i==6:show_report_queue()
            else:st.dataframe(pd.DataFrame(TABLES[i][1:],columns=TABLES[i][0]),hide_index=True,width='stretch')
    st.info('احتمالات 25/50/25 في التقرير لعسل دفعة 8 براويز في مثال الفصل الثاني، وليست توزيع إنتاج الخلية. نموذج الخلية السابق 20/60/20 افتراضي ومستقل؛ لا نخلط المثالين. التقرير يذكر سبعة مواسم دون تفاصيل مواعيدها؛ حافظنا على خمس حصادات معرفة في المحرك السابق، ولم نخترع مواسم إضافية. تقويم التشغيل الحالي يمتد للترحيل النهائي في أكتوبر. التقرير لا يذكر طلب المتجر ولا قدرته اليومية، لذلك إضافات المختبر فرضيات اختبار قابلة للتغيير.')

def show_report_queue():
    rows,m=report_queue()
    st.caption('جدول التقرير الفعلي لـ20 دفعة، وصول كل 13 دقيقة، وخدمة 2 دقيقة/كغ. أول خادم متاح؛ عند التعادل A.')
    cols=st.columns(5)
    for c,label,val in zip(cols,['متوسط الانتظار','نسبة الانتظار','أقصى انتظار','انشغال A','انشغال B'],[f"{m['wait']:.2f} د",f"{m['wait_pct']:.0f}%",f"{m['max_wait']:.1f} د",f"{m['A']:.1f}%",f"{m['B']:.1f}%"]):c.metric(label,val)
    df=pd.DataFrame(rows)
    st.dataframe(df.style.apply(lambda row:['background-color:#834944;color:white' if row['انتظار']>0 else '' for _ in row],axis=1),hide_index=True,width='stretch')
    st.download_button('CSV · جدول التقرير',df.to_csv(index=False).encode('utf-8-sig'),'report_chapter3_queue.csv','text/csv',key='report_queue_csv')

def show_expansion(scene_page):
    st.title('مختبر اتخاذ القرار | What-if Analysis')
    st.write('هل نزيد الشاحنات؟ هل نحتاج طاقمًا جديدًا؟ هل نفتح متجرًا ثانيًا؟ قارن السياسات بمحاكاة الأحداث المتقطعة، لا بتقليل زمن الرحلة يدويًا.')
    st.info('الخط الأساسي S0 ثابت: 150 خلية، 6 عمال، 3 شاحنات ومتجر واحد. كل شاحنة تتطلب عاملين. حالة الطقس والمحصول مشتركة في كل زوج من التجارب.')
    from analysis_core import expansion_from,descriptor
    active=st.session_state.r
    ap=expansion_from(active) or Expansion()
    st.caption('المدخلات أدناه مسودة تجربة؛ اضغط اعتماد الخطة لتصبح نتائجها التشغيل المعتمد في كل الصفحات.')
    a,b=st.columns(2)
    with a:
        st.subheader('الموارد المقترحة')
        trucks=st.slider('عدد الشاحنات المقترح',3,5,max(4,ap.trucks))
        crew=st.selectbox('طاقم النقل المقترح',[0,2,4],index=(ap.extra_crew or 2)//2)
        st.caption(f'خطة TC+ تضيف {crew} عمال دائمين للنقل فقط؛ ولا تغيّر عمال الحقل أو المستودع.')
        choices=st.multiselect('الخطط التي تريد اختبارها',['T+','TC+','R+','TR+'],default=['T+','TC+','R+'],format_func=NAMES.get)
        st.subheader('ظروف المحاكاة')
        y=st.selectbox('الإنتاج C1',['random','poor','normal','abundant'],format_func={'random':'عشوائي (20/60/20)','poor':'شحيح','normal':'عادي','abundant':'وفير'}.get,index=['random','poor','normal','abundant'].index(ap.scenario.yield_mode),key='ex_yield')
        warm=st.selectbox('الأيام الدافئة C2',['4','0','2','7','random'],index=['4','0','2','7','random'].index(ap.scenario.warm),key='ex_warm')
        incident=st.checkbox('C3 · حوادث النقل',ap.scenario.incidents,key='ex_incident')
        winter=st.checkbox('C4 · يناير شديد محتمل',ap.scenario.winter,key='ex_winter')
    with b:
        st.subheader('فرضيات السوق والمتجر')
        demand=st.number_input('إجمالي طلب السوق المشترك (كغ/يوم)',0.,500.,float(ap.demand),1.)
        capacity=st.number_input('قدرة خدمة المتجر الواحد (كغ/يوم)',1.,500.,float(ap.daily_capacity),1.)
        travel=st.number_input('زمن المستودع إلى المتجر الثاني (دقيقة)',1.,120.,float(ap.second_travel),1.)
        st.caption('قيم افتراضية وليست بيانات السوق. لا نضاعف الطلب عند فتح متجر؛ تتقاسم المتاجر الطلب نفسه. المخزون الابتدائي صفر، والطلب غير الملبّى لا ينتقل للغد.')
        with st.expander('التكاليف الإضافية للدورة · اختياري'):
            truck_cost=st.number_input('كلفة شاحنة إضافية (د.أ)',min_value=0.,value=ap.truck_cost,placeholder='غير معلومة',key='ex_truck_cost')
            worker_cost=st.number_input('كلفة عامل دائم إضافي (د.أ)',min_value=0.,value=ap.worker_cost,placeholder='غير معلومة',key='ex_worker_cost')
            shop_cost=st.number_input('كلفة المتجر الثاني (د.أ)',min_value=0.,value=ap.shop_cost,placeholder='غير معلومة',key='ex_shop_cost')
        seed=int(st.number_input('بذرة التجربة',0,1000000,int(active['config']['seed']),1,key='ex_seed'))
        n=st.selectbox('التكرارات لكل خطة',[1,10,30,100,300],index=1,help='300 للتقييم النهائي وقد يستغرق دقائق عديدة. 1 للفحص فقط.')
    baseline=Expansion(Scenario('S0',y,warm,incident,winter),demand=demand,daily_capacity=capacity,second_travel=travel,truck_cost=truck_cost,worker_cost=worker_cost,shop_cost=shop_cost)
    all_plans={'S0':baseline,'T+':replace(baseline,trucks=trucks),'TC+':replace(baseline,trucks=trucks,extra_crew=crew),'R+':replace(baseline,shops=2),'TR+':replace(baseline,trucks=trucks,extra_crew=crew,shops=2)}
    plans=[('S0',baseline)]+[(k,all_plans[k]) for k in choices]
    col1,col2=st.columns([1,1])
    with col1:
        st.subheader('مشاهدة تشغيل 3D')
        watch_name=st.selectbox('خطة العرض',list(all_plans),index=list(all_plans).index(descriptor(active)['code']) if descriptor(active)['code'] in all_plans else 0,format_func=NAMES.get)
        st.button('▶ مشاهدة تشغيل واحد',on_click=request_expansion,args=(all_plans[watch_name],seed,scene_page),type='primary',width='stretch')
        st.button('اعتماد الخطة على المشروع بالكامل',on_click=request_expansion,args=(all_plans[watch_name],seed,None),width='stretch',key='apply_lab')
    with col2:
        st.subheader('التجربة الإحصائية')
        run=st.button(f'قارن {len(plans)} خطط × {n} تشغيل',type='primary',disabled=not choices,width='stretch')
        st.caption('نفس البذور لجميع الخطط؛ مدة ترحيل الخلايا من أول طلب إلى آخر تسليم، وليس وقت القيادة وحده.')
    key=(tuple(plans),seed,n)
    if run:
        bar=st.progress(0,text='بدء المحاكاة...')
        def progress(j,total):bar.progress(j/total,text=f'{j} / {total} بذرة مشتركة')
        try:
            out=compare_expansions(plans,seed,n,progress,processes=min(4,max(1,(os.cpu_count() or 2)-1)) if n>=10 else 1)
        except (OSError,RuntimeError):
            out=compare_expansions(plans,seed,n,progress,processes=1)
        st.session_state.expansion_results=(key,out);bar.empty()
    saved=st.session_state.get('expansion_results')
    if saved and saved[0]==key:
        results(*saved[1],n,seed)
    elif saved:st.warning('تغيرت المدخلات؛ أعد تشغيل المقارنة حتى لا تعرض نتائج قديمة.')
    else:
        st.caption('شغّل المقارنة لعرض نتائج مدخلاتك الجديدة.')
    if not (saved and saved[0]==key):
        root=Path(__file__).resolve().parent/'data'
        meta_path=root/'expansion_example_assumptions.json'
        if meta_path.exists():
            meta=json.loads(meta_path.read_text(encoding='utf-8'))
            if st.toggle('عرض المقارنة المرجعية المحسوبة مسبقًا',value=False):
                st.warning(f"نتائج جاهزة مستقلة عن اختياراتك الحالية: {meta['replications']} تشغيل لكل خطة، بذور من {meta['base_seed']}، إنتاج عشوائي 20/60/20، 4 أيام دافئة وC3/C4 مفعّلان؛ 4 شاحنات، عاملان إضافيان في TC+، طلب 12 وقدرة كل متجر 8 كغ/يوم، مسار المتجر الثاني 12 دقيقة. الكلف غير معلومة.")
                def read(name):
                    f=pd.read_csv(root/(name+'.csv'))
                    return f.astype(object).where(pd.notna(f),None).to_dict('records')
                results(read('expansion_example_summary'),read('expansion_example_replications'),read('expansion_example_paired'),meta['replications'],meta['base_seed'])
    with st.expander('منهجية نموذج المتجر'):
        st.markdown('''- تنقل الشاحنات العسل من المستودع كما في المحرك؛ المتجر المقترح يستلم جزءًا من الشحنات بالتناوب حسب إجمالي الكميات المخصصة.
- نموذج بيع منفصل بالأحداث يستخدم مواعيد وصول الشحنات الحقيقية من SimPy. من 20/9/2026 حتى 15/10/2027، في كل يوم عند 18:00 يطلب السوق كمية ثابتة ويشتري حتى قدرة كل متجر والمخزون المتاح.
- يحسب الطلب المفقود بسبب نقص المخزون منفصلًا عن الطلب الذي لم يُلبَّ رغم وجود مخزون. كل الكميات الواصلة تساوي المبيعات + الرصيد المتبقي، ولا يوجد بيع لمخزون غير متاح.
- لا ندّعي وجود طلب إضافي أو نجاح اقتصادي حقيقي؛ قرار التوسع يحتاج بيانات مبيعات فعلية وتكاليف.
- أزمنة البيع ليست خدمة عملاء ميدانية مقاسة؛ لا يستهلك المتجر عمال المنحل، وطاقم المتجر وتكلفته ضمن فرضية تكلفة المتجر إذا أدخلتها.''')

def results(means,rows,delta,n,seed):
    st.divider();st.subheader(f'نتائج {n} تشغيل لكل خطة · البذور {seed}–{seed+n-1}')
    df=pd.DataFrame(means)
    display=df.copy();display['plan']=display.plan.map(NAMES);display['march_same_shift']*=100
    cols=['plan','hive_wait_min','october_hours','march_hours','march_same_shift','loss_kg','damaged','sorting_days','retail_sold_kg','retail_unmet_kg','retail_capacity_unmet_kg','added_cost']
    st.dataframe(display[cols].rename(columns={'plan':'الخطة',**LABELS}).round(2),hide_index=True,width='stretch')
    tabs=st.tabs(['النقل','المتاجر','النتائج والتكاليف','فروق التجارب'])
    with tabs[0]:
        base=means[0]
        st.plotly_chart(px.bar(display,x='plan',y='march_hours',color='plan',labels={'plan':'الخطة','march_hours':LABELS['march_hours']},title='زمن توزيع الربيع — الأقل أفضل',text_auto='.2f'),width='stretch')
        st.plotly_chart(px.bar(display,x='plan',y='hive_wait_min',color='plan',labels={'plan':'الخطة','hive_wait_min':LABELS['hive_wait_min']},title='متوسط انتظار رحلة الخلايا',text_auto='.2f'),width='stretch')
        for row in means[1:]:
            if row['plan'] in ('T+','TC+','TR+'):
                gain=base['march_hours']-row['march_hours']
                st.write(f"**{NAMES[row['plan']]}:** "+(f"توزيع مارس أسرع بمقدار {gain:.2f} ساعة في المتوسط." if gain>0.005 else f"لا تحسن في مدة توزيع مارس ({gain:+.2f} ساعة وفر)."))
        st.caption('وقت الخدمة الأساسي ثابت؛ زيادة عدد العربات تخفض الانتظار فقط إذا وجدت موارد كافية للعمل بالتوازي. وقت إنهاء النقل لا يساوي مدة قيادة واحدة.')
    with tabs[1]:
        retail_chart=display[['plan','retail_sold_kg','retail_stock_unmet_kg','retail_capacity_unmet_kg']].rename(columns={'retail_sold_kg':'مباع','retail_stock_unmet_kg':'نقص المخزون','retail_capacity_unmet_kg':'اختناق قدرة البيع'})
        st.plotly_chart(px.bar(retail_chart,x='plan',y=['مباع','نقص المخزون','اختناق قدرة البيع'],barmode='stack',labels={'plan':'الخطة','value':'كغ','variable':'المقياس'},color_discrete_sequence=['#388866','#c48b46','#aa5552'],title='الطلب المشترك: مباع / نقص مخزون / اختناق بيع'),width='stretch')
        st.dataframe(display[['plan','shop_kg','retail_sold_kg','retail_unsold_kg','retail_capacity_days','retail_fill_pct']].rename(columns={'plan':'الخطة',**LABELS}).round(2),hide_index=True,width='stretch')
        base=means[0];candidate=next((r for r in means if r['plan']=='R+'),None)
        if candidate:
            gain=candidate['retail_sold_kg']-base['retail_sold_kg']
            st.metric('فرق المبيعات التجريبية لمتجرين مقابل متجر',f'{gain:+.1f} كغ')
            st.write('تشير التجربة إلى زيادة في المبيعات تحت هذه الفرضيات. تحقّق من الطلب الحقيقي والكلفة قبل استنتاج الجدوى.' if gain>0.005 else 'لم يظهر تحسن في المبيعات تحت هذه الفرضيات؛ لا يوجد هنا دليل على الحاجة لمتجر آخر.')
    with tabs[2]:
        st.dataframe(display.rename(columns={'plan':'الخطة',**LABELS}).round(2),hide_index=True,width='stretch')
        st.caption('الخانة الفارغة في الكلفة تعني سعرًا غير مدخل، وليس صفرًا. تسليم العسل ليس بيعًا؛ البيع التجريبي مقيد بأفق زمني مشترك.')
    with tabs[3]:
        d=pd.DataFrame(delta);d=d[d.plan!='S0'];d['المقياس']=d.metric.map(LABELS);d['الخطة']=d.plan.map(NAMES)
        st.dataframe(d[['الخطة','المقياس','mean_difference','ci95_low','ci95_high','pairs']].round(3),hide_index=True,width='stretch')
        st.caption('فرق الخطة − S0 لكل بذرة. حدود 95% تقريبية بتوزيع طبيعي، لا تظهر لفحص تشغيل واحد.')
    st.download_button('CSV · جميع التشغيلات',pd.DataFrame(rows).to_csv(index=False).encode('utf-8-sig'),'expansion_replications.csv','text/csv')
    st.download_button('CSV · المقارنة والفروق',pd.DataFrame(delta).to_csv(index=False).encode('utf-8-sig'),'expansion_paired_differences.csv','text/csv')
