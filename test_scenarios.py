import unittest
from scenarios import Scenario,watch,compare,run_pair,SEASONS,DECISIONS
from verification import verify
from model import day
class Scenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r={d:watch(Scenario(d),42) for d in DECISIONS}

    def test_resource_and_balance(self):
        for d,r in self.r.items():
            self.assertEqual([x for x in verify(r) if x['Status']!='PASS'],[],d)
            self.assertEqual(r['config']['tank_capacity'],100)
            self.assertEqual(r['config']['trucks'],3)
            self.assertEqual(r['summary']['hives_final'],150)
            for q in r['tasks']:
                self.assertGreaterEqual(q['start']%1440,360-1e-5)
                self.assertLessEqual(q['end']%1440,1080+1e-5)

    def test_staff(self):
        for d,r in self.r.items():
            for q in r['tasks']:
                if q['station']=='opening':self.assertEqual(len(q['workers']),2 if d=='S2' else 3)
                if q['station']=='extractor':self.assertEqual(q['service'],13)
                if q['station']=='packing':
                    tank=int(q['entity'].rsplit('-T',1)[1].split('-P')[0])
                    self.assertIn(q['server'],(tank,3))
                if q['station']=='wrapping':self.assertEqual(len(q['workers']),4)
                if any(w>=7 for w in q['workers']):
                    self.assertEqual(d,'S5')
                    self.assertTrue(any(a<=q['start']<q['end']<=b for a,b in SEASONS))
        self.assertTrue(any(7 in q['workers'] for q in self.r['S5']['tasks']))
        self.assertEqual(self.r['S3']['config']['packing_points'],3)

    def test_calendar(self):
        for d,stride in [('S0',2),('S1',1)]:
            days=[int(x['finish']//1440) for x in self.r[d]['harvests'] if x['key'].startswith('JUN')]
            self.assertEqual([b-a for a,b in zip(days,days[1:])],[stride,stride])
    def test_storage(self):
        r=self.r['S4']
        self.assertEqual(r['config']['storage_capacity'],1600)
        self.assertEqual((r['summary']['added_cost'],r['summary']['damaged'],r['summary']['wrapped']),(480,0,0))
    def test_conditions(self):
        self.assertTrue(watch(Scenario('S0','poor','0',False,True),46)['summary']['severe_january'])
        for mode,kg,n in [('poor',4,4),('normal',8,6),('abundant',15,7)]:
            r=watch(Scenario('S0',mode,'2',False,False),46)
            self.assertFalse(r['summary']['severe_january'])
            self.assertTrue(all(t['fault']=='none' for t in r['trucks']))
            for q in r['harvests']:
                self.assertEqual(q['potential_kg'],q['hives']*kg)
                if q['skip']:self.assertEqual(q['tyoun_loss_kg'],.5*q['potential_kg'])
                else:self.assertEqual(q['frames'],q['hives']*n)
    def test_replay_matches_replication(self):
        for d in ('S1','S2','S5'):
            seed,a,b=run_pair((Scenario(d),42))
            self.assertEqual(b[1],self.r[d]['summary']['damaged'])
            self.assertAlmostEqual(b[2],self.r[d]['summary']['sorting_days'])
    def test_price_and_pairing(self):
        self.assertEqual(Scenario('S5',seasonal_cost=250).price(),500)
        self.assertIsNone(Scenario('S3').price())
        s=Scenario('S0','poor','0',False,False)
        means,raw=compare(s,seed=42,count=3)
        self.assertEqual(means[0],means[1])
        self.assertEqual([r[0] for r in raw],[42,43,44])
