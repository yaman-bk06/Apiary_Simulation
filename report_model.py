"""V5 report equations, independently evaluated in Python.
The extracted constants and JS parity fixtures come from the exact V5 HTML.
No legacy simulation outcomes are used here.
"""
from pathlib import Path
from statistics import fmean
from random import Random
import hashlib,json,math

ROOT=Path(__file__).resolve().parent
C=json.loads((ROOT/'reference/report_constants.json').read_text())
SOURCE=ROOT/'reference/Honey_Line_Interactive_Report.html'
DECISIONS=('S1','S2','S3','S4','S5','S6','S8','S9')
Y=C['Y']

def verify_source():
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=C['source_sha256']:
        raise RuntimeError('Reference HTML changed: re-extract constants and rerun parity tests.')

def decisions(value):
    if not isinstance(value,dict):raise ValueError('Decisions must be an object')
    if set(value)-set(DECISIONS):raise ValueError('Unknown decision; S7 is not defined.')
    d={k:bool(value.get(k,False)) for k in DECISIONS}
    if d['S2'] and d['S8']:raise ValueError('S2 and S8 are alternative opening policies.')
    if d['S9'] and not (d['S6'] and d['S8']):raise ValueError('S9 requires S6 and S8.')
    return d

def loss(d):
    return 0 if d<1 else min(1,.20+.05*(d-1))

def kind(d):
    return 'poor' if d<25 else 'normal' if d<75 else 'abundant'

def fillers(d):
    return 3 if d.get('S3') else 2 if d.get('S2') or d.get('S8') else 1

def hours(y,d):
    frame_count=C['JUNE']*C['SITE']*Y[y]['fr']
    kg=C['JUNE']*C['SITE']*Y[y]['kg']
    return {
        'Opening':frame_count/(C['MACH']['open'] if d.get('S8') else C['OPEN']*(2 if d.get('S2') else 3)),
        'Extraction':frame_count/(C['MACH']['big'] if d.get('S6') else C['MACH']['old']),
        'Filling':kg/(C['FILL']*fillers(d)),
    }

def june_loss(y,d):
    return sum(loss(n)*C['SITE']*Y[y]['kg']*C['PRICE'] for n in C['ORDER']['S1' if d.get('S1') else 'S0'])

def queue(kgs,n):
    if n not in (1,2,3) or not 1<=len(kgs)<=300:raise ValueError('Queue must have 1–3 points and 1–300 batches.')
    free=[0.]*n;busy=[0.]*n;rows=[]
    for i,kg in enumerate(kgs):
        if not math.isfinite(kg) or kg<=0:raise ValueError('Batch weight must be positive.')
        a=i*13
        # Same tie-breaking as the embedded report: first currently free point; otherwise earliest completion.
        p=next((j for j,t in enumerate(free) if t<=a),None)
        if p is None:p=min(range(n),key=lambda j:free[j])
        s=max(a,free[p]);sv=2*kg;e=s+sv
        free[p]=e;busy[p]+=sv
        rows.append({'i':i+1,'kg':kg,'a':a,'s':s,'p':'ABC'[p],'sv':sv,'w':s-a,'e':e})
    T=max(free);w=[r['w'] for r in rows]
    return {'rows':rows,'T':T,'avg':sum(w)/len(w),'pct':100*sum(x>.001 for x in w)/len(w),'max':max(w),'util':[100*b/T for b in busy]}

def wrap(x):
    h=x*C['WRAP']['min']/60
    material=x*C['WRAP']['jd'];labor=h/C['DAY']*C['WAGE']
    return {'jd':material,'labor':labor,'total':material+labor,'days':h/C['WRAP']['crew']/C['DAY']}

def scenario(y,d):
    d=decisions(d)
    h=hours(y,d); active=fillers(d); max_h=max(h.values())
    k=','.join(k for k in ('S2','S3','S6','S8') if d[k])
    staff=C['LISTED'].get(k,(0 if d['S8'] else 2 if d['S2'] else 3)+1+active+1)
    frames=C['JUNE']*C['SITE']*Y[y]['fr']
    return {'decisions':d,'hours':h,'max':max_h,'bottleneck':max(h,key=h.get),'staff':staff,'team':8 if d['S5'] else 6,
        'cost':sum(v for k,v in C['COST'].items() if d[k]),'juneLost':june_loss(y,d),
        'storageCapacity':C['HELD']+(C['COST']['S4']/C['TANK']['cost']*C['TANK']['holds'] if d['S4'] else 0),
        'activeFill':active,'openingStaff':0 if d['S8'] else 2 if d['S2'] else 3,
        'tankCount':3 if d['S3'] else 2,'batchFrames':24 if d['S6'] else 8,'batchMin':7 if d['S6'] else 13,
        'rates':{k:frames/v for k,v in h.items()}}

def close(a,b):
    return type(a) is not bool and isinstance(a,(float,int)) and isinstance(b,(float,int)) and math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-8) or a==b

def compute(payload):
    y=payload.get('y','normal')
    if y not in Y:raise ValueError('Unknown yield.')
    d=decisions(payload.get('decisions',{}))
    selected=scenario(y,d);baseline=scenario(y,{})
    f=payload.get('frameCount',1500)
    if isinstance(f,bool) or not isinstance(f,int) or not 0<=f<=1500:raise ValueError('Frame count must be 0–1500.')
    over=max(0,f-selected['storageCapacity'])
    qy=payload.get('queueYear',y)
    if qy not in (*Y,'random'):raise ValueError('Unknown queue year.')
    kgs=payload.get('queueKgs')
    if kgs is None:kgs=[Y[kind(d)]['batch'] for d in C['DIGITS']] if qy=='random' else [Y[qy]['batch']]*23
    if not isinstance(kgs,list) or any(type(x) not in (int,float) or x not in [v['batch'] for v in Y.values()] for x in kgs):
        raise ValueError('Queue weights must be report batch values.')
    q=queue(kgs,selected['activeFill'])
    return {'selected':selected,'baseline':baseline,'queue':q,'inventory':{'stored':min(f,selected['storageCapacity']),'overflow':over,'wrap':wrap(over),'unprotected_loss_jd':over*C['MOTH']},'source':'V5 HTML','status':'Computed / warehouse-only, not annual outcomes'}

def demo(payload):
    """Reproduce the HTML's deliberately partial three-component loss demonstration, with matched draws.
    Incidents are counted only; the HTML has no incident→honey loss formula.
    """
    y=payload.get('y','normal');warm=str(payload.get('warm','4'))
    if y not in (*Y,'random') or warm not in ('0','2','4','7','random'):raise ValueError('Invalid condition.')
    count=payload.get('count',300);seed=payload.get('seed',42)
    if type(count) is not int or count not in (1,300) or type(seed) is not int or not 0<=seed<=1000000:raise ValueError('Use 1 or 300 trials and seed 0–1,000,000.')
    d=decisions(payload.get('decisions',{}))
    rng=Random(seed); rows=[]
    for i in range(count):
        yy=kind(rng.randrange(100)) if y=='random' else y
        w=rng.randrange(8) if warm=='random' else int(warm)
        snow=bool(payload.get('winter',False)) and rng.random()<1/7
        incident=sum(rng.random()<.1 for _ in range(3)) if payload.get('incident',False) else 0
        # 60 hives for thyme, one site for January: exactly the limited HTML demo.
        common=(.5*60*Y[yy]['kg'] if w==0 else 0)+(.5*C['SITE']*Y[yy]['kg'] if snow else 0)
        a=june_loss(yy,{})/C['PRICE']+common;b=june_loss(yy,d)/C['PRICE']+common
        rows.append({'run':i+1,'year':yy,'warm':w,'snow':snow,'incidents':incident,'baseline_kg':a,'selected_kg':b})
    return {'count':count,'seed':seed,'baseline_avg_kg':fmean(x['baseline_kg'] for x in rows),'selected_avg_kg':fmean(x['selected_kg'] for x in rows),
        'avg_saved_kg':fmean(x['baseline_kg']-x['selected_kg'] for x in rows),'rows':rows,
        'assumed':'Random season shares 25/50/25, uniform warm 0–7 when random; three illustrative transport-day draws.',
        'limitation':'Illustrative demo, not the final model. No annual moth/processing delay/incident loss estimates. Two warm days have undefined loss.'}
