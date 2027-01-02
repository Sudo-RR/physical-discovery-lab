# Experimental independence (spec PRs 1–2)

**`registry.py`** holds the hypotheses and their assumptions.

- Each `HypothesisSpec` carries the fields listed in spec §5.2. Each `Assumption` has one of nine classifications.
- `ydse()` registers H0–H6 from spec §13.3 with the assumptions in §5.4, and links them to Lean declarations in `theories/Models.lean`.
- Exactly one assumption is the **target**: coherent superposition. `background()`, the only set an admissibility gate may use, never contains it.

**`graph.py`** builds a typed, time-indexed dependency graph. It has the 18 node types and 10 edge types of §6.2, and every edge carries a source and evidence.

- `structure()` scans imports (including attribute use through module aliases) to find which code implements the hidden world and which implements the scientist's predictions.
- `build()` adds the runtime flow from a journal: hypotheses, designs, guard decisions, observations, probes, posteriors, and the evaluator's disclosure.

**`auditor.py`** detects the prohibited patterns of §6.3:

- **A:** hidden truth reaches the scientist other than through an observation.
- **B:** anything other than public inputs feeds a mutation proposal.
- **C:** the target hypothesis configures or implements the apparatus or world.
- **D:** the target hypothesis is used as an admissibility constraint.
- **E:** evaluator labels reach design or conclusions.
- **F:** expectations select or delete acquired observations.
- **G:** a frozen rule is retuned on the held-out results it scores.
- **T:** information flows backwards in time.

Prediction-driven design and observation(t) → inference(t+1) are accepted as legitimate.

It also assigns classifications. **I0** means one implementation produces both the world and the predictions. I1–I3 follow §6.6. No synthetic run can be I4.

**`controls.py`** holds one deliberately contaminated graph per pattern, plus the clean skeleton. These are negative controls, not experiments.

**`report.py`** audits every investigation in a replay trace:

```sh
python -m independence.report benchmarks/replay_trace.json
```

**Current finding.** All 20 replayed investigations are free of prohibited flows, and all are **I0**. The world (`benchmarks/world.py`) and the scientist (`agents/theories.py`, `agents/inference.py`) share `backends.fast_analytical.parts`, `jones` and `agents.manifest.design_of`. Every existing benchmark result is therefore a self-consistency test, not independent evidence for the optical law. That is the experimental circularity of spec §2.1. The independent worlds W1–W3 (spec PR 5) are the planned remedy.

**Limits.**

- The graph is as complete as the journal and the import scan make it. Dynamic imports or data passed through files would not appear.
- The rules are explicit policies, not a proof that no bias exists. The formal version of the policy is obligation LA-05 (spec PR 7), not done yet.
