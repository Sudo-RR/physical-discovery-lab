"""Deliberate circularity controls (spec §8.8, campaign G) and legitimate cases.

Each contaminated graph injects one prohibited dependency into an otherwise
clean investigation skeleton. None of these graphs are experiments; they are
negative controls for the auditor and never enter the evidence population.
"""
from independence.graph import Graph


def skeleton():
    g = Graph()
    g.node("world", "hidden-state", 0, "hidden world")
    g.node("solver", "propagation-solver", 0, "independent solver")
    g.edge("solver", "world", "implements", "fixture", "world code")
    g.node("H", "hypothesis", 1, "target: coherent superposition", target=True)
    g.node("R", "hypothesis", 1, "rival: independent intensities")
    g.node("design", "experimental-design", 2, "EIG design")
    g.edge("H", "design", "selects", "fixture", "prediction used to choose an informative design")
    g.edge("R", "design", "selects", "fixture", "rival prediction")
    g.node("admission", "decision-rule", 0, "apparatus checks", admissibility=True)
    g.node("obs", "observation", 3, "ADU")
    g.edge("design", "obs", "configures", "fixture", "manifest executed")
    g.edge("world", "obs", "generates", "fixture", "instrument output")
    g.node("post", "conclusion", 4, "posterior")
    g.edge("obs", "post", "supports", "fixture", "likelihood")
    g.node("H2", "hypothesis", 5, "revised hypothesis")
    g.edge("post", "H2", "derived-from", "fixture", "adaptive revision")
    g.node("design2", "experimental-design", 6, "next design")
    g.edge("H2", "design2", "selects", "fixture", "next prediction")
    g.node("label", "evaluator-label", 9, "truth disclosed after the run")
    g.edge("world", "label", "generates", "fixture", "evaluator disclosure")
    return g


def inject(pattern):
    g = skeleton()
    if pattern == "A":      # simulator truth read by hypothesis generation
        g.edge("world", "H2", "reads", "fixture", "generator reads hidden parameters")
    elif pattern == "B":    # mutation proposer reads hidden world labels
        g.node("mut", "mutation-proposal", 2, "proposal")
        g.edge("world", "mut", "reads", "fixture", "proposer reads world id")
    elif pattern == "C":    # apparatus response changes to favour the preferred theory
        g.edge("H", "world", "configures", "fixture", "simulator reads preferred hypothesis")
    elif pattern == "D":    # admissibility filter rejects every non-wave response
        g.edge("H", "admission", "assumes", "fixture", "admission requires fringes")
    elif pattern == "E":    # design selector reads evaluator outcomes
        g.edge("label", "design2", "selects", "fixture", "design reads the score")
    elif pattern == "F":    # observation processor removes contradictory measurements
        g.edge("H", "obs", "selects", "fixture", "drop pixels off the predicted curve")
    elif pattern == "G":    # frozen threshold retuned on the held-out results it scores
        g.node("rule", "decision-rule", 10, "frozen threshold", frozen=True)
        g.nodes["obs"].meta["held_out"] = True
        g.edge("obs", "rule", "configures", "fixture", "threshold tuned on held-out data")
        g.edge("rule", "obs", "evaluates", "fixture", "rule scores the same data")
    elif pattern == "I0":   # detector processing inserts the expected fringe pattern
        g.node("predict:theory", "propagation-solver", 0, "scientist prediction code")
        g.edge("solver", "predict:theory", "implements", "fixture", "shared code")
    else:
        raise ValueError(pattern)
    return g


PATTERNS = ("A", "B", "C", "D", "E", "F", "G")
