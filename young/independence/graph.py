"""Time-indexed scientific dependency graph (spec §6.2).

Nodes and edges are typed. Every edge records where it came from (source) and
why it is believed (evidence). `build` assembles a graph from an investigation
journal (runtime information flow) plus a static scan of which modules
implement the world and the scientist's predictions (structural dependency).
"""
import ast
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path

NODE_TYPES = ("theorem", "physical-assumption", "hypothesis", "numerical-approximation",
              "experimental-design", "cad-geometry", "optical-component", "propagation-solver",
              "source-model", "detector-model", "calibration-model", "observation",
              "analysis-procedure", "decision-rule", "conclusion", "hidden-state",
              "mutation-proposal", "evaluator-label")
EDGE_TYPES = ("derived-from", "assumes", "implements", "reads", "configures", "generates",
              "calibrates", "selects", "evaluates", "supports")
ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Node:
    id: str
    type: str
    time: float | None = None
    label: str = ""
    meta: dict = field(default_factory=dict)


@dataclass
class Edge:
    src: str
    dst: str
    type: str
    source: str
    evidence: str


class Graph:
    def __init__(self):
        self.nodes, self.edges = {}, []

    def node(self, id, type, time=None, label="", **meta):
        if type not in NODE_TYPES:
            raise ValueError(f"node type {type}")
        if id in self.nodes:
            return self.nodes[id]
        self.nodes[id] = Node(id, type, time, label, meta)
        return self.nodes[id]

    def edge(self, src, dst, type, source, evidence):
        if type not in EDGE_TYPES or src not in self.nodes or dst not in self.nodes:
            raise ValueError(f"edge {src} -{type}-> {dst}")
        if not source or not evidence:
            raise ValueError("every edge needs a source and evidence")
        self.edges.append(Edge(src, dst, type, source, evidence))

    def out(self, id):
        return [e for e in self.edges if e.src == id]

    def paths(self, start, accept, through=lambda e, n: True, limit=10000):
        """All simple paths from start to a node satisfying accept(node).
        through(edge, node) may veto traversal of an edge into a node."""
        found, stack, seen = [], [(start, [start])], 0
        while stack and seen < limit:
            here, path = stack.pop()
            seen += 1
            for e in self.out(here):
                if e.dst in path or not through(e, self.nodes[e.dst]):
                    continue
                trail = path + [e.dst]
                if accept(self.nodes[e.dst]):
                    found.append(trail)
                stack.append((e.dst, trail))
        return found

    def export(self):
        doc = dict(nodes=[vars(n) for n in sorted(self.nodes.values(), key=lambda n: n.id)],
                   edges=sorted(map(vars, self.edges),
                                key=lambda e: (e["src"], e["dst"], e["type"])))
        raw = json.dumps(doc, sort_keys=True, separators=(",", ":"), default=str).encode()
        return dict(doc, sha256=hashlib.sha256(raw).hexdigest())


# ---------------------------------------------------------------- static structure

def imports(path):
    """(module, name) pairs imported by a Python file, resolved without running it."""
    tree = ast.parse(Path(path).read_text())
    out, aliases = set(), {}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module:
            for a in n.names:
                out.add((n.module, a.name))
                aliases[a.asname or a.name] = f"{n.module}.{a.name}"
        elif isinstance(n, ast.Import):
            for a in n.names:
                out.add((a.name, "*"))
                aliases[a.asname or a.name] = a.name
    # Attribute use through a module alias, e.g. eac.design_of -> agents.manifest.design_of
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and \
                n.value.id in aliases:
            out.add((aliases[n.value.id], n.attr))
    return out


def structure(g, world="worlds/analytical.py", scientist=("agents/theories.py",
                                                         "agents/inference.py")):
    """Which code implements the hidden world and which implements predictions.
    The instrument shell (benchmarks/world.py) only validates and admits; the
    optical law comes from the world family module."""
    g.node("world", "hidden-state", 0, f"hidden world ({world})", module=world)
    world_uses = imports(ROOT/world) | {(m, n) for m, n in imports(ROOT/"benchmarks/world.py")
                                        if not m.startswith("agents")}
    # Follow imports inside the worlds package so shared helpers are attributed.
    for module, name in list(world_uses):
        if module.startswith("worlds.") and (ROOT/(module.replace(".", "/") + ".py")).exists():
            world_uses |= imports(ROOT/(module.replace(".", "/") + ".py"))
    for f in scientist:
        g.node(f"predict:{f}", "propagation-solver", 0, f"scientist predictions ({f})")
    for module, name in sorted(world_uses):
        if module.startswith(("backends", "agents")) and name != "*":
            node = f"code:{module}.{name}"
            kind = ("propagation-solver" if module.startswith("backends")
                    else "detector-model" if name in ("design_of",) else "analysis-procedure")
            g.node(node, kind, 0, f"{module}.{name}", module=module)
            g.edge(node, "world", "implements", world, f"{world} imports {module}.{name}")
            for f in scientist:
                if (module, name) in imports(ROOT/f):
                    g.edge(node, f"predict:{f}", "implements", f,
                           f"{f} imports {module}.{name}")
    return g


# ---------------------------------------------------------------- runtime flow

KIND = dict(Theory="hypothesis", Proposal="experimental-design", Decision="decision-rule",
            Critique="analysis-procedure", Observation="observation",
            Posterior="conclusion", Assessment="conclusion")


def build(events, prefix="", world_module="worlds/analytical.py"):
    """Graph of one investigation from its journal events (ids starting with prefix)."""
    g = structure(Graph(), world_module)
    g.node("admission", "decision-rule", 0, "young_manifest + validate_manifest")
    mine = [e for e in events if e["id"].startswith(prefix)]
    rank = {e["id"]: i + 1 for i, e in enumerate(mine)}
    for e in mine:
        t = rank[e["id"]]
        if e["kind"] == "Analysis":
            method = e["data"]["method"]
            if method.startswith("evaluator"):
                g.node(e["id"], "evaluator-label", t, method)
                g.edge("world", e["id"], "generates", "run_full_demo.py",
                       "evaluator discloses the hidden truth after the run")
                continue
            kind = ("experimental-design" if method in ("design search",
                                                        "over-complete optical graph pruning")
                    else "conclusion" if method == "investigation summary"
                    else "hypothesis" if method == "theory origin"
                    else "analysis-procedure")
            g.node(e["id"], kind, t, method)
        else:
            g.node(e["id"], KIND.get(e["kind"], "analysis-procedure"), t, e["kind"])
        for p in e["parents"]:
            if p not in g.nodes:
                continue
            src, dst = g.nodes[p], g.nodes[e["id"]]
            kind = {("conclusion", "experimental-design"): "selects",
                    ("hypothesis", "experimental-design"): "selects",
                    ("decision-rule", "observation"): "selects",
                    ("observation", "analysis-procedure"): "reads",
                    ("observation", "conclusion"): "supports"}.get((src.type, dst.type),
                                                                   "derived-from")
            g.edge(p, e["id"], kind, "journal", "parent link in the hash-chained journal")
        if e["kind"] == "Observation":
            g.edge("world", e["id"], "generates", "benchmarks/world.py",
                   "instrument returned these ADU values")
        if e["kind"] == "Decision" and e["data"]["status"].startswith(("admitted", "rejected")):
            g.edge("admission", e["id"], "evaluates", "agents/manifest.py",
                   "Rust and structural verdict")
    # Observations inform every later posterior, which is adaptive inference.
    posts = [n for n in g.nodes.values() if n.type == "conclusion"]
    for o in [n for n in g.nodes.values() if n.type == "observation"]:
        for p in posts:
            if p.time > o.time and not any(x.src == o.id and x.dst == p.id for x in g.edges):
                g.edge(o.id, p.id, "supports", "agents/inference.py",
                       "every fit uses all earlier batches")
    return g
