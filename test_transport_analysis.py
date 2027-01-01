import unittest
from dataclasses import replace
from model import Apiary, Config
from transport_analysis import transport_ledger
from math import isclose
class TransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=Apiary(Config()).run()
        cls.ledger=transport_ledger(cls.r)
    def test_event_ids_and_durations(self):
        es={x['id']:x for x in self.r['events']}
        for row in self.ledger:
            for key,kind in [('queue_enter','QUEUE_ENTER'),('service_start','SERVICE_START'),('load_start','LOAD_START'),('depart','TRAVEL_START'),('arrive','UNLOAD_START'),('deliver','DELIVER'),('end','SERVICE_END')]:
                e=es[row['event_ids'][key]]
                self.assertEqual((e['kind'],e['entity'],e['time']),(kind,row['entity'],row[key]))
            self.assertAlmostEqual(row['wait'],row['service_start']-row['queue_enter'])
            self.assertAlmostEqual(row['system'],row['wait']+row['service'])
            self.assertAlmostEqual(row['service'],row['repair']+row['load']+row['outbound']+row['unload']+row['return_min'])
    def test_honey_amount_is_kg(self):
        self.assertAlmostEqual(sum(x['quantity'] for x in self.ledger if x['cargo']=='honey'),self.r['summary']['shop_kg'])
    def test_hive_positions_conserved(self):
        loc={i:'NAIMA' for i in range(1,151)}
        changes=[]
        for r in self.r['trucks']:
            if r['cargo']=='hives':
                changes.extend([(r['depart'],0,r),(r['deliver'],1,r)])
        for _,phase,r in sorted(changes,key=lambda x:(x[0],-x[1])):
            for i in r['hives']:
                self.assertEqual(loc[i],r['origin'] if phase==0 else 'TRANSIT')
                loc[i]='TRANSIT' if phase==0 else r['destination']
            self.assertEqual(len(loc),150)
        self.assertEqual(set(loc.values()),{'RAJIB'})
    def test_alternate_configuration(self):
        r=Apiary(replace(Config(),workers=8,trucks=4,transport_fault=.35,seed=23)).run()
        self.assertEqual(len(transport_ledger(r)),len(r['trucks']))
