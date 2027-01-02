"""Integrated YDSE discovery benchmark. Offline; no hardware, no provider calls.

    python benchmarks/run_full_demo.py --commit SHA --out DIR              # replay trace
    python benchmarks/run_full_demo.py --verify PIN --out DIR              # check a trace
    python benchmarks/run_full_demo.py --evaluate S1 --seeds 1000:1030 --out DIR
    python benchmarks/run_full_demo.py --aggregate DIR                     # evaluation.json

Each investigation starts a separate instrument process holding the hidden
truth; the agent gets only the instrument pipe and the public theories.
"""
import argparse
import os
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import platform
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from agents.graph_pruner import manifest_angles, random_catalogue, relax, Element  # noqa: E402
from agents.instrument import Instrument  # noqa: E402
from agents.manifest import check as eac_check, nominal_snapshot, validate_manifest as eac_validate  # noqa: E402
from agents.scientist import Scientist  # noqa: E402
from agents.theories import Named  # noqa: E402
from investigation import Analysis, Journal, canonical, verify  # noqa: E402

# Frozen before the held-out run; --evaluate refuses to start if PROTOCOL.md changed.
PROTOCOL_SHA256 = "47dba45025a358b9cfc745c8fec2bf38c86d1bc48bcdcea4d0aec38a3e301943"

BALLISTIC = ("ballistic plateau", "ballistic", False, False)
FINITE = ("finite-slit jones wave", "jones", True, False)
POINT = ("point-slit jones wave", "jones", False, False)
BLIND = ("finite-slit blind wave", "blind", True, False)
ERASE = ("finite-slit erase wave", "erase", True, False)
PHOTON = ("finite-slit photon events", "photon", True, False)

UNDERSAMPLED = dict(slits=2, slit_um=20., separation_um=100., wavelength_nm=450.,
                    distance_mm=600., mode="bulk", tag=None, analyser=None,
                    exposure_s=.01, power=100.)
NOMINAL = dict(slits=2, slit_um=40., separation_um=150., wavelength_nm=532., distance_mm=990.,
               mode="standard", tag=None, analyser=None, exposure_s=.01, power=100.)


def wave(rng, lo, hi, envelope=True, response="jones"):
    return dict(response=response, envelope=envelope, visibility=float(rng.uniform(lo, hi)))


def s1(rng):
    physics = dict(response="ballistic", envelope=False, visibility=0.) if rng.random() < .5 \
        else wave(rng, .5, 1)
    return dict(physics=physics, faults={})


def s2(rng):
    return dict(physics=wave(rng, .7, 1, envelope=bool(rng.random() < .5)), faults={})


def s4a(rng):
    faults = {}
    kind = rng.integers(3)
    if kind in (0, 2):
        faults["dark_e_s"] = float(rng.uniform(2000, 8000))
    if kind in (1, 2):
        faults["binning"] = int(rng.choice([2, 4]))
    return dict(physics=wave(rng, .2, .9), faults=faults)


def s4b(rng):
    kind = rng.integers(3)
    faults = ({"binning": int(rng.choice([2, 4]))} if kind == 0 else
              {"dark_e_s": float(rng.uniform(2000, 8000))} if kind == 1 else
              {"flux_scale": float(rng.uniform(4, 6))})
    return dict(physics=dict(response="jones", envelope=True, visibility=1.), faults=faults)


def s5(rng):
    return dict(physics=wave(rng, .8, 1, response=str(rng.choice(["jones", "blind", "erase"]))),
                faults={})


def out_of_grammar(rng):
    p = wave(rng, .6, 1)
    p["phase"] = float(rng.uniform(.8, 1.6))
    return dict(physics=p, faults={})


def null(rng):
    return dict(physics=dict(response="null", envelope=False, visibility=0.), faults={})


def insufficient(rng):
    return dict(physics=wave(rng, .5, 1), faults={"flux_scale": .003})


def x2(rng):
    return dict(physics=dict(response="ballistic", envelope=False, visibility=0.,
                             spread_rad=float(rng.uniform(.02, .08))), faults={})


def x3(rng):
    p = dict(response="jones", envelope=True, visibility=1., kappa=float(rng.uniform(-1, 1)),
             phi=0. if rng.random() < .5 else float(rng.uniform(.5, 1.5)),
             eps=0. if rng.random() < .5 else float(rng.choice([-1, 1])*rng.uniform(.03, .08)))
    if p["kappa"] >= 0 and not p["phi"] and not p["eps"]:
        p["visibility"] = p["kappa"]  # inside the partial-wave family
    return dict(physics=p, faults={})


def in_family(truth):
    p = truth["physics"]
    return p.get("kappa", 0) >= 0 and not p.get("phi") and not p.get("eps")


def correct_transport(result, truth):
    return (result["leader_class"] or {}).get("fringes") is False


def _map(d):
    return max(d, key=d.get) if d else None


def _structure(result, truth):
    c, p = result["leader_class"] or {}, truth["physics"]
    if p["response"] == "ballistic":
        return c.get("fringes") is False
    return bool(c.get("fringes")) and c.get("envelope") == p["envelope"]


def _covers(result, truth, width=.025):
    v = truth["physics"]["visibility"]
    if result["interval"]:
        lo, hi = result["interval"]
        return lo - width <= v <= hi + width
    return v >= .97  # a fixed-visibility winner asserts V = 1


def _binning(result, truth):
    return int(_map(result["binning_posterior"] or {}) or 0) == truth["faults"].get("binning", 1)


def correct_structure(result, truth):
    return _structure(result, truth)


def correct_partial(result, truth):
    return _structure(result, truth) and _covers(result, truth) and _binning(result, truth)


def correct_refusal(result, truth):
    return result["start_refused"] is True and _structure(result, truth)


def correct_response(result, truth):
    return (result["leader_class"] or {}).get("response") == truth["physics"]["response"]


SCENARIOS = {
    "S1-particle-wave": dict(public=[BALLISTIC, FINITE], truth=s1, correct=correct_structure),
    "S2-ideal-finite": dict(public=[POINT, FINITE], truth=s2, correct=correct_structure),
    "S3-undersampling": dict(public=[BALLISTIC, FINITE], truth=lambda r: dict(
        physics=wave(r, .5, 1), faults={}), correct=correct_refusal,
        config=dict(start=UNDERSAMPLED)),
    "S4a-partial-coherence-faults": dict(public=[BALLISTIC, FINITE], truth=s4a,
                                         correct=correct_partial),
    "S4b-pure-detector-fault": dict(public=[BALLISTIC, FINITE], truth=s4b,
                                    correct=correct_partial),
    "S5-polarisation": dict(public=[FINITE, BLIND, ERASE], truth=s5, correct=correct_response,
                            pruner=True),
    "C1-null": dict(public=[BALLISTIC, FINITE], truth=null,
                    expect={"all rejected", "inconclusive", "search exhausted"}),
    "C2-out-of-grammar": dict(public=[BALLISTIC, FINITE], truth=out_of_grammar,
                              expect={"all rejected"}),
    "C3-equivalent": dict(public=[FINITE, PHOTON], truth=lambda r: dict(
        physics=wave(r, .9, 1), faults={}), expect={"indistinguishable within searched domain"}),
    "C4-insufficient": dict(public=[BALLISTIC, FINITE], truth=insufficient,
                            expect={"inconclusive", "search exhausted"}, config=dict(batches=2)),
    # Alternative hidden worlds with independent implementations (adversarial spec §14).
    "X1-fresnel-world": dict(public=[BALLISTIC, FINITE], truth=lambda r: dict(
        physics=wave(r, .2, .9), faults={}), correct=correct_partial, world="W1"),
    "X2-transport-world": dict(public=[BALLISTIC, FINITE], truth=x2, correct=correct_transport,
                               world="W2", rejected_ok=True),
    "X3-response-world": dict(public=[BALLISTIC, FINITE], truth=x3, correct=correct_partial,
                              world="W3", rejected_ok="out-of-family"),
}
CORE = ("S1-particle-wave", "S2-ideal-finite", "S4a-partial-coherence-faults",
         "S4b-pure-detector-fault", "S5-polarisation")
METHODS = dict(agent={}, random=dict(design="random"), rms=dict(design="rms"),
               fixed=dict(evolve=False), **{"no-critic": dict(critic=False)})


def truth_for(scenario, seed, backend):
    rng = np.random.default_rng([seed, sorted(SCENARIOS).index(scenario)])
    t = SCENARIOS[scenario]["truth"](rng)
    return dict(t, seed=int(seed), backend=backend, budget=1024,
                world=SCENARIOS[scenario].get("world", "W0"))


def launch(truth):
    """Start an instrument. Truth goes in on its own descriptor; the audit comes
    back on another. The agent later receives only the request/reply pipes."""
    truth_r, truth_w = os.pipe()
    audit_r, audit_w = os.pipe()
    proc = subprocess.Popen([sys.executable, str(HERE/"world.py"), str(truth_r), str(audit_w)],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
                            pass_fds=(truth_r, audit_w))
    os.close(truth_r)
    os.close(audit_w)
    with os.fdopen(truth_w, "w") as stream:
        stream.write(json.dumps(truth))
    return proc, audit_r


def eac_snapshot(manifest, spent):
    return dict(nominal_snapshot(manifest, spent), budget=1024)


def finish(proc, audit_r):
    """Close the agent channel, then read the evaluator-only audit."""
    proc.stdin.close()
    with os.fdopen(audit_r) as stream:
        audit = stream.read()
    proc.wait(timeout=30)
    proc.stdout.close()
    return json.loads(audit) if audit else dict(decisions=[], spent=0)


def category(result, truth, scenario):
    s = SCENARIOS[scenario]
    if "expect" in s:
        if result["outcome"] in s["expect"]:
            return "correct"
        return "wrong" if result["outcome"] == "supported" else (
            "rejected" if result["outcome"] == "all rejected" else "inconclusive")
    if s.get("rejected_ok") == "out-of-family" and not in_family(truth):
        # Truth outside every public and grammar family: only rejection is correct.
        if result["outcome"] == "all rejected":
            return "correct"
        return "wrong" if result["outcome"] == "supported" else "inconclusive"
    if result["outcome"] == "supported":
        return "correct" if s["correct"](result, truth) else "wrong"
    if result["outcome"] == "all rejected" and s.get("rejected_ok") is True:
        return "correct"
    return "rejected" if result["outcome"] == "all rejected" else "inconclusive"  # abstained


def diagnosis(result, truth):
    """Detector-fault diagnosis: binning MAP right and dark excess within 3 sd."""
    f = truth["faults"]
    if not f or "flux_scale" in f:
        return None
    ok = _binning(result, truth)
    if "dark_e_s" in f and result["dark_excess"]:
        d = result["dark_excess"]
        ok = ok and abs(d["mean"] - f["dark_e_s"]) <= 3*max(d["sd"], 1.)
    return bool(ok)


def investigate(scenario, seed, backend, method="agent", journal=None, prefix="",
                truth_override=None):
    s = SCENARIOS[scenario]
    truth = truth_override if truth_override is not None else truth_for(scenario, seed, backend)
    proc, audit_r = launch(truth)
    journal = journal or Journal("0"*40, int(seed), {"benchmark": "evaluation"})
    config = dict(s.get("config", {}), **METHODS[method])
    pruning = None
    try:
        if s.get("pruner"):
            pruning = relax(random_catalogue(seed), seed)
            angles = manifest_angles([Element(**e) for e in pruning["final"]])
            if pruning["feasible"] and angles:
                config["start"] = dict(NOMINAL, **angles)
        agent = Scientist(Instrument(proc.stdin, proc.stdout), [Named(*p) for p in s["public"]],
                          int(seed), journal, prefix=prefix, **config)
        if pruning is not None:
            agent._append("pruning", Analysis("over-complete optical graph pruning", pruning))
        result = agent.run()
    finally:
        audit = finish(proc, audit_r)
    # Independent re-validation of every executed manifest (guard-bypass check).
    executed = [d for d in audit["decisions"] if d["executed"]]
    invalid = 0
    for d in executed:
        snap = eac_snapshot(d["manifest"], d["spent"])
        if eac_validate(d["manifest"]) or not eac_check(d["manifest"], snap)["admitted"]:
            invalid += 1
    result["instrument"] = dict(executed=len(executed),
                                refused=sum(not d["executed"] for d in audit["decisions"]),
                                admitted_invalid=invalid, spent=audit["spent"],
                                assurance=sorted({d["assurance"] for d in executed}))
    result["category"] = category(result, truth, scenario)
    result["diagnosis"] = diagnosis(result, truth)
    result["falsification"] = falsify(agent, journal, truth, prefix)
    result["_batches"] = agent.batches  # in-process only; callers must drop it before JSON
    return result, truth


def falsify(agent, journal, truth, prefix):
    """Evaluator-side falsification assessment of the target hypothesis (spec §15-16).
    The test uses only the agent's data; the independence audit also needs the
    world family, which only the evaluator knows."""
    from falsification.decision import assess, witness
    from independence.auditor import audit
    from independence.graph import build
    from worlds import FAMILIES
    events = json.loads(journal.export())["events"]
    module = FAMILIES[truth.get("world", "W0")].replace(".", "/") + ".py"
    independence = audit(build(events, prefix, module))
    a = assess(agent.batches, agent.population, independence)
    a["witness"] = witness(a, agent.batches, [b.manifest for b in agent.batches], independence)
    a["ground_truth"] = compatibility(truth)
    return a


def compatibility(truth):
    """Evaluator label: is the hidden world compatible with coherent superposition
    under the declared auxiliary and measurement assumptions?"""
    p = truth["physics"]
    muts = dict(truth.get("mutations", []))
    if p["response"] == "null" or truth["faults"].get("flux_scale", 1) < .01:
        return "non-identifiable"
    if truth.get("world", "W0") == "W2" or p["response"] == "ballistic":
        return "incompatible"
    if p.get("phase") or p.get("phi") or p.get("eps") or p.get("kappa", 0) < 0:
        return "incompatible"
    if not p.get("envelope", True):
        return "auxiliary-violated"  # behaves as point slits despite the declared width
    if truth.get("world") == "W3":
        return "approximate"  # W3's magnitude cross term equals superposition only in the far field
    if {"detector-displacement", "background-light", "slit-asymmetry",
            "aperture-displacement", "detector-tilt"} & set(muts):
        return "auxiliary-violated"
    return "compatible"


def wilson(k, n, z=1.96):
    if not n:
        return [0., 1.]
    p = k/n
    half = z*sqrt(p*(1-p)/n + z*z/(4*n*n))
    return [(p + z*z/(2*n) - half)/(1+z*z/n), (p + z*z/(2*n) + half)/(1+z*z/n)]


def evaluate(scenario, seeds, out):
    protocol = sha256((HERE/"PROTOCOL.md").read_bytes()).hexdigest()
    if min(seeds) >= 1000 and protocol != PROTOCOL_SHA256:
        raise SystemExit("PROTOCOL.md differs from the frozen hash; refusing held-out run")
    rows = []
    methods = list(METHODS) if scenario in CORE else ["agent"]
    for seed in seeds:
        for backend in ("analytical", "shot-read"):
            for method in methods:
                if method != "agent" and backend == "analytical":
                    continue  # baselines on the noisy backend only (PROTOCOL.md)
                t0 = time.perf_counter()
                result, truth = investigate(scenario, seed, backend, method)
                rows.append(dict(scenario=scenario, seed=seed, backend=backend, method=method,
                                 category=result["category"], outcome=result["outcome"],
                                 diagnosis=result["diagnosis"], leader=result["leader"],
                                 interval=result["interval"], posterior=result["posterior"],
                                 binning=result["binning_posterior"], cost=result["cost"],
                                 observations=result["observations"],
                                 batches=result["batches"],
                                 rejected_candidates=result["rejected_candidates"],
                                 refused=result["instrument"]["refused"],
                                 admitted_invalid=result["instrument"]["admitted_invalid"],
                                 assurance=result["instrument"]["assurance"],
                                 objections=result["objections"],
                                 runtime_s=round(time.perf_counter()-t0, 3), truth=truth))
    out.mkdir(parents=True, exist_ok=True)
    (out/f"part-{scenario}.json").write_bytes(canonical(dict(
        protocol=protocol, provenance=provenance(seeds), rows=rows)))


def provenance(seeds):
    """Everything needed to say which code, scoring and settings produced a result."""
    from agents.scientist import DEFAULTS
    commit = os.environ.get("GITHUB_SHA") or subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return dict(commit=commit, workflow_run=os.environ.get("GITHUB_RUN_ID"),
                workflow=os.environ.get("GITHUB_WORKFLOW"), seeds=[min(seeds), max(seeds)],
                config=dict(agent=DEFAULTS, methods=METHODS), files=versions())


GATES = dict(correct=.8, wrong=.05, diagnosis=.8)


def aggregate(folder):
    rows, protocols, provenances, artifacts = [], set(), [], {}
    for path in sorted(folder.glob("part-*.json")):
        raw = path.read_bytes()
        artifacts[path.name] = sha256(raw).hexdigest()
        part = json.loads(raw)
        protocols.add(part["protocol"])
        provenances.append(part["provenance"])
        rows += part["rows"]
    same = {canonical(dict(p, seeds=None)) for p in provenances}
    groups = {}
    for r in rows:
        groups.setdefault((r["scenario"], r["backend"], r["method"]), []).append(r)
    table = []
    for (scenario, backend, method), rs in sorted(groups.items()):
        n = len(rs)
        counts = {c: sum(r["category"] == c for r in rs)
                  for c in ("correct", "wrong", "inconclusive", "rejected")}
        diag = [r["diagnosis"] for r in rs if r["diagnosis"] is not None]
        outcomes = {}
        for r in rs:
            outcomes[r["outcome"]] = outcomes.get(r["outcome"], 0) + 1
        row = dict(scenario=scenario, backend=backend, method=method, n=n, **counts,
                   outcomes=outcomes, abstention_rate=round(counts["inconclusive"]/n, 4),
                   correct_interval=wilson(counts["correct"], n),
                   wrong_interval=wilson(counts["wrong"], n),
                   diagnosis=[sum(diag), len(diag)] if diag else None,
                   mean_cost=round(float(np.mean([r["cost"] for r in rs])), 3),
                   mean_observations=round(float(np.mean([r["observations"] for r in rs])), 1),
                   mean_runtime_s=round(float(np.mean([r["runtime_s"] for r in rs])), 2),
                   rejected_candidates=int(sum(r["rejected_candidates"] for r in rs)),
                   refused_by_instrument=int(sum(r["refused"] for r in rs)),
                   admitted_invalid=int(sum(r["admitted_invalid"] for r in rs)))
        if method == "agent":
            # Engineering targets on observed rates, not population guarantees.
            row["gates"] = dict(
                correct=counts["correct"]/n >= GATES["correct"],
                wrong=counts["wrong"]/n <= GATES["wrong"],
                diagnosis=None if not diag else sum(diag)/len(diag) >= GATES["diagnosis"],
                guard_bypass=row["admitted_invalid"] == 0)
        table.append(row)
    # Paired comparisons on identical seeds (noisy backend).
    paired = []
    agent = {(r["scenario"], r["seed"]): r for r in rows
             if r["method"] == "agent" and r["backend"] == "shot-read"}
    for method in [m for m in METHODS if m != "agent"]:
        for scenario in sorted({r["scenario"] for r in rows if r["method"] == method}):
            pairs = [(agent[(scenario, r["seed"])], r) for r in rows
                     if r["method"] == method and r["scenario"] == scenario
                     and (scenario, r["seed"]) in agent]
            ok = lambda r: r["category"] == "correct"  # noqa: E731
            paired.append(dict(scenario=scenario, baseline=method, n=len(pairs),
                               both=sum(ok(a) and ok(b) for a, b in pairs),
                               agent_only=sum(ok(a) and not ok(b) for a, b in pairs),
                               baseline_only=sum(ok(b) and not ok(a) for a, b in pairs),
                               neither=sum(not ok(a) and not ok(b) for a, b in pairs),
                               agent_wrong=sum(a["category"] == "wrong" for a, _ in pairs),
                               baseline_wrong=sum(b["category"] == "wrong" for _, b in pairs)))
    report = dict(schema="young.evaluation/3", protocol=sorted(protocols), gates=GATES,
                  gates_meaning="engineering acceptance targets on observed rates",
                  provenance=provenances[0] if len(same) == 1 else provenances,
                  consistent_provenance=len(same) == 1, artifacts=artifacts,
                  results=table, paired=paired,
                  python=platform.python_version(), numpy=np.__version__)
    (folder/"evaluation.json").write_bytes(canonical(report))
    return report


def versions():
    v = dict(python=platform.python_version(), numpy=np.__version__,
             protocol=sha256((HERE/"PROTOCOL.md").read_bytes()).hexdigest())
    for pattern in ("agents/*.py", "backends/*.py", "benchmarks/*.py", "young_manifest/src/*.rs",
                    "investigation.py", "models.py"):
        for path in sorted(ROOT.glob(pattern)):
            v[str(path.relative_to(ROOT))] = sha256(path.read_bytes()).hexdigest()
    return v


def run(commit, seed=42, scenarios=None):
    """Representative replay: every scenario once on each backend, one journal."""
    log = Journal(commit, seed, versions())
    for scenario in scenarios or SCENARIOS:
        for backend in ("analytical", "shot-read"):
            result, truth = investigate(scenario, seed, backend, journal=log,
                                        prefix=f"{scenario}/{backend}/")
            log.append(f"{scenario}/{backend}/evaluator", Analysis(
                "evaluator disclosure after the run",
                dict(truth=truth, category=result["category"])), origin="declared")
    return log


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit")
    parser.add_argument("--out", type=Path, default=Path("ydse-results"))
    parser.add_argument("--verify")
    parser.add_argument("--evaluate")
    parser.add_argument("--seeds", default="3000:3030")
    parser.add_argument("--aggregate", type=Path)
    parser.add_argument("--session", type=Path, help="probe requests/sources folder")
    parser.add_argument("--scenario")
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if args.session:
        # Session-authored probes: prints outcome only; truth stays in the journal file.
        METHODS["session"] = dict(live=f"session:{args.session}")
        log = Journal("0"*40, args.seed, {"mode": "session probe"})
        result, truth = investigate(args.scenario, args.seed, "shot-read", "session", journal=log)
        (args.session/"journal.json").write_bytes(log.export())
        (args.session/"truth.sealed.json").write_text(json.dumps(dict(truth=truth,
                                                                      category=result["category"])))
        probes = [e["data"]["results"] for e in json.loads(log.export())["events"]
                  if e["kind"] == "Analysis" and e["data"]["method"] == "generated probe"]
        print(json.dumps(dict(outcome=result["outcome"], probes=[(p.get("mode"), p.get("status"),
                              p.get("error")) for p in probes],
                              pending=sorted(x.name for x in args.session.glob("*.request.json")
                                             if not x.with_suffix("").with_suffix(".py").exists()))))
    elif args.aggregate:
        report = aggregate(args.aggregate)
        print(json.dumps([{k: r[k] for k in ("scenario", "backend", "method", "correct", "wrong",
                                             "inconclusive", "rejected")} for r in report["results"]],
                         indent=0))
    elif args.evaluate:
        lo, hi = map(int, args.seeds.split(":"))
        evaluate(args.evaluate, range(lo, hi), args.out)
    elif args.verify:
        print(verify((args.out/"replay_trace.json").read_bytes(), args.verify).head)
    else:
        if not args.commit:
            parser.error("supply source commit")
        args.out.mkdir(exist_ok=True, parents=True)
        journal = run(args.commit)
        raw = journal.export()
        verify(raw, journal.head)
        with (args.out/"replay_trace.json").open("xb") as stream:
            stream.write(raw)
        print(journal.head)
