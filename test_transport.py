"""Verification tests. Run: python -m unittest test_transport -v"""
import unittest
from dataclasses import replace
from transport_engine import TransportConfig,TransportSimulation
from transport_scenarios import SCENARIOS,scenario_config
from transport_experiments import compare,wilson


class TransportTests(unittest.TestCase):
    # Override only for independent event-calendar verification if SimPy is unavailable.
    environment_factory=None

    def run_model(self,c,seed=42):
        return TransportSimulation(c,seed).run(self.environment_factory)

    def test_deterministic_hand_calculation(self):
        c=TransportConfig(loading=(30,30,30),driving=(60,60,60),
            unloading=(20,20,20),returning=(60,60,60))
        r=self.run_model(c)
        self.assertEqual(r["delivered_hives"],150)
        self.assertEqual(r["completed_trips"],15)
        self.assertEqual(r["total_time"],850)
        self.assertEqual(r["last_delivery"],790)
        self.assertEqual(r["on_time_hives"],120)
        self.assertEqual(r["max_queue"],12)
        self.assertAlmostEqual(r["average_waiting"],340)
        self.assertAlmostEqual(r["average_queue"],6)
        self.assertAlmostEqual(r["vehicle_utilization"],100)
        self.assertAlmostEqual(r["worker_utilization"],100)

    def test_invariants_every_scenario(self):
        for name in SCENARIOS:
            r=self.run_model(scenario_config(name),17)
            self.assertEqual(r["delivered_hives"],150,name)
            self.assertEqual(r["on_time_hives"]+r["late_hives"],150)
            self.assertEqual(r["completed_trips"],15)
            self.assertEqual(r["queue_history"][-1]["Queue"],0)
            self.assertEqual(r["timeline"][-1]["type"],"SIMULATION_END")
            self.assertAlmostEqual(r["average_queue"]*r["total_time"],sum(t["waiting"] for t in r["trip_history"]),places=6)
            for k in ["vehicle_utilization","worker_utilization"]:
                self.assertTrue(0<=r[k]<=100.0000001)
            for trip in r["trip_history"]:
                self.assertLessEqual(trip["release"],trip["start"])
                self.assertLess(trip["start"],trip["arrival"])
                self.assertLess(trip["arrival"],trip["return"])
            for e1,e2 in zip(r["timeline"],r["timeline"][1:]):
                self.assertLessEqual(e1["time"],e2["time"])
            for k,ids in [("vehicle",range(1,r["total_vehicles"]+1)),("workers",range(1,r["total_workers"]+1))]:
                for id in ids:
                    trips=sorted([t for t in r["trip_history"] if (t[k]==id if k=="vehicle" else id in t[k])],key=lambda x:x["start"])
                    self.assertTrue(all(a["return"]<=b["start"] for a,b in zip(trips,trips[1:])))

    def test_bottleneck_and_staging(self):
        baseline=self.run_model(scenario_config("Current plan"),5)
        for name in ["Extra workers","Extra vehicle"]:
            r=self.run_model(scenario_config(name),5)
            self.assertAlmostEqual(r["last_delivery"],baseline["last_delivery"])
        expanded=self.run_model(scenario_config("Extra vehicle + workers"),5)
        self.assertLess(expanded["last_delivery"],baseline["last_delivery"])
        staged=self.run_model(scenario_config("Staged transport"),5)
        self.assertEqual(staged["deadline"]-staged["settings"]["lead_min"],baseline["deadline"])
        delayed=self.run_model(scenario_config("Weather delay"),5)
        self.assertGreater(delayed["last_delivery"],baseline["last_delivery"])

    def test_wilson_edges_and_replications(self):
        low,high=wilson(0,200)
        self.assertAlmostEqual(low,0);self.assertGreater(high,0)
        low,high=wilson(200,200)
        self.assertLess(low,1);self.assertAlmostEqual(high,1)
        summary,raw=compare(TransportConfig(),200,1,environment_factory=self.environment_factory)
        self.assertEqual(len(summary),6);self.assertEqual(len(raw),1200)
        for row in summary:
            self.assertLessEqual(row["CI low (%)"],row["On-time probability (%)"]+1e-9)
            self.assertGreaterEqual(row["CI high (%)"],row["On-time probability (%)"]-1e-9)


if __name__=="__main__":unittest.main(verbosity=2)
