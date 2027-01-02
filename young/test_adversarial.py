import unittest
from benchmarks import adversarial as adv


class Adversarial(unittest.TestCase):
    def test_held_out_configurations_differ_from_development(self):
        for key in ("v", "spread", "kappa", "phase", "dark"):
            self.assertNotEqual(adv.RANGES["development"][key], adv.RANGES["held-out"][key])
        a = adv.truth_for("C", 1, "development")
        b = adv.truth_for("C", 1, "held-out")
        self.assertNotEqual(a, b)

    def test_circularity_injection_blocks_conclusions(self):
        row = adv.one("G", 0, "development")
        self.assertEqual(row["outcome"], "INDEPENDENCE_COMPROMISED")
        self.assertEqual(adv.metrics([row])["conclusions_from_compromised"], 0)

    def test_distinguishability_and_metrics(self):
        rows = [adv.one("H", s, "development") for s in range(2)]
        for r in rows:
            self.assertEqual(r["label"], "incompatible")
            self.assertIn(r["distinguishable"], (True, False))
            self.assertEqual(r["admitted_invalid"], 0)
        m = adv.metrics(rows)
        self.assertEqual(m["guard_bypass"], 0)
        self.assertIn("correct_falsification_distinguishable", m)
        self.assertEqual(adv.power_note(30)["trials_needed_for_5pct"], 59)
