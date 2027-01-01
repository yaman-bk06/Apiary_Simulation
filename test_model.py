import unittest
from dataclasses import replace
from model import Apiary, Config
from verification import verify
from queue_tables import single_example, multi_example
from visualization_3d import build_html

class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=Apiary(Config()).run()

    def test_default_verification(self):
        failures=[x for x in verify(self.base) if x['Status']!='PASS']
        self.assertEqual(failures,[])

    def test_reproducibility(self):
        r=Apiary(Config()).run()
        self.assertEqual(r['summary'],self.base['summary'])
        self.assertEqual(r['events'],self.base['events'])

    def test_severe_weather(self):
        r=Apiary(replace(Config(),weather_mode='severe')).run()
        self.assertTrue(r['summary']['severe_january'])
        self.assertTrue(any(e['kind']=='WEATHER_SEVERE' for e in r['events']))
        self.assertTrue(all(x['Status']=='PASS' for x in verify(r)))

    def test_alternative_resources(self):
        r=Apiary(replace(Config(),workers=8,storage_capacity=600,strategy='urgent')).run()
        self.assertTrue(all(x['Status']=='PASS' for x in verify(r)))

    def test_zero_warm_days(self):
        r=Apiary(replace(Config(),warm_days=0)).run()
        self.assertTrue(all(x['Status']=='PASS' for x in verify(r)))

    def test_teaching_examples(self):
        a,b=single_example(),multi_example()
        self.assertEqual(sum(x['Wait'] for x in a),56)
        self.assertEqual(sum(x['Wait'] for x in b),32)

    def test_replay_payload(self):
        h=build_html(self.base,{'minute':1,'inside':True,'station':'extractor'})
        self.assertIn('"minute":1',h)
        self.assertNotIn('/* BUNDLE */',h)
        self.assertNotIn('/* DATA */ null',h)

if __name__=='__main__':
    unittest.main()
