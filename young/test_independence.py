import json
from pathlib import Path
import unittest

from independence.auditor import audit
from independence.controls import PATTERNS, inject, skeleton
from independence.graph import Graph, build
from independence.registry import Assumption, HypothesisSpec, Registry, ydse
from independence.report import run

HERE = Path(__file__).resolve().parent


class RegistryTests(unittest.TestCase):
    def test_ydse_hierarchy(self):
        r = ydse()
        self.assertEqual(sorted(r.hypotheses), ["H0", "H1", "H2", "H3", "H4", "H5", "H6"])
        self.assertEqual([a.id for a in r.targets()], ["superposition"])
        self.assertNotIn("superposition", [a.id for a in r.background()])
        self.assertIn("fraunhofer", r.hypotheses["H1"].approximation_assumptions)
        self.assertNotIn("fraunhofer", r.hypotheses["H3"].approximation_assumptions)
        self.assertEqual(r.hypotheses["H2"].parent_hypothesis_id, "H1")

    def test_target_cannot_be_auxiliary_or_duplicated(self):
        r = Registry()
        r.assume(Assumption("t", "target-hypothesis", "target"))
        with self.assertRaises(ValueError):
            r.add(HypothesisSpec("X", None, "x", (), ("t",), (), {}, "", (), ()))
        with self.assertRaises(ValueError):
            r.add(HypothesisSpec("Y", None, "y", ("missing",), (), (), {}, "", (), ()))
        r.assume(Assumption("t2", "target-hypothesis", "second target"))
        with self.assertRaises(ValueError):
            r.check()
        with self.assertRaises(ValueError):
            Assumption("bad", "vibes", "not a classification")


class AuditorTests(unittest.TestCase):
    def test_every_injected_pattern_is_detected(self):
        for p in PATTERNS:
            found = {f["pattern"] for f in audit(inject(p), ("H",))["findings"]}
            self.assertIn(p, found, p)
        levels = [c["level"] for c in audit(inject("I0"))["classification"]]
        self.assertEqual(levels, ["I0"])

    def test_legitimate_science_is_accepted(self):
        report = audit(skeleton(), ("H",))
        self.assertFalse(report["compromised"], report["findings"])
        self.assertNotIn("I4", [c["level"] for c in report["classification"]])

    def test_edges_need_evidence_and_types(self):
        g = Graph()
        g.node("a", "hypothesis")
        g.node("b", "observation")
        with self.assertRaises(ValueError):
            g.edge("a", "b", "selects", "", "")
        with self.assertRaises(ValueError):
            g.edge("a", "b", "teleports", "x", "y")
        with self.assertRaises(ValueError):
            g.node("c", "vibe")

    def test_real_trace_is_clean_but_self_consistent(self):
        trace = json.loads((HERE/"benchmarks/replay_trace.json").read_bytes())
        report = run(trace)
        self.assertEqual(len(report["investigations"]), 20)
        for inv in report["investigations"]:
            self.assertFalse(inv["compromised"], inv["findings"][:3])
            levels = {c["level"] for c in inv["classification"]}
            self.assertEqual(levels, {"I0"})  # world and theories share fast_analytical.parts
            shared = inv["classification"][0]["shared"]
            self.assertIn("backends.fast_analytical.parts", shared)

    def test_audit_is_deterministic(self):
        trace = json.loads((HERE/"benchmarks/replay_trace.json").read_bytes())
        prefix = "S1-particle-wave/shot-read/"
        self.assertEqual(build(trace["events"], prefix).export()["sha256"],
                         build(trace["events"], prefix).export()["sha256"])


class DesignBias(unittest.TestCase):
    def test_names_and_order_do_not_choose_the_experiment(self):
        from agents.instrument import Instrument
        from agents.scientist import Scientist
        from agents.theories import Named
        from benchmarks.run_full_demo import finish, launch, truth_for
        from investigation import Journal
        chosen = []
        for public in ([Named("ballistic", "ballistic", False, False),
                        Named("wave", "jones", True, False)],
                       [Named("zz renamed wave", "jones", True, False),
                        Named("aa renamed particle", "ballistic", False, False)]):
            proc, audit_fd = launch(truth_for("S1-particle-wave", 11, "shot-read"))
            try:
                s = Scientist(Instrument(proc.stdin, proc.stdout), public, 11,
                              Journal("0"*40, 11, {"t": "1"}), batches=1)
                s.run()
            finally:
                finish(proc, audit_fd)
            chosen.append([b.manifest for b in s.batches])
        self.assertEqual(chosen[0], chosen[1])


class WorldClassification(unittest.TestCase):
    def test_independent_worlds_are_not_self_consistency(self):
        from independence.graph import Graph, structure
        from independence.auditor import classify
        levels = {}
        for module in ("worlds/analytical.py", "worlds/fresnel.py", "worlds/transport.py",
                       "worlds/response.py"):
            levels[module] = sorted(c["level"] for c in classify(structure(Graph(), module)))
        self.assertEqual(levels["worlds/analytical.py"], ["I0"])
        self.assertEqual(levels["worlds/fresnel.py"], ["I1", "I2"])
        for m in ("worlds/transport.py", "worlds/response.py"):
            self.assertNotIn("I0", levels[m])
