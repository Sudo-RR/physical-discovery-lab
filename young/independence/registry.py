"""Hypothesis and assumption registry (spec §5).

Every hypothesis names the assumptions its predictions need, each with one of
nine classifications. Exactly one assumption per investigation is the target
physical hypothesis. It can be challenged like any other, and the registry
refuses to treat it as a background constraint.
"""
from dataclasses import dataclass, field

KINDS = ("mathematical-definition", "established-result", "background-physical",
         "target-hypothesis", "auxiliary-physical", "apparatus", "measurement",
         "numerical-approximation", "statistical")
LEAN = "young/theories/Models.lean"


@dataclass(frozen=True)
class Assumption:
    id: str
    kind: str
    statement: str
    source: str = ""

    def __post_init__(self):
        if self.kind not in KINDS or not self.id or not self.statement.strip():
            raise ValueError(f"invalid assumption {self.id!r}")


@dataclass(frozen=True)
class HypothesisSpec:
    hypothesis_id: str
    parent_hypothesis_id: str | None
    mathematical_expression: str
    physical_assumptions: tuple
    auxiliary_assumptions: tuple
    approximation_assumptions: tuple
    parameter_domains: dict
    applicable_experimental_domain: str
    predicted_observables: tuple
    formal_derivation_references: tuple
    mutation_lineage: tuple = ()
    source_revision: str = "unpinned"
    schema: str = field(default="young.hypothesis/1")

    def assumption_ids(self):
        return self.physical_assumptions + self.auxiliary_assumptions + \
            self.approximation_assumptions


class Registry:
    def __init__(self):
        self.assumptions, self.hypotheses = {}, {}

    def assume(self, *items):
        for a in items:
            if a.id in self.assumptions and self.assumptions[a.id] != a:
                raise ValueError(f"assumption {a.id} redefined")
            self.assumptions[a.id] = a

    def add(self, spec):
        missing = [i for i in spec.assumption_ids() if i not in self.assumptions]
        if missing:
            raise ValueError(f"{spec.hypothesis_id}: undeclared assumptions {missing}")
        if spec.parent_hypothesis_id and spec.parent_hypothesis_id not in self.hypotheses:
            raise ValueError(f"{spec.hypothesis_id}: unknown parent")
        for i in spec.auxiliary_assumptions + spec.approximation_assumptions:
            if self.assumptions[i].kind == "target-hypothesis":
                raise ValueError(f"{spec.hypothesis_id}: target listed as auxiliary")
        self.hypotheses[spec.hypothesis_id] = spec

    def targets(self):
        return [a for a in self.assumptions.values() if a.kind == "target-hypothesis"]

    def background(self):
        """Constraints any admissibility gate may use: never the target (spec §3.5)."""
        return [a for a in self.assumptions.values()
                if a.kind in ("mathematical-definition", "established-result",
                              "background-physical", "apparatus")]

    def check(self):
        if len(self.targets()) != 1:
            raise ValueError("exactly one target physical hypothesis must be marked")
        return True

    def export(self):
        def spec(h):
            return {k: (list(v) if isinstance(v, tuple) else v) for k, v in vars(h).items()}
        return dict(assumptions={k: vars(a) for k, a in sorted(self.assumptions.items())},
                    hypotheses={k: spec(h) for k, h in sorted(self.hypotheses.items())})


def ydse(revision="unpinned"):
    """YDSE hierarchy H0-H6 (spec §13.3) with the §5.4 assumptions."""
    r = Registry()
    A = Assumption
    r.assume(
        A("superposition", "target-hypothesis",
          "Coherent optical fields superpose and produce interference in the measured intensity"),
        A("positivity", "background-physical", "Measured intensity is finite and non-negative"),
        A("geometry-known", "apparatus", "The aperture geometry equals the manifest values"),
        A("both-transmit", "auxiliary-physical", "Both apertures transmit light"),
        A("coherent-source", "auxiliary-physical", "The source is sufficiently coherent"),
        A("detector-characterised", "measurement",
          "Detector gain, dark current, pixel width and saturation are characterised or inferred"),
        A("stable-environment", "auxiliary-physical",
          "Environmental disturbances stay within the declared drift bounds"),
        A("scalar", "numerical-approximation", "Scalar optical propagation"),
        A("paraxial", "numerical-approximation", "Paraxial propagation, |x/L| <= 0.05"),
        A("fraunhofer", "numerical-approximation", "Fraunhofer regime, D^2/(lambda L) <= 0.1"),
        A("no-polarisation", "numerical-approximation",
          "Unmodelled polarisation effects are negligible"),
        A("independent-particles", "auxiliary-physical",
          "Particles travel independently with a uniform angular spread"),
        A("gaussian-noise", "statistical",
          "Pixel noise is Gaussian with shot, read and 1% model variance"),
        A("sinc-envelope", "established-result",
          "Fraunhofer diffraction of a uniform slit gives a sinc^2 envelope",
          f"{LEAN}:Young.Models.finiteWave"),
    )
    wave = ("superposition",)
    aux = ("both-transmit", "coherent-source", "detector-characterised", "stable-environment")
    approx = ("scalar", "paraxial", "fraunhofer", "no-polarisation")
    x = ("fringe visibility", "fringe spacing", "envelope width", "central intensity")
    dom = "two untagged slits, far field, |x/L| <= 0.05"
    rows = [
        ("H0", None, "I = I1 + I2 (no cross term)", (), ("independent-particles", "both-transmit",
         "detector-characterised"), ("paraxial",), {}, (f"{LEAN}:Young.Models.particles",)),
        ("H1", None, "I = |E1 + E2|^2 = sinc^2(a k) (1 + cos(2 d k)) / 2", wave, aux, approx, {},
         (f"{LEAN}:Young.Models.finiteWave", f"{LEAN}:Young.Models.narrow")),
        ("H2", "H1", "I = I1 + I2 + 2 Re(gamma E1 E2*), |gamma| <= 1", wave,
         aux[:1] + aux[2:], approx, {"visibility": [0, 1]},
         (f"{LEAN}:Young.Models.partialWave", f"{LEAN}:Young.Models.visibility_zero",
          f"{LEAN}:Young.Models.positive_profile")),
        ("H3", "H1", "Fresnel field propagation without the Fraunhofer approximation", wave, aux,
         ("scalar", "paraxial", "no-polarisation"), {}, ()),
        ("H4", "H2", "H2 observed through a characterised non-ideal detector", wave,
         ("both-transmit", "coherent-source", "stable-environment"), approx,
         {"visibility": [0, 1], "binning": [1, 2, 4], "dark_excess_e_s": "unbounded"}, ()),
        ("H5", None, "A well-formed even response satisfying positivity, not assuming "
         "superposition (typed grammar, agents/theories.py)", (), ("detector-characterised",),
         ("paraxial",), {"coefficients": [0, 1]}, ()),
        ("H6", None, "None of the available hypotheses is adequate (all-model rejection)", (), (),
         (), {}, ()),
    ]
    for hid, parent, expr, phys, aux_, appr, params, refs in rows:
        r.add(HypothesisSpec(hid, parent, expr, phys, aux_, appr, params,
                             dom, x if hid != "H6" else (), refs,
                             (parent,) if parent else (), revision))
    r.check()
    return r


def spec_for(theory, registry):
    """Map a loop theory (agents.theories) onto the registry hierarchy."""
    c = theory.klass()
    if theory.kind == "symbolic":
        return "H5"
    if c["response"] == "ballistic":
        return "H0"
    if theory.params:
        return "H2"
    return "H1"
