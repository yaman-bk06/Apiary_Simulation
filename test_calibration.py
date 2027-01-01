"""Synthetic unit-test observations only, NOT field data."""
import csv,io,unittest
from dataclasses import replace
from calibration import evaluate_trips,apply_calibration,parse_stage_outcomes,TRIP_COLUMNS
from transport_engine import TransportConfig
from annual_engine import AnnualSimulation
from verification import quick_verify


def synthetic_csv(holdout_shift=0,one_day=False):
    out=io.StringIO();w=csv.DictWriter(out,fieldnames=TRIP_COLUMNS);w.writeheader()
    for i in range(24):
        x=holdout_shift if i>=18 else 0
        w.writerow(dict(trip_id=f"test-{i}",date="2027-10-01" if one_day else f"2027-10-{i//6+1:02d}",
            route="main_to_rajib",hives=10,weather="clear",loading_min=25+i%6+x,
            travel_min=55+i%6+x,unloading_min=17+i%6+x,return_min=58+i%6+x))
    w.writerow(dict(trip_id="test-excluded",date="2027-10-05",route="main_to_rajib",hives=10,
        weather="rain",loading_min=30,travel_min=99,unloading_min=20,return_min=98))
    return out.getvalue().encode()


class CalibrationTests(unittest.TestCase):
    environment_factory=None

    def test_chronological_holdout(self):
        a=evaluate_trips(synthetic_csv());b=evaluate_trips(synthetic_csv(holdout_shift=40))
        self.assertEqual((a["eligible"],a["excluded"],a["training_count"],a["holdout_count"]),(24,1,18,6))
        self.assertEqual(a["fitted"],b["fitted"])
        self.assertGreater(b["total_holdout_mean"],a["total_holdout_mean"])
        self.assertNotEqual(a["data_sha256"],b["data_sha256"])
        self.assertEqual(a["holdout_first"][:10],"2027-10-04")
        config=apply_calibration(TransportConfig(),a)
        self.assertEqual(config.duration_profile_scope,"rajib_move_only")
        self.assertNotEqual(config.loading,TransportConfig().loading)
        for lo,mode,hi in a["fitted"].values():self.assertLessEqual(lo,mode);self.assertLessEqual(mode,hi)

    def test_invalid_and_blank_inputs(self):
        with self.assertRaises(ValueError):evaluate_trips(synthetic_csv(one_day=True))
        with self.assertRaises(ValueError):evaluate_trips(b"trip_id,date\n")
        header=b"stage_key,actual_finish_minus_deadline_hours,actual_on_time_hives\n"
        self.assertEqual(parse_stage_outcomes(header+b"spring_move,,\n",{"spring_move"},150),[])
        a=parse_stage_outcomes(header+b"spring_move,1.5,140\n",{"spring_move"},150)
        self.assertEqual(a[0]["actual_on_time_hives"],140)
        with self.assertRaises(ValueError):parse_stage_outcomes(header+b"spring_move,1.5,150\n",{"spring_move"},150)

    def test_route_scope_and_verification(self):
        base=TransportConfig()
        calibrated=replace(base,loading=(55,55,55),driving=(120,120,120),unloading=(45,45,45),
            returning=(120,120,120),duration_profile_scope="rajib_move_only")
        a=AnnualSimulation(base,seed=44).run(self.environment_factory)
        b=AnnualSimulation(calibrated,seed=44).run(self.environment_factory)
        by=lambda r,key:next(x for x in r["summary"] if x["key"]==key)["finish_min"]
        self.assertEqual(by(a,"spring_move"),by(b,"spring_move"))
        self.assertGreater(by(b,"rajib_move"),by(a,"rajib_move"))
        checks=quick_verify(self.environment_factory)
        self.assertTrue(all(c["status"]=="PASS" for c in checks),checks)

if __name__=="__main__":unittest.main(verbosity=2)
