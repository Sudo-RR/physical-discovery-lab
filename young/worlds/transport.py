"""W2: incoherent intensity transport without any field interference.

Every aperture point emits independent particles with a Gaussian angular
spread of hidden width sigma (radians). Detector intensity is the sum over
slits of the aperture convolved with that spread. Ideal polarisers attenuate
by Malus's law and never create interference. Normalised to 0.5 on axis for
a narrow aperture, matching the public independent-particle convention.
"""
import numpy as np

from worlds.fresnel import jones_rows

FORMULATION = "geometric particle transport with Gaussian angular spread (no fields)"


def intensity(physics, app, x):
    x = np.asarray(x, float)
    if physics["response"] == "null":
        return np.zeros_like(x)
    sigma = physics.get("spread_rad", .05)
    L = app["distance_mm"]*1000.
    n = app["slits"]
    t, w = np.polynomial.legendre.leggauss(32)
    out = np.zeros_like(x)
    for j in range(n):
        c = (j - (n-1)/2)*app["separation_um"]
        xi = c + app["slit_um"]/2*t
        out = out + (np.exp(-.5*((x[..., None] - xi)/(L*sigma))**2) @ (w/2))
    # Ideal polarisers attenuate each path (Malus); they never create interference.
    through = float(np.mean(np.sum(jones_rows(app)**2, axis=1)))
    return .5*through*out/n
