"""Streamlit annual operations module. Integrated by Stage 6 app.py."""
from dataclasses import asdict
import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from annual_plan import default_plan,TaskSpec,plan_rows,EPOCH,date_label
from annual_inventory import StockPolicy,DEFAULT_FEED,DEFAULT_FRAMES
from annual_engine import AnnualSimulation
from visualization_3d import render_3d
from annual_experiments_ui import annual_experiments_dashboard


def number(label,key,value,min_value=0.0,step=1.0):
    return float(st.number_input(label,min_value=float(min_value),value=float(value),step=float(step),key=key))


def stock_form(label,key,default,step):
    st.markdown("**"+label+"**")
    return StockPolicy(
        number("Initial stock",key+"_initial",default.initial,step=step),
        number("Reorder point",key+"_point",default.reorder_point,step=step),
        number("Order quantity",key+"_quantity",default.order_quantity,min_value=step,step=step),
        number("Lead time (days)",key+"_lead",default.lead_days,min_value=.25,step=.25),
        number("Unit purchase cost (JOD)",key+"_cost",default.unit_cost,step=.1),
    )


def export_csv(label,rows,name):
    st.download_button(label,pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig"),name,"text/csv")


def annual_dashboard(settings,scenario,seed,base,scenario_options):
    st.title("Annual apiary operations")
    st.caption(f"Selected plan: {scenario} • Seed {seed} • {settings.trucks} trucks • {settings.workers} workers")
    st.info("Illustrative 2027 calendar. All work dates, durations, inventory policies and yield assumptions are editable—not verified owner data.")
    defaults=default_plan()
    with st.expander("Configure annual calendar and inventory"):
        st.write("Each of the 15 hive batches follows the stages below in order. Change release/deadline dates using YYYY-MM-DD HH:MM. Durations are minutes per batch. Move durations and crew size use the transport model, not the work-duration cells.")
        editable=["key","name","release","deadline","kind","duration_min","duration_mode","duration_max","crew","feed_per_hive","frames_per_hive","potential_yield_per_hive"]
        df=pd.DataFrame(plan_rows(defaults))[editable]
        edited=st.data_editor(df,hide_index=True,disabled=["key","name","kind"],num_rows="fixed",key="annual_calendar")
        st.caption("Shift applies to non-transport tasks; complete truck trips may run overnight.")
        c1,c2=st.columns(2)
        with c1:start=number("Work shift starts (hour)","annual_shift_start",8,0,.5)
        with c2:end=number("Work shift ends (hour)","annual_shift_end",18,0,.5)
        a,b=st.columns(2)
        with a:feed=stock_form("Feed (kg)","annual_feed",DEFAULT_FEED,1)
        with b:frames=stock_form("Frames (units)","annual_frames",DEFAULT_FRAMES,1)
    raw=edited.to_dict("records")
    by_key={r["key"]:r for r in raw}
    plan=[]
    valid=True
    try:
        for s in defaults:
            fields=asdict(s);fields.update(by_key[s.key])
            if fields["crew"]!=int(fields["crew"]) or fields["frames_per_hive"]!=int(fields["frames_per_hive"]):
                raise ValueError("Crew and frames must be whole numbers.")
            fields["crew"]=int(fields["crew"]);fields["frames_per_hive"]=int(fields["frames_per_hive"])
            plan.append(TaskSpec(**fields))
        m=AnnualSimulation(settings,plan,feed,frames,seed,start,end)
    except (ValueError,TypeError,KeyError,OverflowError) as e:
        st.error("Invalid inputs: "+str(e))
        valid=False
    signature={"settings":asdict(settings),"scenario":scenario,"seed":seed,"calendar":raw,
               "feed":asdict(feed),"frames":asdict(frames),"shift_start":start,"shift_end":end,
               "base":asdict(base),"scenario_options":scenario_options.copy()}
    clicked=st.button("Run annual simulation",type="primary",disabled=not valid)
    if valid and (clicked or "annual_run" not in st.session_state):
        try:
            with st.spinner("Running annual SimPy event model..."):
                result=m.run()
            st.session_state["annual_run"]={"result":result,"inputs":signature}
        except (ValueError,RuntimeError) as e:
            st.error(str(e))
    if "annual_run" not in st.session_state:return
    stored=st.session_state["annual_run"];r=stored["result"];active=stored["inputs"]
    st.caption(f"Showing: {active['scenario']} • Seed {r['seed']} • {r['completed_jobs']} completed batch-stage jobs")
    if not valid or active!=signature:st.warning("Inputs differ from the displayed run. Run annual simulation to apply changes.")
    view=st.radio("Annual view",["Calendar & performance","Inventory","Rajib 3D replay","Annual experiments","Detailed records"],horizontal=True,key="annual_view")
    if view=="Calendar & performance":
        a,b,c,d=st.columns(4)
        a.metric("Completed batch jobs",r["completed_jobs"])
        b.metric("Rajib on time",f"{r['rajib_on_time']} / {r['total_hives']}")
        c.metric("Stockout-affected jobs",r["stockout_jobs"])
        d.metric("Annual operation finished",r["completion_date"][:10])
        a,b,c,d=st.columns(4)
        a.metric("Estimated yield (kg)",f"{r['estimated_yield_kg']:.1f}")
        b.metric("Estimated loss (kg)",f"{r['estimated_loss_kg']:.1f}")
        c.metric("Estimated cost (JOD)",f"{r['estimated_cost_jod']:,.2f}")
        d.metric("Maximum waiting jobs",r["max_queue"])
        if r["rajib_all_on_time"]:st.success("All hives reached Rajib before or at its configured deadline in this simulated year.")
        else:st.warning(f"{r['rajib_late']} hives missed the Rajib deadline in this simulated year.")
        if not r["all_stages_by_year_end"]:st.error("At least one annual stage continued beyond the reference year's end.")
        df=pd.DataFrame(r["summary"])
        df["First start"]=pd.to_datetime(df["actual_start"]);df["Last completion"]=pd.to_datetime(df["actual_finish"])
        df["Deadline"]=pd.to_datetime(df["deadline"]);df["Status"]=df["late_hives"].apply(lambda x:"Late hives" if x else "All on time")
        f=px.timeline(df,x_start="First start",x_end="Last completion",y="task",color="Status",
            color_discrete_map={"All on time":"#6a9a75","Late hives":"#cf7954"},
            hover_data={"late_hives":True,"mean_wait_hours":":.2f"},title="Actual stage spans and calendar deadlines")
        f.add_trace(go.Scatter(x=df["Deadline"],y=df["task"],mode="markers",name="Deadline",marker=dict(symbol="diamond",size=9,color="#e0b75f")))
        f.update_yaxes(autorange="reversed",title=None,categoryorder="array",categoryarray=list(df["task"]))
        f.update_layout(height=550,xaxis_title="Illustrative reference year 2027",legend_title=None)
        st.plotly_chart(f)
        st.caption("Bars span first start to last completion, including waiting gaps between individual batches. Diamonds show the fixed deadline.")
        st.subheader("Seasonal workload")
        monthly=pd.DataFrame(r["monthly"])
        long=monthly.melt(id_vars="month",value_vars=["worker_hours","vehicle_hours"],var_name="Resource",value_name="Busy hours")
        st.plotly_chart(px.bar(long,x="month",y="Busy hours",color="Resource",barmode="group",title="Monthly occupied resource-hours"))
        a,b,c,d=st.columns(4)
        a.metric("Worker busy hours",f"{r['worker_hours']:,.1f}")
        b.metric("Vehicle busy hours",f"{r['vehicle_hours']:,.1f}")
        c.metric("Calendar worker utilization",f"{r['annual_worker_utilization']:.2f}%")
        d.metric("Calendar vehicle utilization",f"{r['annual_vehicle_utilization']:.2f}%")
        st.caption("Calendar utilization uses the entire simulated year (24 hours/day) as the denominator; compare monthly busy hours for peak pressure, not shift utilization.")
        st.subheader("Stage-level delays")
        st.dataframe(df[["task","planned_start","deadline","actual_finish","on_time_hives","late_hives","mean_wait_hours","mean_stock_wait_hours","mean_dependency_delay_hours","stockout_batches"]].round(2),hide_index=True)
        st.subheader("Seasonal production sensitivity")
        st.dataframe(pd.DataFrame(r["production"]).round(3),hide_index=True)
        st.caption("Yield and loss are modeled sensitivity proxies based on editable potential yields and delay rates, not agronomic predictions.")
        st.subheader("Modeled cost breakdown")
        costs=pd.DataFrame({"Category":["Labor","Vehicle operation","Purchased inventory","Resource fixed allocation"],"Estimated JOD":[r["labor_cost_jod"],r["vehicle_cost_jod"],r["inventory_cost_jod"],r["fixed_cost_jod"]]})
        st.plotly_chart(px.bar(costs,x="Category",y="Estimated JOD"))
        st.caption("Purchase cost includes simulated stock receipts; initial stock is excluded. Rates do not represent verified invoices or overtime premiums.")
    elif view=="Inventory":
        st.subheader("Feed and frame inventory")
        stock=pd.DataFrame(r["inventory"])
        st.dataframe(stock.round(3),hide_index=True)
        a,b,c=st.columns(3)
        a.metric("Stockout-affected jobs",r["stockout_jobs"])
        b.metric("Total stock-blocked job-hours",f"{r['stock_wait_hours']:.1f}")
        c.metric("Purchased stock cost (JOD)",f"{r['inventory_cost_jod']:.2f}")
        log=pd.DataFrame(r["inventory_log"])
        log["Date"]=pd.to_datetime(EPOCH)+pd.to_timedelta(log["minute"],unit="m")
        for item,unit in (("feed","kg"),("frames","units")):
            sub=log[log["item"]==item]
            f=px.line(sub,x="Date",y="stock",line_shape="hv",title=f"{item.title()} stock ({unit})")
            f.add_hline(y=active[item]["reorder_point"],line_dash="dash",line_color="#dbb56a",annotation_text="Reorder point")
            for event,symbol,color in [("ORDER","triangle-up","#e5b96b"),("RECEIPT","circle","#6cad83")]:
                part=sub[sub["event"]==event]
                f.add_trace(go.Scatter(x=part["Date"],y=part["stock"],mode="markers",name=event,marker=dict(symbol=symbol,color=color,size=8),text=part["quantity"],hovertemplate="Quantity: %{text}<extra></extra>"))
            f.update_yaxes(rangemode="tozero",title=unit)
            st.plotly_chart(f)
        st.caption("Inventory is never negative. A job waits for missing materials; orders arrive after the configured lead time. Stock wait is cumulative batch-job time, not elapsed calendar time.")
        affected=pd.DataFrame([j for j in r["jobs"] if j["stockout"]])
        if not affected.empty:
            st.subheader("Jobs affected by a stock shortage")
            affected["Ready"]=affected["ready"].map(date_label);affected["Started"]=affected["start"].map(date_label)
            st.dataframe(affected[["batch","task","Ready","Started","stock_wait_min","resource_wait_min","shift_wait_min"]].round(2),hide_index=True)
        export_csv("Export inventory transactions",r["inventory_log"],"annual_inventory_events.csv")
    elif view=="Rajib 3D replay":
        st.subheader("October move to Rajib")
        st.caption("Actual movement events from the annual run, including upstream preparation delays. Only Rajib movement is shown, not concurrent annual jobs.")
        a,b,c=st.columns(3)
        a.metric("Delivered on time",r["rajib_on_time"])
        b.metric("Late",r["rajib_late"])
        c.metric("Dispatch-window length",f"{r['rajib_replay']['total_time']/60:.2f} h")
        render_3d(r["rajib_replay"],height=760)
    elif view=="Annual experiments":
        annual_experiments_dashboard(r,active)
    else:
        st.subheader("Batch-stage records")
        jobs=pd.DataFrame(r["jobs"])
        for column in ("planned","ready","start","complete","deadline"):
            jobs[column+"_date"]=jobs[column].map(date_label)
        st.dataframe(jobs[["batch","task","hives","planned_date","ready_date","start_date","complete_date","deadline_date","late_min","stock_wait_min","shift_wait_min","resource_wait_min","truck"]].round(2),hide_index=True)
        export_csv("Export annual batch-stage records",jobs,"annual_batch_jobs.csv")
        export_csv("Export stage summary",r["summary"],"annual_stage_summary.csv")
        export_csv("Export resource intervals",r["resource_intervals"],"annual_resource_intervals.csv")
        st.download_button("Export model input assumptions",json.dumps(active,indent=2,default=str),"annual_model_inputs.json","application/json")
        st.download_button("Export actual Rajib event timeline",json.dumps(r["rajib_replay"]["timeline"],indent=2),"annual_rajib_timeline.json","application/json")
