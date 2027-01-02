"""Numerical acceptance of the independent worlds (adversarial spec §21.4).
Reference values are computed here from closed forms, not from backends/."""
import ast
import unittest
import numpy as np
from worlds import fresnel, response, transport

APP = dict(slits=2, slit_um=40., separation_um=150., wavelength_nm=532., distance_mm=990.,
           tag_deg=None, analyser_deg=None)
WAVE = dict(response="jones", envelope=True, visibility=1.)


def closed_form(app, x, v):
    k = np.pi*np.asarray(x)/(app["wavelength_nm"]*app["distance_mm"])
    z = app["slit_um"]*k
    env = np.where(z == 0, 1., np.sin(z)/np.where(z == 0, 1, z))**2
    return env*(1 + v*np.cos(2*app["separation_um"]*k))/2


class Fresnel(unittest.TestCase):
    def test_far_field_limit(self):
        far = dict(APP, distance_mm=20000.)
        x = np.linspace(-60000, 60000, 121)
        for v in (1., .4, 0.):
            got = fresnel.intensity(dict(WAVE, visibility=v), far, x)
            np.testing.assert_allclose(got, closed_form(far, x, v), atol=2e-3)

    def test_quadrature_convergence(self):
        x = np.linspace(-20000, 20000, 81)
        a = fresnel.intensity(WAVE, APP, x)
        b = fresnel.intensity(WAVE, APP, x, panels=16, order=96)
        self.assertLess(np.max(abs(a-b)), 1e-9)

    def test_scaling_is_dimensionless(self):
        s = 1.7
        scaled = dict(APP, slit_um=APP["slit_um"]*s, separation_um=APP["separation_um"]*s,
                      distance_mm=APP["distance_mm"]*s*s)
        x = np.linspace(-15000, 15000, 31)
        np.testing.assert_allclose(fresnel.intensity(WAVE, APP, x),
                                   fresnel.intensity(WAVE, scaled, x*s), atol=1e-9)

    def test_power_conservation_independent_of_interference(self):
        # Fresnel propagation is unitary: the integrated intensity equals the
        # aperture width whatever the coherence, a check not based on fringes.
        near = dict(APP, distance_mm=400.)
        x = np.linspace(-40000, 40000, 40001)
        dx = x[1]-x[0]
        lam_l = near["wavelength_nm"]*near["distance_mm"]
        for v in (1., 0.):
            total = np.sum(fresnel.intensity(dict(WAVE, visibility=v), near, x))*dx
            total *= (2*near["slit_um"])**2/lam_l
            self.assertAlmostEqual(total/(2*near["slit_um"]), 1, delta=.02)

    def test_near_field_shadow(self):
        wide = dict(APP, slits=1, slit_um=3000., distance_mm=100.)
        f = wide["slit_um"]**2/(wide["wavelength_nm"]*wide["distance_mm"])
        centre = fresnel.intensity(WAVE, wide, np.array([0.]))[0]*f
        self.assertAlmostEqual(centre, 1, delta=.15)  # geometric shadow, Fresnel ripple

    def test_incoherent_and_crossed_marks_remove_the_cross_term(self):
        x = np.linspace(-20000, 20000, 81)
        single = sum(fresnel.intensity(WAVE, dict(APP, slits=1), x - c)
                     for c in (-75., 75.))/4
        np.testing.assert_allclose(fresnel.intensity(dict(WAVE, visibility=0.), APP, x),
                                   single, atol=1e-9)
        crossed = dict(APP, tag_deg=90)
        got = fresnel.intensity(WAVE, crossed, x)
        np.testing.assert_allclose(got, single/2, atol=1e-9)
        restored = fresnel.intensity(WAVE, dict(crossed, analyser_deg=45), x)
        self.assertGreater(np.ptp(restored/np.maximum(single, 1e-12)), .4)  # fringes return


class Alternatives(unittest.TestCase):
    def test_transport_has_no_fringes(self):
        x = np.linspace(-30000, 30000, 601)
        y = transport.intensity(dict(response="ballistic", spread_rad=.03), APP, x)
        self.assertTrue(np.all(y > 0))
        curvature = np.diff(np.sign(np.diff(y)))
        self.assertLessEqual(np.count_nonzero(curvature), 1)  # one smooth hump

    def test_response_family(self):
        far = dict(APP, distance_mm=20000.)
        x = np.linspace(-40000, 40000, 81)
        np.testing.assert_allclose(response.intensity(dict(response="jones", kappa=.6), far, x),
                                   fresnel.intensity(dict(WAVE, visibility=.6), far, x),
                                   atol=1e-9)
        rng = np.random.default_rng(0)
        for _ in range(20):
            p = dict(response="jones", kappa=rng.uniform(-1, 1), phi=rng.uniform(0, np.pi),
                     eps=rng.uniform(-.1, .1))
            self.assertTrue(np.all(response.intensity(p, APP, x) >= 0))
        with self.assertRaises(ValueError):
            response.intensity(dict(response="jones", kappa=1.5), APP, x)

    def test_independent_worlds_import_no_scientist_code(self):
        from pathlib import Path
        here = Path(__file__).resolve().parent/"worlds"
        for name in ("fresnel.py", "transport.py", "response.py"):
            tree = ast.parse((here/name).read_text())
            mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
                {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
            self.assertFalse({m for m in mods if m and m.split(".")[0] in
                              ("agents", "backends", "models", "benchmarks")}, name)
