"""Exact transport event ledger, derived without changing the simulation engine."""
from collections import defaultdict
from math import isclose

def transport_ledger(result):
    tasks = {r['entity']:r for r in result['tasks'] if r['station']=='transport'}
    events = defaultdict(dict)
    for e in result['events']:
        if e['station']=='transport' or e['kind']=='SHOP_RECEIVED':
            events[e['entity']][e['kind']]=e
    rows=[]
    for tr in sorted(result['trucks'],key=lambda x:(x['start'],x['truck'])):
        q=tasks[tr['entity']]; es=events[tr['entity']]
        phase_keys=[('queue_enter','QUEUE_ENTER'),('service_start','SERVICE_START'),('load_start','LOAD_START'),('depart','TRAVEL_START'),('arrive','UNLOAD_START'),('deliver','DELIVER'),('end','SERVICE_END')]
        row={'entity':tr['entity'],'request_id':q['id'],'truck':tr['truck'],'workers':tr['workers'],'absent':q.get('absent'),'origin':tr['origin'],'destination':tr['destination'],'cargo':tr['cargo'],'quantity':es['SHOP_RECEIVED']['kg'] if tr['cargo']=='honey' else tr['quantity'],'unit':{'honey':'kg','frames':'frame','hives':'hive'}[tr['cargo']],'fault':tr['fault']}
        row.update({key:es[kind]['time'] for key,kind in phase_keys})
        row['event_ids']={key:es[kind]['id'] for key,kind in phase_keys}
        if 'TRUCK_REPAIR' in es:row['event_ids']['repair']=es['TRUCK_REPAIR']['id']
        row.update(wait=q['wait'],repair=row['load_start']-row['service_start'],load=row['depart']-row['load_start'],outbound=row['arrive']-row['depart'],unload=row['deliver']-row['arrive'],return_min=row['end']-row['deliver'],service=q['service'],system=q['system'])
        assert all(isclose(row[k],tr[v],abs_tol=1e-7) for k,v in [('service_start','start'),('depart','depart'),('arrive','arrive'),('deliver','deliver'),('end','end')])
        assert isclose(row['queue_enter'],q['arrival'],abs_tol=1e-7)
        assert all(row[b]>=row[a] for a,b in zip([k for k,_ in phase_keys],[k for k,_ in phase_keys][1:]))
        assert isclose(row['service'],sum(row[k] for k in ['repair','load','outbound','unload','return_min']),abs_tol=1e-7)
        assert isclose(row['system'],row['wait']+row['service'],abs_tol=1e-7)
        rows.append(row)
    assert len(rows)==len(tasks)
    return rows
