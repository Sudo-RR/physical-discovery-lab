"""Public mutation catalogue (adversarial spec §8). Committed before a campaign.

Each operator names the component it changes, its kind, and a public parameter
domain. Nothing here refers to hidden worlds, hypotheses or outcomes.
Kinds:
  physical          apparatus geometry, source or propagation law (spec §8.1-8.3)
  numerical         solver settings (§8.4); never evidence against a physical law
  instrumental      detector (§8.5)
  environmental     §8.6
  implementation    software faults (§8.7); never an admissible alternative theory
"""
from dataclasses import dataclass

# Families whose implementation supports each operator (checked at application).
ALL = ("W0", "W1", "W2", "W3")
FIELD = ("W1", "W3")


@dataclass(frozen=True)
class Operator:
    name: str
    component: str
    kind: str
    low: float
    high: float
    unit: str
    families: tuple = ALL
    integer: bool = False


CATALOGUE = (
    # geometry (§8.1)
    Operator("slit-asymmetry", "aperture", "physical", -.25, .25, "fraction of width", FIELD),
    Operator("aperture-displacement", "aperture", "physical", -5., 5., "um", FIELD),
    Operator("detector-displacement", "detector", "physical", -300., 300., "um", ALL),
    Operator("detector-tilt", "detector", "physical", -.02, .02, "rad", FIELD),
    Operator("partial-obstruction", "aperture", "physical", .3, 1., "amplitude of slit 1", FIELD),
    # source (§8.2)
    Operator("spectral-bandwidth", "source", "physical", 0., 8., "nm FWHM", FIELD),
    Operator("phase-jitter", "source", "physical", 0., 1.5, "rad rms", FIELD),
    Operator("source-intensity", "source", "physical", .5, 2., "flux factor", ALL),
    # propagation law (§8.3)
    Operator("incoherent-transport", "propagation", "physical", .02, .08, "rad spread", ALL),
    Operator("cross-term-strength", "propagation", "physical", -1., 1., "kappa", ALL),
    Operator("phase-displacement", "propagation", "physical", 0., 3.14159, "rad", ALL),
    Operator("phase-distance", "propagation", "physical", -.08, .08, "relative eps", ALL),
    # numerical (§8.4)
    Operator("quadrature-order", "solver", "numerical", 1, 6, "nodes per panel", FIELD, True),
    Operator("single-precision", "solver", "numerical", 0, 1, "flag", FIELD, True),
    # detector (§8.5)
    Operator("gain-error", "detector", "instrumental", .7, 1.3, "factor", ALL),
    Operator("dark-excess", "detector", "instrumental", 0., 8000., "e/s", ALL),
    Operator("saturation-lower", "detector", "instrumental", .2, 1., "fraction of full well",
             ALL),
    Operator("nonlinearity", "detector", "instrumental", 0., .3, "relative at full well", ALL),
    Operator("dead-pixels", "detector", "instrumental", 0., .2, "fraction", ALL),
    Operator("sensitivity-gradient", "detector", "instrumental", -.3, .3, "per detector half",
             ALL),
    Operator("pixel-binning", "detector", "instrumental", 1, 4, "factor", ALL, True),
    Operator("calibration-drift", "detector", "instrumental", -.05, .05, "gain per acquisition",
             ALL),
    # environment (§8.6)
    Operator("vibration", "environment", "environmental", 0., 200., "um rms lateral", ALL),
    Operator("background-light", "environment", "environmental", 0., .2, "relative intensity",
             ALL),
    Operator("alignment-drift", "environment", "environmental", 0., 100., "um per acquisition",
             ALL),
    # implementation faults (§8.7)
    Operator("unit-error-wavelength", "software", "implementation", 10, 10, "factor", FIELD,
             True),
    Operator("coordinate-sign-error", "software", "implementation", 1, 1, "flag", ALL, True),
    Operator("wrong-clipping", "software", "implementation", .05, .3, "fraction of ADC range",
             ALL),
    Operator("double-dark-subtraction", "software", "implementation", 1, 1, "flag", ALL, True),
)
BY_NAME = {o.name: o for o in CATALOGUE}
