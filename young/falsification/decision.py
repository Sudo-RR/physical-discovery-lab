"""Falsification semantics and decision engine (adversarial spec §15-16).

Test. For a composite hypothesis H with parameter domain Θ_H (its grid, pixel
binning, flux scale A >= 0 and dark excess δ), the statistic is

    T(D) = min over (θ, b) in Θ_H of  max_j |z_j(θ, b, Â, δ̂)|

where z are standardised residuals (censored pixels count only when the model
puts them below the ceiling), and Â, δ̂ are weighted least-squares fits. At the
true parameters, max |z| exceeds c with probability at most α by the union bound
(Gaussian noise), and T is at most that value. So

    sup over θ of P_θ(T > c) <= α,   with c chosen so that 2 n (1 − Φ(c)) = α.

The test is conservative and preregistered terminal: one decision per hypothesis
at the end of an investigation, at α = 0.05. Two approximations are declared:
θ is a finite grid (true parameters between grid points may inflate T slightly),
and σ is the plug-in noise model. A posterior probability is never used as
evidence of falsification (§15.6).
"""
from dataclasses import dataclass, replace
import hashlib
import json
from math import erfc, sqrt

import numpy as np

from agents.inference import BINNING, ceiling, noise_sd, signal_basis
from agents.theories import Named, Unsupported

ALPHA = .05
MIN_SNR = 3.   # below this fitted-signal significance the data cannot test anything


def cutoff(n, alpha=ALPHA):
    """c with 2 n (1 - Φ(c)) = alpha (bisection on erfc)."""
    lo, hi = 0., 40.
    for _ in range(200):
        mid = (lo + hi)/2
        if n*erfc(mid/sqrt(2)) > alpha:
            lo = mid
        else:
            hi = mid
    return hi


# ---------------------------------------------------------------- relaxed variants
@dataclass(frozen=True)
class Shifted:
    """Auxiliary relaxation: an unknown detector offset x0 (µm)."""
    theory: object
    x0: float
    kind = "named"

    @property
    def grid(self):
        return self.theory.grid

    @property
    def params(self):
        return self.theory.params

    def supports(self, design):
        return self.theory.supports(design)

    def basis(self, design, x):
        return self.theory.basis(design, np.asarray(x) + self.x0)


@dataclass(frozen=True)
class Background:
    """Auxiliary relaxation: an unmodelled uniform background (stray light)."""
    theory: object
    kind = "named"

    @property
    def params(self):
        return self.theory.params + ("background",)

    @property
    def grid(self):
        g = self.theory.grid
        levels = np.linspace(0, .5, 11)
        return np.array([list(a) + [b] for a in g for b in levels])

    def supports(self, design):
        return self.theory.supports(design)

    def basis(self, design, x):
        b, c = self.theory.basis(design, x)
        rows = np.concatenate([b, np.ones((1,) + b.shape[1:])])
        levels = np.linspace(0, .5, 11)
        coef = np.array([list(ci) + [lv] for ci in c for lv in levels])
        return rows, coef


@dataclass(frozen=True)
class Fresnel:
    """Approximation relaxation: the same physics without the Fraunhofer form."""
    theory: Named
    kind = "named"

    @property
    def grid(self):
        return self.theory.grid

    @property
    def params(self):
        return self.theory.params

    def supports(self, design):
        return True

    def basis(self, design, x):
        from backends.fast_analytical import parts
        coherent, independent = parts(replace(design, propagation="fresnel"), x)
        v = self.theory.grid[:, 0] if self.theory.params else np.ones(1)
        return np.stack([coherent, independent]), np.stack([v, 1-v], axis=1)


# ---------------------------------------------------------------- statistic
def statistic(theory, batches, caps=None):
    """Profile statistic T and the number of pixels it is taken over."""
    from agents.manifest import CAPABILITIES
    caps = caps or CAPABILITIES
    top = ceiling(caps)
    y = np.concatenate([b.y for b in batches])
    h = np.concatenate([b.h for b in batches])
    c0 = np.concatenate([b.c0 for b in batches])
    free = np.concatenate([b.keep for b in batches])
    sd = noise_sd(np.where(free, y, top), caps)
    best, detail = np.inf, None
    for binning in BINNING:
        rows, coef = [], None
        try:
            for b in batches:
                if b.open:
                    basis, coef = signal_basis(theory, b.designs[binning], b.x, caps)
                    rows.append(basis)
                else:
                    rows.append(None)
        except Unsupported:
            continue
        if coef is None:
            coef = np.ones((len(theory.grid), 1))
        m = coef.shape[1]
        basis = np.concatenate([np.zeros((m, len(b.y))) if r is None else r
                                for r, b in zip(rows, batches)], axis=1)
        g = coef @ basis                                   # (G, N)
        w = np.where(free, 1/sd**2, 0.)
        # Weighted least squares for (A, δ) per θ, A clipped at zero.
        u = y - c0
        s_gg, s_gh, s_hh = (w*g*g).sum(1), (w*g*h).sum(1), (w*h*h).sum()
        s_gu, s_hu = (w*g*u).sum(1), (w*h*u).sum()
        det = s_gg*s_hh - s_gh**2
        ok = det > 1e-12*np.maximum(s_gg*s_hh, 1e-300)
        a = np.where(ok, (s_hh*s_gu - s_gh*s_hu)/np.where(ok, det, 1), 0.)
        a = np.maximum(a, 0.)
        d = (s_hu - s_gh*a)/max(s_hh, 1e-300)
        mu = c0 + a[:, None]*g + d[:, None]*h
        z = np.where(free, np.abs(y - mu)/sd, np.maximum(0., (top - mu)/sd))
        t = z.max(1)
        t = np.where((g >= -1e-9).all(1), t, np.inf)
        j = int(np.argmin(t))
        if t[j] < best:
            a_sd = 1/np.sqrt(max(s_gg[j], 1e-300))
            best, detail = float(t[j]), dict(theta=theory.grid[j].tolist(), binning=binning,
                                            amplitude=float(a[j]), amplitude_sd=float(a_sd),
                                            dark_excess=float(d[j]))
    return best, len(y), detail


def decide(theory, batches):
    t, n, detail = statistic(theory, batches)
    c = cutoff(n)
    return dict(statistic=t, threshold=c, n=n, rejected=bool(t > c), alpha=ALPHA,
                best_fit=detail)


# ---------------------------------------------------------------- outcomes
OUTCOMES = ("FALSIFIED_CONDITIONAL_MODEL", "NOT_FALSIFIED", "INCONCLUSIVE",
            "AUXILIARY_ASSUMPTION_FAILURE", "APPROXIMATION_FAILURE", "APPARATUS_INVALID",
            "NUMERICAL_FAILURE", "ALL_MODELS_REJECTED", "INDEPENDENCE_COMPROMISED")

TARGET = [Named("H1 coherent superposition", "jones", True, False)]
# Only assumptions that are not independently characterised may be relaxed.
# The slit geometry comes from the admitted manifest (characterised), so the
# envelope is never dropped: dropping both envelope and coherence would turn
# the target into the independent-particle rival, a vacuous rescue.
CHARACTERISED = ("geometry-known",)
AUXILIARY = dict(coherence=[Named("H2 partial coherence", "jones", True, True)])


def assess(batches, rivals=(), independence=None, offsets=range(-400, 401, 50)):
    """Outcome for the target hypothesis (coherent superposition) and a witness."""
    obs = [b for b in batches if b.open]
    record = dict(target="superposition", decisions={})
    if independence and independence.get("compromised"):
        return dict(record, outcome="INDEPENDENCE_COMPROMISED",
                    reason="prohibited dependency in the investigation graph")
    if not obs:
        return dict(record, outcome="INCONCLUSIVE", reason="no acquired signal data")
    censored = sum((~b.keep).sum() for b in obs)
    total = sum(len(b.y) for b in obs)
    if censored > .5*total:
        return dict(record, outcome="APPARATUS_INVALID",
                    reason=f"{censored}/{total} pixels saturated")
    # Numerical validity of the scientist's own predictions (integration refinement).
    if not _converged(TARGET[0], obs[-1]):
        return dict(record, outcome="NUMERICAL_FAILURE",
                    reason="prediction changes under refined pixel integration")
    tests = {"H1": decide(TARGET[0], batches)}
    record["decisions"] = tests
    fit = tests["H1"]["best_fit"] or {}
    if fit.get("amplitude", 0) < MIN_SNR*fit.get("amplitude_sd", np.inf) and \
            all(decide(r, batches)["rejected"] is False for r in AUXILIARY["coherence"]):
        return dict(record, outcome="INCONCLUSIVE",
                    reason="no significant signal: the hypotheses are not identifiable here")
    if not tests["H1"]["rejected"]:
        return dict(record, outcome="NOT_FALSIFIED",
                    reason="the observations do not meet the preregistered rejection rule; "
                           "this is not evidence that the hypothesis is true")
    # H1 rejected: which assumption fails? Relax auxiliary assumptions first.
    for name, variants in AUXILIARY.items():
        for v in variants:
            tests[name] = decide(v, batches)
            if not tests[name]["rejected"]:
                theta = (tests[name]["best_fit"] or {}).get("theta") or [1.]
                tested = theta[0] >= .05
                return dict(record, outcome="AUXILIARY_ASSUMPTION_FAILURE", failed=name,
                            target_tested=tested,
                            reason=(f"rejected as stated, compatible once '{name}' is relaxed"
                                    + ("" if tested else "; no interference term was "
                                       "observed, so the target itself was not tested")))
    base = AUXILIARY["coherence"][0]
    for label, variant in [("detector-offset", Shifted(base, float(x0))) for x0 in offsets] + \
            [("background", Background(base))]:
        r = decide(variant, batches)
        if not r["rejected"]:
            tests[label] = r
            return dict(record, outcome="AUXILIARY_ASSUMPTION_FAILURE", failed=label,
                        reason=f"compatible once the {label} assumption is relaxed")
    try:
        tests["fresnel"] = decide(Fresnel(base), batches)
        if not tests["fresnel"]["rejected"]:
            return dict(record, outcome="APPROXIMATION_FAILURE",
                        reason="Fraunhofer form rejected; Fresnel propagation compatible")
    except (Unsupported, ValueError):
        pass
    survivors = [r for r in rivals if not decide(r, batches)["rejected"]]
    outcome = "FALSIFIED_CONDITIONAL_MODEL" if survivors or not rivals else "ALL_MODELS_REJECTED"
    return dict(record, outcome=outcome,
                reason="coherent superposition rejected with every tested relaxation",
                surviving_rivals=[getattr(r, "formula", str(r)) for r in survivors])


def _converged(theory, batch, tol=1e-2):
    d = batch.designs[1]
    fine = replace(d, sensor=replace(d.sensor, integration_samples=min(
        4*d.sensor.integration_samples, 4096)))
    try:
        a = signal_basis(theory, d, batch.x)[0]
        b = signal_basis(theory, fine, batch.x)[0]
    except Unsupported:
        return True
    return float(np.max(abs(a - b))) <= tol*max(float(np.max(abs(b))), 1e-9)


def witness(assessment, batches, manifests, independence, decision_rule="falsification/1"):
    """Structured falsification witness (spec §15.8). Evidence under stated
    conditions, not a proof that a physical law is false."""
    raw = hashlib.sha256(json.dumps([b.y.tolist() for b in batches]).encode()).hexdigest()
    h1 = assessment.get("decisions", {}).get("H1", {})
    return dict(
        hypothesis_id="H1", tested_assumptions=["superposition", "coherent-source",
                                                "detector-characterised", "scalar", "paraxial",
                                                "fraunhofer"],
        experiment_manifest=hashlib.sha256(json.dumps(manifests, sort_keys=True).encode())
        .hexdigest(),
        admitted_parameter_domain=dict(visibility=[0, 1], binning=list(BINNING),
                                       amplitude=">= 0", dark_excess="free"),
        raw_observation_hash=raw, calibration_evidence=[len(b.y) for b in batches if not b.open],
        independence_classification=(independence or {}).get("classification"),
        test_statistic=h1.get("statistic"), rejection_threshold=h1.get("threshold"),
        uncertainty=dict(alpha=ALPHA, approximations=["finite θ grid", "plug-in Gaussian σ"]),
        alternative_explanations=[k for k in assessment.get("decisions", {}) if k != "H1"],
        decision_rule_version=decision_rule, outcome=assessment["outcome"],
        conclusion_scope="the stated conditional model, under the listed assumptions, in this "
                         "simulated apparatus; not a statement about nature")
