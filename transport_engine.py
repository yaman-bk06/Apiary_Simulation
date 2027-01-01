"""Discrete-event model of the critical transport operation, in minutes.

Assumptions: one truck and a crew of two stay occupied from loading until
return. Both resources are allocated atomically, so no artificial hold-and-wait.
All durations and economic inputs remain illustrative until owner validation.
"""
from dataclasses import dataclass, asdict
from collections import deque
from math import ceil
from random import Random
from statistics import mean, pstdev


@dataclass(frozen=True)
class TransportConfig:
    hives: int = 150
    trucks: int = 3
    workers: int = 6
    capacity: int = 10
    crew_size: int = 2
    loading: tuple = (20, 30, 40)
    driving: tuple = (45, 60, 90)
    unloading: tuple = (15, 20, 30)
    returning: tuple = (45, 60, 90)
    deadline_min: float = 720.0  # shared deadline relative to normal 06:00 start
    lead_min: float = 0.0
    early_batches: int = 0
    travel_factor: float = 1.0
    handling_factor: float = 1.0
    weather: str = "clear"
    duration_profile_scope: str = "all_moves"
    duration_profile_source: str = "Illustrative assumptions"
    vehicle_hour_cost: float = 5.0
    worker_hour_cost: float = 3.0
    vehicle_setup_cost: float = 10.0
    worker_setup_cost: float = 4.0
    loss_kg_per_hive_hour: float = 0.025
    max_loss_kg_per_hive: float = 2.0

    def validate(self):
        for name in ("hives","trucks","workers","capacity","crew_size"):
            v=getattr(self,name)
            if not isinstance(v,int) or v <= 0:
                raise ValueError(name+" must be a positive integer")
        if self.duration_profile_scope not in ("all_moves","rajib_move_only"):
            raise ValueError("Unrecognized duration profile scope.")
        if self.workers < self.crew_size:
            raise ValueError("At least one complete crew is required.")
        if self.deadline_min <= 0 or self.lead_min < 0:
            raise ValueError("Deadline must be positive; lead time cannot be negative.")
        if not 0 <= self.early_batches <= ceil(self.hives/self.capacity):
            raise ValueError("Invalid number of early batches.")
        for name in ("loading","driving","unloading","returning"):
            a,b,c=getattr(self,name)
            if not 0 < a <= b <= c:
                raise ValueError("Invalid triangular distribution: "+name)
        for name in ("travel_factor","handling_factor"):
            if getattr(self,name)<=0:raise ValueError(name+" must be positive")
        for name in ("vehicle_hour_cost","worker_hour_cost","vehicle_setup_cost",
                     "worker_setup_cost","loss_kg_per_hive_hour","max_loss_kg_per_hive"):
            if getattr(self,name)<0:raise ValueError(name+" cannot be negative")
        return self


class TransportSimulation:
    """SimPy process-driven FIFO dispatcher using atomic resource allocation."""

    def __init__(self, settings=None, seed=42, record_timeline=True):
        self.c=(settings or TransportConfig()).validate()
        self.seed=int(seed)
        self.record_timeline=record_timeline

    def run(self, environment_factory=None):
        if environment_factory is None:
            import simpy
            environment_factory=simpy.Environment
        env=environment_factory()
        c=self.c
        rng=Random(self.seed)
        available_trucks=list(range(1,c.trucks+1))
        available_workers=list(range(1,c.workers+1))
        waiting=deque()
        batches=[]
        # Sample each batch in a fixed order; the same seed produces the same
        # underlying draws across scenarios (common random numbers).
        for i,start in enumerate(range(1,c.hives+1,c.capacity)):
            durations=[]
            for values,factor in ((c.loading,c.handling_factor),
                                  (c.driving,c.travel_factor),
                                  (c.unloading,c.handling_factor),
                                  (c.returning,c.travel_factor)):
                low,mode,high=values
                durations.append(rng.triangular(low,high,mode)*factor)
            batches.append({
                "id":i+1,"hives":list(range(start,min(start+c.capacity,c.hives+1))),
                "release":0.0 if i<c.early_batches else c.lead_min,
                "durations":durations,
            })

        absolute_deadline=c.deadline_min+c.lead_min
        timeline=[]; logs=[]; queue_history=[{"Time":0.0,"Queue":0}]
        delivery_history=[{"Time":0.0,"Delivered":0}]
        trip_history=[]; arrivals={}; event_id=0; delivered=0

        def log(kind,vehicle=None,workers=(),hives=(),duration=0.0,origin=None,destination=None):
            nonlocal event_id
            event_id+=1
            if self.record_timeline:
                timeline.append({
                    "id":event_id,"time":float(env.now),"type":kind,
                    "vehicle_id":vehicle,"worker_ids":list(workers),
                    "hive_ids":list(hives),"duration":float(duration),
                    "origin":origin,"destination":destination,
                })
                desc=kind.replace("_"," ").title()
                if vehicle is not None:desc+=f" | Truck {vehicle}"
                if hives:desc+=f" | {len(hives)} hives"
                logs.append({"Time":round(float(env.now),2),"Event":desc})

        def set_queue():
            row={"Time":float(env.now),"Queue":len(waiting)}
            # At identical timestamps retain the final right-continuous state;
            # a batch immediately dispatched never counts as queued.
            if queue_history[-1]["Time"]==row["Time"]:queue_history[-1]=row
            else:queue_history.append(row)

        def receive(batch):
            yield env.timeout(batch["release"])
            waiting.append(batch)
            log("WAITING",hives=batch["hives"],origin="Main Apiary")
            dispatch()
            set_queue()

        def dispatch():
            while waiting and available_trucks and len(available_workers)>=c.crew_size:
                batch=waiting.popleft()
                vehicle=available_trucks.pop(0)
                workers=available_workers[:c.crew_size]
                del available_workers[:c.crew_size]
                started=float(env.now)
                log("LOADING_START",vehicle,workers,batch["hives"],batch["durations"][0],origin="Main Apiary")
                env.process(trip(batch,vehicle,workers,started))
            set_queue()

        def trip(batch,vehicle,workers,started):
            nonlocal delivered
            hives=batch["hives"]
            loading,driving,unloading,returning=batch["durations"]
            yield env.timeout(loading)
            log("LOADING_END",vehicle,workers,hives,origin="Main Apiary")
            log("TRANSPORT_START",vehicle,workers,hives,driving,"Main Apiary","Rajib")
            yield env.timeout(driving)
            log("TRANSPORT_END",vehicle,workers,hives,destination="Rajib")
            log("UNLOADING_START",vehicle,workers,hives,unloading,destination="Rajib")
            yield env.timeout(unloading)
            arrival=float(env.now)
            for hive in hives:arrivals[hive]=arrival
            delivered+=len(hives)
            row={"Time":arrival,"Delivered":delivered}
            if delivery_history[-1]["Time"]==arrival:delivery_history[-1]=row
            else:delivery_history.append(row)
            log("UNLOADING_END",vehicle,workers,hives,destination="Rajib")
            log("RETURN_START",vehicle,workers,duration=returning,origin="Rajib",destination="Main Apiary")
            yield env.timeout(returning)
            finished=float(env.now)
            log("RETURN_END",vehicle,workers,destination="Main Apiary")
            trip_history.append({
                "batch":batch["id"],"hives":len(hives),"vehicle":vehicle,
                "workers":list(workers),"release":batch["release"],"start":started,
                "arrival":arrival,"return":finished,"waiting":started-batch["release"],
                "trip_time":finished-started,"late":arrival>absolute_deadline,
            })
            available_trucks.append(vehicle);available_trucks.sort()
            available_workers.extend(workers);available_workers.sort()
            dispatch()

        log("SIMULATION_START")
        for batch in batches:env.process(receive(batch))
        env.run()
        total_time=float(env.now)
        log("SIMULATION_END")
        set_queue()
        if len(arrivals)!=c.hives or len(trip_history)!=len(batches):
            raise RuntimeError("Incomplete simulation; verify resource settings.")

        # Time-weighted queue length and independent finite-run waiting statistics.
        queue_area=sum(a["Queue"]*(b["Time"]-a["Time"]) for a,b in zip(queue_history,queue_history[1:]))
        wait=[t["waiting"] for t in trip_history]
        trip_times=[t["trip_time"] for t in trip_history]
        busy_vehicle=sum(trip_times)
        busy_worker=busy_vehicle*c.crew_size
        on_time=sum(t<=absolute_deadline for t in arrivals.values())
        late_hive_hours=sum(max(0,t-absolute_deadline)/60 for t in arrivals.values())
        lost_kg=sum(min(c.max_loss_kg_per_hive,c.loss_kg_per_hive_hour*max(0,t-absolute_deadline)/60) for t in arrivals.values())
        variable_cost=busy_vehicle/60*c.vehicle_hour_cost+busy_worker/60*c.worker_hour_cost
        readiness_cost=c.trucks*c.vehicle_setup_cost+c.workers*c.worker_setup_cost
        return {
            "settings":asdict(c),"seed":self.seed,"deadline":absolute_deadline,
            "start_hour":6.0-c.lead_min/60,
            "total_hives":c.hives,"total_vehicles":c.trucks,"total_workers":c.workers,
            "total_time":total_time,"delivered_hives":delivered,"completed_trips":len(trip_history),
            "last_delivery":max(arrivals.values()),"on_time_hives":on_time,"late_hives":c.hives-on_time,
            "all_on_time":on_time==c.hives,"average_waiting":mean(wait),"max_waiting":max(wait),
            "average_trip_time":mean(trip_times),"trip_std":pstdev(trip_times),
            "average_queue":queue_area/total_time,"max_queue":max(r["Queue"] for r in queue_history),
            "vehicle_utilization":100*busy_vehicle/(c.trucks*total_time),
            "worker_utilization":100*busy_worker/(c.workers*total_time),
            "vehicle_busy_hours":busy_vehicle/60,"worker_busy_hours":busy_worker/60,
            "late_hive_hours":late_hive_hours,"lost_production_kg":lost_kg,
            "variable_cost_jod":variable_cost,"readiness_cost_jod":readiness_cost,
            "cost_jod":variable_cost+readiness_cost,"queue_history":queue_history,
            "delivery_history":delivery_history,"trip_history":trip_history,
            "logs":logs,"timeline":timeline,
        }
