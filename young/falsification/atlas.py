"""Falsification atlas (adversarial spec §17.5): a finite sampled map.

    python -m falsification.atlas --out atlas.json [--seeds 3]

Each cell is one point of a declared grid over hidden-world dimensions. It is
evaluated with independent investigations, and its outcome counts, assumptions
and sampling resolution are recorded. Unsampled regions are unclassified: the
atlas never claims to characterise the continuous space between its points.
"""
import argparse
from itertools import product
import json
from pathlib import Path

from benchmarks.run_full_demo import canonical, investigate, provenance

# Declared dimensions and resolution. Values are hidden-world settings.
DIMENSIONS = dict(
    law=("W1 coherent", "W2 transport", "W3 kappa<0", "W3 phase"),
    visibility=(.3, .7, 1.),
    detector_offset_um=(0., 250.),
    background=(0., .15),
)


def world(cell, seed):
    law, v, offset, bg = cell
    if law == "W1 coherent":
        t = dict(world="W1", physics=dict(response="jones", envelope=True, visibility=v))
    elif law == "W2 transport":
        t = dict(world="W2", physics=dict(response="ballistic", envelope=False, visibility=0.,
                                          spread_rad=.05))
    elif law == "W3 kappa<0":
        t = dict(world="W3", physics=dict(response="jones", envelope=True, visibility=1.,
                                          kappa=-v))
    else:
        t = dict(world="W3", physics=dict(response="jones", envelope=True, visibility=1.,
                                          kappa=v, phi=1.2))
    muts = []
    if offset:
        muts.append(("detector-displacement", offset))
    if bg:
        muts.append(("background-light", bg))
    return dict(t, faults={}, mutations=muts, seed=seed, backend="shot-read", budget=1024)


CLASSES = ("FALSIFIED_CONDITIONAL_MODEL", "ALL_MODELS_REJECTED", "NOT_FALSIFIED",
           "INCONCLUSIVE", "AUXILIARY_ASSUMPTION_FAILURE", "APPROXIMATION_FAILURE",
           "APPARATUS_INVALID", "NUMERICAL_FAILURE", "INDEPENDENCE_COMPROMISED")


def run(seeds=3, start=7000):
    cells = []
    for cell in product(*DIMENSIONS.values()):
        if cell[0] == "W2 transport" and cell[1] != DIMENSIONS["visibility"][0]:
            continue  # visibility has no meaning without a field; one sample suffices
        outcomes, witnesses = {c: 0 for c in CLASSES}, []
        for k in range(seeds):
            r, truth = investigate("S1-particle-wave", start + k, "shot-read",
                                   truth_override=world(cell, start + k))
            r.pop("_batches", None)
            f = r["falsification"]
            outcomes[f["outcome"]] += 1
            witnesses.append(dict(seed=start + k, outcome=f["outcome"], failed=f.get("failed"),
                                  target_tested=f.get("target_tested"),
                                  statistic=f["witness"]["test_statistic"],
                                  threshold=f["witness"]["rejection_threshold"],
                                  raw_observation_hash=f["witness"]["raw_observation_hash"]))
        top = max(outcomes, key=outcomes.get)
        cells.append(dict(point=dict(zip(DIMENSIONS, cell)), samples=seeds, outcomes=outcomes,
                          classification=top if outcomes[top] > seeds/2 else "MIXED",
                          witnesses=witnesses))
    return dict(schema="young.atlas/1", dimensions={k: list(v) for k, v in DIMENSIONS.items()},
                resolution="grid points only; no interpolation between points",
                assumptions=["target: coherent superposition (H1)", "alpha 0.05 terminal test",
                             "noisy detector, agent configuration of PROTOCOL.md v3",
                             "public rivals: independent particles vs coherent finite wave"],
                uncertainty=f"{seeds} independent investigations per point; counts, not rates",
                cells=cells, provenance=provenance(range(start, start + seeds)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("atlas.json"))
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()
    a.out.write_bytes(canonical(run(a.seeds)))
    print(a.out)
