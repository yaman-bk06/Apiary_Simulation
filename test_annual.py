"""Run with real SimPy: python -m unittest test_annual -v"""
import unittest
from dataclasses import replace
from annual_engine import AnnualSimulation
from annual_inventory import StockPolicy,DEFAULT_FRAMES,DEFAULT_FEED
from annual_plan import DAY
from transport_scenarios import SCENARIOS,scenario_config

class AnnualTests(unittest.TestCase):
    environment_factory=None

    def run_model(self,name="Current plan",seed=42,**kw):
        return AnnualSimulation(scenario_config(name),seed=seed,**kw).run(self.environment_factory)

    def test_operational_and_inventory_invariants(self):
        for name in SCENARIOS:
            r=self.run_model(name,seed=12)
            self.assertEqual(r["completed_jobs"],180)
            self.assertEqual(r["rajib_on_time"]+r["rajib_late"],150)
            self.assertEqual(set(r["final_locations"].values()),{"Main Apiary"})
            self.assertEqual(r["queue_history"][-1]["waiting"],0)
            self.assertTrue(r["all_stages_by_year_end"])
            self.assertAlmostEqual(sum(j["waiting_min"] for j in r["jobs"]),r["average_queue"]*r["horizon_min"],places=5)
            for j in r["jobs"]:
                self.assertAlmostEqual(j["waiting_min"],j["stock_wait_min"]+j["resource_wait_min"]+j["shift_wait_min"],places=5)
                self.assertLessEqual(j["ready"],j["start"])
                if j["kind"]!="move":
                    self.assertGreaterEqual(j["start"]%DAY,8*60-1e-7)
                    self.assertLessEqual(j["complete"]%DAY,18*60+1e-7)
            for b in range(1,16):
                jobs=sorted([j for j in r["jobs"] if j["batch"]==b],key=lambda j:j["start"])
                self.assertEqual(len(jobs),12)
                self.assertTrue(all(x["complete"]<=y["ready"] for x,y in zip(jobs,jobs[1:])))
            for stock in r["inventory"]:
                self.assertAlmostEqual(stock["initial"]+stock["received"]-stock["issued"],stock["ending"],places=6)
            self.assertTrue(all(e["stock"]>=-1e-8 for e in r["inventory_log"]))
            for field,n in [("vehicle",r["settings"]["trucks"]),("workers",r["settings"]["workers"])]:
                for id in range(1,n+1):
                    spans=sorted([x for x in r["resource_intervals"] if (x[field]==id if field=="vehicle" else id in x[field])],key=lambda x:x["start"])
                    self.assertTrue(all(a["end"]<=b["start"] for a,b in zip(spans,spans[1:])))
            for k in ("worker_hours","vehicle_hours"):
                self.assertAlmostEqual(r[k],sum(m[k] for m in r["monthly"]),places=5)
            self.assertGreaterEqual(r["estimated_yield_kg"],0)
            self.assertLessEqual(r["estimated_loss_kg"],sum(s["potential_kg"] for s in r["production"]))

    def test_inventory_propagates_delay(self):
        abundant=StockPolicy(10000,0,500,1,1)
        full=self.run_model(feed=abundant,frames=abundant)
        scarce=self.run_model(feed=abundant,frames=StockPolicy(0,0,100,3,1))
        self.assertEqual(full["stockout_jobs"],0)
        self.assertGreater(scarce["stockout_jobs"],0)
        def row(result,key):return next(x for x in result["summary"] if x["key"]==key)
        self.assertGreater(row(scarce,"spring_prep")["finish_min"],row(full,"spring_prep")["finish_min"])
        self.assertGreater(row(scarce,"spring_move")["finish_min"],row(full,"spring_move")["finish_min"])
        self.assertGreater(row(scarce,"spring_move")["mean_dependency_delay_hours"],0)

    def test_reproducibility_and_replay(self):
        a=self.run_model("Staged transport",931)
        b=self.run_model("Staged transport",931)
        self.assertEqual(a,b)
        replay=a["rajib_replay"]
        self.assertEqual(replay["timeline"][0]["type"],"SIMULATION_START")
        self.assertEqual(replay["timeline"][-1]["type"],"SIMULATION_END")
        self.assertEqual(replay["on_time_hives"],a["rajib_on_time"])
        self.assertGreater(replay["deadline"],0)
        self.assertEqual(sum(len(e["hive_ids"]) for e in replay["timeline"] if e["type"]=="UNLOADING_END"),150)
        self.assertTrue(all(x["time"]<=y["time"] for x,y in zip(replay["timeline"],replay["timeline"][1:])))

if __name__=="__main__":unittest.main(verbosity=2)
