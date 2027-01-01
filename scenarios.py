"""Experiment adapter for the unmodified annual SimPy model.
All times are minutes from model.EPOCH. Only allocation policy is specialized.
"""
from collections import OrderedDict, defaultdict
from dataclasses import dataclass, replace, asdict
from random import Random
from statistics import fmean
from model import Apiary, Config, Hub, day

DECISIONS = {
 'S0':'يوم حقل ثم يوم مستودع · 3 فتح، 1 ماكينة، 1 تعبئة، 1 نقل',
 'S1':'حقل متتالٍ ثم مستودع متتالٍ في حزيران',
 'S2':'2 فتح، 1 ماكينة، 2 تعبئة، 1 نقل',
 'S3':'نقطة تعبئة ثالثة',
 'S4':'6 خزانات براويز إضافية بدل التغليف · 480 د.أ',
 'S5':'عاملان موسميان في حزيران ومن 20/9 إلى 15/10'}
YIELDS={'random':(.2,.6,.2),'poor':(1.,0.,0.),'normal':(0.,1.,0.),'abundant':(0.,0.,1.)}
SEASONS=[(day(a),day(b)) for a,b in [('2026-09-20','2026-10-16'),('2027-06-01','2027-07-01'),('2027-09-20','2027-10-16')]]
JUNE=day('2027-06-15')//1440
JULY=day('2027-07-01')//1440
METRICS=('loss_kg','damaged','sorting_days','added_cost')

@dataclass(frozen=True)
class Scenario:
    decision:str='S0'
    yield_mode:str='random'
    warm:str='4'
    incidents:bool=True
    winter:bool=True
    point_cost:float|None=None
    seasonal_cost:float|None=None  # per person, all seasonal periods combined

    def config(self,seed):
        if self.decision not in DECISIONS or self.warm not in ('0','2','4','7','random'):
            raise ValueError('Unknown scenario or warm-day option')
        lo,mid,hi=YIELDS[self.yield_mode]
        warm=Random(seed*1000003+71431).choice([0,2,4,7]) if self.warm=='random' else int(self.warm)
        return Config(seed=seed,p_low=lo,p_mid=mid,p_high=hi,warm_days=warm,
            transport_fault=.1 if self.incidents else 0.,severe_weather=1/7 if self.winter else 0.,
            weather_mode='random' if self.winter else 'normal',
            workers=8 if self.decision=='S5' else 6,packing_points=3 if self.decision=='S3' else 2,
            storage_capacity=1600 if self.decision=='S4' else 400,
            packing_extra_cost=self.point_cost or 0.,worker_extra_cost=self.seasonal_cost or 0.)

    def price(self):
        if self.decision=='S4':return 480.
        if self.decision=='S3':return self.point_cost
        if self.decision=='S5':return None if self.seasonal_cost is None else 2*self.seasonal_cost
        return 0.

class PolicyHub(Hub):
    """Same atomic grants and releases as Hub, with shifts and station eligibility.
    Per-station FIFO groups avoid repeatedly scanning thousands of pending frames.
    """
    def __init__(self,m):
        super().__init__(m)
        self.policy=m.scenario.decision
        self.groups=defaultdict(OrderedDict)
        self.pending=Pending(self.groups)
        self.openers=(1,2) if self.policy=='S2' else (1,2,3)
        self.fillers=(3,5) if self.policy=='S2' else (5,)
        self.free['worker']=[1,2,3,4,5,6]
        if self.policy=='S5':
            self.free['worker'] += [7,8]
            self.env.process(self.season_changes())

    def season_changes(self):
        for start,end in SEASONS:
            if start:
                yield self.env.timeout(start-self.env.now)
                self.free['worker'].extend([7,8])
                self.m.event('SEASON_START','calendar','W7 W8','WAREHOUSE')
                self.dispatch()
            yield self.env.timeout(end-self.env.now)
            for w in (7,8):self.free['worker'].remove(w)
            self.m.event('SEASON_END','calendar','W7 W8','WAREHOUSE')
            self.dispatch()

    def shift_start(self,t,d,kind):
        if self.policy!='S1' or kind not in ('field','warehouse') or t<(JUNE-2)*1440 or t>=JULY*1440:
            return super().shift_start(t,d,kind)
        for k in range(int(t//1440),int(t//1440)+24):
            field=(k<JUNE+3) if JUNE<=k<JULY else (k%2==0)
            if field!=(kind=='field'):continue
            begin=max(t,1440*k+360)
            if begin+d<=1440*k+1080+1e-7:return begin
        raise RuntimeError('No legal shift for '+kind)

    def request(self,station,*args,**kw):
        if station=='opening':kw['workers']=len(self.openers)
        return super().request(station,*args,**kw)

    def crew(self,r):
        free=self.free['worker'];n=r['need']['worker'];station=r['station']
        if len(free)<n:return None
        if station=='opening':pool=self.openers
        elif station=='extractor':pool=(4,)
        elif station=='packing':pool=self.fillers+(7,8)
        elif station=='transport':pool=(6,7,8,5,3,2,1,4)
        elif station=='wrapping':pool=(7,8,6,1,2,3,5,4)
        else:return free[:n]
        staff=[i for i in pool if i in free]
        return staff[:n] if len(staff)>=n else None

    def dispatch(self):
        if self.running:return
        self.running=True
        try:
            while self.pending:
                now=float(self.env.now);chosen=None
                for key,queue in self.groups.items():
                    if not queue:continue
                    r=next(iter(queue.values()))
                    if chosen and r['id']>=chosen[0]['id']:continue
                    if r['station']=='packing':
                        if not any(w in self.free['worker'] for w in self.fillers+(7,8)):continue
                        if r['outlet'] not in self.free['pack'] and 3 not in self.free['pack']:continue
                    nxt=self.shift_start(now,r['duration'],r['kind'])
                    if nxt>now+1e-7:
                        self.wake_at(nxt);continue
                    if any(len(self.free[k])<v for k,v in r['need'].items()):continue
                    crew=self.crew(r)
                    if crew is None:continue
                    if r['condition'] and not r['condition']():
                        # Other lots may fit the remaining honey capacity.
                        r=next((item for item in queue.values() if item['condition']()),None)
                        if not r:continue
                    chosen=(r,crew)
                if chosen is None:break
                r,crew=chosen;self.pending.remove(r)
                alloc={k:self.free[k][:n] for k,n in r['need'].items()}
                alloc['worker']=crew
                if r['station']=='packing':
                    alloc['pack']=[r['outlet'] if r['outlet'] in self.free['pack'] else 3]
                for k,ids in alloc.items():
                    for resource in ids:self.free[k].remove(resource)
                r.update(alloc=alloc,start=now)
                if r['on_grant']:r['on_grant'](r)
                self.m.event('SERVICE_START',r['station'],r['entity'],r['site'],
                    workers=[w for w in crew if w!=r.get('absent')],
                    truck=(alloc['truck'] or [None])[0],detail='خدمة بدأت',
                    request_id=r['id'],server=(alloc['machine'] or alloc['pack'] or [None])[0])
                r['event'].succeed(r)
        finally:self.running=False

class Pending:
    def __init__(self,groups):self.groups=groups;self.count=0
    def __len__(self):return self.count
    def __contains__(self,r):return r['id'] in self.groups[r['_key']]
    def append(self,r):
        # The inherited pack() entity ends in -T{tank number}-P{lot}.
        r['outlet']=int(r['entity'].rsplit('-T',1)[1].split('-P')[0]) if r['station']=='packing' else None
        k=r['_key']=(r['station'],r['duration'],tuple(r['need'].values()),r['outlet'])
        self.groups[k][r['id']]=r;self.count+=1
    def remove(self,r):
        del self.groups[r['_key']][r['id']];self.count-=1
        if not self.groups[r['_key']]:del self.groups[r['_key']]

class ScenarioApiary(Apiary):
    def __init__(self,scenario,seed,record=True):
        self.scenario=scenario
        super().__init__(scenario.config(seed),record=record)
        self.hub=PolicyHub(self)

    def run(self):
        r=super().run()
        # Only frames actually sorted enter this arithmetic mean.
        days=fmean((f['extracted_at']-f['harvest'])/1440 for f in self.frames) if self.frames else None
        r['summary'].update(sorting_days=days,added_cost=self.scenario.price())
        r['scenario']=asdict(self.scenario)
        return r

def watch(scenario,seed=42):
    return ScenarioApiary(scenario,seed).run()

def run_pair(args):
    scenario,seed=args
    base=replace(scenario,decision='S0')
    def metrics(s):
        r=ScenarioApiary(s,seed,record=False).run()['summary']
        return tuple(r[k] for k in METRICS)
    a=metrics(base)
    return seed,a,a if base==scenario else metrics(scenario)

def compare(scenario,seed=42,progress=None,processes=1,count=300):
    """Exactly one seed per replication, shared by S0 and the decision."""
    jobs=[(scenario,seed+i) for i in range(count)]
    results=[]
    def collect(pairs):
        for pair in pairs:
            results.append(pair)
            if progress and (len(results)%5==0 or len(results)==count):progress(len(results),count)
    if processes>1:
        from concurrent.futures import ProcessPoolExecutor
        import multiprocessing as mp
        with ProcessPoolExecutor(max_workers=processes,mp_context=mp.get_context('spawn')) as pool:
            collect(pool.map(run_pair,jobs,chunksize=2))
    else:collect(map(run_pair,jobs))
    assert [x[0] for x in results]==list(range(seed,seed+count))
    def summarize(col):
        rows=[x[col] for x in results]
        return {k:fmean(v) if None not in v else None for k,v in zip(METRICS,zip(*rows))}
    return [summarize(1),summarize(2)],results
