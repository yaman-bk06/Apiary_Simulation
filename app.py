"""Updated course-aligned Apiary Operations Lab. Run: python -m streamlit run app.py"""
import json, math
from dataclasses import replace
from statistics import mean,stdev
import pandas as pd
import plotly.express as px
import streamlit as st
from model import Apiary,Config,SITES,route,date_label,day
from queue_tables import single_example,multi_example,course_table,metrics
from verification import verify
from scenario_panel import toggle, open_panel
from transport_analysis import transport_ledger
from visualization_3d import render_3d, build_html
from expansion_ui import show_report, show_report_queue, show_expansion
from report_source import TABLES
from expansion import watch_expansion, Expansion
from integrated_ui import active_context, controls, header, comparison, queue_section, inventory_section, experiment_section, frame
from analysis_core import nominal_servers, queue_events

st.set_page_config(page_title='Apiary Operations Lab 3D',page_icon='🐝',layout='wide')
st.markdown("""<style>
.block-container{padding-top:1.75rem;max-width:1500px}
[data-testid=stMetric]{background:linear-gradient(130deg,#203a31,#294c3d);color:#f1f4e7;border:1px solid #648b6655;border-radius:12px;padding:14px}
[data-testid=stMetric] label,[data-testid=stMetricValue]{color:#f5e6ba}
[data-testid=stSidebar] h1{font-size:1.35rem}
h1,h2,h3{letter-spacing:-.035em}
div[data-testid=stDataFrame]{border:1px solid #98aa9344;border-radius:8px}
[data-testid=stSidebar]{min-width:min(395px,92vw)}
.scenario-result{width:100%;font-size:12px;text-align:center;font-variant-numeric:tabular-nums}
.scenario-result td,.scenario-result th{padding:7px 4px!important;text-align:center}
.scenario-result thead{background:#203d36;color:#ffe3a3}
.st-key-scenario_drawer{border-color:#8b986e!important}
</style>""",unsafe_allow_html=True)
PAGES=['1 · Introduction | النظام','2 · Probability | الاحتمالات','3 · Queueing | الطوابير','4 · Inventory | المخزون','5 · 3D Simulation | المشهد','6 · Experiments & Verification','7 · مختبر اتخاذ القرار','8 · التقرير المرجعي']
st.sidebar.title('Apiary Operations Lab')
st.sidebar.caption('V10 • 150 خلية | دورة تشغيلية')
st.sidebar.button('Close scenario' if st.session_state.get('panel_open') else 'Scenario',on_click=toggle,key='sc_toggle',width='stretch',type='primary')
open_panel(PAGES[4])
global_slot=st.sidebar.container()
if st.session_state.get('expansion_requested'):
    plan,sd=st.session_state.pop('expansion_requested')
    with st.spinner('تشغيل خطة التوسع في SimPy...'):
        st.session_state.r=watch_expansion(plan,sd)
    st.session_state.boot={}
    st.session_state.watching=None
if 'page' not in st.session_state:st.session_state.page=PAGES[4]
page=st.sidebar.radio('مساحات المشروع بالترتيب',PAGES,key='page')
st.sidebar.divider()
st.sidebar.caption('الإعدادات اليدوية القديمة (لا تُطبق إلا بالزر أدناه)')
seed=int(st.sidebar.number_input('Random seed (manual)',0,1_000_000,42,1))
strategy=st.sidebar.selectbox('خطة العمال', ['alternating','shared','urgent'],format_func={'alternating':'يوم حقل / يوم مستودع','shared':'تقاسم الموارد حسب FIFO','urgent':'أولوية حماية البراويز والتعبئة'}.get)
with st.sidebar.expander('الموارد والمخزون',expanded=False):
    workers=st.number_input('العمال',4,12,6,1)
    trucks=st.number_input('العربات',1,5,3,1)
    cabinets=st.number_input('الخزانات (200 برواز/خزان افتراض)',1,6,2,1)
    initial_stock=st.number_input('رصيد براويز البداية (افتراض)',0,int(cabinets)*200,0,10)
    packing_points=st.number_input('نقاط التعبئة',1,4,2,1)
    tanks=st.number_input('المنضجات (100 كغ لكل واحد)',1,4,2,1)
    storage_policy=st.radio('سياسة الحفظ',['auto','wrap'],format_func={'auto':'التخزين أولاً ثم التغليف','wrap':'التغليف دون خزان للبراويز النهائية'}.get)
with st.sidebar.expander('التوزيعات والطقس'):
    warm=st.number_input('الأيام الدافئة للطيون (مدخل ثابت غير مُعاير)',0,7,4,1)
    p_low=st.number_input('P(4 kg) افتراض',0.,1.,.2,.05)
    p_mid=st.number_input('P(8 kg) افتراض',0.,1.,.6,.05)
    p_high=1-p_low-p_mid
    st.caption(f'P(15 kg) = {p_high:.2f}')
    weather=st.selectbox('طقس يناير',['random','normal','severe'],format_func={'random':'احتمالي 1/7','normal':'عادي','severe':'شديد (اختبار ضغط)'}.get)
    fault=st.number_input('احتمال خلل لكل يوم طلب نقل',0.,1.,.10,.05)
with st.sidebar.expander('قيم تحتاج تثبيتًا'):
    cap_j=st.selectbox('حمولة يناير',[50,30],index=0)
    cap_o=st.selectbox('حمولة أكتوبر',[30,50],index=0)
    mcrew=st.number_input('عدد مشغلي الماكينة (افتراض)',1,3,1,1)
    handle=st.number_input('تحميل/تفريغ البراويز (دقائق، افتراض)',5,40,20,5)
    repair=st.number_input('إصلاح العربة (دقائق، افتراض)',0,90,60,15)
    pack_kg=st.number_input('حجم دفعة التعبئة (كغ، افتراض)',1.,10.,5.,1.)
    shop_kg=st.number_input('دفعة شحن للمتجر (كغ، افتراض)',25.,250.,100.,25.)
    extra_worker_cost=st.number_input('كلفة العامل الإضافي للدورة (د.أ؛ 0 = غير معلومة)',0.,2000.,0.,10.)
    extra_truck_cost=st.number_input('كلفة العربة الإضافية للدورة (د.أ؛ 0 = غير معلومة)',0.,5000.,0.,10.)
    extra_pack_cost=st.number_input('كلفة نقطة التعبئة الإضافية (د.أ؛ 0 = غير معلومة)',0.,2000.,0.,10.)
cfg=Config(seed=seed,workers=int(workers),trucks=int(trucks),storage_capacity=int(cabinets)*200,initial_stock=int(initial_stock),packing_points=int(packing_points),tanks=int(tanks),warm_days=int(warm),p_low=p_low,p_mid=p_mid,p_high=max(0.,p_high),weather_mode=weather,transport_fault=fault,january_capacity=cap_j,october_capacity=cap_o,machine_crew=int(mcrew),frames_handling_min=int(handle),fault_repair_min=int(repair),pack_kg=pack_kg,shop_batch_kg=shop_kg,strategy=strategy,storage_policy=storage_policy,worker_extra_cost=extra_worker_cost,truck_extra_cost=extra_truck_cost,packing_extra_cost=extra_pack_cost)
valid=p_high>=-1e-8
if not valid:st.sidebar.error('مجموع احتمالي 4 و8 كغ يجب ألا يتجاوز 1.')
run_btn=st.sidebar.button('استبدال التشغيل بالإعدادات اليدوية',type='primary',disabled=not valid, use_container_width=True)
if 'r' not in st.session_state or run_btn:
    try:
        with st.spinner('تشغيل محرك الأحداث SimPy...'):
            r=Apiary(cfg if valid else Config()).run() if run_btn else watch_expansion(Expansion(),42)
        st.session_state.r=r;st.session_state.boot={};st.session_state.watching=None
    except (ValueError,AssertionError,RuntimeError) as e:
        st.error(f'تعذر تشغيل هذه الإعدادات: {e}')
        if 'r' not in st.session_state:st.stop()
r=st.session_state.r;s=r['summary'];active=Config(**r['config'])
e,baseline=active_context(r)
with global_slot:
    controls(r)
header(r,e)
st.sidebar.caption(f'التشغيل المعروض: seed {active.seed} • {active.workers} workers • {active.trucks} trucks')
if r.get('expansion'):st.sidebar.success(f"مختبر التوسع · {active.trucks} شاحنات · {r['expansion']['shops']} متجر")
elif r.get('scenario'):st.sidebar.caption('المشهد مرتبط بقرار '+r['scenario']['decision']+' · تشغيل الإعدادات اليدوية يعيد الوضع الأصلي.')
elif cfg!=active:st.sidebar.warning('الإعدادات تغيرت؛ اضغط تشغيل الدورة لتطبيقها.')
st.sidebar.caption('التضاريس والمواعيد غير المثبتة والاحتمالات الناقصة افتراضات ظاهرة وليست قياسات ميدانية.')
def download(label,rows,fn):
    frame=pd.DataFrame(rows)
    st.download_button(label,frame.to_csv(index=False).encode('utf-8-sig'),fn,'text/csv',key=fn)
def table(rows):
    df=pd.DataFrame(rows)
    st.dataframe(df,hide_index=True,use_container_width=True)
    return df
def date_rows(rows,fields):
    return [{**x,**{k:date_label(x[k]) for k in fields if k in x}} for x in rows]
def summary_metrics():
    a,b,c,d=st.columns(4)
    a.metric('الخلايا في راجب عند النهاية',f"{s['hives_final']} / 150")
    b.metric('العسل المعبأ / المستلم',f"{s['shop_kg']:,.1f} kg")
    c.metric('خسارة عسل مقدّرة',f"{s['loss_kg']:,.1f} kg")
    d.metric('براويز متضررة',s['damaged'])
    if r.get('retail'):
        a,b,c=st.columns(3);a.metric('المبيعات التجريبية',f"{s['retail_sold_kg']:.1f} kg");b.metric('طلب غير ملبّى',f"{s['retail_unmet_kg']:.1f} kg");c.metric('زمن توزيع مارس',f"{s['march_hours']:.2f} h")
def goto3d(minute,station):
    st.session_state.boot={'minute':float(minute),'inside':station in ['extractor','packing','stock','wrapping','opening','tank','receiving'],'station':station}
    st.session_state.page=PAGES[4]
def goto_trip(minute,entity):
    st.session_state.boot={'minute':float(minute),'inside':False,'station':'transport','trip':entity}
    st.session_state.page=PAGES[4]
if page==PAGES[0]:
    st.title('Chapter 1 · النظام والمشكلة')
    st.write('محاكاة دورة المنحل (20/9/2026 إلى منتصف 10/2027) لإيجاد اختناقات نقل وجني وفرز العسل باستخدام موارد مشتركة.')
    summary_metrics()
    st.subheader('System and components')
    table([{'مفهوم':'Entities','تمثيل':'150 خلية، خمس مجموعات تشغيلية؛ براويز وعسل ومجموعات نقل'},{'مفهوم':'Resources','تمثيل':f'{active.workers} عمال / {active.trucks} شاحنات · {e["identity"]["shops"]} متجر'},{'مفهوم':'Events','تمثيل':'إتاحة، تحميل، وصول، قطف، فرز، تعبئة، تخزين، تغليف أو تلف'},{'مفهوم':'State','تمثيل':'مواقع الخلايا، العمال المتاحون، الطوابير والأرصدة والكمية المعبأة'},{'مفهوم':'Classification','تمثيل':'Discrete-event, dynamic, stochastic, coupled'}])
    st.subheader('الموارد الفعلية في التشغيل المعتمد')
    table(e['resources'])
    comparison(e,['march_hours','shop_kg','retail_sold_kg'])
    st.subheader('التقويم التشغيلي المستخدم')
    table(date_rows(r['stages'],['planned','actual']))
    st.caption('تواريخ يناير 10 ومارس 5 والتجميع 17 سبتمبر وموقع تهيئة البداية وتوزيع مارس اختيارات نمذجة معلنة؛ راجعها مع صاحب المنحل.')
    st.subheader('المواقع والمسارات')
    table([{'الموقع':v['name'],'الوصف':v['role'],'من المتجر (دقيقة)':v['from_shop'],'المصدر':'مسار مقترح افتراضي' if k=='SHOP2' else 'افتراض 3 دقائق' if k=='WAREHOUSE' else 'التقرير المرفق'} for k,v in r.get('sites',SITES).items()])
    st.info('راجب–كريمة: 20 دقيقة. النعيمة–راجب: 40 دقيقة. الروابط الأخرى تُقدّر عبر عجلون. هندسة الخريطة غير مساحية.')
    st.button('انتقل إلى المشهد 3D',on_click=goto3d,args=(0,'calendar'))
elif page==PAGES[1]:
    st.title('Chapter 2 · Probability as using in simulation')
    st.warning('توزيع الأوزان لإنتاج الخلية افتراضي وقابل للتعديل. المشاهدات الفعلية غير متوفرة؛ العدد 8 كغ الأكثر شيوعًا حسب تقرير المنحل.')
    probs=[active.p_low,active.p_mid,active.p_high];xs=[4,8,15]
    cumulative=0;rows=[]
    for x,p,n in zip(xs,probs,[4,6,7]):
        begin=cumulative;cumulative+=p
        rows.append({'X (kg)':x,'Frames':n,'PMF P(X=x)':p,'CDF F(x)':cumulative,'U interval':f'[{begin:.3f}, {cumulative:.3f})'})
    a,b=st.columns(2)
    with a:
        table(rows)
        mu=sum(x*p for x,p in zip(xs,probs));var=sum((x-mu)**2*p for x,p in zip(xs,probs))
        st.metric('E[X] — expected yield',f'{mu:.2f} kg');st.metric('Variance / SD',f'{var:.2f} / {math.sqrt(var):.2f}')
    with b:
        st.plotly_chart(px.bar(pd.DataFrame(rows),x='X (kg)',y='PMF P(X=x)',title='Discrete probability mass'),use_container_width=True)
        st.plotly_chart(px.line(pd.DataFrame(rows),x='X (kg)',y='CDF F(x)',line_shape='hv',markers=True,title='Cumulative distribution'),use_container_width=True)
    st.subheader('السحبات الفعلية قبل خسائر الطقس والتأخير')
    frame(e['probability'])
    pm=e['probability_math']
    st.write(f"E[X] = 4 × {active.p_low:.2f} + 8 × {active.p_mid:.2f} + 15 × {active.p_high:.2f} = {pm['expected']:.2f} kg؛ عدد السحبات المسجلة: {pm['n']}.")
    st.caption('توسيع الموارد لا يغيّر توزيع الإنتاج المفترض. الأثر يظهر في الخسائر والتأخير والكمية التي تصل للمتاجر.')
    comparison(e,['loss_kg','sorting_days','shop_kg','retail_sold_kg'])
    with st.expander('مثال الفصل الثاني في التقرير — عسل الدفعة من 8 براويز'):
        st.dataframe(pd.DataFrame(TABLES[4][1:],columns=TABLES[4][0]),hide_index=True,width='stretch')
        batch_x=[8.,10.7,16.8];batch_p=[.25,.50,.25]
        batch_mu=sum(x*p for x,p in zip(batch_x,batch_p));batch_var=sum(p*(x-batch_mu)**2 for x,p in zip(batch_x,batch_p))
        st.write(f'التوقع {batch_mu:.2f} كغ · التباين {batch_var:.2f} · الانحراف المعياري {math.sqrt(batch_var):.2f} كغ.')
        st.caption('هذا مثال مستقل عن توزيع إنتاج الخلية في المحرك. احتمالات الجدول افتراضية كما يوضح التقرير.')
    st.subheader('Bernoulli — خلل النقل والطقس')
    table([{'المتغير':'خلل في يوم طلب النقل','P(1)':active.transport_fault,'P(0)':1-active.transport_fault,'الأثر':'نوع ومدة الخلل افتراضان؛ غياب يضاعف خدمة التحميل/التفريغ'}, {'المتغير':'يناير شديد','P(1)':active.severe_weather,'P(0)':1-active.severe_weather,'الأثر':'تأخير 14 يومًا وخفض أول إنتاج لاحق 50%'}])
    st.write(f'يناير في التشغيل الحالي: **{"طقس شديد" if s["severe_january"] else "طقس عادي"}**')
    fault_events=[e for e in r['events'] if e['kind']=='TRANSPORT_FAULT']
    st.dataframe(pd.DataFrame(date_rows(fault_events,['time'])),hide_index=True)
    st.caption('الأرقام العشوائية للإنتاج مرتبطة بالبذرة ومعرف الخلية/الموسم. زمن الخدمة ثابت في المثال التعليمي، والوصولات الفعلية للمستودع ناتجة عن مراحل المحرك.')
elif page==PAGES[2]:
    st.title('Chapter 3 · Queueing Simulation')
    st.caption('جدول الشريحة 34 للخادم الواحد، والشريحة 84 للخوادم المتعددة. البيانات الفعلية من سجل SimPy، لا حركة الرسوم.')
    integrated,example,actual,history,transport=st.tabs(['تحليل الخطة المعتمدة','الأمثلة المحلولة من التقرير','جداول التشغيل الفعلي','Event order & queue graph','دورة رحلة النقل'])
    with integrated:
        queue_section(r,e,baseline)
    with example:
        st.subheader('جدول المحاكاة الوارد في التقرير المرفق')
        show_report_queue()
        st.divider()
        st.subheader('Single-server | ماكينة الفرز')
        st.dataframe(pd.DataFrame(single_example()),hide_index=True,use_container_width=True)
        a,b,c=st.columns(3);a.metric('Mean wait','7 min');b.metric('Idle','22 min');c.metric('Utilization','82.54%')
        st.latex(r'B_i=\max(A_i,E_{i-1}),\ E_i=B_i+S_i,\ W_i=B_i-A_i,\ T_i=E_i-A_i')
        st.subheader('Multi-server | نقطتا التعبئة')
        st.dataframe(pd.DataFrame(multi_example()),hide_index=True,use_container_width=True)
        a,b,c=st.columns(3);a.metric('Mean wait','4 min');b.metric('Utilization / server','93.02%');c.metric('Wait probability','75%')
        st.caption('وصولات المثال افتراضية؛ مدة الفرز 13 دقيقة معلومة، وتعبئة 5 كغ تستغرق 10 دقائق. المثال التعليمي معزول عن تشغيل الدورة.')
        download('CSV: single-server example',single_example(),'ch3_single_example.csv')
        download('CSV: multi-server example',multi_example(),'ch3_multi_example.csv')
    with actual:
        station=st.selectbox('المحطة',['extractor','packing','opening','transport','wrapping','prepare','harvest'],format_func={'extractor':'ماكينة الفرز','packing':'التعبئة','opening':'فتح البراويز','transport':'النقل','wrapping':'التغليف','prepare':'التهيئة','harvest':'القطف'}.get)
        nserver=nominal_servers(r,station)
        records=[x for x in r['tasks'] if x['station']==station]
        if station in ('extractor','packing'):
            rows=course_table(r['tasks'],station,active.packing_points if station=='packing' else 1)
        else:
            rows=[{'Customer':x['entity'],'Arrival':date_label(x['arrival']),'Begins':date_label(x['start']),'Ends':date_label(x['end']),'Service':x['service'],'Wait':x['wait'],'In system':x['system'],'Workers':','.join(map(str,x['workers'])),'Truck':x['truck'],'event minute':x['start']} for x in sorted(records,key=lambda x:x['arrival'])]
        m=metrics(r['tasks'],station,max(1,nserver))
        a,b,c,d=st.columns(4);a.metric('Customers',m['n']);b.metric('Mean wait',f"{m['wait']:.1f} min");c.metric('Wait probability',f"{m['wait_prob']:.1f}%");d.metric('Mean queue',f"{m['queue']:.2f}")
        if station in ('extractor','packing'):
            a,b,c=st.columns(3);a.metric('Utilization (calendar)',f"{m['util']:.2f}%");b.metric('Max queue',m['max_queue']);c.metric('Server idle total',f"{m['idle']/60:.1f} h")
            st.caption('زمن القياس من أول وصول إلى آخر انتهاء للمحطة، ويشمل الليالي وفترات الوردية. الخمول محسوب حسب ترتيب الخدمة الفعلي.')
        st.dataframe(pd.DataFrame(rows).round(2),hide_index=True,use_container_width=True,height=450)
        if rows:
            choices=[f"{i+1} | {x['Customer']}" for i,x in enumerate(rows)]
            ix=st.selectbox('اختر صفًا للانتقال إلى حدث الخدمة في 3D',range(len(rows)),format_func=lambda i:choices[i])
            st.button('عرض الصف في المشهد',type='primary',on_click=goto_trip if station=='transport' else goto3d,args=(rows[ix]['event minute'],rows[ix]['Customer'] if station=='transport' else station))
            download('تصدير جدول التشغيل CSV',rows,f'ch3_{station}_actual.csv')
        st.info('الوصول بين المحطات مشتق من حدث المرحلة السابقة. بدء الخدمة قد يتأخر بسبب الوردية أو توفر العامل أو سعة المنضج؛ محاكاة التشغيل ليست FIFO بسيطة بمعزل عن هذه القيود.')
    with history:
        st.subheader('ترتيب الأحداث زمنيًا (الشريحة 24)')
        kind=st.selectbox('محطة الأحداث',['all','extractor','packing','opening','transport','stock','wrapping'])
        rows=[x for x in r['events'] if kind=='all' or x['station']==kind]
        st.dataframe(pd.DataFrame(date_rows(rows,['time'])),hide_index=True,height=420,use_container_width=True)
        download('تصدير سجل الأحداث',rows,'ch3_event_log.csv')
        st.subheader('Queue length over clock time')
        stn=st.selectbox('المحطة للرسم',['extractor','packing','opening','transport','wrapping'],key='chart_station')
        series=[{'Clock':date_label(x['minute']),'Queue':x['queue'],'minute':x['minute']} for x in queue_events(r,stn)['series']]
        if series:st.plotly_chart(px.line(pd.DataFrame(series),x='minute',y='Queue',line_shape='hv',hover_data=['Clock'],title='Time-weighted queue'),use_container_width=True)
        else:st.info('لم يتكون طابور لهذه المحطة في التشغيل الحالي.')
    with transport:
        st.subheader('من صف الطابور إلى لحظة وصول الشاحنة')
        ledger=transport_ledger(r)
        st.caption('كل صف رحلة من سجل SimPy. وصول الطلب إلى الطابور A ليس وصول الشاحنة إلى الوجهة. S يشمل الإصلاح (إن وجد) والتحميل والسير والتفريغ والعودة.')
        horizon=r['end']
        util=100*sum(x['service'] for x in ledger)/(active.trucks*horizon) if horizon else 0
        a,b,c,d=st.columns(4)
        a.metric('الرحلات المكتملة',len(ledger))
        b.metric('متوسط الانتظار W',f"{mean(x['wait'] for x in ledger):.1f} min" if ledger else '—')
        c.metric('متوسط الخدمة S',f"{mean(x['service'] for x in ledger):.1f} min" if ledger else '—')
        d.metric('انشغال العربات / الدورة',f"{util:.2f}%")
        st.latex(r'W=B-A,\quad S=E-B,\quad T=W+S=E-A')
        st.caption('الانشغال = مجموع دقائق حجز العربات ÷ (عدد العربات × زمن الدورة بالكامل)، بما فيه أيام عدم العمل. لا يمثل انشغال الوردية.')
        cols=['entity','truck','origin','destination','cargo','quantity','unit','wait','repair','load','outbound','unload','return_min','service','system']
        st.dataframe(pd.DataFrame(ledger)[cols].round(2),hide_index=True,use_container_width=True)
        download('تصدير تفاصيل كل رحلة وأرقام الأحداث',ledger,'ch3_transport_ledger.csv')
        if ledger:
            k=st.selectbox('الرحلة المراد تحليلها',range(len(ledger)),format_func=lambda i:f"{ledger[i]['entity']} · T{ledger[i]['truck']} · {ledger[i]['origin']} → {ledger[i]['destination']}")
            j=ledger[k]
            phases=[('queue_enter','A: وصول الطلب'),('service_start','B: حجز الموارد'),('load_start','بدء التحميل'),('depart','المغادرة'),('arrive','وصول الشاحنة / بدء التفريغ'),('deliver','تسليم الحمولة'),('end','E: العودة وتحرير الموارد')]
            st.dataframe(pd.DataFrame([{'Event':label,'Clock':date_label(j[key]),'Event ID':j['event_ids'][key],'Elapsed from A (min)':round(j[key]-j['queue_enter'],2)} for key,label in phases]),hide_index=True,use_container_width=True)
            phase=st.selectbox('الحدث لعرضه مباشرة في 3D',range(len(phases)),format_func=lambda i:phases[i][1])
            st.button('عرض الشاحنة عند هذا الحدث',type='primary',on_click=goto_trip,args=(j[phases[phase][0]],j['entity']))
            st.info('المناولة الفردية وحركة الأجسام تمثيل بصري داخل الفترات المسجلة؛ عدد الخلايا ينتقل دفعة واحدة عند DELIVER. لا تُضاف أزمنة جديدة إلى نموذج الطوابير.')
elif page==PAGES[3]:
    st.title('Chapter 4 · Inventory Simulation')
    a,b,c,d=st.columns(4);a.metric('المخزون',f"{s['stored']} / {active.storage_capacity}");b.metric('تم تغليفها',s['wrapped']);c.metric('مصابة بالعث',s['damaged']);d.metric('أعيد استخدامها',s['reused'])
    st.info('عداد الخطر يبدأ عند الفرز. البرواز غير المحمي عند الدقيقة 300 يصنف متضررًا. التخزين الأول ثم التغليف هو الوضع الافتراضي، وقرار الإرجاع إلى الخلايا ممثل كإعادة استخدام فورية لأن زمن إعادتها غير مثبت.')
    df=pd.DataFrame(r['inventory'])
    if len(df):
        df['Clock']=df.time.map(date_label)
        st.plotly_chart(px.line(df,x='time',y=['stored','waiting','wrapped','damaged'],line_shape='hv',hover_data=['Clock'],title='Storage / risk state over time'),use_container_width=True)
        st.dataframe(df[['Clock','event','frame','qty','stored','waiting','wrapped','damaged','reused']],hide_index=True,use_container_width=True,height=420)
    download('Inventory transaction log CSV',r['inventory'],'ch4_inventory.csv')
    inventory_section(r,e)
    st.subheader('معادلة الجرد')
    st.write(f"رصيد بداية {active.initial_stock} + تخزين جديد {s['stored_new']} = رصيد نهاية {s['stored']}. لا تتجاوز السعة {active.storage_capacity}.")
    events=[x for x in r['events'] if x['kind'] in ('FRAME_WAIT','FRAME_DAMAGED','FRAME_WRAPPED')]
    if events:
        e=st.selectbox('اختر حدثًا لمتابعة العث/التغليف داخل المستودع',range(len(events)),format_func=lambda j:f"{date_label(events[j]['time'])} | {events[j]['kind']} | {events[j]['entity']}")
        st.button('عرض الحدث داخل المستودع',on_click=goto3d,args=(events[e]['time'],'stock'))
elif page==PAGES[4]:
    st.title('Apiary 3D · المحاكاة التفاعلية'+(' · '+r['scenario']['decision'] if r.get('scenario') else ''))
    st.caption('الكاميرا الحرة: اسحب بالزر الأيسر للنظر، والأيمن للتنقل، والعجلة للتقدم والتراجع، والوسط لتغيير الارتفاع. زر كاميرا حرة يفصل التتبع دون إيقاف المحاكاة. اضغط مبنى المستودع للدخول. انقر خلية، عربة، عاملًا أو محطة لفحص بيانات الحدث. المشهد يعمل دون CDN بعد تثبيت التطبيق.')
    render_3d(r,st.session_state.get('boot'),790)
    summary_metrics()
    st.expander('التقويم والرحلات الفعلية').dataframe(pd.DataFrame(date_rows(r['routes'],['depart','deliver','return_end'])),hide_index=True,use_container_width=True)
    st.download_button('تصدير المشهد الحالي HTML لإعادة العرض دون خادم',build_html(r).encode('utf-8'),'apiary_replay.html','text/html')
elif page==PAGES[5]:
    st.title('Experiments · Verification')
    st.warning('هذه نتائج نموذج محدث بمدخلات ناقصة ومعلنة، لا نتائج ميدانية. لا تعاد استخدام نتائج النموذج السابق ذي سعة 10 خلايا.')
    summary_metrics()
    checks=verify(r);st.subheader(f"فحوص التحقق: {sum(x['Status']=='PASS' for x in checks)} / {len(checks)}");table(checks)
    st.caption('المقارنة بين S0 وقرارات اللوحة موجودة داخل Scenario. الفحوص أدناه تخص التشغيل الحالي.')
    experiment_section(r,e,baseline)
    st.subheader('المخرجات التفصيلية للدورة')
    table(date_rows(r['harvests'],['deadline','finish']))
    download('التصدير الكامل للرحلات',r['routes'],'annual_routes_updated.csv')
    download('مخرجات القطف والخسائر',r['harvests'],'annual_harvest_updated.csv')

elif page==PAGES[6]:
    show_expansion(PAGES[4])
elif page==PAGES[7]:
    show_report()
    st.subheader('ملحق النتائج المحسوبة للخطة المعتمدة')
    comparison(e)
    st.download_button('تصدير الملحق الحسابي ZIP',__import__('analysis_core').evidence_zip(r,baseline),'active_run_'+e['run_id']+'.zip','application/zip')
