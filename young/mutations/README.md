# Blind experimental mutations (adversarial spec PRs 3–4)

- **`catalogue.py`:** 29 public operators. Each has a component, a kind and a public domain.
  - **Physical:** geometry (slit asymmetry, aperture and detector displacement, tilt, obstruction), source (bandwidth, phase jitter, intensity) and propagation law (incoherent transport, cross-term strength κ, phase displacement φ, phase–distance ε).
  - **Numerical:** quadrature order, single precision.
  - **Instrumental:** gain, dark, saturation, nonlinearity, dead pixels, sensitivity gradient, binning, calibration drift.
  - **Environmental:** vibration, background light, alignment drift.
  - **Implementation faults:** wavelength unit error, coordinate sign error, wrong clipping, double dark subtraction.
- **`proposal.py`:** `propose(PublicInputs)` is the only generator. It takes a capabilities digest, the committed catalogue digest, a seed and a count, and nothing else. It refuses any other argument type and a tampered catalogue. Proposals cannot carry outcome fields. The module imports nothing from the evaluator or the scientist.
- **`executor.py`** (evaluator side): applies one proposal to a *deep copy* of the hidden world and makes exactly one decision, with no resampling:
  - A0: malformed.
  - A1: not available in this world family, or violates finite non-negative intensity.
  - A2: numerical error above 1e-3 against the reference quadrature.
  - A3: admissible.
  - A4: unresolved.
  - F: implementation-fault control, kept out of the evidence population.

  Admissibility never asks whether fringes appear, so alternative laws are admitted (spec §3.5).
- **`campaign.py`:**
  - A content-addressed commitment: catalogue, operators, capabilities, executor hash, world-selection procedure and rules.
  - The §9.2 lifecycle, with a check that the baseline world is unchanged.
  - A restoration check over the hashes of the worlds, the manifest and instrument code, the protocol, all Rust crates and all Lean sources.
- **`benchmarks/world.py`** applies the mutations: apparatus and solver changes through W1/W3, detector, environment and fault changes in the readout pipeline.

**Tests** (`test_mutations.py`):

- blindness: identical proposals across paired hidden worlds, including a different law;
- the proposer accepts public inputs only and has no evaluator imports;
- a truth-aware proposer (B10) is detected as pattern B;
- A0–A4 and F classes;
- the input world is never modified;
- admissibility does not require fringes;
- a committed campaign restores its baseline and refuses a tampered commitment;
- every operator executes through the instrument guard.

**Development campaign** (X1 Fresnel world, seeds 0–7, two blind mutations each):

- Restored: yes.
- All 16 proposals were A3.
- Outcomes: 4 correct, 2 all rejected (slit obstruction, one also with a 147 µm detector offset), 2 search exhausted.
- Scoring mutated worlds needs the falsification semantics of spec PR 6. For example, a 4.7% phase–distance change whose fit stays adequate is "not falsified", not "correct".

**Limits.**

- Blindness rests on the proposer's interface and import boundary, not on an OS boundary.
- The formal statement is LA-06 (spec PR 7).
- W0 supports only detector, environment, fault and law-switch mutations.
