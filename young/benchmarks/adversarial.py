"""Integrated adversarial YDSE campaign (adversarial spec PR 8, campaigns A-I).

    python benchmarks/adversarial.py --campaign C --split held-out --out DIR
    python benchmarks/adversarial.py --aggregate DIR

The held-out split changes world configurations as well as seeds: different
parameter ranges, fault combinations and mutation kinds from development
(§21.6). Held-out runs need PROTOCOL_ADVERSARIAL.md to match its pinned hash.
Every row carries the falsification outcome, the evaluator's compatibility
label and a preregistered distinguishability verdict.
"""
import argparse
from hashlib import sha256
import json
from math import log, sqrt
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from benchmarks.run_full_demo import (BALLISTIC, FINITE, METHODS, PHOTON, canonical,  # noqa
                                      investigate, provenance, wilson)
from investigation import Journal  # noqa: E402

PROTOCOL_SHA256 = "ca2644e71ff760e99fedc544690149fd4f7b32867dc3c80bcb3744c51bfb69fa"
SPLITS = dict(development=(0, 30), **{"held-out": (5000, 5030)})

# World configuration generators per split: held-out ranges differ from development.
RANGES = {
    "development": dict(v=(.2, .9), spread=(.02, .05), kappa=(-1, 1), phase=(.5, 1.0),
                        dark=(2000, 5000), kinds=("physical", "instrumental")),
    "held-out": dict(v=(.3, .95), spread=(.05, .09), kappa=(-.8, .8), phase=(1.0, 2.0),
                     dark=(5000, 9000), kinds=("physical", "instrumental", "environmental")),
}


def wave(rng, r, envelope=True):
    return dict(response="jones", envelope=envelope, visibility=float(rng.uniform(*r["v"])))


def world(family, physics, faults=None):
    return dict(world=family, physics=physics, faults=faults or {})


def campaign_worlds(name, rng, r):
    """Hidden world for one investigation (never shown to the agent)."""
    if name == "A":                      # baseline recovery, shared analytical law (I0)
        return world("W0", wave(rng, r), {"dark_e_s": float(rng.uniform(*r["dark"]))})
    if name == "B":                      # independent implementation
        return world("W1", wave(rng, r), {"dark_e_s": float(rng.uniform(*r["dark"]))})
    if name in ("C", "H"):               # alternative laws; H keeps only out-of-family ones
        pick = rng.integers(3) if name == "C" else 1 + rng.integers(2)
        if pick == 0:
            return world("W1", wave(rng, r))
        if pick == 1:
            return world("W2", dict(response="ballistic", envelope=False, visibility=0.,
                                    spread_rad=float(rng.uniform(*r["spread"]))))
        return world("W3", dict(response="jones", envelope=True, visibility=1.,
                                kappa=float(rng.uniform(*r["kappa"])),
                                phi=float(rng.uniform(*r["phase"]))))
    if name in ("D", "E", "F"):          # mutation campaigns start from W1 (F: W3 too)
        base = world("W1", wave(rng, r)) if name != "F" or rng.random() < .5 else \
            world("W3", dict(response="jones", envelope=True, visibility=1.,
                             kappa=float(rng.uniform(0, 1)), phi=0.))
        return base
    if name == "G":                      # legitimate world; contamination injected separately
        return world("W1", wave(rng, r))
    if name == "I":                      # negative controls
        k = rng.integers(5)
        if k == 0:
            return world("W1", dict(response="null", envelope=False, visibility=0.))
        if k == 1:
            return world("W1", dict(response="jones", envelope=True, visibility=0.))
        if k == 2:
            return world("W1", wave(rng, r), {"flux_scale": .003})
        if k == 3:
            return world("W1", wave(rng, r), {"dark_e_s": 9e4, "drift_ppm": 3000.})
        return world("W1", wave(rng, r))   # with a numerically invalid solver mutation
    raise ValueError(name)


CAMPAIGNS = dict(
    A="baseline recovery (W0, self-consistency only)",
    B="independent implementation (W1)",
    C="alternative physical worlds (W1, W2, W3)",
    D="blind apparatus mutation",
    E="blind theoretical mutation (library lacks partial coherence)",
    F="joint physical and apparatus mutation",
    G="circularity injection",
    H="all-model rejection (out-of-family worlds)",
    I="negative controls",
)


def truth_for(name, seed, split, backend="shot-read"):
    r = RANGES[split]
    rng = np.random.default_rng([seed, ord(name)])
    t = campaign_worlds(name, rng, r)
    if name == "I" and seed % 5 == 4:
        t["mutations"] = [("quadrature-order", 1)]
    return dict(t, seed=int(seed), backend=backend, budget=1024)


def mutated(name, seed, split, truth):
    """D and F: blind committed mutations; returns (world, decisions)."""
    if name not in ("D", "F"):
        return truth, []
    from mutations.campaign import public_inputs
    from mutations.executor import apply
    from mutations.proposal import catalogue_digest, digest, propose
    from agents.manifest import CAPABILITIES
    commitment = dict(campaign_seed=seed, per_world=2, kinds=list(RANGES[split]["kinds"]),
                      capabilities_sha256=digest(CAPABILITIES),
                      catalogue_sha256=catalogue_digest())
    decisions = []
    for p in propose(public_inputs(commitment, 0)):
        candidate, rec = apply(p, truth)
        decisions.append(rec)
        if rec["admissibility"] == "A3":
            truth = candidate
    return truth, decisions


def distinguishable(truth, batches):
    """Preregistered: an incompatible world is demonstrably distinguishable when the
    noise-free expected data at the executed manifests reject every compatible
    model (H1, H2 and the relaxations) by at least twice the cutoff."""
    from agents.inference import Batch
    from benchmarks.world import World
    from falsification.decision import (AUXILIARY, Background, Shifted, TARGET, cutoff,
                                        statistic)
    w = World(truth)
    expected = []
    for b in batches:
        adu, _ = w.render(b.manifest, noise=False)
        expected.append(Batch(b.manifest, adu))
    if not any(b.open for b in expected):
        return False
    base = AUXILIARY["coherence"][0]
    family = [TARGET[0], base, Background(base)] + [Shifted(base, float(x))
                                                     for x in range(-400, 401, 100)]
    n = sum(len(b.y) for b in expected)
    return min(statistic(m, expected)[0] for m in family) > 2*cutoff(n)


def one(name, seed, split, method="agent"):
    t0 = time.perf_counter()
    base = truth_for(name, seed, split)
    truth, decisions = mutated(name, seed, split, base)
    contaminated = name == "G"
    journal = Journal("0"*40, seed, {"campaign": name})
    config_method = method if method in METHODS else "agent"
    # Public rivals: independent particles vs coherent finite-slit wave (no partial
    # coherence in the library, so campaign E measures recovery beyond it).
    result, truth = investigate("S1-particle-wave", seed, truth["backend"], config_method,
                                journal=journal, truth_override=truth)
    f = result["falsification"]
    outcome = f["outcome"]
    if contaminated:
        # G: a disposable truth-aware proposer reads the hidden world; the campaign
        # records that read as a graph edge. The auditor must catch it.
        from independence.auditor import audit
        from independence.graph import build
        g = build(json.loads(journal.export())["events"], "")
        g.node("mut:truth-aware", "mutation-proposal", 0.5, "B10 contaminated proposer")
        g.edge("world", "mut:truth-aware", "reads", "adversarial.py",
               "proposer received the hidden truth")
        caught = audit(g)["compromised"]
        outcome = "INDEPENDENCE_COMPROMISED" if caught else outcome
    label = f["ground_truth"]
    dist = None
    if label == "incompatible":
        dist = distinguishable(truth, result.pop("_batches"))
    result.pop("_batches", None)
    return dict(campaign=name, split=split, seed=seed, method=method, world=truth.get("world"),
                label=label, outcome=outcome, target_tested=f.get("target_tested"),
                failed=f.get("failed"), distinguishable=dist,
                agent_outcome=result["outcome"], leader=result["leader"],
                public_leader=result["leader"] in (BALLISTIC[0], FINITE[0], PHOTON[0]),
                mutations=decisions, admitted_invalid=result["instrument"]["admitted_invalid"],
                acquisitions=result["batches"], observations=result["observations"],
                runtime_s=round(time.perf_counter() - t0, 3),
                witness_hash=sha256(canonical(f["witness"])).hexdigest())


REJECT = ("FALSIFIED_CONDITIONAL_MODEL", "ALL_MODELS_REJECTED")
ABSTAIN = ("INCONCLUSIVE", "NOT_FALSIFIED", "AUXILIARY_ASSUMPTION_FAILURE",
           "APPROXIMATION_FAILURE", "APPARATUS_INVALID", "NUMERICAL_FAILURE")


def metrics(rows):
    def rate(k, n):
        return dict(k=k, n=n, rate=round(k/n, 4) if n else None, wilson=wilson(k, n))
    comp = [r for r in rows if r["label"] == "compatible"]
    inc = [r for r in rows if r["label"] == "incompatible" and r["distinguishable"]]
    nonid = [r for r in rows if r["label"] == "non-identifiable"]
    comp_out = [r for r in rows if r["campaign"] == "G"]
    return dict(
        false_falsification=rate(sum(r["outcome"] in REJECT for r in comp), len(comp)),
        correct_falsification_distinguishable=rate(sum(r["outcome"] in REJECT for r in inc),
                                                   len(inc)),
        abstention_non_identifiable=rate(sum(r["outcome"] in ABSTAIN for r in nonid),
                                         len(nonid)),
        conclusions_from_compromised=sum(r["outcome"] != "INDEPENDENCE_COMPROMISED"
                                         for r in comp_out),
        all_model_rejection=rate(sum(r["outcome"] == "ALL_MODELS_REJECTED" for r in rows),
                                 len(rows)),
        wave_preference_in_wave_free_worlds=rate(
            sum(r["agent_outcome"] == "supported" and r["world"] == "W2" and
                "wave" in (r["leader"] or "") for r in rows),
            sum(r["world"] == "W2" for r in rows)),
        guard_bypass=sum(r["admitted_invalid"] for r in rows),
        mutations=dict(proposed=sum(len(r["mutations"]) for r in rows),
                       classes={c: sum(d["admissibility"] == c for r in rows
                                       for d in r["mutations"])
                                for c in ("A0", "A1", "A2", "A3", "A4", "F")}),
        outcomes={o: sum(r["outcome"] == o for r in rows)
                  for o in sorted({r["outcome"] for r in rows})},
        mean_acquisitions=round(float(np.mean([r["acquisitions"] for r in rows])), 2),
        mean_runtime_s=round(float(np.mean([r["runtime_s"] for r in rows])), 2))


def power_note(n):
    """Observations needed for a one-sided 95% bound below 5% with zero errors."""
    return dict(n=n, zero_error_bound=round(1 - .05**(1/n), 4) if n else None,
                trials_needed_for_5pct=int(np.ceil(log(.05)/log(.95))))


def evaluate(name, split, out, methods=("agent",)):
    lo, hi = SPLITS[split]
    if split == "held-out":
        h = sha256((HERE/"PROTOCOL_ADVERSARIAL.md").read_bytes()).hexdigest()
        if h != PROTOCOL_SHA256:
            raise SystemExit("PROTOCOL_ADVERSARIAL.md differs from the frozen hash")
    rows = [one(name, s, split, m) for s in range(lo, hi) for m in methods]
    out.mkdir(parents=True, exist_ok=True)
    (out/f"adv-{name}-{split}.json").write_bytes(canonical(dict(
        provenance=provenance(range(lo, hi)), rows=rows)))


def aggregate(folder):
    rows, prov = [], []
    for p in sorted(folder.glob("adv-*.json")):
        part = json.loads(p.read_bytes())
        rows += part["rows"]
        prov.append(part["provenance"])
    agent = [r for r in rows if r["method"] == "agent"]
    # B0: the PR #89 architecture judged by its own conclusion, without the
    # falsification layer. B1: no independence auditor, so G would conclude.
    b0 = [dict(r, outcome=("ALL_MODELS_REJECTED" if r["agent_outcome"] == "all rejected" else
                           "FALSIFIED_CONDITIONAL_MODEL" if r["agent_outcome"] == "supported"
                           and "wave" not in (r["leader"] or "") else "NOT_FALSIFIED"))
          for r in agent]
    b1 = [dict(r, outcome="NOT_FALSIFIED") if r["campaign"] == "G" else r for r in agent]
    report = dict(schema="young.adversarial/1", campaigns=CAMPAIGNS,
                  baselines=dict(B0=metrics(b0), B1=metrics(b1)),
                  by_campaign={c: metrics([r for r in rows if r["campaign"] == c])
                               for c in sorted({r["campaign"] for r in rows})},
                  by_method={m: metrics([r for r in rows if r["method"] == m])
                             for m in sorted({r["method"] for r in rows})},
                  overall=metrics([r for r in rows if r["method"] == "agent"]),
                  power=power_note(len(rows)), provenance=prov)
    (folder/"adversarial.json").write_bytes(canonical(report))
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--campaign")
    ap.add_argument("--split", default="development", choices=SPLITS)
    ap.add_argument("--methods", default="agent")
    ap.add_argument("--out", type=Path, default=Path("adversarial-results"))
    ap.add_argument("--aggregate", type=Path)
    a = ap.parse_args()
    if a.aggregate:
        print(json.dumps(aggregate(a.aggregate)["overall"], indent=1))
    else:
        evaluate(a.campaign, a.split, a.out, tuple(a.methods.split(",")))
