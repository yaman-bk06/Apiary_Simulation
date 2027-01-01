"""Annual owner-report-based discrete-event model. Assumptions are explicit."""
from dataclasses import dataclass, asdict, replace
from datetime import datetime,timedelta
from collections import defaultdict
from random import Random
from math import ceil
import simpy

EPOCH=datetime(2026,9,20)
def day(date):
    return int((datetime.fromisoformat(date)-EPOCH).total_seconds()/60)
def date_label(t):
    return (EPOCH+timedelta(minutes=float(t))).strftime('%Y-%m-%d %H:%M')
SITES={
 'NAIMA':{'name':'النعيمة | Naima','x':89,'z':69,'role':'تهيئة','from_shop':25},
 'RAJIB':{'name':'راجب | Rajib','x':-82,'z':45,'role':'ترحيل أكتوبر','from_shop':30},
 'KARIMA':{'name':'كريمة | Karima','x':-132,'z':94,'role':'موسم يناير / قطف يونيو','from_shop':35},
 'ABIN':{'name':'عبين | Abin','x':44,'z':-73,'role':'قطف يونيو','from_shop':15},
 'KAFR':{'name':'كفر ايا | Kafr Aya','x':110,'z':-91,'role':'قطف يونيو','from_shop':20},
 'WADI':{'name':'وادي النوم | Wadi Al-Nom','x':-111,'z':-20,'role':'توزيع مارس (افتراض)','from_shop':20},
 'SHOP':{'name':'متجر عجلون | Ajloun shop','x':0,'z':0,'role':'استلام العسل','from_shop':0},
 'WAREHOUSE':{'name':'المستودع | Warehouse','x':13,'z':14,'role':'الفرز والتعبئة والتخزين','from_shop':3},
}
KNOWN={frozenset(('RAJIB','KARIMA')):20,frozenset(('NAIMA','RAJIB')):40}
def route(a,b):
    if a==b:return [a],0,'same site'
    if frozenset((a,b)) in KNOWN:return [a,b],KNOWN[frozenset((a,b))],'reported route'
    if a=='SHOP' or b=='SHOP':
        other=b if a=='SHOP' else a
        return [a,b],SITES[other]['from_shop'],'assumed' if other=='WAREHOUSE' else 'reported shop route'
    return [a,'SHOP',b],SITES[a]['from_shop']+SITES[b]['from_shop'],'illustrative via Ajloun'
@dataclass(frozen=True)
class Config:
    seed:int=42
    workers:int=6
    trucks:int=3
    tanks:int=2
    tank_capacity:int=100
    storage_capacity:int=400
    initial_stock:int=0
    packing_points:int=2
    pack_kg:float=5
    shop_batch_kg:float=100
    warm_days:int=4
    p_low:float=.2
    p_mid:float=.6
    p_high:float=.2
    transport_fault:float=.10
    severe_weather:float=1/7
    weather_mode:str='random'
    fault_absence_share:float=.5
    fault_repair_min:int=60
    january_capacity:int=50
    october_capacity:int=30
    machine_crew:int=1
    frames_handling_min:int=20
    strategy:str='alternating'
    storage_policy:str='auto'
    preparation_day:int=1
    worker_extra_cost:float=0
    truck_extra_cost:float=0
    packing_extra_cost:float=0
    def validate(self):
        if self.workers<4 or self.trucks<1 or self.packing_points<1 or self.tanks<1 or self.tank_capacity<=0:raise ValueError('Invalid resources')
        if self.january_capacity not in(30,50) or self.october_capacity not in(30,50):raise ValueError('Load capacity must be 30 or 50')
        if self.initial_stock<0 or self.initial_stock>self.storage_capacity:raise ValueError('Initial inventory exceeds capacity')
        if min(self.p_low,self.p_mid,self.p_high)<0 or abs(self.p_low+self.p_mid+self.p_high-1)>1e-8:raise ValueError('Yield probabilities must sum to 1')
        if not 0<=self.transport_fault<=1 or not 0<=self.severe_weather<=1 or not 0<=self.fault_absence_share<=1:raise ValueError('Probability outside [0,1]')
        if not 0<=self.warm_days<=7 or not 1<=self.machine_crew<=self.workers or self.pack_kg<=0 or self.shop_batch_kg<=0:raise ValueError('Invalid process input')
        if self.strategy not in ('alternating','shared','urgent') or self.storage_policy not in ('auto','wrap'):raise ValueError('Invalid strategy')
        return self

class Hub:
    """Single atomic dispatcher. Each request waits for all resource slots and a legal shift."""
    def __init__(self,model):
        self.m=model; self.env=model.env; c=model.c
        self.free={'worker':list(range(1,c.workers+1)),'truck':list(range(1,c.trucks+1)),
                   'machine':[1],'pack':list(range(1,c.packing_points+1))}
        self.pending=[];self.serial=0;self.wake=set(); self.records=[];self.busy=[];self.off={}
        self.running=False
    def shift_start(self,t,d,kind):
        daynum=int(t//1440)
        # Strict alternating schedule is an explicit baseline assumption for field/warehouse.
        for k in range(daynum,daynum+10):
            if self.m.c.strategy=='alternating' and kind in ('field','warehouse'):
                if (k%2==0)!=(kind=='field'):continue
            start=k*1440+360; end=k*1440+1080
            cand=max(t,start)
            if cand+d<=end+1e-7:return cand
        raise RuntimeError('Task cannot fit a 12h shift: '+kind+' '+str(d))
    def request(self,station,entity,site,d,kind,workers=0,truck=0,machine=0,pack=0,priority=0,condition=None,on_grant=None):
        d=float(d)
        if d<0 or d>720:raise ValueError(f'Invalid task duration {station}: {d}')
        self.serial+=1
        r={'id':self.serial,'station':station,'entity':str(entity),'site':site,'duration':d,
           'kind':kind,'arrival':float(self.env.now),'need':{'worker':workers,'truck':truck,'machine':machine,'pack':pack},
           'event':self.env.event(),'priority':priority,'condition':condition,'on_grant':on_grant,'cancelled':False}
        self.pending.append(r)
        self.m.event('QUEUE_ENTER',station,entity,site,detail='طلب موارد',request_id=r['id'])
        self.dispatch()
        return r
    def cancel(self,r):
        if r in self.pending:
            self.pending.remove(r);r['cancelled']=True
            self.m.event('QUEUE_CANCEL',r['station'],r['entity'],r['site'],detail='انتهت صلاحية الانتظار',request_id=r['id'])
            self.dispatch()
    def block_worker(self,worker,until):
        # An absence is modelled by taking a genuinely idle worker out of the free pool.
        if worker not in self.free['worker']:return False
        self.free['worker'].remove(worker);self.off[worker]=until
        def restore():
            yield self.env.timeout(max(0,until-self.env.now))
            self.off.pop(worker,None);self.free['worker'].append(worker);self.free['worker'].sort()
            self.m.event('WORKER_RETURN','transport',f'W{worker}','SHOP',workers=[worker])
            self.dispatch()
        self.env.process(restore());return True
    def wake_at(self,t):
        t=float(t)
        if t<=self.env.now+1e-7 or t in self.wake:return
        self.wake.add(t)
        def w():
            yield self.env.timeout(t-self.env.now)
            self.wake.discard(t);self.dispatch()
        self.env.process(w())
    def dispatch(self):
        if self.running:return
        self.running=True
        try:
            while True:
                selected=None
                ordered=sorted(self.pending,key=lambda r:(-r['priority'] if self.m.c.strategy=='urgent' else 0,r['id']))
                for r in ordered:
                    nxt=self.shift_start(float(self.env.now),r['duration'],r['kind'])
                    if nxt>self.env.now+1e-7:
                        self.wake_at(nxt);continue
                    if any(len(self.free[k])<n for k,n in r['need'].items()):continue
                    if r['condition'] and not r['condition']():continue
                    selected=r;break
                if not selected:break
                r=selected;self.pending.remove(r)
                alloc={k:self.free[k][:n] for k,n in r['need'].items()}
                for k,v in alloc.items():del self.free[k][:len(v)]
                r['alloc']=alloc;r['start']=float(self.env.now)
                if r['on_grant']:r['on_grant'](r)
                self.m.event('SERVICE_START',r['station'],r['entity'],r['site'],workers=[w for w in alloc['worker'] if w!=r.get('absent')],truck=(alloc['truck'] or [None])[0],detail='خدمة بدأت',request_id=r['id'],server=(alloc['machine'] or alloc['pack'] or [None])[0])
                r['event'].succeed(r)
        finally:self.running=False
    def release(self,r):
        now=float(self.env.now);a=r['alloc'];r['end']=now
        for k,val in a.items():
            self.free[k].extend(val);self.free[k].sort()
        rec={k:r[k] for k in ('id','station','entity','site','arrival','start','end','kind')}
        rec.update({'service':now-r['start'],'wait':r['start']-r['arrival'],'system':now-r['arrival'],
                    'workers':[w for w in a['worker'] if w!=r.get('absent')],'absent':r.get('absent'),'truck':(a['truck'] or [None])[0],
                    'server':(a['machine'] or a['pack'] or a['truck'] or [None])[0]})
        self.records.append(rec)
        self.busy.append({'start':r['start'],'end':now,'station':r['station'],'site':r['site'],'entity':r['entity'],'workers':rec['workers'],'absent':rec.get('absent'),'truck':rec['truck'],'server':rec['server']})
        self.m.event('SERVICE_END',r['station'],r['entity'],r['site'],workers=rec['workers'],truck=rec['truck'],request_id=r['id'],server=rec['server'])
        self.dispatch()
    def task(self,*args,**kwargs):
        r=self.request(*args,**kwargs)
        yield r['event']
        yield self.env.timeout(r['duration'])
        self.release(r)
        return r

class Apiary:
    def __init__(self,c=Config(),record=True):
        self.c=c.validate();self.env=simpy.Environment();self.rng=Random(c.seed)
        self.record=record;self.events=[];self.snapshots=[];self.event_no=0;self.hub=Hub(self)
        self.hive_loc={i:'NAIMA' for i in range(1,151)}
        self.truck_moves=[];self.hive_moves=[];self.route_rows=[];self.stages=[];self.harvests=[]
        self.stock=c.initial_stock;self.inventory=[];self.waiting={};self.protected={};self.wrapped=0;self.damaged=0;self.reused=0;self.stored_new=0
        self.tanks=[0.0]*c.tanks;self.reserved=[0.0]*c.tanks
        self.extracted=0.;self.packed=0.;self.sold=0.;self.shop_pending=0.;self.shop_ship_n=0;self.potential=0.;self.loss={'weather':0.,'late':0.,'tyoun':0.};self.left_hive=0.
        self.harvested=0.;self.frame_n=0;self.frames=[];self.transport_day={};self.tasks=[];self.qty=0
        self.severe=(c.weather_mode=='severe' or (c.weather_mode=='random' and Random(c.seed+90210).random()<c.severe_weather))
        self.january_factor=.5 if self.severe else 1.
        self.stage='بداية الدورة';self.frame_trips=0
    def event(self,kind,station,entity,site,**details):
        self.event_no+=1
        if self.record:
            row={'id':self.event_no,'time':float(self.env.now),'kind':kind,'station':station,'entity':str(entity),'site':site,**details}
            self.events.append(row)
            # Compact state checkpoints, duplicate times are resolved by event order.
            self.snapshots.append([float(self.env.now),self.event_no,self.stock,len(self.waiting),self.wrapped,self.damaged,self.reused,
                                   [round(x,6) for x in self.tanks],round(self.packed,6),round(self.sold,6),len(self.hub.pending),len(self.hub.free['worker']),len(self.hub.free['truck']),self.stage])
    def inv(self,action,frame,amount=1):
        self.inventory.append({'time':float(self.env.now),'event':action,'frame':frame,'qty':amount,'stored':self.stock,'waiting':len(self.waiting),'wrapped':self.wrapped,'damaged':self.damaged,'reused':self.reused})
        self.event(action,'stock',frame,'WAREHOUSE',quantity=amount)
    def at(self,t):
        return self.env.timeout(max(0,t-self.env.now))
    def stage_start(self,name,planned,site):
        self.stage=name; self.stages.append({'stage':name,'planned':planned,'actual':float(self.env.now),'site':site})
        self.event('STAGE','calendar',name,site,detail=name)
    def fault(self):
        d=int(self.env.now//1440)
        if d in self.transport_day:return self.transport_day[d]
        rr=Random(self.c.seed*1000003+d*23+615)
        u=rr.random(); kind='none'
        if u<self.c.transport_fault:
            kind='absence' if rr.random()<self.c.fault_absence_share else 'breakdown'
        self.transport_day[d]=[kind,u,False]
        if kind!='none':self.event('TRANSPORT_FAULT','transport',kind,'SHOP',random_digit=round(u*100,4),detail='افتراض نوع الخلل ومدته')
        return self.transport_day[d]
    def route_for(self,origin,dest):
        return route(origin,dest)
    def trip(self,entity,ids,origin,dest,capacity,heavy=False,mud=False,frames=False,honey=False,on_delivery=None):
        assert len(ids)<=capacity if not (frames or honey) else True
        points,travel,source=self.route_for(origin,dest)
        if origin==dest:
            if on_delivery:on_delivery()
            return
        route_out=travel+(30 if mud else 0)
        load=(self.c.frames_handling_min if frames or honey else 60+(30 if heavy else 0))
        unload=(self.c.frames_handling_min if frames or honey else 120+(30 if heavy else 0))
        # Apply one sampled disruption to one trip per affected transport day, not all trips.
        # Bound duration by known default route maxima; disruptive holding may be rescheduled.
        fl=self.fault(); fault='none'
        if not fl[2] and fl[0]!='none':
            fl[2]=True;fault=fl[0]
        need=2
        if fault=='absence':
            load*=2;unload*=2;need=3 if heavy else 2
        delay=self.c.fault_repair_min if fault=='breakdown' else 0
        duration=delay+load+route_out+unload+travel
        # Severe duration can exceed a single shift. Hold crews for overnight trip explicitly.
        # Input limits avoid >720; otherwise mark this trip split into a multi-day assumption.
        if duration>720:
            raise ValueError('Trip exceeds 12h; adjust repair/route/handling assumptions.')
        def assign_absence(rr):
            if fault=='absence':
                rr['absent']=rr['alloc']['worker'][-1]
        r=self.hub.request('transport',entity,origin,duration,'transport',workers=need,truck=1,on_grant=assign_absence)
        yield r['event']; a=r['alloc']; truck=a['truck'][0];w=[x for x in a['worker'] if x!=r.get('absent')];start=float(self.env.now)
        if delay:
            self.event('TRUCK_REPAIR','transport',entity,origin,truck=truck,workers=w,detail=f'{delay} min')
            yield self.env.timeout(delay)
        self.event('LOAD_START','transport',entity,origin,truck=truck,workers=w,quantity=len(ids),cargo='frames' if frames else 'honey' if honey else 'hives')
        yield self.env.timeout(load); depart=float(self.env.now)
        self.event('TRAVEL_START','transport',entity,origin,truck=truck,workers=w,destination=dest)
        yield self.env.timeout(route_out);arrive=float(self.env.now)
        self.event('UNLOAD_START','transport',entity,dest,truck=truck,workers=w)
        yield self.env.timeout(unload);deliver=float(self.env.now)
        if not (frames or honey):
            for i in ids:
                if self.hive_loc[i]!=origin:raise AssertionError('Hive moved twice or wrong origin')
                self.hive_loc[i]=dest
            self.hive_moves.append({'time':deliver,'hives':list(ids),'origin':origin,'destination':dest})
        self.event('DELIVER','transport',entity,dest,truck=truck,workers=w,quantity=len(ids),cargo='frames' if frames else 'honey' if honey else 'hives')
        if on_delivery:on_delivery()
        yield self.env.timeout(travel)
        end=float(self.env.now)
        self.truck_moves.append({'start':start,'depart':depart,'arrive':arrive,'deliver':deliver,'end':end,'truck':truck,'workers':w,'origin':origin,'destination':dest,'path':points,'entity':str(entity),'cargo':'frames' if frames else 'honey' if honey else 'hives','quantity':len(ids),'hives':list(ids) if not (frames or honey) else [],'fault':fault})
        self.route_rows.append({'trip':entity,'origin':origin,'destination':dest,'capacity':capacity,'cargo':'frames' if frames else 'honey' if honey else 'hives','qty':len(ids),'depart':depart,'deliver':deliver,'return_end':end,'travel_min':route_out,'source':source,'fault':fault})
        self.hub.release(r)
    def move(self,ids,origin,dest,cap,label,heavy=False,mud=False):
        processes=[]
        for k in range(0,len(ids),cap):
            batch=ids[k:k+cap]
            processes.append(self.env.process(self.trip(f'{label}-{k//cap+1}',batch,origin,dest,cap,heavy,mud)))
        if processes:yield self.env.all_of(processes)
    def prepare(self):
        # 150 individual cells × 15 min, one worker each.
        tasks=[self.env.process(self.hub.task('prepare',f'H{i}','NAIMA',15,'field',workers=1)) for i in range(1,151)]
        yield self.env.all_of(tasks)
    def harvest_input(self,key,ids):
        # Fixed per-hive draw keyed across scenarios; probabilities are provisional.
        rows=[]
        for hive in ids:
            rng=Random(self.c.seed*1000003 + sum((i+1)*ord(s) for i,s in enumerate(key))*121+hive*97)
            u=rng.random()
            kg,n=(4,4) if u<self.c.p_low else (8,6) if u<self.c.p_low+self.c.p_mid else (15,7)
            rows.append((hive,kg,n,u))
        return rows
    def harvest_entries(self,key,site,ids,deadline,remaining,skip=False,weather_factor=1.):
        raw=self.harvest_input(key,ids)
        yield_counts={str(kg):sum(row[1]==kg for row in raw) for kg in (4,8,15)}
        potential=sum(r[1] for r in raw);self.potential+=potential
        if skip:
            loss=potential*.5
            self.loss['tyoun']+=loss;self.left_hive+=potential-loss
            self.harvests.append({'key':key,'site':site,'hives':len(ids),'deadline':deadline,'finish':float(self.env.now),'potential_kg':potential,'harvested_kg':0.,'weather_loss_kg':0.,'delay_loss_kg':0.,'tyoun_loss_kg':loss,'uncollected_kg':potential-loss,'frames':0,'skip':True,'yield_counts':yield_counts})
            self.event('HARVEST_SKIPPED','harvest',key,site,quantity=potential,detail='أيام دافئة أقل من 4')
            return
        # One day grace after deadline, then 20% first day plus 5% each further day.
        late_days=ceil(max(0,self.env.now-deadline-1440)/1440)
        late_frac=min(1.,.20+.05*(late_days-1)) if late_days else 0.
        frames=[];weather_loss=0.;delay_loss=0.;kg_sum=0.
        for hive,kg,n,u in raw:
            avail=kg*weather_factor; weather_loss+=kg-avail
            kept=avail*(1-late_frac);delay_loss+=avail-kept;kg_sum+=kept
            for j in range(n):
                self.frame_n+=1
                frames.append({'id':f'{key}-H{hive:03}-F{j+1:02}','hive':hive,'kg':kept/n,'reuse':remaining,'harvest':float(self.env.now),'site':site})
        self.loss['weather']+=weather_loss;self.loss['late']+=delay_loss;self.harvested+=kg_sum
        self.frames.extend(frames)
        self.harvests.append({'key':key,'site':site,'hives':len(ids),'deadline':deadline,'finish':float(self.env.now),'potential_kg':potential,'harvested_kg':kg_sum,'weather_loss_kg':weather_loss,'delay_loss_kg':delay_loss,'tyoun_loss_kg':0.,'uncollected_kg':0.,'frames':len(frames),'skip':False,'yield_counts':yield_counts})
        self.event('HARVEST_DONE','harvest',key,site,quantity=len(frames),kg=kg_sum)
        # One assumed frames shipment per harvest location. Partial machine lots processed in groups of up to 8.
        def delivery():
            self.event('FRAMES_RECEIVED','receiving',key,'WAREHOUSE',quantity=len(frames),kg=kg_sum)
            for n in range(0,len(frames),8):
                group=frames[n:n+8];self.tasks.append(self.env.process(self.process_batch(f'{key}-B{n//8+1:03}',group)))
        self.tasks.append(self.env.process(self.trip(f'Frames-{key}',[f['id'] for f in frames],site,'WAREHOUSE',max(1,len(frames)),frames=True,on_delivery=delivery)))
    def cut(self,key,site,ids,deadline,remaining,weather_factor=1.):
        if any(self.hive_loc[i]!=site for i in ids):raise AssertionError('Harvest site mismatch')
        yield self.env.process(self.hub.task('harvest',key,site,720,'field',workers=self.c.workers if self.c.workers<6 else 6))
        self.harvest_entries(key,site,ids,deadline,remaining,weather_factor=weather_factor)
    def tyoun(self,key,deadline,remaining):
        ids=list(range(1,151))
        if self.c.warm_days<4:
            self.harvest_entries(key,'NAIMA',ids,deadline,remaining,skip=True);return
        for i in range(4):
            yield self.env.process(self.hub.task('harvest',f'{key}-DAY{i+1}','NAIMA',720,'field',workers=min(6,self.c.workers)))
        self.harvest_entries(key,'NAIMA',ids,deadline,remaining)
    def free_volume(self):
        return sum(self.c.tank_capacity-x-y for x,y in zip(self.tanks,self.reserved))
    def reserve_tanks(self,kg,r):
        left=kg; portions=[]
        for i,(a,b) in enumerate(zip(self.tanks,self.reserved)):
            q=min(left,max(0,self.c.tank_capacity-a-b))
            if q>1e-9:
                self.reserved[i]+=q;portions.append((i,q));left-=q
        if left>1e-6:raise AssertionError('Tank over-capacity')
        r['portions']=portions
    def process_batch(self,entity,frames):
        yield self.env.process(self.hub.task('opening',entity,'WAREHOUSE',len(frames)*2,'warehouse',workers=3))
        kg=sum(f['kg'] for f in frames)
        # Reserve capacity before extractor grants. This prevents overflowing a maturator.
        r=self.hub.request('extractor',entity,'WAREHOUSE',13,'warehouse',workers=self.c.machine_crew,machine=1,
                           condition=lambda:self.free_volume()+1e-7>=kg,on_grant=lambda rr:self.reserve_tanks(kg,rr))
        yield r['event'];yield self.env.timeout(13)
        self.extracted+=kg
        for i,q in r['portions']:
            self.reserved[i]-=q;self.tanks[i]+=q
            self.event('TANK_FILL','tank',f'T{i+1}','WAREHOUSE',kg=q,quantity=round(self.tanks[i],4))
            left=q;k=0
            while left>1e-7:
                amount=min(self.c.pack_kg,left);left-=amount;k+=1
                self.tasks.append(self.env.process(self.pack(f'{entity}-T{i+1}-P{k}',i,amount)))
        self.event('EXTRACT_DONE','extractor',entity,'WAREHOUSE',quantity=len(frames),kg=kg)
        self.hub.release(r)
        for f in frames:
            ident=f['id'];f['extracted_at']=float(self.env.now)
            if f['reuse']:
                self.reused+=1;self.protected[ident]='reuse';self.inv('FRAME_REUSE',ident)
            elif self.stock<self.c.storage_capacity and self.c.storage_policy=='auto':
                self.stock+=1;self.stored_new+=1;self.protected[ident]='stored';self.inv('FRAME_STORED',ident)
            else:
                self.waiting[ident]=float(self.env.now);self.inv('FRAME_WAIT',ident)
                self.tasks.append(self.env.process(self.wrap(ident)))
    def wrap(self,ident):
        start=self.waiting[ident];limit=start+300
        r=self.hub.request('wrapping',ident,'WAREHOUSE',5,'warehouse',workers=4,priority=10)
        outcome=yield r['event'] | self.env.timeout(max(0,limit-self.env.now))
        if r['event'] not in outcome and not r['event'].triggered:
            self.hub.cancel(r)
            self.waiting.pop(ident,None);self.damaged+=1;self.protected[ident]='damaged';self.inv('FRAME_DAMAGED',ident);return
        done=float(self.env.now)+5
        if done>=limit:
            yield self.env.timeout(max(0,limit-self.env.now))
            self.waiting.pop(ident,None);self.damaged+=1;self.protected[ident]='damaged';self.inv('FRAME_DAMAGED',ident)
            yield self.env.timeout(max(0,done-self.env.now))
        else:
            yield self.env.timeout(5)
            self.waiting.pop(ident,None);self.wrapped+=1;self.protected[ident]='wrapped';self.inv('FRAME_WRAPPED',ident)
        self.hub.release(r)
    def pack(self,entity,tank,q):
        r=self.hub.request('packing',entity,'WAREHOUSE',2*q,'warehouse',workers=1,pack=1,priority=3)
        yield r['event'];yield self.env.timeout(r['duration'])
        self.tanks[tank]-=q;self.tanks[tank]=max(0,self.tanks[tank])
        self.packed+=q;self.shop_pending+=q
        self.event('PACK_DONE','packing',entity,'WAREHOUSE',kg=q,server=r['alloc']['pack'][0])
        self.hub.release(r)
        while self.shop_pending+1e-7>=self.c.shop_batch_kg:
            qship=self.c.shop_batch_kg;self.shop_pending=max(0,self.shop_pending-qship)
            self.tasks.append(self.env.process(self.ship(qship)))
    def ship(self,q):
        self.shop_ship_n+=1; ident=f'SHOP-{self.shop_ship_n:03}'
        def delivered():
            self.sold+=q;self.event('SHOP_RECEIVED','shop',ident,'SHOP',kg=q)
        yield self.env.process(self.trip(ident,['packaged honey'],'WAREHOUSE','SHOP',1,honey=True,on_delivery=delivered))
    def annual(self):
        c=self.c
        yield self.at(day('2026-09-20')+360);self.stage_start('قطف الطيون الأول',day('2026-09-20')+360,'NAIMA')
        yield self.env.process(self.tyoun('TYOUN-26',day('2026-10-15')+1080,True))
        yield self.at(day('2026-10-13')+360);self.stage_start('تهيئة أكتوبر',day('2026-10-13')+360,'NAIMA')
        yield self.env.process(self.prepare())
        yield self.at(day('2026-10-15')+360);self.stage_start('ترحيل راجب',day('2026-10-15')+360,'RAJIB')
        yield self.env.process(self.move(list(range(1,151)),'NAIMA','RAJIB',c.october_capacity,'OCT26'))
        jan=day('2027-01-10')+360+(14*1440 if self.severe else 0)
        yield self.at(day('2027-01-10')+360)
        self.event('WEATHER_SEVERE' if self.severe else 'WEATHER_NORMAL','weather','JAN','RAJIB',detail='تأخير 14 يومًا؛ نقص الموسم الأول 50%' if self.severe else 'لا تأخير جوي شديد')
        yield self.at(jan);self.stage_start('ترحيل كريمة (يناير)',day('2027-01-10')+360,'KARIMA')
        yield self.env.process(self.move(list(range(1,151)),'RAJIB','KARIMA',c.january_capacity,'JAN',mud=True))
        yield self.at(day('2027-03-05')+360);self.stage_start('توزيع الربيع',day('2027-03-05')+360,'KARIMA')
        # Group 5 remains at Karima; destinations for four groups are editable/illustrative.
        dests=['ABIN','KAFR','WADI','NAIMA']
        ps=[self.env.process(self.move(list(range(g*30+1,(g+1)*30+1)),'KARIMA',s,30,f'MAR-G{g+1}',heavy=True)) for g,s in enumerate(dests)]
        yield self.env.all_of(ps)
        yield self.at(day('2027-06-15')+360);self.stage_start('قطف يونيو (3 مواقع)',day('2027-06-15')+360,'KARIMA')
        dl=day('2027-06-15')+1080
        ps=[self.env.process(self.cut('JUN-'+s,s,ids,dl,True,self.january_factor)) for s,ids in [('KARIMA',list(range(121,151))),('ABIN',list(range(1,31))),('KAFR',list(range(31,61)))]]
        yield self.env.all_of(ps)
        yield self.at(day('2027-09-17')+360);self.stage_start('تجميع الخلايا قبل الطيون (افتراض)',day('2027-09-17')+360,'NAIMA')
        ps=[]
        for s in list(SITES):
            if s=='NAIMA':continue
            ids=[h for h,v in self.hive_loc.items() if v==s]
            if ids:ps.append(self.env.process(self.move(ids,s,'NAIMA',30,'SEP-'+s)))
        if ps:yield self.env.all_of(ps)
        yield self.at(day('2027-09-20')+360);self.stage_start('قطف الطيون النهائي',day('2027-09-20')+360,'NAIMA')
        yield self.env.process(self.tyoun('TYOUN-27',day('2027-10-15')+1080,False))
        yield self.at(day('2027-10-13')+360);self.stage_start('تهيئة الترحيل النهائي',day('2027-10-13')+360,'NAIMA')
        yield self.env.process(self.prepare())
        yield self.at(day('2027-10-15')+360);self.stage_start('الترحيل النهائي إلى راجب',day('2027-10-15')+360,'RAJIB')
        yield self.env.process(self.move(list(range(1,151)),'NAIMA','RAJIB',c.october_capacity,'OCT27'))
        # Wait for all dynamically spawned warehouse jobs; transport finished may spawn more.
        while True:
            outstanding=[p for p in self.tasks if not p.triggered]
            if not outstanding:break
            yield self.env.all_of(outstanding)
        # Packed honey delivery to store: capacity for honey unspecified; one consolidated shipment is illustrative.
        if self.shop_pending>1e-7:
            q=self.shop_pending;self.shop_pending=0.
            yield self.env.process(self.ship(q))
        self.stage_start('نهاية التشغيل',day('2027-10-15')+1080,'RAJIB')
    def run(self):
        self.event('SIM_START','calendar','Cycle','NAIMA')
        proc=self.env.process(self.annual())
        self.env.run(until=proc)
        end=float(self.env.now)
        # Every process must have released its allocations once the annual process finishes.
        assert not self.hub.pending, 'Pending jobs at finish'
        assert len(self.hive_loc)==150 and set(self.hive_loc.values())=={'RAJIB'}
        assert abs(self.harvested-self.extracted)<1e-5 and abs(self.extracted-self.packed)<1e-5 and abs(self.packed-self.sold)<1e-5, 'Honey balance'
        assert abs(self.potential-self.harvested-sum(self.loss.values())-self.left_hive)<1e-5,'Potential yield balance'
        assert self.stock==self.c.initial_stock+self.stored_new<=self.c.storage_capacity
        assert len(self.protected)==len(self.frames)==self.stored_new+self.reused+self.wrapped+self.damaged and not self.waiting,'Frame balance'
        summary={'potential_kg':self.potential,'harvested_kg':self.harvested,'extracted_kg':self.extracted,'packed_kg':self.packed,'shop_kg':self.sold,
                 'loss_kg':sum(self.loss.values()),'weather_loss_kg':self.loss['weather'],'late_loss_kg':self.loss['late'],'tyoun_loss_kg':self.loss['tyoun'],'uncollected_kg':self.left_hive,
                 'frames_processed':len(self.frames),'stored_new':self.stored_new,'stored':self.stock,'wrapped':self.wrapped,'damaged':self.damaged,'reused':self.reused,'hives_final':len(self.hive_loc),
                 'severe_january':self.severe,'added_cost':max(0,ceil((self.c.storage_capacity-400)/200))*80+max(0,self.c.workers-6)*self.c.worker_extra_cost+max(0,self.c.trucks-3)*self.c.truck_extra_cost+max(0,self.c.packing_points-2)*self.c.packing_extra_cost,
                 'end':end,'overrun_days':max(0,(end-(day('2027-10-15')+1080))/1440)}
        for st in ('extractor','packing','opening','transport','wrapping'):
            events=[r for r in self.hub.records if r['station']==st]
            summary[st+'_avg_wait']=sum(r['wait'] for r in events)/len(events) if events else 0.
        return {'config':asdict(self.c),'summary':summary,'events':self.events,'snapshots':self.snapshots,
                'tasks':self.hub.records,'resource_intervals':self.hub.busy,'routes':self.route_rows,'trucks':self.truck_moves,'hive_moves':self.hive_moves,
                'inventory':self.inventory,'harvests':self.harvests,'stages':self.stages,'sites':SITES,'end':end}
