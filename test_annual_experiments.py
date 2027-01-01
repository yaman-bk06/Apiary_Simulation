"""Run with installed SimPy: python -m unittest test_annual_experiments -v"""
import unittest
from annual_plan import default_plan
from annual_inventory import DEFAULT_FEED,DEFAULT_FRAMES
from transport_engine import TransportConfig
from annual_experiments import compare_annual,build_scenarios,window_metrics,decision_candidates,SUCCESS_FIELDS

class ExperimentTests(unittest.TestCase):
    environment_factory=None

    def test_fixed_window_math(self):
        r={"settings":{"trucks":2,"workers":4},
           "resource_intervals":[{"start":0,"end":20,"vehicle":1,"workers":[1,2]},
                                 {"start":15,"end":25,"vehicle":None,"workers":[3]}],
           "queue_history":[{"minute":0,"waiting":3},{"minute":15,"waiting":1},{"minute":30,"waiting":0}]}
        m=window_metrics(r,10,20)
        self.assertAlmostEqual(m["vehicle_util"],50)
        self.assertAlmostEqual(m["worker_util"],62.5)
        self.assertAlmostEqual(m["mean_queue"],2)
        self.assertEqual(m["max_queue"],3)

    def test_inventory_alternatives(self):
        plans=build_scenarios(TransportConfig(),default_plan(),DEFAULT_FEED,DEFAULT_FRAMES)
        self.assertEqual(len(plans),8)
        found={x[0]:x for x in plans}
        _,_,c,f,p,stress=found["Inventory readiness"]
        self.assertEqual(f.initial,DEFAULT_FEED.initial);self.assertEqual(p.initial,DEFAULT_FRAMES.initial)
        self.assertGreaterEqual(p.reorder_point,300)
        self.assertEqual(c.trucks,3)
        _,_,c,f,p,stress=found["Integrated plan"]
        self.assertEqual((c.trucks,c.workers,c.lead_min),(4,8,180))
        self.assertTrue(found["Weather delay"][-1])

    def test_full_experiment(self):
        data=compare_annual(TransportConfig(),default_plan(),DEFAULT_FEED,DEFAULT_FRAMES,n=200,
                            master_seed=42,environment_factory=self.environment_factory)
        self.assertEqual(len(data["summary"]),8)
        self.assertEqual(len(data["raw"]),1600)
        self.assertEqual(len(data["stages"]),8*12)
        self.assertEqual(data["seed_count"],200)
        seeds={x["scenario"]:{r["seed"] for r in data["raw"] if r["scenario"]==x["scenario"]} for x in data["summary"]}
        self.assertTrue(all(len(s)==200 and s==seeds["Current plan"] for s in seeds.values()))
        for row in data["summary"]:
            for prefix in SUCCESS_FIELDS:
                p=row[prefix+"_probability"]
                self.assertLessEqual(row[prefix+"_ci_low"],p+1e-9)
                self.assertGreaterEqual(row[prefix+"_ci_high"],p-1e-9)
                self.assertTrue(0<=row[prefix+"_ci_low"]<=row[prefix+"_ci_high"]<=100)
            for peak in ("march","october"):
                for res in ("worker","vehicle"):
                    self.assertTrue(0<=row[f"mean_{peak}_{res}_util"]<=100+1e-8)
        baseline=next(x for x in data["paired"] if x["scenario"]=="Current plan")
        self.assertAlmostEqual(baseline["estimated_cost_jod_delta"],0)
        for candidate in decision_candidates(data["summary"],"rajib",95):
            self.assertFalse(candidate["stress_test"])
            self.assertGreaterEqual(candidate["rajib_ci_low"],95)

if __name__=="__main__":unittest.main(verbosity=2)
