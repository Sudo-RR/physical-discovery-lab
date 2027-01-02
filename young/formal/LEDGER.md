# Proof-to-code correspondence ledger (adversarial spec §11.4)

Evidence status vocabulary:

- **Lean-checked (abstract):** compiled in CI with only the standard axioms. It is about an abstract model, not the runtime code.
- **Rust-tested:** a reference contract exercised by tests, not proved.
- **Runtime-tested:** Python behaviour checked by tests only.
- **Pending Aristotle:** drafted in `ARISTOTLE_RUN6.md`, not submitted.

A proof about an abstract dependency graph does not show that the runtime graph is complete. A proof about a Rust function does not give whole-process non-interference. Those gaps are noted in each row.

| ID | Formal statement | Source (revision: this branch) | Function / declaration | Preconditions | Proof artefact | Trusted assumptions | Runtime integration | Status |
|---|---|---|---|---|---|---|---|---|
| LA-01 | Predicted profiles follow from declared assumptions (non-negativity, symmetry, single path) | `theories/Models.lean` | `positive_profile`, `even`, `one_path` | 0 ≤ v ≤ 1 | CI `lake env lean` | Mathlib, Physlib | `agents/theories.Named` (numerical match tested, no refinement proof) | Lean-checked (abstract) |
| LA-02 | Background assumptions alone need not entail the prediction | `theories/Independence.lean` | `target_needed` | — | CI | — | `independence/registry.background()` excludes the target (tested) | Lean-checked (abstract) |
| LA-03 | Well-typed grammar factors are dimensionless; the W3 response is non-negative for \|κ cos\| ≤ 1 | `Independence.lean`, `Models.lean` | `wellTyped_dimensionless`, `response_nonneg` | `wellTyped f` | CI | — | `agents/theories.dimension_error`, `worlds/response.py` (tested) | Lean-checked (abstract) |
| LA-04 | Limiting cases: zero cross term, perfect coherence, equal intensity, point slit, single aperture | `Models.lean` | `zero_cross_term`, `perfect_coherence`, `equal_intensity`, `narrow`, `one_path` | — | CI | — | `test_limits.py`, `test_worlds.py` | Lean-checked (abstract) |
| LA-05 | An accepted graph has no hidden→scientist walk avoiding observations | `Independence.lean` | `no_blind_leak` | `accept g` | CI | the graph is complete | `independence/auditor.audit` pattern A (tested on controls and real traces) | Lean-checked (abstract); completeness gap open |
| LA-06 | A proposer with no world argument gives equal outputs for any two worlds | `Independence.lean` | `noninterference` | — | CI (`rfl`) | the Python interface matches the type | `mutations/proposal.propose(PublicInputs)` (paired-world test, import scan) | Lean-checked (abstract); Python type boundary unproved |
| LA-07 | A counterexample with established premises refutes a universal conditional; without them it refutes nothing | `Independence.lean` | `counterexample_refutes`, `no_refutation_without_premises` | — | CI | — | `falsification/decision.assess` (the auxiliary relaxation order) | Lean-checked (abstract) |
| LA-08 | Mathematical ⇒ observational ⇒ practical ⇒ search-exhausted, and a failed search does not imply equivalence | `Independence.lean` | `math_obs`, `obs_practical`, `practical_search`, `search_not_equiv` | ε ≥ 0 | CI | — | "indistinguishable within searched domain" wording | Lean-checked (abstract) |
| RA-01 | A mutation touches only its declared components | `young_policy/src/lib.rs` | `in_scope` | — | cargo test | — | `mutations/executor.apply` (works on a deep copy) | Rust-tested; pending Aristotle |
| RA-02 | The blind proposer cannot reach evaluator state | `mutations/proposal.py` | `propose` | — | — | Python process boundary | import scan and paired-world tests | Runtime-tested |
| RA-03 | Only structurally valid, operationally admitted manifests execute | `agents/manifest.py`, `young_manifest` | `validate_manifest`, `check` | — | cargo test, unit tests | host loop | `benchmarks/world.execute` plus evaluator re-validation | Runtime-tested; Run 4/5 drafted |
| RA-04 | Mutations do not modify the baseline | `mutations/campaign.py` | `baseline_hashes`, `run` | — | — | filesystem | restoration test | Runtime-tested |
| RA-05 | No mutated experiment acquires physical authority | `young_policy/src/lib.rs` | `authorise` | — | cargo test | — | `agents/manifest.authorise_execution` (always false for physical) | Rust-tested; pending Aristotle |
| RA-06 | Raw observations are append-only | `young_policy/src/lib.rs`, `investigation.py` | `may_write_observation`, `Journal.append` | — | cargo test, journal tamper tests | hash chain pinned out of band | journal verify | Rust-tested; runtime-tested |
| RA-07 | A policy-rejected graph never gets an independent-evidence label | `young_policy/src/lib.rs` | `independent_label` | — | cargo test | graph completeness | `independence/auditor` | Rust-tested; pending Aristotle |
| RA-08 | Runtime checks never appear as formal coverage | `young_policy/src/lib.rs`, `agents/manifest.py` | `assurance` | — | cargo test, unit tests | `covered` comes only from the reviewed compiler | manifest verdicts | Rust-tested; pending Aristotle |
| RA-09 | The protocol cannot change after the investigation starts | `young_policy/src/lib.rs`, `benchmarks/run_full_demo.py` | `protocol_unchanged`, `PROTOCOL_SHA256` | — | cargo test | — | held-out runs refuse a changed `PROTOCOL.md` | Rust-tested; runtime-tested |
| RA-10 | Units and quantities stay in range with no overflow | `young_manifest`, `young_policy` | `specification`, `quantity_ok` | — | cargo test | — | manifest integers | Rust-tested; Run 4 drafted |

Nothing here is represented as proved unless it says Lean-checked, and Lean results concern the stated abstract models only.
