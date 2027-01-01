"""Replicated annual DES experiment design and peak-window diagnostics.

The annual engine is unchanged. Common random numbers are matched across
scenarios, while replications use distinct pseudo-random seeds.
"""
from dataclasses import asdict,replace
from math import sqrt,ceil
from random import Random
from statistics import mean,stdev
from collections import defaultdict

from annual_engine import AnnualSimulation
from annual_inventory import StockPolicy
from annual_plan import stamp,date_label
from calibration import percentile
from transport_scenarios import SCENARIOS,scenario_config
from transport_experiments import wilson

SUCCESS_FIELDS={
    "rajib":"All hives at Rajib on time",
    "spring":"All spring deliveries on time",
    "annual":"All stage deadlines met",
    "year_end":"All annual jobs finished by year-end",
}
EXTRA_SCENARIOS={
    "Inventory readiness":"Earlier inventory replenishment; original fleet and workers.",
    "Integrated plan":"4 trucks, 8 workers, earlier Rajib batches and earlier replenishment.",
}


def ready_policy(policy,plan,hives,item):
    """Same initial inventory; raise the reorder point and order size to cover
    at least the largest single stage's assumed stock requirement."""
    field="feed_per_hive" if item=="feed" else "frames_per_hive"
    peak=max(getattr(s,field)*hives for s in plan)
    if item=="frames":peak=ceil(peak)
    return replace(policy,reorder_point=max(policy.reorder_point,peak),
                   order_quantity=max(policy.order_quantity,peak))


def build_scenarios(base,plan,feed,frames,include_inventory=True,**options):
    result=[]
    for name,desc in SCENARIOS.items():
        c=scenario_config(name,base,**options)
        result.append((name,desc,c,feed,frames,name=="Weather delay"))
    if include_inventory:
        fr=ready_policy(frames,plan,base.hives,"frames")
        fe=ready_policy(feed,plan,base.hives,"feed")
        result.append(("Inventory readiness",EXTRA_SCENARIOS["Inventory readiness"],
                       scenario_config("Current plan",base,**options),fe,fr,False))
        c=scenario_config("Staged transport",base,**options)
        result.append(("Integrated plan",EXTRA_SCENARIOS["Integrated plan"],
                       replace(c,trucks=4,workers=8),fe,fr,False))
    return result


def peak_windows(plan):
    by={s.key:s for s in plan}
    windows={}
    for label,prep,move in [
        ("march","spring_prep","spring_move"),
        ("october","autumn_prep","rajib_move")
    ]:
        start=min(stamp(by[prep].release),stamp(by[move].release))
        end=stamp(by[move].deadline)
        if end<=start:raise ValueError(f"{label}: peak window must have positive length.")
        windows[label]=(start,end)
    return windows


def overlap(a,b,start,end):
    return max(0.0,min(b,end)-max(a,start))


def window_metrics(r,start,end):
    """Clip actual resources and right-continuous queue to shared fixed dates.
    The denominator is wall-clock window length, not a shift denominator.
    """
    duration=end-start
    worker=vehicle=0.0
    for x in r["resource_intervals"]:
        active=overlap(x["start"],x["end"],start,end)
        worker+=active*len(x["workers"])
        if x["vehicle"] is not None:vehicle+=active
    area=sum(a["waiting"]*overlap(a["minute"],b["minute"],start,end)
              for a,b in zip(r["queue_history"],r["queue_history"][1:]))
    max_q=max((a["waiting"] for a,b in zip(r["queue_history"],r["queue_history"][1:])
               if overlap(a["minute"],b["minute"],start,end)>0),default=0)
    return {
        "worker_util":100*worker/(r["settings"]["workers"]*duration),
        "vehicle_util":100*vehicle/(r["settings"]["trucks"]*duration),
        "mean_queue":area/duration,
        "max_queue":max_q,
    }


def interval(successes,n):
    lo,hi=wilson(successes,n)
    return 100*successes/n,100*lo,100*hi


def mean_ci(values):
    """Large-sample approximate 95% interval on a mean (n >= 200)."""
    avg=mean(values)
    se=stdev(values)/sqrt(len(values))
    return avg,avg-1.959963984540054*se,avg+1.959963984540054*se


def compare_annual(base,plan,feed,frames,shift_start=8,shift_end=18,n=200,
                   master_seed=42,include_inventory=True,progress=None,
                   environment_factory=None,**scenario_options):
    if not isinstance(n,int) or n<200:raise ValueError("Use at least 200 independent annual replications per scenario.")
    plan=tuple(plan)
    definitions=build_scenarios(base,plan,feed,frames,include_inventory,**scenario_options)
    windows=peak_windows(plan)
    seeds=Random(int(master_seed)).sample(range(2**32),n)
    raw=[];stage_rows=[];summary=[];policies=[]
    for idx,(name,desc,c,f,p,stress) in enumerate(definitions):
        reps=[];stage_temp=defaultdict(list)
        policies.append({
            "scenario":name,"type":"Stress test" if stress else "Controllable plan",
            "description":desc,"vehicles":c.trucks,"workers":c.workers,
            "lead_hours":c.lead_min/60,"early_batches":c.early_batches,
            "travel_multiplier":c.travel_factor,"handling_multiplier":c.handling_factor,
            "feed_initial":f.initial,"feed_reorder":f.reorder_point,"feed_order":f.order_quantity,
            "frames_initial":p.initial,"frames_reorder":p.reorder_point,"frames_order":p.order_quantity,
            "feed_lead_days":f.lead_days,"frames_lead_days":p.lead_days,
        })
        for j,seed in enumerate(seeds):
            r=AnnualSimulation(c,plan,f,p,seed,shift_start,shift_end).run(environment_factory)
            stages={s["key"]:s for s in r["summary"]}
            e={"scenario":name,"replication":j+1,"seed":seed,
               "rajib_success":int(r["rajib_all_on_time"]),
               "spring_success":int(stages["spring_move"]["late_hives"]==0),
               "annual_success":int(all(s["late_hives"]==0 for s in stages.values())),
               "year_end_success":int(r["all_stages_by_year_end"]),
               "rajib_late_hives":r["rajib_late"],
               "spring_late_hives":stages["spring_move"]["late_hives"],
               "late_hive_stage_occurrences":sum(s["late_hives"] for s in stages.values()),
               "estimated_cost_jod":r["estimated_cost_jod"],
               "estimated_loss_kg":r["estimated_loss_kg"],
               "estimated_yield_kg":r["estimated_yield_kg"],
               "inventory_cost_jod":r["inventory_cost_jod"],
               "stockout_jobs":r["stockout_jobs"],
               "stock_wait_hours":r["stock_wait_hours"],
               "resource_wait_hours":sum(x["resource_wait_min"] for x in r["jobs"])/60,
               "shift_wait_hours":sum(x["shift_wait_min"] for x in r["jobs"])/60,
               "dependency_delay_hours":sum(x["dependency_delay_min"] for x in r["jobs"])/60,
               "annual_mean_queue":r["average_queue"],
               "annual_max_queue":r["max_queue"],
               "annual_worker_util":r["annual_worker_utilization"],
               "annual_vehicle_util":r["annual_vehicle_utilization"],
               "worker_hours":r["worker_hours"],"vehicle_hours":r["vehicle_hours"],
            }
            for label,(start,end) in windows.items():
                for key,value in window_metrics(r,start,end).items():e[f"{label}_{key}"]=value
            raw.append(e);reps.append(e)
            for s in stages.values():stage_temp[s["key"]].append(s)
            if progress and ((j+1)%10==0 or j+1==n):
                progress(idx*n+j+1,len(definitions)*n,name)
        row={"scenario":name,"replications":n,"stress_test":stress}
        for prefix in SUCCESS_FIELDS:
            successes=sum(e[prefix+"_success"] for e in reps)
            pval,lo,hi=interval(successes,n)
            row.update({prefix+"_successes":successes,prefix+"_probability":pval,
                        prefix+"_ci_low":lo,prefix+"_ci_high":hi})
        continuous=[k for k in reps[0] if k not in {"scenario","replication","seed"}
                    and not k.endswith("_success")]
        for key in continuous:row["mean_"+key]=mean(e[key] for e in reps)
        for key in ("estimated_cost_jod","estimated_loss_kg","estimated_yield_kg"):
            _,lo,hi=mean_ci([e[key] for e in reps])
            row[key+"_mean_ci_low"]=lo;row[key+"_mean_ci_high"]=hi
        summary.append(row)
        for key,rows in stage_temp.items():
            successes=sum(s["late_hives"]==0 for s in rows)
            pval,lo,hi=interval(successes,n)
            finish_delta=[(s["finish_min"]-stamp(s["deadline"]))/60 for s in rows]
            stage_rows.append({"scenario":name,"stage_key":key,"stage":rows[0]["task"],"replications":n,
                "success_probability":pval,"ci_low":lo,"ci_high":hi,
                "mean_late_hives":mean(s["late_hives"] for s in rows),
                "finish_delay_mean_hours":mean(finish_delta),
                "finish_delay_p05_hours":percentile(finish_delta,.05),
                "finish_delay_p95_hours":percentile(finish_delta,.95),
                "mean_stock_wait_hours":mean(s["mean_stock_wait_hours"] for s in rows),
                "mean_dependency_delay_hours":mean(s["mean_dependency_delay_hours"] for s in rows),
                "mean_wait_hours":mean(s["mean_wait_hours"] for s in rows),
                "mean_stockout_batches":mean(s["stockout_batches"] for s in rows)})
    baseline={r["seed"]:r for r in raw if r["scenario"]=="Current plan"}
    paired=[]
    for name,_,_,_,_,_ in definitions:
        reps=[r for r in raw if r["scenario"]==name]
        row={"scenario":name}
        for k in ("estimated_cost_jod","estimated_loss_kg","rajib_late_hives","spring_late_hives"):
            deltas=[r[k]-baseline[r["seed"]][k] for r in reps]
            avg,lo,hi=mean_ci(deltas)
            row[k+"_delta"]=avg;row[k+"_delta_ci_low"]=lo;row[k+"_delta_ci_high"]=hi
        for prefix in SUCCESS_FIELDS:
            row[prefix+"_probability_delta_pp"]=100*mean(r[prefix+"_success"]-baseline[r["seed"]][prefix+"_success"] for r in reps)
        paired.append(row)
    return {"summary":summary,"raw":raw,"stages":stage_rows,"paired":paired,
            "policies":policies,"windows":{k:{"start":date_label(a),"end":date_label(b),"hours":(b-a)/60}
                                          for k,(a,b) in windows.items()},
            "replications":n,"master_seed":int(master_seed),"seed_count":len(seeds)}


def decision_candidates(summary,metric,target):
    """Use the *lower* Wilson bound; a stress scenario is not selectable."""
    if metric not in SUCCESS_FIELDS or not 0<=target<=100:raise ValueError("Invalid criterion")
    candidates=[r for r in summary if not r["stress_test"] and r[metric+"_ci_low"]>=target]
    return sorted(candidates,key=lambda r:(r["mean_estimated_cost_jod"],r["mean_estimated_loss_kg"],-r[metric+"_ci_low"],r["scenario"]))
