# Closed-loop discovery benchmark

One offline command replays the full loop. Each investigation starts a separate
instrument process (`world.py`) that holds the hidden truth and faults and
re-checks every manifest with the Rust guard. The agent (`agents/scientist.py`)
gets the instrument pipe and the public rival theories, never the truth.

The loop:

1. Generate hypotheses.
2. The critic reviews the population.
3. Search designs under the guard and score them by expected information per unit cost.
4. The critic audits the chosen experiment, which is revised or stopped.
5. Compile the manifest.
6. Rust admission.
7. ADU observation.
8. Sandboxed probe.
9. Bayesian update.
10. Repeat, or stop by the rule in `PROTOCOL.md`.

## Reproduce

From `young/`, with Python 3.12, `requirements.txt`, libseccomp and Cargo:

```sh
(cd young_manifest && cargo build --release --locked --offline)
python benchmarks/run_full_demo.py --commit <source sha> --out /tmp/trace   # replay trace
python benchmarks/run_full_demo.py --out benchmarks --verify "$(cat benchmarks/replay_trace.pin)"
python benchmarks/run_full_demo.py --evaluate S1-particle-wave --seeds 0:30 --out /tmp/dev
```

Held-out evaluation (seeds 1000–1029, every scenario, both backends, plus
baselines) runs only on GitHub Actions in `.github/workflows/discovery-eval.yml`.
It refuses to start if `PROTOCOL.md` differs from its pinned hash.
`replay_trace.json` holds one representative seed (42) per scenario and backend.
Its head is pinned in `replay_trace.pin`, and the Observatory build pins the file
hash separately.

Live probe and critic modes need `SOCRATES_LIVE=1` and the user's own Anthropic
credentials (`ant auth login`, or set `ANTHROPIC_API_KEY`). They are capped by
`SOCRATES_LIVE_MAX_CALLS`, recorded in the journal, and never used by the
replay or the evaluation.

## Results

See `evaluation.json` and the table below, copied from the CI run named in the
commit that added them. The targets are engineering gates, not measured claims.
Failed gates stay reported.

### v2 held-out run: seeds 1000–1029, commit 52c464c, Actions run 53314131993 (now inspected)

Review of these results guided the v3 changes, so seeds 1000–1029 are no longer
untouched.

### v3 held-out run: seeds 3000–3029, commit 40aa71c, Actions run 53317450100

`evaluation.json` now holds this run. Provenance is consistent across all parts.
No executed manifest failed independent re-validation (admitted_invalid = 0 everywhere).

**Two gates fail:**

- **C1, blocked source, analytical: 0/30 scored correct.** All 30 runs ended
  "indistinguishable within searched domain", because with no signal no design
  separates the rivals. The frozen v3 rule credits only all rejected, inconclusive
  or search exhausted. This is not a false claim, but it fails the gate as
  registered. The noisy backend scored 30/30 (inconclusive).
- **C2, out of grammar: 22/30 analytical (8 inconclusive), 25/30 noisy, with 1 wrong
  confident conclusion** (the first on C2).

All other agent gates pass:

| Scenario | Analytical | Noisy | Diagnosis |
|---|---|---|---|
| S1 | 30/0/0/0 | 29/0/1/0 | – |
| S2 | 29/0/1/0 | 29/0/1/0 | – |
| S3 | 30/0/0/0 | 29/0/1/0 | – |
| S4a | 30/0/0/0 | 28/0/1/1 | 30/30, 30/30 |
| S4b | 29/1/0/0 | 30/0/0/0 | 18/18, 17/18 |
| S5 | 30/0/0/0 | 30/0/0/0 | – |
| C3 (now requires the qualified indistinguishability outcome) | 30 | 30 | – |
| C4 | 30 | 30 | – |

Columns are correct / wrong / inconclusive / all rejected out of 30.

Paired per-seed comparisons on the noisy backend, agent-only correct vs
baseline-only correct:

- random: 27–0 (S1), 27–0 (S2), 25–0 (S4a), 22–0 (S4b), 24–0 (S5)
- RMS: 0–1 (S1), 1–1 (S2), 3–0 (S4a), 6–0 (S4b), 0–0 (S5)
- no critic: 10 wrong on S4a and 9 on S4b, against 0 for the agent
- fixed library: 11 wrong on S4a

The conclusions from v2 stand. The critic and evolution prevent confident errors
under detector confounds. RMS design ties the agent except on those confounds. The
results are for synthetic worlds sharing one field law. The v3 seeds are now
inspected too.

`PROTOCOL.md` hash `c0029f83…` matched. An earlier run of the same protocol
crashed in S2, S4a and S5 on a journal rounding bug. It was fixed in 52c464c
(bookkeeping only) and the whole evaluation was rerun. No setting changed.

Agent, correct / wrong / inconclusive / all rejected out of 30 (Wilson 95% for correct):

| Scenario | Analytical | Noisy | Detector diagnosis |
|---|---|---|---|
| S1 particle vs wave | 30/0/0/0 | 29/0/1/0 [0.83, 0.99] | – |
| S2 point vs finite | 30/0/0/0 | 30/0/0/0 | – |
| S3 undersampled start refused | 30/0/0/0 | 29/0/1/0 | – |
| S4a partial coherence + faults | 29/**1**/0/0 | 28/0/0/2 [0.79, 0.98] | 29/30, 29/30 |
| S4b pure detector fault | 29/**1**/0/0 | 29/**1**/0/0 | 19/19, 18/19 |
| S5 polarisation response | 30/0/0/0 | 30/0/0/0 | – |
| C1 null (not supported) | 30 | 30 | – |
| C2 out of grammar (all rejected) | 26 (4 inconclusive) | 25 (5 inconclusive) | – |
| C3 equivalent rivals | 30 | 30 | – |
| C4 insufficient data | 30 | 30 | – |

Every agent gate passes: ≥ 80% correct, ≤ 5% wrong, diagnosis ≥ 80%, and zero
instrument refusals (no executed manifest bypassed the guard).

Baselines, noisy backend, correct / wrong / inconclusive / all rejected:

| Scenario | RMS | Random | Fixed library | No critic |
|---|---|---|---|---|
| S1 | 30/0/0/0 | 0/0/30/0 | 27/0/0/3 | 29/0/1/0 |
| S2 | 28/0/1/1 | 3/0/27/0 | 25/0/0/5 | 28/0/2/0 |
| S4a | 26/0/4/0 | 1/0/29/0 | 0/**11**/0/19 | 18/**9**/3/0 |
| S4b | 24/0/6/0 | 4/0/24/2 | 29/1/0/0 | 18/**8**/4/0 |
| S5 | 30/0/0/0 | 9/0/20/1 | 22/2/0/6 | 30/0/0/0 |

What this supports, and what it does not:

- The critic and evolution matter where the measurement model is confounded. On S4a and S4b, disabling the critic gives 9 and 8 confident errors, and the fixed library gives 11 on S4a.
- RMS design selection is a strong baseline on these easy two-hypothesis questions. It ties the agent on S1 and S5, and falls behind only on the fault scenarios (26 vs 28–29 on S4a, 24 vs 29 on S4b). Expected-information design is not shown superior in general.
- C3 is scored correct because every run ended *inconclusive* with zero observations: no admissible design separates the rivals, so the search found nothing informative and the agent stopped. Equivalence was never formally confirmed, because the rule needs a targeted pair search after data.
- C2 produced no false discovery, but 9 of 60 runs ran out of budget (inconclusive) instead of rejecting every candidate.
- "Rejected candidates" counts search proposals the Rust guard refused. Most fail the far-field and detector-coverage contracts.
- Both backends share one field law. None of this is evidence about nature.

## Adversarial held-out campaign: PROTOCOL_ADVERSARIAL.md v1, seeds 5000–5029, Actions run 53328837797

The held-out world configurations differ from development. `adversarial.json` holds the full metrics.

**Agent gates:**

| Gate | Result | |
|---|---|---|
| Correct rejection, incompatible and distinguishable worlds | **47/47 (100%)** | pass |
| False rejection, compatible worlds | **14/173 (8.1%)** | **FAIL** (target ≤ 5%) |
| Abstention or diagnostic, non-identifiable controls | **9/9** | pass |
| Conclusions from the circularity-injected campaign G | **0** (30/30 INDEPENDENCE_COMPROMISED) | pass |
| Guard bypasses | **0** | pass |

**The 14 false rejections, by cause:**

- **4 are numerically invalid worlds** (campaign I, a quadrature-order-1 solver). The
  agent reported falsification from the simulator's numerical artefact. It cannot see
  the world's numerics, and the registered labeller counted these worlds as compatible.
  This is the spec §8.4 failure mode, observed.
- **7 are mutations outside the agent's measurement assumptions:** dead pixels, slit
  obstruction, and binning 3, which is not in the agent's {1, 2, 4}. These arguably
  violate auxiliary assumptions, but v1 labelled them compatible.
- **3 of 90 plain compatible worlds** (campaigns A and B) were rejected. That is
  consistent with α = 0.05 plus model error.

The labels are **not** corrected after the fact: that would be pattern G. A v2
protocol with corrected labels needs a new held-out split.

**Other results:**

- In campaign E, the winning hypothesis lay outside the public library in 30/30 runs
  (partial coherence was generated).
- In wave-free worlds, the agent favoured a wave in 1 of 31 runs.
- 120 blind mutations were proposed; all 120 were A3.
- Baseline B0 (the #89 architecture without falsification) had fewer false
  rejections (8/173) but missed 3 of 47 distinguishable falsifications.
- Baseline B1 (no auditor) would have drawn 30 conclusions from the contaminated
  campaign G.
- Baselines RMS, random, fixed library and no-critic ran on campaigns C, D and H only
  (27 compatible worlds each). Their false rejections were 5, 6, 4 and 2, with every
  distinguishable case rejected.
- Power: 630 rows in total. 59 error-free trials are needed to bound a rate below 5%
  at 95%.
