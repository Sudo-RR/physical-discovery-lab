"""Mutation proposals and the blind proposer (adversarial spec §7).

`propose(public)` is the only generator. Its sole argument is PublicInputs:
capabilities, the committed catalogue digest, a mutation seed and a count.
It cannot see hidden worlds, hypotheses, observations or evaluator scores,
because none of those reach this module. test_mutations checks that paired
hidden worlds get identical proposals, and that this module imports nothing
evaluator-side.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import random

from mutations.catalogue import BY_NAME, CATALOGUE

FORBIDDEN = {"expected_winner", "desired_conclusion", "hidden_truth", "target_hypothesis_score"}


@dataclass(frozen=True)
class PublicInputs:
    capabilities_sha256: str
    catalogue_sha256: str
    seed: int
    count: int
    kinds: tuple = ("physical", "numerical", "instrumental", "environmental", "implementation")


@dataclass(frozen=True)
class MutationProposal:
    mutation_id: str
    target_component: str
    operator: str
    public_parameter_domain: tuple
    proposed_value: float
    mutation_seed: int
    required_capabilities: tuple
    provenance: str

    def __post_init__(self):
        if FORBIDDEN & set(vars(self)):
            raise ValueError("proposal carries outcome information")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def catalogue_digest():
    return digest([asdict(o) for o in CATALOGUE])


def propose(public: PublicInputs):
    if type(public) is not PublicInputs:
        raise TypeError("the proposer accepts public inputs only")
    if public.catalogue_sha256 != catalogue_digest():
        raise ValueError("catalogue differs from the committed one")
    rng = random.Random(public.seed)
    pool = [o for o in CATALOGUE if o.kind in public.kinds]
    out = []
    for i in range(public.count):
        op = rng.choice(pool)
        value = rng.randint(int(op.low), int(op.high)) if op.integer else rng.uniform(op.low,
                                                                                     op.high)
        out.append(MutationProposal(
            mutation_id=f"m{public.seed}-{i}", target_component=op.component, operator=op.name,
            public_parameter_domain=(op.low, op.high, op.unit), proposed_value=value,
            mutation_seed=public.seed, required_capabilities=op.families,
            provenance=f"blind proposer, catalogue {public.catalogue_sha256[:12]}"))
    return out


def valid(p):
    """Structural well-formedness (class A0 when false)."""
    op = BY_NAME.get(p.operator)
    if op is None or op.component != p.target_component:
        return False
    v = p.proposed_value
    return type(v) in (int, float) and op.low <= v <= op.high
