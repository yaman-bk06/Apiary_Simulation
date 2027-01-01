"""Independent replications, paired common random numbers across scenarios,
and Wilson 95% intervals for probability of completing all deliveries on time.
"""
from math import sqrt
from random import Random
from statistics import mean, stdev
from transport_engine import TransportSimulation
from transport_scenarios import SCENARIOS, scenario_config


def wilson(successes,n,z=1.959963984540054):
    if n<=0 or not 0<=successes<=n:raise ValueError("Invalid binomial counts")
    p=successes/n; denom=1+z*z/n
    center=(p+z*z/(2*n))/denom
    radius=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/denom
    return (0.0 if successes==0 else max(0,center-radius),
            1.0 if successes==n else min(1,center+radius))


def compare(base,n=200,master_seed=42,progress=None,environment_factory=None,**scenario_options):
    if n<200:raise ValueError("At least 200 replications per scenario are required.")
    seeds=Random(master_seed).sample(range(2**32),n)
    raw=[];summary=[]
    for k,name in enumerate(SCENARIOS):
        c=scenario_config(name,base,**scenario_options)
        entries=[]
        for i,seed in enumerate(seeds):
            r=TransportSimulation(c,seed,record_timeline=False).run(environment_factory)
            entry={
                "Scenario":name,"Replication":i+1,"Seed":seed,"Success":int(r["all_on_time"]),
                "Late hives":r["late_hives"],
                "Last delivery (h from normal start)":(r["last_delivery"]-c.lead_min)/60,
                "Total operation (h)":r["total_time"]/60,
                "Average wait (min)":r["average_waiting"],
                "Average queue (batches)":r["average_queue"],
                "Vehicle utilization (%)":r["vehicle_utilization"],
                "Worker utilization (%)":r["worker_utilization"],
                "Estimated lost production (kg)":r["lost_production_kg"],
                "Estimated cost (JOD)":r["cost_jod"],
                "Late hive-hours":r["late_hive_hours"],
            }
            raw.append(entry);entries.append(entry)
            if progress and (i+1==n or (i+1)%20==0):progress((k*n+i+1)/(len(SCENARIOS)*n))
        successes=sum(e["Success"] for e in entries)
        lo,hi=wilson(successes,n)
        row={"Scenario":name,"Runs":n,"Successful runs":successes,
             "On-time probability (%)":100*successes/n,"CI low (%)":100*lo,"CI high (%)":100*hi}
        for field in ("Late hives","Last delivery (h from normal start)","Total operation (h)",
                      "Average wait (min)","Average queue (batches)","Vehicle utilization (%)",
                      "Worker utilization (%)","Estimated lost production (kg)","Estimated cost (JOD)","Late hive-hours"):
            row["Mean "+field]=mean(e[field] for e in entries)
        row["SD last delivery (h)"]=stdev(e["Last delivery (h from normal start)"] for e in entries)
        summary.append(row)
    return summary,raw
