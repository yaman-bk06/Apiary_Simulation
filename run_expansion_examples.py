"""Reproduce saved real-engine experiments. python run_expansion_examples.py [replications]"""
import sys,csv,json
from dataclasses import replace,asdict
from pathlib import Path
from expansion import Expansion, compare_expansions
from scenarios import Scenario
if __name__=='__main__':
    count=int(sys.argv[1]) if len(sys.argv)>1 else 30
    p=Expansion(Scenario('S0','random','4',True,True))
    plans=[('S0',p),('T+',replace(p,trucks=4)),('TC+',replace(p,trucks=4,extra_crew=2)),('R+',replace(p,shops=2)),('TR+',replace(p,trucks=4,extra_crew=2,shops=2))]
    results=compare_expansions(plans,42,count,lambda j,n:print(j,'/',n,flush=True) if j%5==0 or j==n else None,processes=4)
    root=Path(__file__).parent/'data';root.mkdir(exist_ok=True)
    for name,rows in zip(('expansion_example_summary','expansion_example_replications','expansion_example_paired'),results):
        with (root/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (root/'expansion_example_assumptions.json').write_text(json.dumps({'replications':count,'base_seed':42,'plans':[(name,asdict(q)) for name,q in plans]},ensure_ascii=False,indent=2),encoding='utf-8')
    for r in results[0]: print(r['plan'],round(r['march_hours'],2),round(r['retail_sold_kg'],2),flush=True)
