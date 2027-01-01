import json,math,unittest
from pathlib import Path
from report_model import C,verify_source,scenario,queue,wrap,compute,demo,decisions
ROOT=Path(__file__).resolve().parent
FIX=json.loads((ROOT/'reference/js_parity.json').read_text())

class TestV5(unittest.TestCase):
    def equal(self,a,b):
        if isinstance(a,dict):
            self.assertEqual(set(a),set(b))
            for k in a:self.equal(a[k],b[k])
        elif isinstance(a,list):
            self.assertEqual(len(a),len(b))
            for x,y in zip(a,b):self.equal(x,y)
        elif isinstance(a,(float,int)) and not isinstance(a,bool):
            self.assertTrue(math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-8),(a,b))
        else:self.assertEqual(a,b)
    def test_source(self):verify_source()
    def test_all_scenario_fixtures(self):
        for c in FIX['cases']:
            with self.subTest(c=c):
                a=scenario(c['year'],c['decisions'])
                self.equal(a['hours'],c['hours']);self.equal(a['juneLost'],c['juneLost'])
    def test_all_queue_fixtures(self):
        for c in FIX['queues']:
            with self.subTest(y=c['y'],n=c['pts']):
                a=queue(c['kgs'],c['pts']);self.equal(a,c['expected'])
                for row in a['rows']:
                    self.assertAlmostEqual(row['s']-row['a'],row['w'])
                    self.assertAlmostEqual(row['e']-row['s'],row['sv'])
    def test_wrapping_fixtures(self):
        for c in FIX['wrap']:self.equal(wrap(c['n']),c['expected'])
    def test_baseline_normal(self):
        a=compute({'y':'normal','decisions':{}})
        self.assertEqual(a['selected']['staff'],6)
        self.assertEqual(a['selected']['max'],24)
        self.assertEqual(a['selected']['juneLost'],2880)
    def test_combo(self):
        a=compute({'y':'normal','decisions':dict(S1=True,S3=True,S6=True,S8=True,S4=True),'frameCount':1500})
        self.assertEqual(a['selected']['cost'],5330)
        self.assertEqual(a['selected']['max'],8)
        self.assertEqual(a['selected']['juneLost'],2160)
        self.assertEqual(a['inventory']['overflow'],0)
        self.assertEqual(a['selected']['storageCapacity'],1600)
    def test_demo_pairs(self):
        p={'y':'normal','decisions':{'S1':True},'warm':'4','winter':True,'incident':True,'count':300,'seed':42}
        a=demo(p);self.equal(a,demo(p))
        self.assertEqual(len(a['rows']),300)
        for x in a['rows']:self.assertAlmostEqual(x['baseline_kg']-x['selected_kg'],36)
        self.assertAlmostEqual(a['avg_saved_kg'],36)
        b=demo({**p,'decisions':{'S3':True}})
        self.assertAlmostEqual(b['avg_saved_kg'],0)
    def test_constraints(self):
        for x in ({'S2':True,'S8':True},{'S9':True},{'S7':True}):
            with self.assertRaises(ValueError):decisions(x)
        with self.assertRaises(ValueError):compute({'frameCount':1501})
if __name__=='__main__':unittest.main()
