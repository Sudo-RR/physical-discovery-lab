# Atlas and falsification data contract for the Observatory

This is for whoever builds Observatory views (spec §23). The backend does not
touch `young/bench/observatory/`.

## Artefacts

### 1. `atlas.json` (`python -m falsification.atlas`, schema `young.atlas/1`)

Built on GitHub Actions by `atlas.yml`, published as the `atlas` artifact.

| Field | Meaning |
|---|---|
| `dimensions` | the grid axes and their values (hidden-world settings) |
| `resolution` | sampling statement; unsampled space is **unclassified** |
| `assumptions` | the conditional scope of every cell |
| `cells[].point` | the grid point, one value per dimension |
| `cells[].outcomes` | counts per outcome class, summing to `samples` |
| `cells[].classification` | the majority class, or `MIXED` when there is no majority |
| `cells[].witnesses[]` | per-run seed, outcome, failed auxiliary assumption, `target_tested`, statistic, threshold, raw-observation hash |

### 2. Per-investigation fields in the replay journal and evaluation rows

- `falsification.outcome` is one of the nine spec §16 classes.
- `falsification.witness` is the spec §15.8 structure, whose `conclusion_scope` must be shown verbatim.
- `independence` holds the findings and the I0–I3 classification.
- Mutation records give the operator, value and A0–A4/F class.

Hidden truths and mutation records must stay hidden in any live or active view. Reveal them only in completed-replay or evaluator views (spec §23.3).

## Display rules (from the spec)

- Show distinct colours for falsified, not falsified, inconclusive, auxiliary failure, approximation failure, apparatus invalid, numerical failure and independence compromised.
- Never fill space between grid points; render unsampled space as unclassified.
- Label NOT_FALSIFIED as "not falsified", never as "confirmed".
- Show `target_tested = false` as "target untested (no interference observed)".
- Every I0 investigation carries "self-consistency, not independent evidence".
