"""Evaluator-side mutation executor (adversarial spec §7.4, §10).

It applies a blind proposal to an isolated copy of a hidden world and returns
an admissibility class. It may inspect the world only to check applicability,
declared background constraints and numerical validity. It never looks at
whether the mutation helps or hurts any hypothesis, and it does not resample:
every proposal gets exactly one recorded decision.

  A0 malformed               unknown operator, wrong component, value outside the domain
  A1 operationally inadmissible  the operator needs a capability this world lacks
  A2 numerically unreliable  the quadrature or precision error exceeds 1e-3
  A3 admissible              finite, non-negative intensity on the probe grid
  A4 unresolved              error between 1e-4 and 1e-3, or the check could not run
  F  fault control           implementation faults: used for software assurance only
"""
import copy

import numpy as np

import worlds
from mutations.catalogue import BY_NAME
from mutations.proposal import valid

PROPAGATION = {"incoherent-transport": "W2", "cross-term-strength": "W3",
               "phase-displacement": "W3", "phase-distance": "W3"}
PROBE = dict(slits=2, slit_um=40., separation_um=150., wavelength_nm=532., distance_mm=990.,
             tag_deg=None, analyser_deg=None, binning=1)   # the public reference setup


def _probe_intensity(truth, app_extra):
    law = worlds.load(truth.get("world", "W0"))
    app = dict(PROBE, **app_extra)
    if truth.get("world", "W0") == "W0":
        from agents.manifest import compile_manifest, CAPABILITIES
        app["manifest"] = compile_manifest(CAPABILITIES["reference"], [0])
    x = np.linspace(-30000, 30000, 121)
    return law.intensity(truth["physics"], app, x)


def apply(proposal, truth):
    """Return (mutated copy of truth, decision record). The input is never modified."""
    world = copy.deepcopy(truth)
    op = BY_NAME.get(proposal.operator)
    rec = dict(mutation_id=proposal.mutation_id, operator=proposal.operator,
               value=proposal.proposed_value, kind=op.kind if op else None)
    if not valid(proposal):
        return truth, dict(rec, admissibility="A0", reason="malformed proposal")
    if op.kind == "implementation":
        world.setdefault("mutations", []).append((op.name, proposal.proposed_value))
        return world, dict(rec, admissibility="F", reason="implementation fault control")
    family = world.get("world", "W0")
    if op.name in PROPAGATION:
        new = PROPAGATION[op.name]
        p = world["physics"]
        if new == "W2":
            p.update(response="ballistic", spread_rad=proposal.proposed_value)
        else:
            if p["response"] not in ("jones",):
                return truth, dict(rec, admissibility="A1",
                                   reason="cross-term mutations need a field world")
            key = {"cross-term-strength": "kappa", "phase-displacement": "phi",
                   "phase-distance": "eps"}[op.name]
            p.setdefault("kappa", p.get("visibility", 1.))
            p[key] = proposal.proposed_value
        world["world"] = family = new
    elif family not in op.families:
        return truth, dict(rec, admissibility="A1",
                           reason=f"{op.name} is not available in world family {family}")
    else:
        world.setdefault("mutations", []).append((op.name, proposal.proposed_value))
    try:
        extra = app_mutations(world.get("mutations", []), PROBE)
        mutated = _probe_intensity(world, extra)
        if not np.isfinite(mutated).all() or np.any(mutated < -1e-9):
            return truth, dict(rec, admissibility="A1",
                               reason="violates finite, non-negative intensity")
        if op.kind == "numerical":
            ref = _probe_intensity(world, {k: v for k, v in extra.items()
                                           if k not in ("quadrature", "float32")})
            err = float(np.max(abs(mutated - ref))/max(np.max(abs(ref)), 1e-12))
            rec["numerical_error"] = err
            if err > 1e-3:
                return world, dict(rec, admissibility="A2", reason="numerically unreliable")
            if err > 1e-4:
                return world, dict(rec, admissibility="A4", reason="numerical error unresolved")
    except (ValueError, FloatingPointError) as exc:
        return truth, dict(rec, admissibility="A4", reason=f"check failed: {exc}")
    return world, dict(rec, admissibility="A3", reason="admissible under background constraints",
                       world=family)


def app_mutations(mutations, app):
    """Apparatus- and solver-level mutations for the field worlds (W1, W3)."""
    out = {}
    for name, v in mutations:
        if name == "slit-asymmetry":
            out["slit_widths"] = [app["slit_um"]*(1+v), app["slit_um"]*(1-v)] + \
                [app["slit_um"]]*(app["slits"]-2)
        elif name == "aperture-displacement":
            out["slit_offsets"] = [0., v] + [0.]*(app["slits"]-2)
        elif name == "detector-tilt":
            out["tilt_rad"] = v
        elif name == "partial-obstruction":
            out["amplitudes"] = [1., v] + [1.]*(app["slits"]-2)
        elif name == "spectral-bandwidth":
            out["bandwidth_nm"] = v
        elif name == "phase-jitter":
            out["phase_jitter_rad"] = v
        elif name == "quadrature-order":
            out["quadrature"] = (1, int(v))
        elif name == "single-precision" and v:
            out["float32"] = True
        elif name == "unit-error-wavelength":
            out["lam_factor"] = v
    return {k: v for k, v in out.items() if k not in ("slit_widths", "slit_offsets", "amplitudes")
            or app["slits"] >= 2}
