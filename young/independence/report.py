"""Audit every investigation in a replay trace.

    python -m independence.report benchmarks/replay_trace.json > independence_audit.json
"""
import json
import sys

from independence.auditor import audit
from independence.graph import build
from independence.registry import ydse


def run(trace):
    events = trace["events"]
    runs = sorted({"/".join(e["id"].split("/")[:2]) for e in events})
    registry = ydse(trace["header"]["commit"])
    out = []
    from worlds import FAMILIES
    for r in runs:
        disclosed = [e for e in events if e["id"] == r + "/evaluator"]
        family = disclosed[0]["data"]["results"]["truth"].get("world", "W0") if disclosed else "W0"
        g = build(events, r + "/", FAMILIES[family].replace(".", "/") + ".py")
        report = audit(g)
        out.append(dict(investigation=r, world=family, graph_sha256=g.export()["sha256"], **report))
    return dict(schema="young.independence/1", commit=trace["header"]["commit"],
                registry=registry.export(), target=[a.id for a in registry.targets()],
                investigations=out)


if __name__ == "__main__":
    with open(sys.argv[1]) as stream:
        print(json.dumps(run(json.load(stream)), indent=1, default=str))
