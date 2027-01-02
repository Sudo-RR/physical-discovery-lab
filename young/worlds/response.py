"""W3: generalised two-beam response (adversarial spec §13.4).

    I = Σ_j I_j + Σ_{j<k} 2 κ sqrt(I_j I_k) cos(δ_jk (1 + ε) + φ)

with per-slit intensities I_j from W1's own single-slit Fresnel integral,
δ_jk = 2π (c_k − c_j) x / (λL), interference strength κ in [−1, 1], phase
displacement φ and a relative change ε of the phase–distance relation.
|κ| ≤ 1 keeps intensity non-negative by Cauchy–Schwarz, checked directly at
every point. This is a candidate simulated behaviour, not a claim about nature.
"""
import numpy as np

from worlds.fresnel import centres, slit_field

FORMULATION = "generalised cross-term response on independent Fresnel envelopes"


def intensity(physics, app, x):
    x = np.asarray(x, float)
    if physics["response"] == "null":
        return np.zeros_like(x)
    kappa, phi, eps = physics.get("kappa", 1.), physics.get("phi", 0.), physics.get("eps", 0.)
    if not -1 <= kappa <= 1:
        raise ValueError("|kappa| > 1 violates non-negativity")
    lam_l = app["wavelength_nm"]*app["distance_mm"]
    norm = (app["slits"]*app["slit_um"])**2/lam_l
    c = centres(app)
    widths = app.get("slit_widths") or [app["slit_um"]]*len(c)
    amps = app.get("amplitudes") or [1.]*len(c)
    single = [np.abs(amp*slit_field(app, x, cj, width=wd))**2/norm
              for cj, wd, amp in zip(c, widths, amps)]
    out = sum(single)
    for j in range(len(c)):
        for k in range(j+1, len(c)):
            delta = 2*np.pi*(c[k]-c[j])*x/lam_l
            out = out + 2*kappa*np.sqrt(single[j]*single[k])*np.cos(delta*(1+eps) + phi)
    if np.any(out < -1e-12):
        raise ValueError("negative intensity")
    return np.maximum(out, 0.)
