"""Streamlit analysis of replicated annual plans; stays separate from 3D playback."""
import json
from collections import defaultdict
from dataclasses import asdict
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from annual_plan import TaskSpec
from annual_inventory import StockPolicy
from transport_engine import TransportConfig
from transport_experiments import wilson
from annual_experiments import compare_annual,decision_candidates,SUCCESS_FIELDS


def csv_download(label,rows,filename):
    frame=pd.DataFrame(rows)
    st.download_button(label,frame.to_csv(index=False).encode("utf-8-sig"),filename,"text/csv")


def annual_experiments_dashboard(annual_result,active):
    st.subheader("Annual scenario experiments")
    st.write("Evaluate the entire annual cycle, not just one transport operation. Each replication is a simulated 365-day reference year using the applied calendar and inventory inputs.")
    if "base" not in active or "scenario_options" not in active:
        st.warning("Click Run annual simulation once to update the saved inputs for this new version.")
        return
    plan=[TaskSpec(**s) for s in annual_result["plan"]]
    base=TransportConfig(**active["base"])
    feed=StockPolicy(**active["feed"]);frames=StockPolicy(**active["frames"])
    opts=active["scenario_options"]
    a,b=st.columns(2)
    with a:n=int(st.number_input("Independent annual replications per scenario",min_value=200,max_value=1000,value=200,step=100,key="annual_n"))
    with b:master_seed=int(st.number_input("Experiment master seed",min_value=0,max_value=1_000_000,value=int(active["seed"]),step=1,key="annual_master_seed"))
    enhanced=st.checkbox("Include inventory-readiness and integrated-plan alternatives (8 scenarios)",value=True,key="annual_enhanced")
    nsc=8 if enhanced else 6
    st.caption(f"{n*nsc:,} simulated years • {nsc} scenarios • same seed sequence across plans for fair comparisons.")
    # Only common model inputs affect comparison; selected single-run scenario is irrelevant.
    fingerprint={"base":active["base"],"calendar":annual_result["plan"],"feed":active["feed"],"frames":active["frames"],
                 "shift_start":active["shift_start"],"shift_end":active["shift_end"],"options":opts,
                 "n":n,"master_seed":master_seed,"enhanced":enhanced}
    if st.button("Run annual scenario experiments",type="primary"):
        bar=st.progress(0.0)
        status=st.empty()
        try:
            def update(done,total,scenario):
                bar.progress(done/total)
                status.caption(f"{scenario} • {done:,} / {total:,} years")
            with st.spinner("Executing full calendar and inventory model..."):
                data=compare_annual(base,plan,feed,frames,shift_start=active["shift_start"],
                    shift_end=active["shift_end"],n=n,master_seed=master_seed,
                    include_inventory=enhanced,progress=update,**opts)
            st.session_state["annual_experiment"]={"data":data,"inputs":fingerprint}
        except (ValueError,RuntimeError) as e:
            st.error(str(e))
        finally:bar.empty();status.empty()
    if "annual_experiment" not in st.session_state:return
    saved=st.session_state["annual_experiment"];data=saved["data"];used=saved["inputs"]
    df=pd.DataFrame(data["summary"]);stage=pd.DataFrame(data["stages"])
    st.caption(f"Displayed experiment: {data['replications']} years per scenario, {len(df)} scenarios, seed {data['master_seed']}.")
    if used!=fingerprint:st.warning("Displayed results use an earlier configuration. Run annual scenario experiments again to apply the changed inputs.")
    metric=st.selectbox("Success criterion",list(SUCCESS_FIELDS),format_func=lambda k:SUCCESS_FIELDS[k],key="annual_success_metric")
    prob=df[metric+"_probability"]
    a,b,c,d=st.columns(4)
    a.metric("Simulated years",f"{data['replications']*len(df):,}")
    b.metric("Baseline success",f"{df.loc[df['scenario']=='Current plan',metric+'_probability'].iloc[0]:.1f}%")
    c.metric("Highest plan success",f"{df.loc[~df['stress_test'],metric+'_probability'].max():.1f}%")
    d.metric("Confidence level","95%")
    colors=["#bd7956" if stress else "#83ac82" for stress in df["stress_test"]]
    f=go.Figure(go.Bar(y=df["scenario"],x=prob,orientation="h",marker_color=colors,
        error_x=dict(type="data",symmetric=False,array=(df[metric+"_ci_high"]-prob).clip(lower=0),arrayminus=(prob-df[metric+"_ci_low"]).clip(lower=0)),
        text=[f"{x:.1f}%" for x in prob],textposition="auto"))
    f.update_layout(title=SUCCESS_FIELDS[metric]+" — probability and 95% Wilson intervals",
        xaxis_title="Success probability (%)",xaxis_range=[0,105],height=max(400,len(df)*52))
    f.update_yaxes(autorange="reversed")
    st.plotly_chart(f)
    st.caption("Orange identifies the weather-delay stress test, not a controllable plan. Intervals are pointwise, not multiple-comparison-adjusted.")
    st.subheader("Modeled decision rule")
    target=float(st.slider("Minimum lower confidence bound (%)",min_value=50,max_value=100,value=95,step=1,key="annual_reliability_target"))
    qualified=decision_candidates(data["summary"],metric,target)
    if qualified:
        candidate=qualified[0]
        st.success(f"Lowest modeled mean cost among qualifying plans: {candidate['scenario']} — "
                   f"{candidate[metric+'_ci_low']:.1f}% lower confidence bound, {candidate['mean_estimated_cost_jod']:,.0f} JOD mean cost.")
    else:
        st.warning("No controllable plan meets this reliability criterion at the selected lower confidence bound. More capacity, inventory or scheduling changes may be needed.")
    st.caption("The rule uses the lower 95% confidence bound rather than the point estimate, then minimizes modeled mean costs. It is conditional on the assumptions and does not establish real-world feasibility.")
    left,right=st.columns(2)
    with left:
        f=px.bar(df,x="scenario",y="mean_estimated_cost_jod",title="Mean modeled cost (JOD)")
        f.update_xaxes(title=None,tickangle=-30);f.update_yaxes(title="JOD")
        st.plotly_chart(f)
    with right:
        f=px.bar(df,x="scenario",y="mean_estimated_loss_kg",title="Mean modeled production loss")
        f.update_xaxes(title=None,tickangle=-30);f.update_yaxes(title="Estimated kg")
        st.plotly_chart(f)
    trade=px.scatter(df,x="mean_estimated_cost_jod",y=metric+"_probability",color="scenario",
        hover_data=["mean_estimated_loss_kg",metric+"_ci_low",metric+"_ci_high"],title="Modeled cost versus reliability")
    trade.update_traces(marker=dict(size=13,line=dict(width=1,color="#86a79a")))
    trade.update_xaxes(title="Mean modeled cost (JOD)");trade.update_yaxes(title="Success probability (%)",range=[-3,105])
    st.plotly_chart(trade)
    st.subheader("Seasonal bottleneck diagnostics")
    peak=st.radio("Peak analysis window",["march","october"],horizontal=True,format_func=str.title,key="annual_peak")
    w=data["windows"][peak]
    st.caption(f"Fixed window for all plans: {w['start']} to {w['end']} ({w['hours']:.1f} calendar hours).")
    util=df[["scenario",f"mean_{peak}_worker_util",f"mean_{peak}_vehicle_util"]].copy()
    util=util.rename(columns={f"mean_{peak}_worker_util":"Workers",f"mean_{peak}_vehicle_util":"Vehicles"})
    util=util.melt(id_vars="scenario",var_name="Resource",value_name="Utilization")
    left,right=st.columns(2)
    with left:
        f=px.bar(util,x="scenario",y="Utilization",color="Resource",barmode="group",title="Occupied share of peak calendar window")
        f.update_yaxes(title="Mean utilization (%)",range=[0,105]);f.update_xaxes(title=None,tickangle=-30)
        st.plotly_chart(f)
    with right:
        f=px.bar(df,x="scenario",y=f"mean_{peak}_mean_queue",title="Time-weighted waiting jobs")
        f.update_yaxes(title="Mean queue (batch jobs)",rangemode="tozero");f.update_xaxes(title=None,tickangle=-30)
        st.plotly_chart(f)
    st.caption("Peak utilization clips all annual resource intervals to the same calendar window. Mean queue is time-weighted. These are not shift-utilization figures.")
    waits=df[["scenario","mean_stock_wait_hours","mean_resource_wait_hours","mean_shift_wait_hours"]].rename(columns={"mean_stock_wait_hours":"Stock shortage","mean_resource_wait_hours":"Resource contention","mean_shift_wait_hours":"Off-shift"})
    waits=waits.melt(id_vars="scenario",var_name="Blocking condition",value_name="Mean job-hours")
    f=px.bar(waits,x="scenario",y="Mean job-hours",color="Blocking condition",title="Annual waiting by blocking condition")
    f.update_xaxes(title=None,tickangle=-30);st.plotly_chart(f)
    st.caption("These conditions partition waiting time using priority stock → shift → resources; dependency delay before a job becomes eligible is separate. They are diagnostic indicators, not isolated causal effects.")
    st.subheader("Stage deadline reliability")
    order=list(dict.fromkeys(stage["stage"]))
    matrix=stage.pivot(index="scenario",columns="stage",values="success_probability").reindex(index=list(df["scenario"]),columns=order)
    heat=go.Figure(go.Heatmap(z=matrix.values,x=matrix.columns,y=matrix.index,zmin=0,zmax=100,colorscale=[[0,"#8a4839"],[.5,"#dec28c"],[1,"#5c9b78"]],
        colorbar=dict(title="On time %"),hovertemplate="%{y}<br>%{x}<br>%{z:.1f}%<extra></extra>"))
    heat.update_layout(height=max(350,len(df)*43),title="Probability all hives meet each stage deadline")
    heat.update_yaxes(autorange="reversed");heat.update_xaxes(tickangle=-45)
    st.plotly_chart(heat)
    focus=st.selectbox("Inspect a scenario",list(df["scenario"]),key="annual_focus")
    rows=stage[stage["scenario"]==focus]
    st.dataframe(rows[["stage","success_probability","ci_low","ci_high","mean_late_hives","mean_wait_hours","mean_stock_wait_hours","mean_dependency_delay_hours","mean_stockout_batches"]].round(2),hide_index=True)
    st.subheader("Matched comparison with current plan")
    paired=pd.DataFrame(data["paired"])
    st.dataframe(paired[["scenario",metric+"_probability_delta_pp","estimated_cost_jod_delta","estimated_loss_kg_delta","spring_late_hives_delta","rajib_late_hives_delta"]].round(3),hide_index=True)
    st.caption("Deltas use matched replication seeds; positive cost/loss means worse than baseline. Success difference is in percentage points. Full exports include approximate large-sample 95% intervals on paired continuous-outcome mean differences.")
    with st.expander("Convergence diagnostic"):
        rows=sorted((r for r in data["raw"] if r["scenario"]==focus),key=lambda r:r["replication"])
        cumulative=[];successes=0
        for i,row in enumerate(rows,1):
            successes+=row[metric+"_success"];lo,hi=wilson(successes,i)
            cumulative.append({"replications":i,"success":100*successes/i,"low":100*lo,"high":100*hi})
        conv=pd.DataFrame(cumulative)
        f=go.Figure()
        f.add_trace(go.Scatter(x=conv["replications"],y=conv["high"],mode="lines",line=dict(width=0),showlegend=False,hoverinfo="skip"))
        f.add_trace(go.Scatter(x=conv["replications"],y=conv["low"],mode="lines",line=dict(width=0),fill="tonexty",fillcolor="rgba(126,166,123,.20)",name="95% Wilson interval"))
        f.add_trace(go.Scatter(x=conv["replications"],y=conv["success"],mode="lines",name="Cumulative estimate"))
        f.update_layout(title=f"{focus}: cumulative success estimate",xaxis_title="Simulated years",yaxis_title="Probability (%)",yaxis_range=[0,100])
        st.plotly_chart(f)
        st.caption("Visual stability is not proof of convergence or field validity.")
    with st.expander("Full experiment definitions and results"):
        st.dataframe(pd.DataFrame(data["policies"]),hide_index=True)
        st.dataframe(df.round(4),hide_index=True)
    st.warning("All dates, duration distributions, yield loss and cost assumptions are illustrative until calibrated and validated with the actual apiary. Confidence intervals quantify Monte Carlo uncertainty, not uncertainty in these inputs.")
    st.subheader("Export experiment evidence")
    a,b,c=st.columns(3)
    with a:csv_download("Annual summary",data["summary"],"annual_experiment_summary.csv")
    with b:csv_download("All replications",data["raw"],"annual_replications.csv")
    with c:csv_download("Stage statistics",data["stages"],"annual_stage_statistics.csv")
    a,b,c=st.columns(3)
    with a:csv_download("Paired differences",data["paired"],"annual_paired_differences.csv")
    with b:csv_download("Scenario definitions",data["policies"],"annual_scenario_policies.csv")
    with c:st.download_button("Experiment inputs",json.dumps({"inputs":used,"windows":data["windows"]},indent=2,default=str),"annual_experiment_inputs.json","application/json")
