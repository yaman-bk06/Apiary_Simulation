"""Optional command-line reproduction of the panel's paired experiment."""
import csv
from scenarios import Scenario,compare,METRICS,DECISIONS
def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('decision',choices=DECISIONS)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--warm',choices=['0','2','4','7','random'],default='random')
    args=p.parse_args()
    result,raw=compare(Scenario(args.decision,warm=args.warm),args.seed,
        lambda n,total:print(n,total,flush=True),processes=args.workers)
    with open('data/'+args.decision+'_paired_300.csv','w',encoding='utf-8',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['seed']+[prefix+k for prefix in ('S0_','selected_') for k in METRICS])
        for seed,a,b in raw:writer.writerow([seed,*a,*b])
    print(result)
if __name__=='__main__':main()
