"""Decision lab: controlled expansions of S0 and a separate retail demand experiment.
No existing service times, biological assumptions or S0–S5 rules are changed.
"""
from dataclasses import dataclass, replace, asdict
from statistics import fmean, stdev
from math import sqrt, isclose
from collections import defaultdict
import simpy
from model import day, SITES, route
from scenarios import Scenario, ScenarioApiary, PolicyHub

HORIZON=day('2027-10-16') # common demand window, matches the original model's operational extension
SHOP2={'name':'متجر ثانٍ | Proposed outlet','x':100,'z':-18,'role':'متجر مقترح (موقع تخطيطي)','from_shop':None}

@dataclass(frozen=True)
class Expansion:
    scenario:Scenario=Scenario()
    trucks:int=3
    extra_crew:int=0
    shops:int=1
    demand:float=12.
    daily_capacity:float=8.
    second_travel:float=12.
    truck_cost:float|None=None
    worker_cost:float|None=None
    shop_cost:float|None=None
    def validate(self):
        if self.scenario.decision!='S0':raise ValueError('Expansion comparisons use S0 staffing and scheduling')
        if not 3<=self.trucks<=5 or self.extra_crew not in (0,2,4) or self.shops not in (1,2):raise ValueError('Invalid expansion')
        if not 0<=self.demand<=500 or not 0<self.daily_capacity<=500 or not 1<=self.second_travel<=120:raise ValueError('Invalid demand/capacity/travel')
        if any(x is not None and x<0 for x in (self.truck_cost,self.worker_cost,self.shop_cost)):raise ValueError('Negative costs')
        return self
    def baseline(self):return replace(self,trucks=3,extra_crew=0,shops=1)
    def price(self):
        parts=((self.trucks-3,self.truck_cost),(self.extra_crew,self.worker_cost),(self.shops-1,self.shop_cost))
        return None if any(n and p is None for n,p in parts) else sum(n*(p or 0) for n,p in parts)

@dataclass(frozen=True)
class ExpandedScenario(Scenario):
    fleet:int=3
    permanent:int=0
    def config(self,seed):
        return replace(super().config(seed),trucks=self.fleet,workers=6+self.permanent)

class ExpansionHub(PolicyHub):
    def __init__(self,m):
        super().__init__(m)
        self.extra=tuple(range(7,7+m.plan.extra_crew))
        self.free['worker'].extend(self.extra)
    def crew(self,r):
        if r['station']=='transport':
            # New permanent workers are dedicated to transport; existing team may still take trips.
            pool=self.extra+(6,5,3,2,1,4)
            staff=[w for w in pool if w in self.free['worker']]
            n=r['need']['worker']
            return staff[:n] if len(staff)>=n else None
        if r['station'] in ('prepare','harvest','wrapping'):
            if r['station']=='wrapping':pool=(6,1,2,3,5,4)
            else:pool=tuple(range(1,7))
            staff=[w for w in pool if w in self.free['worker']]
            n=r['need']['worker']
            return staff[:n] if len(staff)>=n else None
        # Original PolicyHub's packing pool mentions 7,8 only for seasonal staff.
        if r['station']=='packing':
            staff=[w for w in self.fillers if w in self.free['worker']]
            n=r['need']['worker']
            return staff[:n] if len(staff)>=n else None
        return super().crew(r)

class ExpansionApiary(ScenarioApiary):
    def __init__(self,plan,seed,record=True):
        self.plan=plan.validate()
        s=ExpandedScenario(**asdict(plan.scenario),fleet=plan.trucks,permanent=plan.extra_crew)
        super().__init__(s,seed,record=record)
        self.hub=ExpansionHub(self)
        self.outlets=['SHOP']+(['SHOP2'] if plan.shops==2 else [])
        self.committed={k:0. for k in self.outlets}
        self.deliveries=[]
    def route_for(self,origin,destination):
        if 'SHOP2' in (origin,destination):
            if {origin,destination}!={'WAREHOUSE','SHOP2'}:raise ValueError('Proposed outlet serves warehouse only')
            return [origin,destination],self.plan.second_travel,'proposed outlet travel assumption'
        return route(origin,destination)
    def ship(self,q):
        # Equal assumed outlet service rates: balance cumulative committed kilograms, no invented demand.
        dest=min(self.outlets,key=lambda k:self.committed[k])
        self.committed[dest]+=q
        self.shop_ship_n+=1; ident=f'SHOP-{self.shop_ship_n:03}'
        def delivered():
            self.sold+=q
            self.deliveries.append({'time':float(self.env.now),'site':dest,'kg':q,'trip':ident})
            self.event('SHOP_RECEIVED','shop',ident,dest,kg=q)
        yield self.env.process(self.trip(ident,['packaged honey'],'WAREHOUSE',dest,1,honey=True,on_delivery=delivered))
    def run(self):
        r=super().run()
        r['scenario']=asdict(self.plan.scenario)
        r['expansion']=asdict(self.plan)
        r['sites']={**SITES,**({'SHOP2':{**SHOP2,'from_shop':self.plan.second_travel+SITES['WAREHOUSE']['from_shop']}} if self.plan.shops==2 else {})}
        retail=retail_run(self.deliveries,self.plan)
        assert isclose(sum(d['kg'] for d in self.deliveries),r['summary']['shop_kg'],abs_tol=1e-6)
        r['retail']=retail
        r['summary'].update(retail['summary'])
        r['summary']['added_cost']=self.plan.price()
        task={x['entity']:x for x in r['tasks'] if x['station']=='transport'}
        trips=r['trucks'];hives=[x for x in trips if x['cargo']=='hives']
        def span(prefix):
            group=[x for x in hives if x['entity'].startswith(prefix)]
            return (max(x['deliver'] for x in group)-min(task[x['entity']]['arrival'] for x in group))/60 if group else 0.
        r['summary'].update(hive_wait_min=fmean(task[x['entity']]['wait'] for x in hives) if hives else 0.,
           october_hours=span('OCT26'),march_hours=span('MAR-'),january_hours=span('JAN-'),
           truck_busy_hours=sum(x['end']-x['start'] for x in trips)/60,
           truck_util_calendar=100*sum(x['end']-x['start'] for x in trips)/(self.plan.trucks*r['end']),
           honey_trip_count=sum(x['cargo']=='honey' for x in trips),trip_count=len(trips),
           march_same_shift=float(span('MAR-')<=12+1e-8))
        return r

def retail_run(deliveries,plan):
    """Independent SimPy inventory/service model fed by actual warehouse delivery timestamps.
    Daily market demand is shared across stores, not doubled when a store opens.
    Customers buy up to per-store service capacity; unmet daily demand is lost, no backlog.
    Initial store stock zero, no decay/space constraint; delivery after common horizon not sold.
    """
    env=simpy.Environment()
    sites=['SHOP']+(['SHOP2'] if plan.shops==2 else [])
    stock={s:0. for s in sites};sold=stock.copy();delivered=stock.copy()
    days=[];stock_lost=0.;capacity_lost=0.;stock_days=0;capacity_days=0
    def receive(d):
        yield env.timeout(d['time'])
        stock[d['site']]+=d['kg'];delivered[d['site']]+=d['kg']
    for d in sorted(deliveries,key=lambda x:x['time']):
        if 0<=d['time']<HORIZON:env.process(receive(d))
    def demand():
        nonlocal stock_lost,capacity_lost,stock_days,capacity_days
        for k in range(HORIZON//1440):
            yield env.timeout(k*1440+1080-env.now)
            before=sum(stock.values());remaining=plan.demand;previous_sold=dict(sold)
            # Visit stock-rich outlet first, then other outlets, under one daily market budget.
            for s in sorted(sites,key=lambda x:(-stock[x],x)):
                qty=min(remaining,plan.daily_capacity,stock[s]);stock[s]-=qty;sold[s]+=qty;remaining-=qty
            shortage=min(remaining,max(0.,plan.demand-before));capacity=max(0.,remaining-shortage)
            stock_lost+=shortage;capacity_lost+=capacity
            stock_days+=shortage>1e-7;capacity_days+=capacity>1e-7
            days.append({'time':float(env.now),'stock':dict(stock),'sold':dict(sold),'received':dict(delivered),
                         'unmet':stock_lost+capacity_lost,'capacity_unmet':capacity_lost,'daily_sold':{s:sold[s]-previous_sold[s] for s in sites},'daily_demand':plan.demand,'daily_stock_unmet':shortage,'daily_capacity_unmet':capacity})
    env.process(demand());env.run(until=HORIZON)
    total=plan.demand*(HORIZON//1440);sales=sum(sold.values());arrived=sum(delivered.values())
    assert isclose(arrived,sales+sum(stock.values()),abs_tol=1e-6)
    assert isclose(total,sales+stock_lost+capacity_lost,abs_tol=1e-6)
    summary={'retail_demand_kg':total,'retail_sold_kg':sales,'retail_delivered_kg':arrived,
             'retail_unsold_kg':sum(stock.values()),'retail_unmet_kg':stock_lost+capacity_lost,
             'retail_stock_unmet_kg':stock_lost,'retail_capacity_unmet_kg':capacity_lost,
             'retail_stockout_days':stock_days,'retail_capacity_days':capacity_days,
             'retail_fill_pct':100*sales/total if total else 100.}
    return {'summary':summary,'days':days,'deliveries':deliveries,'by_store':{s:{'delivered':delivered[s],'sold':sold[s],'stock':stock[s]} for s in sites},
            'horizon':HORIZON,'demand_per_day':plan.demand,'capacity_per_store_day':plan.daily_capacity}

METRICS=('hive_wait_min','october_hours','march_hours','january_hours','march_same_shift','truck_busy_hours','truck_util_calendar',
         'loss_kg','damaged','sorting_days','shop_kg','retail_sold_kg','retail_unsold_kg','retail_unmet_kg','retail_stock_unmet_kg',
         'retail_capacity_unmet_kg','retail_fill_pct','retail_capacity_days','added_cost')

def watch_expansion(plan,seed=42):return ExpansionApiary(plan,seed).run()
def compare_seed(job):
    plans,seed=job;result=[]
    for name,p in plans:
        r=ExpansionApiary(p,seed,record=False).run()['summary']
        result.append({'plan':name,'seed':seed,**{k:r[k] for k in METRICS}})
    return result
def compare_expansions(plans,seed=42,count=300,progress=None,processes=1):
    """Common random seeds for every plan. Return individual runs and paired differences."""
    if count<1 or count>300:raise ValueError('1–300 replications required')
    jobs=[(plans,seed+i) for i in range(count)];rows=[]
    def collect(it):
        for j,group in enumerate(it,1):
            rows.extend(group)
            if progress:progress(j,count)
    if processes>1:
        from concurrent.futures import ProcessPoolExecutor
        import multiprocessing as mp
        with ProcessPoolExecutor(max_workers=processes,mp_context=mp.get_context('spawn')) as pool:collect(pool.map(compare_seed,jobs,chunksize=1))
    else:collect(map(compare_seed,jobs))
    means=[];delta=[];base={x['seed']:x for x in rows if x['plan']==plans[0][0]}
    for name,_ in plans:
        xs=[x for x in rows if x['plan']==name]
        means.append({'plan':name,**{k:fmean(x[k] for x in xs) if all(x[k] is not None for x in xs) else None for k in METRICS}})
        for k in METRICS:
            d=[x[k]-base[x['seed']][k] for x in xs if x[k] is not None and base[x['seed']][k] is not None]
            m=fmean(d) if d else None;half=1.96*stdev(d)/sqrt(len(d)) if len(d)>1 else None
            delta.append({'plan':name,'metric':k,'mean_difference':m,'ci95_low':m-half if half is not None else None,'ci95_high':m+half if half is not None else None,'pairs':len(d)})
    return means,rows,delta
