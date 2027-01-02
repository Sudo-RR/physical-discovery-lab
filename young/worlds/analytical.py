"""W0: the original analytical simulator. Self-consistency baseline only.

It shares backends.fast_analytical with the scientist, so any result it yields
is classified I0 and is not independent evidence for its own optical law.
"""
from dataclasses import replace

import numpy as np

from agents import manifest as eac
from backends.fast_analytical import jones, parts

FORMULATION = "Fraunhofer closed form (shared with the scientist)"


def intensity(physics, apparatus, x):
    design = eac.design_of(apparatus["manifest"], binning=apparatus["binning"])
    design = replace(design, bench=replace(design.bench, distance_mm=apparatus["distance_mm"]))
    if physics["response"] == "null":
        return np.zeros_like(x)
    if physics["response"] == "ballistic":
        return np.full_like(x, .5*np.sum(jones(design)**2)/design.bench.slits)
    point = not physics["envelope"]
    phase = physics.get("phase", 0.)
    coherent, independent = parts(design, x, point=point, phase=phase)
    tagged = len(set(design.tags_deg)) > 1
    if physics["response"] == "blind" and tagged:
        coherent, independent = parts(replace(design, tags_deg=()), x, point=point, phase=phase)
    if physics["response"] == "erase" and tagged:
        coherent = independent
    v = physics["visibility"]
    return v*coherent + (1-v)*independent
