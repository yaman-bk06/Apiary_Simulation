"""Batch-level annual discrete-event model using SimPy.

A job becomes eligible only after its planned release AND predecessor completion.
One shared fleet and worker pool serve all 12 stages. Material stock and scheduled
work shifts can delay jobs; a move retains its truck/crew until return.
"""
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
from math import ceil, floor
from random import Random
from statistics import mean

from annual_plan import EPOCH, YEAR_MIN, DAY, default_plan, stamp, date_label
from annual_inventory import Inventory, DEFAULT_FEED, DEFAULT_FRAMES
from transport_engine import TransportConfig


class AnnualSimulation:
    def __init__(self,settings=None,plan=None,feed=DEFAULT_FEED,frames=DEFAULT_FRAMES,
                 seed=42,shift_start=8,shift_end=18):
        self.c=(settings or TransportConfig()).validate()
        self.plan=tuple(plan or default_plan())
        self.feed=feed.validate();self.frames=frames.validate()
        self.seed=int(seed);self.shift_start=float(shift_start);self.shift_end=float(shift_end)
        if not 0<=self.shift_start<self.shift_end<=24:raise ValueError("Invalid daily work shift")
        for spec in self.plan:
            spec.validate()
            if spec.kind!="move" and spec.crew>self.c.workers:raise ValueError("Task crew exceeds workers")
            if spec.kind!="move" and spec.duration_max>(self.shift_end-self.shift_start)*60:
                raise ValueError("A non-transport task cannot fit within the daily shift.")
        if len({s.key for s in self.plan})!=len(self.plan):raise ValueError("Duplicate task keys")
        if not {"spring_move","spring_harvest","rajib_move","rajib_harvest"}<={s.key for s in self.plan}:
            raise ValueError("The annual plan must retain the seasonal move/harvest tasks.")
        for n in (self.frames.initial,self.frames.reorder_point,self.frames.order_quantity):
            if int(n)!=n:raise ValueError("Frame inventory is counted in whole units.")

    def run(self,environment_factory=None):
        if environment_factory is None:
            import simpy
            environment_factory=simpy.Environment
        env=environment_factory();c=self.c;specs=self.plan;rng=Random(self.seed)
        batches=[list(range(start,min(start+c.capacity,c.hives+1))) for start in range(1,c.hives+1,c.capacity)]
        free_trucks=list(range(1,c.trucks+1));free_workers=list(range(1,c.workers+1))
        locations={b:"Main Apiary" for b in range(len(batches))}
        pending=[];jobs=[];intervals=[];events=[];queue_history=[{"minute":0.0,"waiting":0,"stock_blocked":0}]
        rajib_events=[];rajib_event_id=0;rajib_trips=[];wakes=set()
        rajib_spec=next(s for s in specs if s.key=="rajib_move")
        rajib_origin=stamp(rajib_spec.release)-c.lead_min
        if rajib_origin<0:raise ValueError("Staged departure predates the reference year.")

        profiles={}
        assumed=TransportConfig()
        for b,hives in enumerate(batches):
            for i,spec in enumerate(specs):
                if spec.kind=="move":
                    vals=[]
                    profile=assumed if c.duration_profile_scope=="rajib_move_only" and spec.key!="rajib_move" else c
                    for values in (profile.loading,profile.driving,profile.unloading,profile.returning):
                        lo,mode,hi=values;vals.append(rng.triangular(lo,hi,mode))
                    if spec.key=="rajib_move":
                        vals=[v*(c.travel_factor if j in (1,3) else c.handling_factor) for j,v in enumerate(vals)]
                    profiles[b,i]=vals
                else:
                    profiles[b,i]=[rng.triangular(spec.duration_min,spec.duration_max,spec.duration_mode)*len(hives)/c.capacity]

        def log(event,job=None,vehicle=None):
            events.append({"minute":float(env.now),"event":event,
                "task":job["spec"].name if job else None,"batch":job["batch"]+1 if job else None,
                "vehicle":vehicle})

        def rajib_log(kind,job=None,truck=None,workers=(),hives=(),duration=0,origin=None,destination=None):
            nonlocal rajib_event_id
            if job is not None and job["spec"].key!="rajib_move":return
            rajib_event_id+=1
            rajib_events.append({"id":rajib_event_id,"time":float(env.now)-rajib_origin,
                "type":kind,"vehicle_id":truck,"worker_ids":list(workers),"hive_ids":list(hives),
                "duration":float(duration),"origin":origin,"destination":destination})

        def set_queue():
            row={"minute":float(env.now),"waiting":len(pending),"stock_blocked":sum(j["reason"]=="stock" for j in pending)}
            if queue_history[-1]["minute"]==row["minute"]:queue_history[-1]=row
            else:queue_history.append(row)

        def set_reason(job,reason):
            now=float(env.now)
            if job["reason"] is not None:
                job["waits"][job["reason"]]+=max(0,now-job["reason_at"])
            job["reason"]=reason;job["reason_at"]=now
            if reason=="stock":job["stockout"]=True

        def next_shift(now,duration):
            day=floor(now/DAY)*DAY
            start=day+self.shift_start*60;end=day+self.shift_end*60
            if now<start:return start
            if now+duration<=end+1e-8:return now
            return day+DAY+self.shift_start*60

        def demand(job):
            n=len(batches[job["batch"]]);s=job["spec"]
            return {"feed":n*s.feed_per_hive,"frames":n*s.frames_per_hive}

        def reason(job):
            s=job["spec"]
            if not inventory.available(demand(job)):return "stock"
            if s.kind!="move" and next_shift(float(env.now),job["durations"][0])>env.now+1e-8:return "shift"
            crew=c.crew_size if s.kind=="move" else int(s.crew)
            if len(free_workers)<crew or (s.kind=="move" and not free_trucks):return "resources"
            return None

        def wake_at(when):
            if when in wakes:return
            wakes.add(when)
            def wake():
                yield env.timeout(max(0,when-float(env.now)))
                wakes.discard(when);dispatch()
            env.process(wake())

        def dispatch():
            # FIFO among eligible jobs: an unavailable item or shift does not
            # reserve scarce workers or prevent independent ready jobs.
            while True:
                candidate=next((j for j in pending if reason(j) is None),None)
                if candidate is None:break
                j=candidate;pending.remove(j);s=j["spec"];set_reason(j,None)
                inventory.issue(demand(j))
                crew=c.crew_size if s.kind=="move" else int(s.crew)
                workers=free_workers[:crew];del free_workers[:crew]
                truck=free_trucks.pop(0) if s.kind=="move" else None
                start=float(env.now)
                log("START",j,truck)
                if truck is not None:
                    rajib_log("LOADING_START",j,truck,workers,batches[j["batch"]],j["durations"][0],s.origin)
                env.process(execute(j,start,truck,workers))
            for j in pending:
                blocked=reason(j);set_reason(j,blocked)
                if blocked=="stock":
                    for item,qty in demand(j).items():
                        if inventory.level[item]+1e-8<qty:inventory.request(item,qty)
                elif blocked=="shift":wake_at(next_shift(float(env.now),j["durations"][0]))
            set_queue()

        inventory=Inventory(env,{"feed":self.feed,"frames":self.frames},dispatch)

        def planned_release(b,i):
            s=specs[i];release=stamp(s.release)
            if s.key=="rajib_move" and b<c.early_batches:release-=c.lead_min
            return release

        def schedule(b,i,prior_done):
            if i>=len(specs):return
            ready=max(prior_done,planned_release(b,i))
            def release():
                yield env.timeout(max(0,ready-float(env.now)))
                s=specs[i]
                j={"batch":b,"index":i,"spec":s,"planned":planned_release(b,i),
                    "ready":float(env.now),"durations":profiles[b,i],"reason":None,"reason_at":float(env.now),
                    "waits":{"stock":0.0,"shift":0.0,"resources":0.0},"stockout":False}
                pending.append(j);log("READY",j)
                if s.key=="rajib_move":rajib_log("WAITING",j,hives=batches[b],origin=s.origin)
                dispatch()
            env.process(release())

        def complete(j,start,truck,workers):
            s=j["spec"];b=j["batch"];done=float(env.now);deadline=stamp(s.deadline)
            row={"batch":b+1,"hives":len(batches[b]),"task_key":s.key,"task":s.name,
                 "kind":s.kind,"location":s.destination,"planned":j["planned"],"ready":j["ready"],
                 "start":start,"complete":done,"deadline":deadline,
                 "dependency_delay_min":max(0,j["ready"]-j["planned"]),
                 "waiting_min":start-j["ready"],"stock_wait_min":j["waits"]["stock"],
                 "shift_wait_min":j["waits"]["shift"],"resource_wait_min":j["waits"]["resources"],
                 "late_min":max(0,done-deadline),"stockout":j["stockout"],
                 "truck":truck,"worker_ids":list(workers)}
            jobs.append(row);log("COMPLETE",j,truck)
            schedule(b,j["index"]+1,done)
            return row

        def release_resources(j,truck,workers,start):
            end=float(env.now);intervals.append({"task_key":j["spec"].key,"batch":j["batch"]+1,
                "start":start,"end":end,"vehicle":truck,"workers":list(workers)})
            free_workers.extend(workers);free_workers.sort()
            if truck is not None:free_trucks.append(truck);free_trucks.sort()
            dispatch()

        def execute(j,start,truck,workers):
            b=j["batch"];s=j["spec"];hives=batches[b]
            if locations[b]!=s.origin:raise RuntimeError(f"Location mismatch: {s.name}, batch {b+1}")
            if s.kind!="move":
                yield env.timeout(j["durations"][0])
                complete(j,start,truck,workers)
                release_resources(j,truck,workers,start)
                return
            loading,driving,unloading,returning=j["durations"]
            yield env.timeout(loading)
            rajib_log("LOADING_END",j,truck,workers,hives,origin=s.origin)
            rajib_log("TRANSPORT_START",j,truck,workers,hives,driving,s.origin,s.destination)
            yield env.timeout(driving)
            rajib_log("TRANSPORT_END",j,truck,workers,hives,destination=s.destination)
            rajib_log("UNLOADING_START",j,truck,workers,hives,unloading,destination=s.destination)
            yield env.timeout(unloading)
            locations[b]=s.destination
            row=complete(j,start,truck,workers)
            rajib_log("UNLOADING_END",j,truck,workers,hives,destination=s.destination)
            rajib_log("RETURN_START",j,truck,workers,duration=returning,origin=s.destination,destination=s.origin)
            yield env.timeout(returning)
            rajib_log("RETURN_END",j,truck,workers,destination=s.origin)
            if s.key=="rajib_move":rajib_trips.append({**row,"returned":float(env.now)})
            release_resources(j,truck,workers,start)

        inventory.start()
        for b in range(len(batches)):schedule(b,0,0)
        env.run()
        if pending or len(jobs)!=len(specs)*len(batches):raise RuntimeError("Annual model did not finish all tasks.")
        horizon=max(YEAR_MIN,float(env.now));completion=max(j["complete"] for j in jobs)
        queue_history.append({"minute":horizon,"waiting":0,"stock_blocked":0})
        total_q=sum(a["waiting"]*(b["minute"]-a["minute"]) for a,b in zip(queue_history,queue_history[1:]))
        worker_min=sum((x["end"]-x["start"])*len(x["workers"]) for x in intervals)
        truck_min=sum(x["end"]-x["start"] for x in intervals if x["vehicle"] is not None)
        stock_summary=inventory.summary()
        inventory_cost=sum(x["purchase_cost_jod"] for x in stock_summary)
        labor_cost=worker_min/60*c.worker_hour_cost
        vehicle_cost=truck_min/60*c.vehicle_hour_cost
        # One allocation cost per available resource for this modeled year.
        fixed_cost=c.trucks*c.vehicle_setup_cost+c.workers*c.worker_setup_cost
        by_key=defaultdict(list)
        for j in jobs:by_key[j["task_key"]].append(j)
        task_summary=[]
        for s in specs:
            js=by_key[s.key]
            late=sum(j["hives"] for j in js if j["late_min"]>1e-8)
            task_summary.append({"key":s.key,"task":s.name,"planned_start":s.release,"deadline":s.deadline,
                "actual_start":date_label(min(j["start"] for j in js)),"actual_finish":date_label(max(j["complete"] for j in js)),
                "start_min":min(j["start"] for j in js),"finish_min":max(j["complete"] for j in js),
                "on_time_hives":c.hives-late,"late_hives":late,"mean_wait_hours":mean(j["waiting_min"] for j in js)/60,
                "mean_stock_wait_hours":mean(j["stock_wait_min"] for j in js)/60,
                "mean_dependency_delay_hours":mean(j["dependency_delay_min"] for j in js)/60,
                "stockout_batches":sum(j["stockout"] for j in js)})
        production=[]
        for move_key,harvest_key,season in (("spring_move","spring_harvest","Spring"),("rajib_move","rajib_harvest","Autumn")):
            moves={j["batch"]:j for j in by_key[move_key]}
            harvest=by_key[harvest_key];potential=next(s.potential_yield_per_hive for s in specs if s.key==harvest_key)
            total_potential=0;loss=0
            for j in harvest:
                # Explicit sensitivity proxy only. Delayed bloom arrival/harvest
                # accumulate separately, with a per-hive seasonal cap.
                loss_each=min(potential,c.max_loss_kg_per_hive,
                    (moves[j["batch"]]["late_min"]+j["late_min"])/60*c.loss_kg_per_hive_hour)
                total_potential+=potential*j["hives"];loss+=loss_each*j["hives"]
            production.append({"season":season,"potential_kg":total_potential,"estimated_loss_kg":loss,"estimated_yield_kg":total_potential-loss})
        monthly=defaultdict(lambda:{"worker_hours":0.0,"vehicle_hours":0.0})
        for x in intervals:
            current=x["start"]
            while current<x["end"]-1e-8:
                from datetime import timedelta
                dt=EPOCH+timedelta(minutes=current)
                nxt=datetime(dt.year+(dt.month==12),1 if dt.month==12 else dt.month+1,1)
                end=min(x["end"],(nxt-EPOCH).total_seconds()/60)
                if end<=current:break
                k=dt.strftime("%Y-%m")
                monthly[k]["worker_hours"]+=(end-current)/60*len(x["workers"])
                if x["vehicle"] is not None:monthly[k]["vehicle_hours"]+=(end-current)/60
                current=end
        for month in range(1,13):monthly.setdefault(f"2027-{month:02d}",{"worker_hours":0.0,"vehicle_hours":0.0})
        monthly_rows=[{"month":k,**monthly[k]} for k in sorted(monthly)]
        rajib_end=max(x["returned"] for x in rajib_trips)
        for k,kind,t in ((0,"SIMULATION_START",0.0),(rajib_event_id+1,"SIMULATION_END",rajib_end-rajib_origin)):
            rajib_events.append({"id":k,"time":t,"type":kind,"vehicle_id":None,"worker_ids":[],"hive_ids":[],"duration":0,"origin":None,"destination":None})
        rajib_events.sort(key=lambda x:(x["time"],x["id"]))
        rajib_late=sum(j["hives"] for j in rajib_trips if j["late_min"]>1e-8)
        rajib_replay={"timeline":rajib_events,"total_time":rajib_end-rajib_origin,
            "total_hives":c.hives,"total_vehicles":c.trucks,"total_workers":c.workers,
            "deadline":stamp(rajib_spec.deadline)-rajib_origin,"start_hour":(rajib_origin%DAY)/60,
            "settings":asdict(c),"delivered_hives":c.hives,"late_hives":rajib_late,
            "on_time_hives":c.hives-rajib_late,"last_delivery":max(j["complete"] for j in rajib_trips)-rajib_origin,
            "completed_trips":len(rajib_trips)}
        return {"seed":self.seed,"settings":asdict(c),"plan":[asdict(s) for s in specs],
            "jobs":jobs,"summary":task_summary,"inventory_log":inventory.log,"inventory":stock_summary,
            "resource_intervals":intervals,"monthly":monthly_rows,"events":events,"queue_history":queue_history,
            "horizon_min":horizon,"completion_min":completion,"completion_date":date_label(completion),
            "all_stages_by_year_end":completion<=YEAR_MIN,"completed_jobs":len(jobs),
            "total_hives":c.hives,"final_locations":{k+1:v for k,v in locations.items()},
            "rajib_on_time":c.hives-rajib_late,"rajib_late":rajib_late,"rajib_all_on_time":rajib_late==0,
            "rajib_replay":rajib_replay,"worker_hours":worker_min/60,"vehicle_hours":truck_min/60,
            "average_queue":total_q/horizon,"max_queue":max(x["waiting"] for x in queue_history),
            "annual_vehicle_utilization":100*truck_min/(c.trucks*horizon),
            "annual_worker_utilization":100*worker_min/(c.workers*horizon),
            "stockout_jobs":sum(j["stockout"] for j in jobs),"stock_wait_hours":sum(j["stock_wait_min"] for j in jobs)/60,
            "production":production,"estimated_loss_kg":sum(x["estimated_loss_kg"] for x in production),
            "estimated_yield_kg":sum(x["estimated_yield_kg"] for x in production),
            "labor_cost_jod":labor_cost,"vehicle_cost_jod":vehicle_cost,"inventory_cost_jod":inventory_cost,
            "fixed_cost_jod":fixed_cost,"estimated_cost_jod":labor_cost+vehicle_cost+inventory_cost+fixed_cost}
