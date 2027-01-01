import unittest,math,zipfile,io
from dataclasses import replace
from analysis_core import *
class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=Expansion();cls.b=watch_expansion(cls.p,42);cls.r=watch_expansion(replace(cls.p,trucks=4,extra_crew=2,shops=2),42)
    def test_identity(self):
        self.assertNotEqual(run_id(self.r),run_id(self.b))
        self.assertEqual(descriptor(self.r)['shops'],2)
        self.assertEqual(descriptor(self.r)['trucks'],4)
        self.assertEqual(run_id(baseline_run(self.r)),run_id(self.b))
    def test_all_math(self):
        for r in (self.b,self.r):
            for x in inventory_rows(r):self.assertAlmostEqual(x['طرف 1'],x['طرف 2'],places=6)
            for x in transport_rows(r):
                self.assertAlmostEqual(x['W'],x['B']-x['A'])
                self.assertAlmostEqual(x['T'],x['W']+x['S'])
            for x in queue_rows(r):
                self.assertEqual(x['الطلبات'],x['المكتملة']+x['الملغاة'])
                q=queue_events(r,x['station'])
                self.assertEqual(q['pending'],0)
                self.assertGreaterEqual(q['queue_calendar'],0)
            p,m=probability_rows(r);self.assertEqual(sum(x['عدد السحبات'] for x in p),sum(h['hives'] for h in r['harvests']))
            self.assertAlmostEqual(sum(x['X (kg)']*x['عدد السحبات'] for x in p),r['summary']['potential_kg'])
    def test_effect(self):
        self.assertLess(self.r['summary']['march_hours'],self.b['summary']['march_hours'])
        self.assertEqual(len(fleet_rows(self.r)),4)
        self.assertEqual(len(retail_rows(self.r)[0]),2)
        self.assertTrue(any(x['إلى']=='SHOP2' for x in transport_rows(self.r)))
        self.assertEqual(probability_rows(self.r),probability_rows(self.b))
        z=zipfile.ZipFile(io.BytesIO(evidence_zip(self.r,self.b)))
        self.assertIsNone(z.testzip())
        self.assertIn('transport.csv',z.namelist())
if __name__=='__main__':unittest.main()
