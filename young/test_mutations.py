import ast
import copy
from pathlib import Path
import unittest

from benchmarks.run_full_demo import truth_for
from independence.auditor import audit
from independence.controls import skeleton
from mutations import campaign
from mutations.catalogue import BY_NAME, CATALOGUE
from mutations.executor import apply
from mutations.proposal import MutationProposal, PublicInputs, catalogue_digest, propose

HERE = Path(__file__).resolve().parent


def public(seed=3, count=6):
    from agents.manifest import CAPABILITIES
    from mutations.proposal import digest
    return PublicInputs(digest(CAPABILITIES), catalogue_digest(), seed, count)


class Blindness(unittest.TestCase):
    def test_paired_worlds_get_identical_proposals(self):
        worlds = [truth_for("S4a-partial-coherence-faults", s, "shot-read") for s in (1, 2)]
        worlds.append(dict(worlds[0], world="W2", physics=dict(response="ballistic")))
        self.assertNotEqual(worlds[0], worlds[1])
        proposals = []
        for w in worlds:
            _ = w  # the proposer has no parameter through which a world could pass
            proposals.append(propose(public()))
        self.assertEqual(proposals[0], proposals[1])
        self.assertEqual(proposals[0], proposals[2])
        self.assertNotEqual(propose(public(seed=4)), proposals[0])

    def test_proposer_accepts_public_inputs_only(self):
        with self.assertRaises(TypeError):
            propose(dict(seed=1, hidden_truth={}))
        with self.assertRaises(ValueError):
            propose(PublicInputs("x", "tampered", 1, 1))
        tree = ast.parse((HERE/"mutations/proposal.py").read_text())
        mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
            {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        self.assertFalse({m for m in mods if m and m.split(".")[0] in
                          ("worlds", "benchmarks", "agents", "independence")})
        with self.assertRaises(TypeError):
            MutationProposal("m", "aperture", "slit-asymmetry", (), .1, 1, (), "p",
                             hidden_truth=1)

    def test_truth_aware_proposer_is_detected(self):
        g = skeleton()
        g.node("mut", "mutation-proposal", 2, "B10 contaminated proposer")
        g.edge("world", "mut", "reads", "fixture", "proposer reads hidden world")
        self.assertIn("B", {f["pattern"] for f in audit(g)["findings"]})


class Admissibility(unittest.TestCase):
    def setUp(self):
        self.truth = truth_for("X1-fresnel-world", 0, "analytical")

    def proposal(self, name, value, component=None):
        op = BY_NAME[name]
        return MutationProposal("t", component or op.component, name, (op.low, op.high, op.unit),
                                value, 0, op.families, "test")

    def test_classes(self):
        frozen = copy.deepcopy(self.truth)
        cases = {("slit-asymmetry", .1): "A3", ("slit-asymmetry", 9.): "A0",
                 ("quadrature-order", 1): "A2", ("coordinate-sign-error", 1): "F",
                 ("cross-term-strength", -.5): "A3", ("dark-excess", 3000.): "A3"}
        for (name, value), expected in cases.items():
            _, rec = apply(self.proposal(name, value), self.truth)
            self.assertEqual(rec["admissibility"], expected, (name, value, rec))
        _, rec = apply(self.proposal("slit-asymmetry", .1, component="detector"), self.truth)
        self.assertEqual(rec["admissibility"], "A0")
        w0 = truth_for("S1-particle-wave", 0, "analytical")
        _, rec = apply(self.proposal("detector-tilt", .01), w0)
        self.assertEqual(rec["admissibility"], "A1")  # W0 has no tilt capability
        self.assertEqual(self.truth, frozen)  # the input world is never modified

    def test_admissibility_does_not_require_fringes(self):
        # Alternative laws that destroy interference are admitted (spec §3.5, pattern D).
        for name, value in (("incoherent-transport", .05), ("cross-term-strength", 0.),
                            ("phase-displacement", 2.)):
            world, rec = apply(self.proposal(name, value), self.truth)
            self.assertEqual(rec["admissibility"], "A3", rec)


class Campaign(unittest.TestCase):
    def test_committed_isolated_and_restored(self):
        c = campaign.commit("X1-fresnel-world", [0, 1], per_world=2)
        report = campaign.run(c, backend="analytical")
        self.assertTrue(report["restored"], report["changed"])
        self.assertEqual(len(report["rows"]), 2)
        for row in report["rows"]:
            self.assertEqual(len(row["decisions"]), 2)
            self.assertEqual(row["admitted_invalid"], 0)
        tampered = dict(c, per_world=9)
        with self.assertRaises(ValueError):
            campaign.run(tampered)

    def test_catalogue_covers_the_spec(self):
        kinds = {o.kind for o in CATALOGUE}
        self.assertEqual(kinds, {"physical", "numerical", "instrumental", "environmental",
                                 "implementation"})
        self.assertGreaterEqual(len(CATALOGUE), 25)


class Adapters(unittest.TestCase):
    def test_every_operator_executes_through_the_guard(self):
        from agents.instrument import Instrument
        from agents.manifest import CAPABILITIES, compile_manifest
        from agents.search import candidate_positions
        from benchmarks.run_full_demo import finish, launch
        ref = CAPABILITIES["reference"]
        manifest = compile_manifest(ref, candidate_positions(ref)[::6])
        base = truth_for("X1-fresnel-world", 0, "shot-read")
        clean = None
        for op in CATALOGUE:
            value = op.high if op.integer else (op.low + op.high)/2
            prop = MutationProposal("t", op.component, op.name, (op.low, op.high, op.unit),
                                    value, 0, op.families, "test")
            world, rec = apply(prop, base)
            if rec["admissibility"] not in ("A3", "A2", "F"):
                continue
            proc, fd = launch(world)
            try:
                reply = Instrument(proc.stdin, proc.stdout).execute(manifest)
            finally:
                report = finish(proc, fd)
            self.assertEqual(reply["status"], "ok", (op.name, reply))
            self.assertTrue(all(0 <= v < 2**14 for v in reply["adu"]))
            self.assertEqual(report["decisions"][0]["assurance"], "formally-covered")
            if op.name == "gain-error":
                clean = reply["adu"]
        self.assertIsNotNone(clean)
