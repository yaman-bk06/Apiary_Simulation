from queue_tables import single_example,multi_example
from collections import defaultdict
from math import isclose
def verify(r):
    s=r['summary'];c=r['config'];ans=[]
    def check(name,ok,evidence):ans.append({'Check':name,'Status':'PASS' if ok else 'FAIL','Evidence':str(evidence)})
    h={i:'NAIMA' for i in range(1,151)};ok=True
    for e in sorted(r['hive_moves'],key=lambda x:x['time']):
        for i in e['hives']:
            ok &= h[i]==e['origin']; h[i]=e['destination']
    check('Hive conservation + route origins',ok and all(v=='RAJIB' for v in h.values()),f"{len(h)} hives; all at Rajib")
    check('Honey mass balance',isclose(s['potential_kg'],s['harvested_kg']+s['loss_kg']+s['uncollected_kg'],abs_tol=1e-5) and isclose(s['harvested_kg'],s['shop_kg'],abs_tol=1e-5),'Potential = loss + uncollected + shipped')
    check('Frame flow conservation',s['frames_processed']==s['stored_new']+s['wrapped']+s['damaged']+s['reused'],f"{s['frames_processed']} processed instances")
    check('Storage limit',all(0<=x['stored']<=c['storage_capacity'] for x in r['inventory']) and s['stored']==s['stored_new']+c['initial_stock'],f"capacity {c['storage_capacity']}")
    check('Tank volume bounds',all(-1e-6<=z<=c['tank_capacity']+1e-6 for x in r['snapshots'] for z in x[7]),'No negative / overflowing maturators')
    slots=defaultdict(list)
    for x in r['resource_intervals']:
        for w in x['workers']:slots[('worker',w)].append((x['start'],x['end']))
        if x.get('absent'):slots[('worker',x['absent'])].append((x['start'],x['end']))
        if x['truck']:slots[('truck',x['truck'])].append((x['start'],x['end']))
        if x['station'] in ('extractor','packing'):slots[(x['station'],x['server'])].append((x['start'],x['end']))
    overlap=0
    for a in slots.values():
        a.sort();overlap+=sum(y[0]<x[1]-1e-7 for x,y in zip(a,a[1:]))
    check('Exclusive resource allocation',overlap==0,f'{overlap} overlaps')
    check('Course table arithmetic',all(abs(x['wait']-(x['start']-x['arrival']))<1e-7 and abs(x['system']-x['wait']-x['service'])<1e-7 for x in r['tasks']),'W=B−A; T=W+S')
    check('Chronological events',all(a['time']<=b['time'] for a,b in zip(r['events'],r['events'][1:])),'Monotonic event clock')
    check('Single-server teaching case',sum(x['Wait'] for x in single_example())==56 and sum(x['Idle'] for x in single_example())==22 and single_example()[-1]['Ends']==126,'56 wait; 22 idle; end 126')
    check('Multi-server teaching case',sum(x['Wait'] for x in multi_example())==32 and multi_example()[-1]['P2 Ends']==43,'32 wait; end 43')
    waiting={}
    valid=True
    for x in r['inventory']:
        if x['event']=='FRAME_WAIT':waiting[x['frame']]=x['time']
        if x['event']=='FRAME_DAMAGED':valid &= abs(x['time']-waiting.pop(x['frame'],float('inf'))-300)<1e-5
        if x['event']=='FRAME_WRAPPED':valid &= x['time']-waiting.pop(x['frame'],float('inf'))<300
    check('Five-hour moth threshold',bool(valid) and not waiting,'All at-risk frames handled / damaged at t+300')
    check('Hive transport capacities',all(x['qty']<=x['capacity'] for x in r['routes'] if x['cargo']=='hives'),'30 or 50; no overload')
    from transport_analysis import transport_ledger
    try:
        ledger=transport_ledger(r)
        check("Transport timeline and Chapter 3",len(ledger)==len(r["trucks"]),f"{len(ledger)} trips; W + S = T; phase durations = S; event IDs matched")
    except (AssertionError,KeyError,ValueError) as exc:
        check("Transport timeline and Chapter 3",False,repr(exc))
    from analysis_core import inventory_rows,queue_events,STATIONS,probability_rows
    rows=inventory_rows(r)
    check('Integrated inventory balances',all(isclose(x['طرف 1'],x['طرف 2'],abs_tol=1e-5) for x in rows),f'{len(rows)} balance equations')
    p,m=probability_rows(r)
    if m['n'] is not None:
        check('Recorded PMF draws',sum(x['عدد السحبات'] for x in p)==sum(h['hives'] for h in r['harvests']) and isclose(sum(x['X (kg)']*x['عدد السحبات'] for x in p),s['potential_kg'],abs_tol=1e-6),'Observed raw yields reproduce potential honey')
    queues=[queue_events(r,k) for k in STATIONS]
    check('Integrated event queues',all(q['pending']==0 and q['area']>=-1e-6 for q in queues),'All queue entries resolve, including cancelled wrapping requests')
    return ans
