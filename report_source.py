"""Read-only transcription of tables in the supplied report."""
import json
from pathlib import Path
from statistics import fmean
REPORT=Path(__file__).resolve().parent/'report'
TABLES=json.loads((REPORT/'report_tables.json').read_text(encoding='utf-8'))
def report_queue():
    result=[];available={'A':0.,'B':0.}
    for row in TABLES[6][1:]:
        n,u,kg,inter,arrival,begin,server,service,wait,end=row
        kg,inter,arrival,begin,service,wait,end=map(float,(kg,inter,arrival,begin,service,wait,end))
        expected=min(available,key=available.get)
        b=max(arrival,available[expected]);e=b+2*kg
        assert server==expected and abs(b-begin)<1e-6 and abs(e-end)<1e-6 and abs(begin-arrival-wait)<1e-6 and abs(service-2*kg)<1e-6
        available[server]=e
        result.append(dict(zip(TABLES[6][0],[int(n),int(u),kg,inter,arrival,begin,server,service,wait,end])))
    end=max(x['نهاية'] for x in result)
    return result,{'wait':fmean(x['انتظار'] for x in result),'wait_pct':100*sum(x['انتظار']>0 for x in result)/len(result),'max_wait':max(x['انتظار'] for x in result),
                   **{p:100*sum(x['خدمة'] for x in result if x['نقطة']==p)/end for p in ['A','B']}}
