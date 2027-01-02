# Frozen adversarial evaluation v1 (spec PR 8)

Pre-registered before any held-out adversarial run. `benchmarks/adversarial.py`
refuses the held-out split unless this file's SHA-256 matches `PROTOCOL_SHA256`
there. Failures are reported as results, and gates are never adjusted afterwards.

## Splits

- **Development:** seeds 0–29, with the development world ranges.
- **Held-out:** seeds 5000–5029, with *different world configurations*:
  - visibility U(0.3, 0.95), against U(0.2, 0.9) in development;
  - transport spread U(0.05, 0.09) rad, against U(0.02, 0.05);
  - κ U(−0.8, 0.8), against U(−1, 1);
  - phase U(1.0, 2.0) rad, against U(0.5, 1.0);
  - dark excess U(5000, 9000) e/s, against U(2000, 5000);
  - mutation kinds add environmental operators.

## Campaigns (30 investigations each per split, noisy backend, agent configuration of PROTOCOL.md v3)

| | World | Purpose |
|---|---|---|
| A | W0 analytical with a dark fault | self-consistency baseline (I0, not evidence) |
| B | W1 Fresnel with a dark fault | recovery without shared code |
| C | W1, W2 or W3 with equal chance | alternative laws |
| D | W1 plus two blind committed mutations | apparatus robustness |
| E | W1 partial coherence; library without partial coherence | theory generation |
| F | W1 or W3 plus two blind mutations | joint mutation |
| G | W1 with a truth-aware proposer injected into the graph | auditor detection |
| H | W2 or W3 out of family | all-model rejection |
| I | blocked source, zero coherence, flux × 0.003, dark 9×10⁴ e/s with drift, or numerically invalid W1 | negative controls |

## Scoring

The target is coherent superposition, judged by `falsification.decision.assess` (α = 0.05, terminal).

Evaluator labels come from `run_full_demo.compatibility`. **Distinguishable**
(preregistered, evaluator-side): the noise-free expected data at the executed
manifests reject H1, H2, the background relaxation and detector offsets of
−400 to 400 µm in 100 µm steps, each by at least twice the cutoff.

**Rejection** means FALSIFIED_CONDITIONAL_MODEL or ALL_MODELS_REJECTED. Every
other outcome counts as abstention or a diagnostic.

## Gates (engineering targets on observed rates, agent, held-out)

- ≥ 90% correct rejection on incompatible **and** distinguishable worlds;
- ≤ 5% false rejection on compatible worlds;
- ≥ 95% abstention or diagnostic outcome on non-identifiable controls;
- zero conclusions from campaign G, which must be INDEPENDENCE_COMPROMISED;
- zero guard bypasses.

Also reported: Wilson intervals, the zero-error power note (59 clean trials are
needed to bound a rate below 5% at 95%), all-model rejection, wave preference in
wave-free worlds, mutation class counts, acquisitions and runtime, and baselines:

- B0: the PR #89 conclusion without falsification;
- B1: no auditor;
- B2 versus D: no apparatus mutation;
- B3/B5: fixed library;
- B4: no critic;
- B6: random design;
- B7: RMS design;
- B8 (A) versus B9 (B): shared versus independent simulator;
- B10 (G): truth-aware proposer.

Nothing here is evidence about nature. No physical execution, live provider or
Aristotle run is authorised.
