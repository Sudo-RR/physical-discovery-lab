# Falsification semantics and decisions (adversarial spec PR 6)

## The test

**Profiled composite test** (`decision.statistic`):

    T = min over θ ∈ Θ_H, binning b, flux A ≥ 0, dark δ of max_j |z_j|

- Censored pixels count only when the model predicts them below the ceiling.
- With c set by 2n(1 − Φ(c)) = α, the union bound gives sup over θ of P_θ(T > c) ≤ α. This is conservative.
- **Preregistered terminal rule:** one decision per hypothesis at the end of an investigation, α = 0.05.
- **Declared approximations:** θ is a finite grid, and σ is the plug-in Gaussian noise model.
- A posterior probability is never used as evidence of falsification.

## Deciding the outcome

Steps for the target hypothesis (coherent superposition, spec §13.3 H1), in order:

1. **INDEPENDENCE_COMPROMISED** if the investigation graph (`independence.auditor`) shows a prohibited flow.
2. **INCONCLUSIVE** if there is no signal data, or the fitted signal is below 3 sd (non-identifiable, e.g. a blocked source).
3. **APPARATUS_INVALID** if more than half the pixels are saturated.
4. **NUMERICAL_FAILURE** if the scientist's own prediction changes under 4× finer pixel integration.
5. **NOT_FALSIFIED** if H1 passes. This is not evidence that H1 is true.
6. **AUXILIARY_ASSUMPTION_FAILURE** if H1 fails but relaxing an assumption that is *not independently characterised* rescues the fit:
   - source coherence (H2);
   - an unknown detector offset (±400 µm);
   - uniform background light.

   The slit geometry comes from the manifest, so it is characterised and never relaxed. Dropping the envelope as well as coherence would turn the target into the particle rival, a vacuous rescue. When the coherence rescue fits V < 0.05, `target_tested` is false: no interference term was seen, so superposition itself was not tested (spec §17.4).
7. **APPROXIMATION_FAILURE** if the Fraunhofer form fails but Fresnel propagation fits.
8. **FALSIFIED_CONDITIONAL_MODEL** if every relaxation fails but some rival survives. If no rival survives either, the outcome is **ALL_MODELS_REJECTED**.

Each assessment carries a §15.8 **witness**. Among other things it records the raw-observation hash, the manifest hash, the statistic and threshold, the independence classification, the alternative explanations tried, and its scope: "the stated conditional model … not a statement about nature".

## Evaluator-side labels

`run_full_demo.compatibility(truth)` labels each hidden world:

- **compatible:** a Jones wave, any visibility, detector faults;
- **incompatible:** ballistic, transport, or a cross term with a phase, κ < 0 or ε;
- **non-identifiable:** null, or nearly no flux;
- **auxiliary-violated:** point slits despite the declared width, detector-offset mutations;
- **approximate:** W3 in-family, which equals superposition only in the far field.

## Tests (`test_falsification.py`)

- the cutoff equation;
- **observed false rejection ≤ α on 120 compatible draws**;
- profiling (V = 0.437 data reject V = 1 but not free V);
- each outcome class, including detector offset → auxiliary failure and the vacuous-rescue guard;
- the witness completeness and its hash binding to the raw data.

## Development table (seeds 0–7, noisy; 9 scenarios, 72 runs)

| Hidden label | Outcomes |
|---|---|
| compatible (33) | 11 NOT_FALSIFIED, 21 auxiliary failure (coherence), **1 ALL_MODELS_REJECTED (false falsification, 3%)** |
| incompatible (27) | 20 ALL_MODELS_REJECTED, 6 FALSIFIED, **1 auxiliary rescue (miss)** |
| non-identifiable (8) | 8 INCONCLUSIVE |
| auxiliary-violated (2) | 2 FALSIFIED (correct as a conditional claim under known geometry) |
| approximate (2) | 2 ALL_MODELS_REJECTED |

These are development numbers. The frozen campaign is spec PR 8.

## Limits

- The union-bound test is conservative, so it has low power for subtle deviations.
- Sequential looks are not tested: only the terminal decision is made.
- The relaxation set is finite and hand-declared. A rescue by an untested relaxation stays possible, which is the Duhem–Quine limit.
