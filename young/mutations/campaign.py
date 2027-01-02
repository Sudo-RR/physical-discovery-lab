"""Committed, isolated mutation campaigns (adversarial spec §7.6, §9).

Lifecycle per investigation:
  baseline snapshot -> blind proposals -> isolated mutated copy -> admissibility
  -> investigation -> sealed record -> restoration check.
The commitment is content-addressed and fixed before any run. The scientist
never sees it. Only A3 mutations enter the primary population; every decision
is recorded. Execution is simulation only.
"""
from hashlib import sha256
import json
from pathlib import Path

from mutations.catalogue import CATALOGUE
from mutations.executor import apply
from mutations.proposal import PublicInputs, catalogue_digest, digest, propose

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ("worlds/*.py", "agents/manifest.py", "benchmarks/world.py",
            "benchmarks/PROTOCOL.md", "young_manifest/src/*.rs", "young_protocol/src/*.rs",
            "young_execution/src/*.rs", "young_dispatch/src/*.rs", "theories/*.lean",
            "theory/*.lean")


def baseline_hashes():
    out = {}
    for pattern in BASELINE:
        for path in sorted(ROOT.glob(pattern)):
            out[str(path.relative_to(ROOT))] = sha256(path.read_bytes()).hexdigest()
    return out


def commit(scenario, seeds, per_world=2, kinds=None, seed=0):
    from agents.manifest import CAPABILITIES
    executor = (ROOT/"mutations/executor.py").read_bytes()
    doc = dict(schema="young.mutation-campaign/1", scenario=scenario, seeds=list(seeds),
               per_world=per_world, kinds=list(kinds or ("physical", "instrumental",
                                                         "environmental")),
               campaign_seed=seed, catalogue_sha256=catalogue_digest(),
               operators=[o.name for o in CATALOGUE],
               capabilities_sha256=digest(CAPABILITIES),
               executor_sha256=sha256(executor).hexdigest(),
               world_selection="benchmarks.run_full_demo.truth_for(scenario, seed, backend)",
               applicability="A3 only enters the primary population; A0-A2, A4 and F are "
                             "recorded and excluded")
    return dict(doc, sha256=digest(doc))


def public_inputs(commitment, index):
    return PublicInputs(commitment["capabilities_sha256"], commitment["catalogue_sha256"],
                        seed=commitment["campaign_seed"]*100003 + index,
                        count=commitment["per_world"], kinds=tuple(commitment["kinds"]))


def run(commitment, backend="shot-read", method="agent"):
    from benchmarks.run_full_demo import investigate, truth_for
    if commitment["sha256"] != digest({k: v for k, v in commitment.items() if k != "sha256"}):
        raise ValueError("commitment was altered")
    before = baseline_hashes()
    rows = []
    for i, seed in enumerate(commitment["seeds"]):
        base = truth_for(commitment["scenario"], seed, backend)
        frozen = json.dumps(base, sort_keys=True)
        world, decisions = base, []
        for proposal in propose(public_inputs(commitment, i)):
            candidate, record = apply(proposal, world)
            decisions.append(record)
            if record["admissibility"] == "A3":
                world = candidate
        if json.dumps(base, sort_keys=True) != frozen:
            raise RuntimeError("baseline world was modified")
        admitted = [d for d in decisions if d["admissibility"] == "A3"]
        result, truth = investigate(commitment["scenario"], seed, backend, method,
                                    truth_override=world)
        result.pop("_batches", None)
        rows.append(dict(seed=seed, decisions=decisions, admitted=len(admitted),
                         category=result["category"], outcome=result["outcome"],
                         leader=result["leader"], admitted_invalid=result["instrument"]
                         ["admitted_invalid"], world=truth.get("world", "W0"),
                         sealed=digest(dict(truth=truth, result=result))))
    after = baseline_hashes()
    restored = before == after
    return dict(commitment=commitment["sha256"], rows=rows, restored=restored,
                changed=[k for k in before if before[k] != after.get(k)])
