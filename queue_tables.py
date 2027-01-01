"""Course Ch3 tables derived from actual queue records; deterministic teaching cases."""
from statistics import mean
from model import date_label

def single_example():
    arrival=[0,6,12,18,65,71,100,106];out=[];end=0
    for i,a in enumerate(arrival):
        b=max(a,end);e=b+13
        out.append({'Customer':i+1,'Interarrival':None if i==0 else a-arrival[i-1],'Arrival':a,'Service':13,'Begins':b,'Ends':e,'Wait':b-a,'In system':e-a,'Idle':b-end})
        end=e
    return out

def multi_example():
    arrival=[0,3,4,9,10,13,29,32];free=[0,0];out=[]
    for i,a in enumerate(arrival):
        avail=[k for k,t in enumerate(free) if t<=a]
        j=min(avail) if avail else min(range(2),key=lambda k:(free[k],k))
        b=max(a,free[j]);e=b+10;free[j]=e
        row={'Customer':i+1,'RD arrival':None,'Interarrival':None if i==0 else a-arrival[i-1],'Arrival':a,'RD service':None}
        for k in range(2):
            for name,x in [('Begins',b),('Service',10),('Ends',e)]:row[f'P{k+1} {name}']=x if k==j else None
        row.update({'Wait':b-a});out.append(row)
    return out

def course_table(records,station,servers=1):
    records=sorted((r for r in records if r['station']==station),key=lambda r:(r['arrival'],r['id']))
    if not records:return []
    prev_a=None;zero=records[0]['arrival'];prev_end=zero;rows=[]
    idle_map={}
    for q in sorted(records,key=lambda r:(r['start'],r['id'])):
        idle_map[q['id']]=max(0,q['start']-prev_end);prev_end=q['end']
    for r in records:
        a,b,e=(r[k]-zero for k in ['arrival','start','end'])
        row={'Customer':r['entity'],'Arrival clock':date_label(r['arrival'])}
        if servers>1:row['RD arrival']=None
        row.update({'Interarrival':None if prev_a is None else a-prev_a,'Arrival':a})
        if servers==1:
            row.update({'Service':e-b,'Begins':b,'Ends':e,'Wait':b-a,'In system':e-a,'Idle':idle_map[r['id']]})
        else:
            row['RD service']=None
            for j in range(1,servers+1):
                for label,value in [('Begins',b),('Service',e-b),('Ends',e)]:row[f'P{j} {label}']=value if r['server']==j else None
            row.update({'Wait':b-a,'In system':e-a})
        row['event minute']=r['start'];row['request ID']=r['id']
        prev_a=a;rows.append(row)
    return rows

def metrics(records,station,servers):
    rows=[r for r in records if r['station']==station]
    if not rows:return {'n':0,'wait':0,'wait_prob':0,'system':0,'util':0,'queue':0,'max_queue':0,'idle':0}
    t0=min(r['arrival'] for r in rows);t1=max(r['end'] for r in rows);dur=t1-t0
    delta=[]
    for r in rows:
        if r['wait']>1e-7:delta.extend([(r['arrival'],1),(r['start'],-1)])
    state=0;max_q=0
    for t,v in sorted(delta,key=lambda x:(x[0],x[1])):
        state+=v;max_q=max(max_q,state)
    return {'n':len(rows),'wait':mean(r['wait'] for r in rows),'wait_prob':100*mean(r['wait']>1e-7 for r in rows),
            'system':mean(r['system'] for r in rows),'util':100*sum(r['service'] for r in rows)/(dur*servers) if dur else 0,
            'queue':sum(r['wait'] for r in rows)/dur if dur else 0,'max_queue':max_q,
            'idle':dur*servers-sum(r['service'] for r in rows),'duration':dur}
