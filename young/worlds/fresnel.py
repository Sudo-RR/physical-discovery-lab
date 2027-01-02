"""W1: independent scalar Fresnel–Kirchhoff propagation (numpy only).

Written without any scientist code. For each slit the 1-D Fresnel integral
    E_j(x) = (λL)^(-1/2) ∫_slit exp(iπ (x−ξ)² / (λL)) dξ
is evaluated by composite Gauss–Legendre quadrature, so near-field structure
is retained (no Fraunhofer approximation). Each path carries a Jones vector
(incident linear 45°, ideal polarisers). Partial coherence is an ensemble over
uniformly spaced relative phases mixed with a coherent fraction. Intensity is
divided by (N a)² / (λL), the coherent on-axis far-field peak, the public
normalisation convention.
"""
import numpy as np

FORMULATION = "Fresnel–Kirchhoff 1-D scalar integral with Gauss–Legendre quadrature"
ORDER = 48        # nodes per panel
PANELS = 8        # panels per slit


def centres(app):
    n = app["slits"]
    c = (np.arange(n) - (n-1)/2)*app["separation_um"]
    return c + np.asarray(app.get("slit_offsets", np.zeros(n)), float)


def lam_l(app, x=0.):
    """λL in µm², with an optional detector tilt adding path length x·sin(tilt)."""
    lam = app["wavelength_nm"]*app.get("lam_factor", 1.)
    length = app["distance_mm"]*1000. + np.asarray(x)*np.sin(app.get("tilt_rad", 0.))
    return lam*1e-3*length


def slit_field(app, x, centre, panels=PANELS, order=ORDER, width=None):
    """Complex scalar field of one slit at x (µm), before normalisation."""
    panels, order = app.get("quadrature", (panels, order))
    x = np.asarray(x, float)*np.cos(app.get("tilt_rad", 0.))
    ll = lam_l(app, x)
    if np.ndim(ll):
        ll = ll[..., None]
    a = app["slit_um"] if width is None else width
    t, w = np.polynomial.legendre.leggauss(order)
    edges = np.linspace(-a/2, a/2, panels+1)
    field = np.zeros(np.shape(x), complex)
    dtype = np.complex64 if app.get("float32") else complex
    for lo, hi in zip(edges[:-1], edges[1:]):
        xi = centre + (lo+hi)/2 + (hi-lo)/2*t
        phase = np.pi*(x[..., None] - xi)**2/ll
        field = field + (np.exp(1j*phase).astype(dtype) @ (w*(hi-lo)/2).astype(dtype))
    return field/np.sqrt(np.squeeze(ll, -1) if np.ndim(ll) else ll)


def jones_rows(app):
    n = app["slits"]
    f = np.tile(np.array([1., 1.])/np.sqrt(2), (n, 1))
    if app["tag_deg"] is not None:
        for j in range(n):
            ang = np.radians(app["tag_deg"] if j % 2 else 0.)
            u = np.array([np.cos(ang), np.sin(ang)])
            f[j] = u*(f[j] @ u)
    if app["analyser_deg"] is not None:
        ang = np.radians(app["analyser_deg"])
        u = np.array([np.cos(ang), np.sin(ang)])
        f = np.outer(f @ u, u)
    return f


def fields(app, x, **kw):
    """Per-slit vector fields, shape (..., N, 2), normalised."""
    widths = app.get("slit_widths") or [app["slit_um"]]*app["slits"]
    amps = app.get("amplitudes") or [1.]*app["slits"]
    scalar = np.stack([amp*slit_field(app, x, c, width=wd, **kw)
                       for c, wd, amp in zip(centres(app), widths, amps)], axis=-1)
    norm = app["slits"]*app["slit_um"]/np.sqrt(app["wavelength_nm"]*app["distance_mm"])
    return scalar[..., None]*jones_rows(app)/norm


def intensity(physics, app, x, **kw):
    x = np.asarray(x, float)
    bw = app.get("bandwidth_nm", 0.)
    if bw:
        # Spectral average over a flat band of the stated width (5 lines).
        lines = app["wavelength_nm"] + bw*(np.arange(5)/4 - .5)
        return np.mean([intensity(physics, dict(app, wavelength_nm=l, bandwidth_nm=0.), x, **kw)
                        for l in lines], axis=0)
    jitter = app.get("phase_jitter_rad", 0.)
    if jitter and app["slits"] > 1:
        # Gaussian relative-phase noise on every odd path (Gauss-Hermite, 7 nodes).
        t, w = np.polynomial.hermite_e.hermegauss(7)
        w = w/w.sum()
        base = physics.get("phase", 0.)
        return sum(wk*intensity(dict(physics, phase=base + jitter*tk),
                                dict(app, phase_jitter_rad=0.), x, **kw)
                   for tk, wk in zip(t, w))
    if physics["response"] == "null":
        return np.zeros_like(x)
    if physics["response"] != "jones":
        raise ValueError("W1 implements coherent-wave physics only")
    e = fields(app, x, **kw)
    if physics.get("phase"):
        e = e*np.exp(1j*physics["phase"]*(np.arange(app["slits"]) % 2))[:, None]
    coherent = np.sum(np.abs(e.sum(axis=-2))**2, axis=-1)
    # Incoherent part: average over independent uniform phases of every path.
    n, m = app["slits"], 16
    grids = np.meshgrid(*[np.arange(m)*2*np.pi/m]*(n-1), indexing="ij")
    phases = np.stack([np.zeros(grids[0].size)] + [g.ravel() for g in grids]) if n > 1 \
        else np.zeros((1, 1))
    mixed = np.zeros_like(coherent)
    for k in range(phases.shape[1]):
        rot = np.exp(1j*phases[:, k])[:, None]
        mixed += np.sum(np.abs((e*rot).sum(axis=-2))**2, axis=-1)
    mixed /= phases.shape[1]
    v = physics["visibility"]
    return v*coherent + (1-v)*mixed
