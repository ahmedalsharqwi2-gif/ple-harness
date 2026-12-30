import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness import safe_eval, convert, extract_quantities, critic_check, Harness, plan, classify_failure, CostLedger, build_prompt
class T(unittest.TestCase):
    def test_eval(self): self.assertAlmostEqual(safe_eval("2*(3+4)**2"), 98)
    def test_eval_vars(self): self.assertAlmostEqual(safe_eval("m*g", {"m":2,"g":9.81}), 19.62)
    def test_eval_rejects_code(self):
        for bad in ["__import__('os')", "x.y", "[1,2][0]"]:
            with self.assertRaises(Exception): safe_eval(bad)
    def test_convert(self):
        self.assertAlmostEqual(convert(1,"km")[0], 1000)
        self.assertAlmostEqual(convert(1,"bar")[0], 1e5)
        self.assertEqual(convert(5,"kW")[1], "W")
    def test_quantities(self):
        q = extract_quantities("beam 3.5 m, load 12 kN ignore, pressure 2 bar")
        self.assertEqual(len(q), 3); self.assertAlmostEqual(q[1]["value_si"], 12000); self.assertAlmostEqual(q[2]["value_si"], 2e5)
    def test_critic(self):
        v = critic_check([{"expr":"10/4","stated":2.5},{"expr":"10/4","stated":3}])
        self.assertTrue(v[0]["ok"]); self.assertFalse(v[1]["ok"])
    def test_plan_and_no_model(self):
        self.assertEqual(len(plan("x")), 5)
        s = Harness(state_path="/tmp/ple-test-state.json").run("rod 200 mm")
        self.assertEqual(s["status"], "awaiting_model")
        self.assertAlmostEqual(s["quantities"][0]["value_si"], 0.2)
    def test_more_units(self):
        self.assertAlmostEqual(convert(12,"kN")[0], 12000)
        self.assertEqual(convert(3,"kV")[1], "V")
    def test_failure_and_ledger(self):
        self.assertEqual(classify_failure("wrong unit conversion"), "unit")
        self.assertEqual(classify_failure("missing deliverable file"), "missing_deliverable")
        led=CostLedger(); led.add("m1",100,50,10,0.5); led.add("m1",200,50,20,0.7)
        s=led.summary()["m1"]; self.assertEqual(s["tokens"],400)
        self.assertAlmostEqual(s["mean_score"],0.6)
    def test_prompt(self):
        p=build_prompt("rod 200 mm"); self.assertIn("SI",p); self.assertIn("0.2",p)
if __name__ == "__main__": unittest.main()
