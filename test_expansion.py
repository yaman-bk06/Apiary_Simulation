import unittest
from dataclasses import replace
from math import isclose
from expansion import Expansion, watch_expansion, compare_expansions, retail_run, HORIZON
from scenarios import Scenario,watch
from verification import verify
from report_source import report_queue

class ExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=Expansion(Scenario('S0','normal','4',False,False))
        cls.base=watch_expansion(cls.p,42)
        cls.trucks=watch_expansion(replace(cls.p,trucks=4),42)
        cls.crew=watch_expansion(replace(cls.p,trucks=4,extra_crew=2),42)
        cls.store=watch_expansion(replace(cls.p,shops=2),42)
    def test_baseline_matches_original(self):
        r=watch(self.p.scenario,42)
        for k in ('loss_kg','damaged','sorting_days','shop_kg','end'):
            self.assertAlmostEqual(r['summary'][k],self.base['summary'][k])
        self.assertEqual(r['trucks'],self.base['trucks'])
    def test_fleet_not_magic(self):
        self.assertEqual(self.trucks['summary']['march_hours'],self.base['summary']['march_hours'])
        self.assertLess(self.crew['summary']['march_hours'],self.base['summary']['march_hours'])
        for r in (self.base,self.trucks,self.crew,self.store):
            self.assertTrue(all(x['Status']=='PASS' for x in verify(r)))
            self.assertEqual(150,r['summary']['hives_final'])
        self.assertTrue(any(w>6 for q in self.crew['tasks'] for w in q['workers']))
        self.assertTrue(all(q['station']=='transport' for q in self.crew['tasks'] if any(w>6 for w in q['workers'])))
    def test_second_store_is_actual_destination(self):
        self.assertIn('SHOP2',self.store['sites'])
        self.assertNotIn('SHOP2',self.base['sites'])
        self.assertTrue(any(x['destination']=='SHOP2' for x in self.store['trucks']))
        self.assertTrue(all(abs(x['arrive']-x['depart']-12)<1e-8 for x in self.store['trucks'] if x['destination']=='SHOP2'))
        self.assertEqual(self.store['retail']['summary']['retail_demand_kg'],self.base['retail']['summary']['retail_demand_kg'])
        self.assertEqual(len(self.store['retail']['by_store']),2)
        for r in (self.base,self.store):
            s=r['summary']
            self.assertAlmostEqual(s['retail_delivered_kg'],s['retail_sold_kg']+s['retail_unsold_kg'])
            self.assertAlmostEqual(s['retail_demand_kg'],s['retail_sold_kg']+s['retail_unmet_kg'])
    def test_retail_boundary(self):
        p=replace(self.p,demand=0,shops=2)
        r=retail_run([{'time':0,'site':'SHOP','kg':100},{'time':HORIZON+1,'site':'SHOP2','kg':50}],p)
        self.assertEqual(r['summary']['retail_sold_kg'],0)
        self.assertEqual(r['summary']['retail_unsold_kg'],100)
        p=replace(self.p,demand=12,daily_capacity=8)
        r=retail_run([{'time':0,'site':'SHOP','kg':10000}],p)['summary']
        self.assertEqual(r['retail_capacity_unmet_kg'],4*(HORIZON//1440))
        self.assertEqual(r['retail_stock_unmet_kg'],0)
    def test_cost_and_pairs(self):
        self.assertIsNone(replace(self.p,trucks=4).price())
        self.assertEqual(replace(self.p,trucks=4,extra_crew=2,shops=2,truck_cost=1000,worker_cost=200,shop_cost=500).price(),1900)
        mean,rows,delta=compare_expansions([('S0',self.p),('T+',replace(self.p,trucks=4))],count=2)
        self.assertEqual([r['seed'] for r in rows],[42,42,43,43])
        self.assertTrue(all(x['pairs']==2 for x in delta if x['metric']!='added_cost'))
    def test_report_exact(self):
        rows,m=report_queue()
        self.assertEqual(len(rows),20);self.assertEqual(m['wait'],1.44);self.assertEqual(m['wait_pct'],25)
if __name__=='__main__':unittest.main()
