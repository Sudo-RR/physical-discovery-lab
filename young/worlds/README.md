# Hidden world families (adversarial spec PR 5)

`benchmarks/world.py` is the instrument shell. It validates, admits, integrates
pixels and applies noise. The optical law comes from the hidden `truth["world"]`
family, which the agent never sees.

| Family | Module | Law | Shares scientist code | Classification |
|---|---|---|---|---|
| W0 | `analytical.py` | Fraunhofer closed form | yes (`fast_analytical.parts`, `jones`, `design_of`) | I0, self-consistency only |
| W1 | `fresnel.py` | 1-D Fresnel–Kirchhoff integral, Jones paths, phase-ensemble coherence | no (numpy only) | I1 + I2 |
| W2 | `transport.py` | incoherent particle transport with a Gaussian angular spread, Malus attenuation | no | I1, alternative law |
| W3 | `response.py` | generalised cross term: κ, phase φ, phase–distance change ε | no (uses W1's single-slit integral) | I1, alternative law |

The classifications come from `independence.auditor.classify`: an import scan plus
each module's declared `FORMULATION`.

**Numerical acceptance** (`test_worlds.py`). References are computed in the test from
closed forms:

- far-field agreement with the closed form;
- Gauss–Legendre convergence below 1e-9;
- dimensionless scaling;
- power conservation (∫I dx = aperture width) whatever the coherence;
- the geometric near-field shadow;
- V = 0 and crossed marks remove the cross term, and the analyser restores it;
- W2 has no fringes;
- W3 stays non-negative for |κ| ≤ 1 and equals W1 in the far field for κ = V.

**Limits.**

- W1 and W3 still assume scalar wave propagation. W1 is evidence only about the
  Fraunhofer approximation, not about wave optics itself.
- W1 implements only the coherent-wave (Jones) response. The blind and erase
  responses exist only in W0.
- W3 ignores polarising elements except through its envelopes.
- No world here is empirical evidence, and none is classified I4.

**Development scenarios** (seeds 0–7, noisy backend; not yet in any frozen protocol):

- **X1 (W1):** 8/8 correct.
- **X2 (W2):** 6 correct and 2 search exhausted. No fringes were ever claimed.
- **X3 (W3):** 2 correct and 1 wrong (κ = −0.15, φ = 0.79 read as V ≈ 0). Two in-family truths
  (κ = 0.34 and 0.63) were rejected outright, probably approximation mismatch with
  the agent's Fraunhofer models, and 3 runs abstained.

X3 scoring counts only rejection as correct out of family and ignores
detectability. It is provisional until the falsification framework (spec PR 6)
separates approximation failure and non-identifiability.
