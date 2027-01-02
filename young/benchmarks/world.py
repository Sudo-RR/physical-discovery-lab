"""Evaluator-side simulated instrument. Run as a separate process.

    world.py TRUTH_FD AUDIT_FD

The hidden truth arrives once on TRUTH_FD. The agent channel (stdin/stdout)
accepts only `capabilities` and `execute`; anything else is refused. When the
agent channel closes, the evaluator audit (every decision and every executed
manifest) is written to AUDIT_FD, which only the evaluator holds. Every
manifest is validated structurally and by the Rust guard on the instrument's
own snapshot before anything is simulated. Execution mode is simulation only.
"""
import os
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agents import manifest as eac  # noqa: E402  (admission only: validation and guard)
import worlds  # noqa: E402


class World:
    def __init__(self, truth):
        self.truth = truth
        self.rng = np.random.default_rng(truth["seed"])
        self.spent = 0
        self.acquisitions = 0
        self.log = []

    def snapshot(self, manifest):
        snap = eac.nominal_snapshot(manifest, self.spent)
        snap["budget"] = self.truth.get("budget", eac.CAPABILITIES["budget_positions"])
        return snap

    def execute(self, manifest):
        if not isinstance(manifest, dict):
            return dict(status="refused", reasons=["structure: manifest must be an object"],
                        assurance="rejected")
        errors = eac.validate_manifest(manifest)
        verdict = (dict(admitted=False, reasons=["structure: " + e for e in errors],
                        assurance="rejected") if errors
                   else eac.check(manifest, self.snapshot(manifest)))
        allowed = eac.authorise_execution(verdict, "simulation")
        self.log.append(dict(admitted=verdict["admitted"], reasons=verdict["reasons"],
                             assurance=verdict["assurance"], executed=allowed,
                             manifest=manifest if allowed else None, spent=self.spent))
        if not allowed:
            return dict(status="refused", reasons=verdict["reasons"],
                        assurance=verdict["assurance"])
        adu, x = self.render(manifest)
        self.spent += len(x)
        return dict(status="ok", adu=adu.tolist(), assurance=verdict["assurance"],
                    mode="simulation")


    def render(self, manifest, noise=None):
        """ADU for an admitted manifest. noise=False gives the noise-free expectation
        (evaluator use only: it needs the hidden truth)."""
        f = self.truth["faults"]
        mut = dict(self.truth.get("mutations", []))
        k = self.acquisitions
        self.acquisitions += 1
        spec, ex, det = manifest["specification"], manifest["execution"], eac.CAPABILITIES["detector"]
        binning = int(mut.get("pixel-binning", f.get("binning", 1)))
        drift = 1 + self.rng.normal()*f.get("drift_ppm", 0.)*1e-6
        # The apparatus is read from the integer manifest here, not through scientist code.
        app = dict(slits=spec["slits"], slit_um=float(spec["slit_um"]),
                   separation_um=float(spec["separation_um"]),
                   wavelength_nm=float(spec["wavelength_nm"]),
                   distance_mm=float(spec["distance_mm"])*drift, tag_deg=spec["tag_deg"],
                   analyser_deg=spec["analyser_deg"], manifest=manifest, binning=binning)
        from mutations.executor import app_mutations
        app.update(app_mutations(self.truth.get("mutations", []), app))
        flux = (eac.CAPABILITIES["flux_per_power"]*ex["power"]/ex["divisor"]
                * f.get("flux_scale", 1.)*mut.get("source-intensity", 1.))
        pitch = spec["pitch_um"]*binning
        n = det["integration_samples"]
        x = np.asarray(spec["positions_um"], float)
        # Detector position errors: displacement, alignment drift, vibration, sign fault.
        shift = mut.get("detector-displacement", 0.) + k*mut.get("alignment-drift", 0.)
        if mut.get("vibration"):
            shift += self.rng.normal(0, mut["vibration"])
        if mut.get("coordinate-sign-error"):
            actual = -x + shift if not shift else x - shift
        else:
            actual = x + shift
        samples = actual[:, None] + ((np.arange(n)+.5)/n-.5)*pitch
        open_ = spec["shutter"] == "open"
        law = worlds.load(self.truth.get("world", "W0"))
        signal = law.intensity(self.truth["physics"], app, samples).mean(1) if open_ else 0*x
        if open_:
            window = 50*app["distance_mm"]*1000/1000
            signal = signal*(1 + mut.get("sensitivity-gradient", 0.)*x/window)
            signal = signal + mut.get("background-light", 0.)
            frac = mut.get("dead-pixels", 0.)
            if frac:
                dead = (np.abs(np.sin(x*12.9898 + 78.233))*43758.5453) % 1 < frac
                signal = np.where(dead, 0., signal)
        t = ex["exposure_ms"]/1000
        dark = det["dark_e_s"] + f.get("dark_e_s", 0.) + mut.get("dark-excess", 0.)
        electrons = t*(signal*flux*pitch*det["efficiency"] + dark)
        if (self.truth["backend"] == "shot-read") if noise is None else noise:
            electrons = self.rng.poisson(np.maximum(electrons, 0)) + \
                self.rng.normal(0, det["read_sigma_e"], x.shape)
        full = det["saturation_e"]*mut.get("saturation-lower", 1.)
        beta = mut.get("nonlinearity", 0.)
        electrons = electrons*(1 - beta*np.clip(electrons, 0, None)/full)
        if mut.get("double-dark-subtraction"):
            electrons = np.maximum(electrons - t*det["dark_e_s"], 0)
        gain = det["gain_adu_per_e"]*mut.get("gain-error", 1.)*(1 + k*mut.get("calibration-drift", 0.))
        top = (2**det["bit_depth"]-1)*mut.get("wrong-clipping", 1.)
        adu = np.clip(np.rint(np.minimum(electrons, full)*gain), 0, top)
        return adu, x


AGENT_OPERATIONS = ("capabilities", "execute")


def serve(truth_stream, stream_in, stream_out, audit_stream):
    world = World(json.loads(truth_stream.read()))
    for raw in stream_in:
        try:
            request = json.loads(raw)
            op = request.get("op") if isinstance(request, dict) else None
            if op not in AGENT_OPERATIONS:
                reply = dict(status="error", reasons=["operation not available to the agent"])
            elif op == "capabilities":
                reply = eac.CAPABILITIES
            else:
                reply = world.execute(request.get("manifest"))
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            reply = dict(status="error", reasons=[type(exc).__name__])
        stream_out.write(json.dumps(reply) + "\n")
        stream_out.flush()
    audit_stream.write(json.dumps(dict(decisions=world.log, spent=world.spent)))
    audit_stream.flush()


if __name__ == "__main__":
    with os.fdopen(int(sys.argv[1])) as truth, os.fdopen(int(sys.argv[2]), "w") as audit:
        serve(truth, sys.stdin, sys.stdout, audit)
