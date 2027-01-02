"""Experimental independence auditor (spec §6).

Detects the prohibited patterns A-G over a typed, time-indexed dependency
graph, while accepting legitimate dependencies: prediction -> design, and
observation(t) -> inference(t+1). A cycle check alone cannot tell these
apart, so each rule states which node types, edge types and time order are
allowed. Classifications I0-I4 describe evidence properties; they are not a
ranking of scientific validity, and no synthetic run is ever I4.
"""
from independence.graph import Graph

SCIENTIST = ("hypothesis", "experimental-design", "conclusion", "analysis-procedure")


def _finding(pattern, path, why):
    return dict(pattern=pattern, path=path, rationale=why)


def _blind(g, start, targets):
    """Paths from start into targets that do not pass through an observation:
    information reaching the scientist only as data is how experiments work."""
    return g.paths(start, lambda n: n.type in targets,
                   through=lambda e, n: n.type != "observation" and e.type != "evaluates")


def audit(g: Graph, target_hypotheses=()):
    f = []
    nodes = g.nodes.values()
    # A: hidden truth reaches the scientist other than through observations.
    for h in [n for n in nodes if n.type == "hidden-state"]:
        for p in _blind(g, h.id, SCIENTIST):
            if not (len(p) == 2 and g.nodes[p[1]].type == "evaluator-label"):
                f.append(_finding("A", p, "hidden state flows to the scientist without "
                                  "passing through an observation"))
    # B: anything but public inputs reaching a mutation proposal.
    for m in [n for n in nodes if n.type == "mutation-proposal"]:
        for e in [e for e in g.edges if e.dst == m.id]:
            src = g.nodes[e.src]
            if src.type in ("hidden-state", "evaluator-label", "hypothesis", "observation",
                            "conclusion") or src.meta.get("hidden"):
                f.append(_finding("B", [e.src, m.id], f"mutation proposal reads {src.type}"))
    # C: the target hypothesis configures or implements the apparatus or world response.
    for t in [n for n in nodes if n.id in target_hypotheses or n.meta.get("target")]:
        for p in g.paths(t.id, lambda n: n.type in ("hidden-state", "detector-model",
                                                    "source-model", "optical-component"),
                         through=lambda e, n: e.type in ("configures", "implements")):
            f.append(_finding("C", p, "target hypothesis conditions the apparatus response"))
    # D: the target hypothesis used as an admissibility constraint.
    for t in [n for n in nodes if n.id in target_hypotheses or n.meta.get("target")]:
        for e in g.out(t.id):
            d = g.nodes[e.dst]
            if d.type == "decision-rule" and d.meta.get("admissibility") and \
                    e.type in ("assumes", "configures", "implements"):
                f.append(_finding("D", [t.id, d.id], "admissibility presupposes the target"))
    # E: evaluator labels reaching design or conclusion.
    for lab in [n for n in nodes if n.type == "evaluator-label"]:
        for p in g.paths(lab.id, lambda n: n.type in ("experimental-design", "conclusion",
                                                      "hypothesis", "mutation-proposal")):
            f.append(_finding("E", p, "evaluator label reaches the scientific process"))
    # F: expectations selecting or deleting acquired observations.
    for e in g.edges:
        s, d = g.nodes[e.src], g.nodes[e.dst]
        if d.type == "observation" and s.type in ("hypothesis", "conclusion") and \
                e.type in ("selects", "configures", "generates"):
            f.append(_finding("F", [s.id, d.id], f"{s.type} {e.type} acquired observations"))
        if d.meta.get("deleted_by_expectation"):
            f.append(_finding("F", [s.id, d.id], "observation removed by expected result"))
    # G: held-out results modifying a frozen decision rule that then scores them.
    for e in g.edges:
        s, d = g.nodes[e.src], g.nodes[e.dst]
        if s.meta.get("held_out") and d.type == "decision-rule" and d.meta.get("frozen") and \
                e.type in ("configures", "derived-from"):
            scored = any(x.src == d.id and x.dst == s.id and x.type == "evaluates"
                         for x in g.edges)
            if scored:
                f.append(_finding("G", [s.id, d.id], "frozen rule changed after seeing the "
                                  "held-out results it evaluates"))
    # Temporal order: runtime information cannot flow backwards.
    for e in g.edges:
        s, d = g.nodes[e.src], g.nodes[e.dst]
        if s.time is not None and d.time is not None and s.time > d.time and \
                s.type not in ("propagation-solver", "decision-rule"):
            f.append(_finding("T", [s.id, d.id], "information flows backwards in time"))
    return dict(findings=f, compromised=bool(f), classification=classify(g),
                nodes=len(g.nodes), edges=len(g.edges))


def classify(g):
    """I0 when one implementation produces both the world and the predictions."""
    shared = []
    for n in g.nodes.values():
        if n.type not in ("propagation-solver", "detector-model"):
            continue
        impl = {e.dst for e in g.out(n.id) if e.type == "implements"}
        if "world" in impl and any(i.startswith("predict:") for i in impl):
            shared.append(n.label)
    world = g.nodes.get("world")
    labels = []
    if shared:
        labels.append(dict(level="I0", shared=sorted(shared),
                           meaning="world and scientist share prediction code: a "
                                   "self-consistency test, not independent evidence"))
    elif world is not None:
        labels.append(dict(level="I1", meaning="world implemented independently of the "
                                               "scientist's prediction code"))
        formulation = _formulation(world.meta.get("module", ""))
        if formulation and "Fraunhofer" not in formulation:
            labels.append(dict(level="I2", formulation=formulation,
                               meaning="world uses a different computational formulation from "
                                       "the Fraunhofer approximation the scientist tests"))
    if world is not None and world.meta.get("precommitted_population") and \
            not any(e.dst == "world" and g.nodes[e.src].type == "hypothesis" for e in g.edges):
        labels.append(dict(level="I3", meaning="world drawn blind from a precommitted population"))
    assert all(x["level"] != "I4" for x in labels)  # no synthetic run is external evidence
    return labels


def _formulation(module):
    """Declared FORMULATION string of a world module, read without importing it."""
    import ast
    from independence.graph import ROOT
    path = ROOT/module
    if not module or not path.exists():
        return None
    for n in ast.parse(path.read_text()).body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "FORMULATION"
                                             for t in n.targets):
            return ast.literal_eval(n.value)
    return None
