"""Continuous-review inventory; replenishment is a simulated future event."""
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class StockPolicy:
    initial:float
    reorder_point:float
    order_quantity:float
    lead_days:float
    unit_cost:float

    def validate(self):
        vals=(self.initial,self.reorder_point,self.order_quantity,self.lead_days,self.unit_cost)
        if not all(isfinite(v) for v in vals):raise ValueError("Stock inputs must be finite")
        if self.initial<0 or self.reorder_point<0 or self.order_quantity<=0 or self.lead_days<=0 or self.unit_cost<0:
            raise ValueError("Invalid inventory policy: positive quantity and lead time required.")
        return self

DEFAULT_FEED=StockPolicy(220,80,300,2,0.6)
DEFAULT_FRAMES=StockPolicy(220,100,240,2,1.1)


class Inventory:
    """One open purchase order per item; no consumption before material arrives."""
    def __init__(self,env,policies,on_receipt):
        self.env=env
        self.policy={k:v.validate() for k,v in policies.items()}
        self.on_receipt=on_receipt
        self.level={k:float(v.initial) for k,v in self.policy.items()}
        self.pending={k:0.0 for k in self.policy}
        self.issued={k:0.0 for k in self.policy}
        self.received={k:0.0 for k in self.policy}
        self.orders={k:0 for k in self.policy}
        self.log=[]
        for item in self.policy:self._log(item,"INITIAL",0)

    def _log(self,item,event,qty):
        self.log.append({"minute":float(self.env.now),"item":item,"event":event,
                         "quantity":float(qty),"stock":self.level[item],"on_order":self.pending[item]})

    def available(self,demand):
        return all(self.level[k]+1e-8>=qty for k,qty in demand.items())

    def request(self,item,required=0):
        p=self.policy[item]
        if self.pending[item]>0:return
        if self.level[item]<=p.reorder_point+1e-8 or self.level[item]+1e-8<required:
            self.pending[item]=p.order_quantity
            self.orders[item]+=1
            self._log(item,"ORDER",p.order_quantity)
            self.env.process(self._receive(item,p.order_quantity,p.lead_days*1440))

    def start(self):
        for k in self.policy:self.request(k)

    def _receive(self,item,quantity,delay):
        yield self.env.timeout(delay)
        self.pending[item]=0
        self.level[item]+=quantity
        self.received[item]+=quantity
        self._log(item,"RECEIPT",quantity)
        self.on_receipt()
        self.request(item)

    def issue(self,demand):
        if not self.available(demand):raise RuntimeError("Cannot issue unavailable inventory")
        for k,qty in demand.items():
            if qty:
                self.level[k]=max(0,self.level[k]-qty)
                self.issued[k]+=qty
                self._log(k,"ISSUE",qty)
                self.request(k)

    def summary(self):
        return [{"item":k,"initial":self.policy[k].initial,"received":self.received[k],
            "issued":self.issued[k],"ending":self.level[k],"orders":self.orders[k],
            "purchase_cost_jod":self.received[k]*self.policy[k].unit_cost}
            for k in self.policy]
