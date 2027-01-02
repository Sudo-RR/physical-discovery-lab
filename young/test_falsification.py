import unittest
import numpy as np
from agents.inference import Batch, ceiling
from agents.manifest import CAPABILITIES, compile_manifest, design_of
from backends.fast_analytical import parts
from falsification.decision import OUTCOMES, assess, cutoff, decide, witness
from agents.theories import Named

REF = CAPABILITIES["reference"]
H1 = Named("H1", "jones", True, False)


def observe(rng, v=1., x=np.linspace(-15000, 15000, 24), flux=1., shift=0., background=0.,
            ballistic=False, spec=REF, dark=True):
    m = compile_manifest(spec, x)
    d = design_of(m)
    n = d.sensor.integration_samples
    s = np.asarray(m["specification"]["positions_um"], float)[:, None] + shift + \
        ((np.arange(n)+.5)/n-.5)*d.sensor.pitch_um
    if ballistic:
        rel = np.full(s.shape[0], .5)
    else:
        c, i = parts(d, s)
        rel = (v*c + (1-v)*i).mean(1)
    e = d.protocol.exposure_s*((rel + background)*d.bench.photons_per_um_s*flux*
                               d.sensor.pitch_um*.8 + 10)
    y = np.minimum(np.rint(rng.poisson(e) + rng.normal(0, 2, e.shape)), ceiling())
    out = [Batch(m, y)]
    if dark:
        dm = compile_manifest(REF, np.linspace(-1000, 1000, 8), shutter="closed")
        out.append(Batch(dm, np.rint(rng.poisson(.1, 8) + rng.normal(0, 2, 8))))
    return out


class Semantics(unittest.TestCase):
    def test_cutoff(self):
        from math import erfc, sqrt
        for n in (1, 10, 100):
            c = cutoff(n)
            self.assertAlmostEqual(n*erfc(c/sqrt(2)), .05, places=6)

    def test_false_rejection_rate_on_compatible_data(self):
        rng = np.random.default_rng(0)
        rejected = sum(decide(H1, observe(rng))["rejected"] for _ in range(120))
        self.assertLessEqual(rejected/120, .05)  # preregistered alpha, observed rate

    def test_composite_hypothesis_is_profiled(self):
        rng = np.random.default_rng(1)
        data = observe(rng, v=.437)
        self.assertTrue(decide(H1, data)["rejected"])                    # V = 1 is wrong
        self.assertFalse(decide(Named("H2", "jones", True, True), data)["rejected"])

    def test_outcomes(self):
        rng = np.random.default_rng(2)
        cases = {
            "NOT_FALSIFIED": observe(rng),
            "AUXILIARY_ASSUMPTION_FAILURE": observe(rng, v=.5),
            "INCONCLUSIVE": observe(rng, flux=0.),
        }
        for expected, data in cases.items():
            self.assertEqual(assess(data)["outcome"], expected, expected)
        shifted = assess(observe(rng, shift=250.))
        self.assertEqual(shifted["outcome"], "AUXILIARY_ASSUMPTION_FAILURE")
        self.assertEqual(shifted["failed"], "detector-offset")
        wide = np.linspace(-45000, 45000, 48)
        flat = assess(observe(rng, ballistic=True, x=wide), rivals=[H1])
        self.assertIn(flat["outcome"], ("ALL_MODELS_REJECTED", "FALSIFIED_CONDITIONAL_MODEL"))
        # A narrow scan cannot separate "no superposition" from "incoherent source".
        narrow = assess(observe(rng, ballistic=True, x=np.linspace(-2000, 2000, 24)))
        if narrow["outcome"] == "AUXILIARY_ASSUMPTION_FAILURE":
            self.assertFalse(narrow["target_tested"])
        bright = dict(REF, power=149., exposure_s=.025, mode="coarse")
        sat = assess(observe(rng, flux=40., spec=bright, x=np.linspace(-3000, 3000, 24)))
        self.assertEqual(sat["outcome"], "APPARATUS_INVALID")
        self.assertEqual(assess(observe(rng), independence=dict(compromised=True))["outcome"],
                         "INDEPENDENCE_COMPROMISED")
        self.assertEqual(assess([])["outcome"], "INCONCLUSIVE")

    def test_witness_is_complete_and_bound_to_the_data(self):
        rng = np.random.default_rng(3)
        data = observe(rng, v=.5)
        a = assess(data)
        w = witness(a, data, [b.manifest for b in data], dict(classification=[{"level": "I1"}]))
        for key in ("hypothesis_id", "tested_assumptions", "experiment_manifest",
                    "admitted_parameter_domain", "raw_observation_hash", "calibration_evidence",
                    "independence_classification", "test_statistic", "rejection_threshold",
                    "uncertainty", "alternative_explanations", "decision_rule_version",
                    "conclusion_scope"):
            self.assertIn(key, w)
        self.assertIn(a["outcome"], OUTCOMES)
        data[0].y[0] += 1
        self.assertNotEqual(witness(a, data, [], None)["raw_observation_hash"],
                            w["raw_observation_hash"])
        self.assertIn("not a statement about nature", w["conclusion_scope"])
