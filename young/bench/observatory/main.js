import { overview } from "./atlas.js";
import { replayFrame, wireReplay } from "./replay.mjs";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

const $ = (id) => document.getElementById(id),
  data = window.CAMPAIGN,
  cases = data.candidates.slice();
const names = [
  "Coherent reference",
  "No interference term",
  "Partial coherence",
  "Phase-law alternative",
  "Wavelength detuning",
  "Slit spacing change",
  "Out-of-travel rail",
  "Vibration / jitter",
  "Detector displacement",
  "Offset exceeds range",
  "Insufficient quadrature",
  "Pitch unit mismatch",
  "Calibration missing",
];
const cats = {
  control: "Reference",
  model: "Model intervention",
  parametric: "Source parameters",
  geometric: "Geometry",
  environmental: "Environment",
  instrumental: "Detector alignment",
  numerical: "Numerical support",
  implementation: "Implementation",
  operational: "Operational readiness",
};
const name = (c) =>
  names[c.id] ||
  "Detector offset " +
    (c.profile.offset_um > 0 ? "+" : "") +
    c.profile.offset_um +
    " μm";
const status = (c) =>
  ({
    admissible: "Admitted",
    inadmissible: "Blocked",
    unresolved: "Unresolved",
  })[c.decision.status];
const cls = (c) =>
  ({ admissible: "ok", inadmissible: "bad", unresolved: "pending" })[
    c.decision.status
  ];
let selected = 0,
  filter = "all",
  lens = "claim",
  view = "cad";
let focusBefore = null;
const pad = (n) => String(n).padStart(2, "0");
const setupEqual = (a, b) =>
  JSON.stringify(a.setup) === JSON.stringify(b.setup);
import { rank, assess } from "./search.mjs";
const ledger = {
  "Source coherence":
    "Measure coherence independently of the fitted visibility.",
  "Apparatus geometry":
    "Measure wavelength, rail length, slit separation and width.",
  "Detector response":
    "Calibrate origin, pitch, dark counts, linearity and saturation.",
  Environment: "Record vibration and alignment drift throughout acquisition.",
  "Model selection":
    "Register uncertainty and the rejection rule before collecting blinded data.",
};
const historyLog = [];
let rival = 1,
  frozen = null,
  gridIndex = null;
const byId = (id) => document.getElementById(id);
const steps = [
  "Phenomenon",
  "Theory",
  "Criticism",
  "Experiment",
  "Assurance",
  "Empirical frontier",
];
const jobs = [
  "Assembly editor",
  "Optical studio",
  "Multiphysics",
  "Optical bench",
  "Design review",
  "Campaign control",
  "Proof inspector",
  "Campaign replay",
  "Prediction explorer",
  "Adaptive discovery",
  "Admission benchmark",
  "Lab handover",
];
function log(action) {
  historyLog.push({
    step: historyLog.length + 1,
    action,
    case: cases[selected].key ?? "campaign-" + selected,
  });
}
function chooseGrid(i) {
  const group = data.grid.slice(i, i + 4);
  gridIndex = i;
  cases.splice(
    0,
    4,
    ...group.map((c, j) => ({
      ...data.candidates[j],
      ...c,
      id: j,
      key: "grid-" + c.id,
    })),
  );
  select(rival, true);
  closeModal();
}
function search() {
  const rows = rank(data.grid, rival);
  return `<p>Which geometry most separates the reference from a rival? Rank 12 designs by RMS difference across 600 pixel means. Larger differences are easier to distinguish under equal independent noise. No uncertainty model has been fitted.</p>
 <label>Rival model <select id="rival">${[1, 2, 3].map((i) => `<option value="${i}" ${rival === i ? "selected" : ""}>${names[i]}</option>`).join("")}</select></label>
 <p>λ = 532 nm · slit width 40 μm · pitch 50 μm · ${data.verification}. The rail and separation vary together across a fixed grid.</p>
 <div class="rows">${rows.map(({ a, score }) => `<button class="row" data-grid="${a.id}" ${score === null ? "disabled" : ""}>${a.setup.rail_mm} mm rail · ${a.setup.centres_um} μm spacing · ${score === null ? "Blocked — " + a.decision.reasons.join(", ") : "RMS " + score.toFixed(5) + " →"}</button>`).join("")}</div>
 <p>Choosing a design replaces cases 00–03 as a group. Other interventions retain their original settings. The adaptive discovery workflow separately replays the repository’s proposal grid and information gain policy.</p><button id="resetGrid" class="secondary">Restore original campaign</button>`;
}
function atlas() {
  return [
    [
      "Physical",
      "Coherent addition",
      "Removing the cross term changes fringe contrast. This cannot distinguish every imaginable particle model.",
      1,
    ],
    [
      "Mathematical",
      "Phase law",
      "The carrier period follows from the stipulated paraxial relation. Change its frequency while preserving the envelope.",
      3,
    ],
    [
      "Apparatus",
      "Mechanical travel",
      "The commanded rail must fit the virtual travel envelope including tolerance.",
      6,
    ],
    [
      "Environment",
      "Stable propagation",
      "Two displaced evaluations approximate motion. Independent monitoring could separate motion from low coherence.",
      7,
    ],
    [
      "Measurement",
      "Detector origin",
      "Unknown registration shifts can mimic a disagreement with the phase model.",
      8,
    ],
    [
      "Numerical",
      "Pixel integration",
      "Unsupported quadrature undermines the computed means. Test convergence independently.",
      10,
    ],
    [
      "Implementation",
      "Consistent units",
      "A nanometre conversion error invalidates the pixel grid.",
      11,
    ],
    [
      "Operational",
      "Calibration",
      "An assertion of calibration needs independent instrument evidence.",
      12,
    ],
  ]
    .map(
      ([type, title, why, i]) =>
        `<div class="row"><span class="label">${type}</span><b>${title}</b><p>${why}</p><button class="secondary" data-probe="${i}">Test ${name(cases[i])} →</button></div>`,
    )
    .join("");
}
function freezeStudy() {
  const c = cases[selected];
  const models = cases
    .slice(0, 4)
    .filter((m) => setupEqual(c, m) && m.prediction);
  if (!c.prediction || !models.length) return;
  const record = {
    schema: "socrates.study/1",
    origin: "synthetic",
    physical_authority: false,
    verification: data.verification,
    sources: data.sha256,
    independentChecks: ledger,
    operationalReplays: data.operations[JSON.stringify(c.setup)] ?? null,
    seed: data.seed,
    design: c.setup,
    selected: c,
    models,
    assumptions: [
      "scalar far field",
      "shared diffraction envelope",
      "relative pixel means",
      "asserted calibration",
    ],
    rule: {
      metric: "pixel RMS",
      tolerance: 0.02,
      scope: "illustrative synthetic rehearsal only",
    },
    history: historyLog.slice(),
  };
  frozen = JSON.stringify(record);
  log("Froze synthetic comparison");
  openModal("rehearse");
}
function rehearsal() {
  const c = cases[selected],
    valid = c.prediction && cases.slice(0, 4).some((m) => setupEqual(m, c));
  return `<p>Register the four model predictions at the current geometry before selecting a synthetic outcome. Each model passes if its pixel RMS error is at most 0.02. This illustrative threshold has no empirical calibration.</p>
 ${valid ? '<button id="freezeStudy" class="secondary">Freeze new comparison at selected setup</button>' : "<p>Choose an admitted search design with matching rival profiles first.</p>"}
 ${frozen ? `<p id="frozenSummary"></p><label>Simulated outcome <select id="outcome"><option value="">Missing</option><option value="0">Reference</option><option value="1">No cross term</option><option value="2">Half visibility</option><option value="3">Modified phase</option><option value="flat">Uniform background</option></select></label><div id="assessment" aria-live="polite"></div><button class="secondary" id="saveStudy">Export frozen study</button>` : ""}
 <p>Real handover requires independent calibration, dark frames, detector uncertainty, blinded observations and a pre-registered selection rule. Download the frozen study before leaving this session.</p>`;
}
function wireStudy() {
  if (byId("freezeStudy")) byId("freezeStudy").onclick = freezeStudy;
  if (!frozen) return;
  const record = JSON.parse(frozen);
  byId("frozenSummary").textContent =
    "Frozen setup · " +
    record.design.rail_mm +
    " mm rail · " +
    record.design.centres_um +
    " μm spacing. Changing the live case leaves this comparison intact.";
  const outcome = byId("outcome");
  function evaluate() {
    const observation =
      outcome.value === ""
        ? null
        : outcome.value === "flat"
          ? Array(600).fill(0.35)
          : record.models[Number(outcome.value)].prediction;
    const verdict = assess(record.models, observation, record.rule.tolerance);
    byId("assessment").innerHTML =
      "<h3>" +
      verdict.result +
      "</h3>" +
      verdict.errors
        .map(
          (e, i) =>
            "<p>" + i + " · " + names[i] + " · RMS " + e.toFixed(5) + "</p>",
        )
        .join("");
    const result = { study: record, observation, verdict };
    byId("saveStudy").onclick = () => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([JSON.stringify(result, null, 2)], {
          type: "application/json",
        }),
      );
      a.download = "socrates-study.json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
    if (observation)
      log(
        "Rehearsal on " +
          record.design.rail_mm +
          " mm / " +
          record.design.centres_um +
          " μm · " +
          outcome.value +
          " · " +
          verdict.result,
      );
  }
  outcome.onchange = evaluate;
  evaluate();
}
function extra(kind) {
  const sections = {
    operations: [
      "Replay the selected apparatus",
      () => `<p>Precomputed Rust compile, execution guard and dispatch traces for the exact nominal geometry. Each run requests 1,000 events. The spacing contract is separate from the profile model. No hardware commands are sent.</p>
 <label>Scenario <select id="fault"><option value="none">Nominal</option><option value="busy:0">Station busy</option><option value="interlock:0">Interlock open</option><option value="budget">999-event budget</option></select></label>
 <pre id="trace" class="record" aria-live="polite"></pre>`,
    ],
    studio: [
      "Optical bench · reference render",
      () => '<p>Fixed view of case 00 at the original geometry. This ray-traced illustration does not follow bench edits or represent a physical observation.</p><img alt="Studio render of a finned laser, slit plate and detector on a circular optical table" style="width:100%;border-radius:18px" src="data:image/webp;base64,__STUDIO__">',
    ],
    search: ["Search experimental designs", search],
    atlas: [
      "Which assumptions can fail?",
      () => '<div class="rows">' + atlas() + "</div>",
    ],
    journal: [
      "Investigation history",
      () =>
        "<p>Session history · human choices and deterministic computations. No autonomous agent is running.</p><ol>" +
        historyLog
          .map((h) => "<li>" + h.case + " · " + h.action + "</li>")
          .join("") +
        "</ol>",
    ],
    platform: [
      "Laboratory workflows",
      () =>
        '<p>These tools open in a separate tab with their own study settings. Your current investigation stays open. Keep the three HTML files together.</p><div class="rows">' +
        jobs
          .map(
            (j, i) =>
              `<a class="row" target="_blank" rel="noopener" href="physical-lab.html#workflow-${i}">${j} ↗</a>`,
          )
          .join("") +
        "</div>",
    ],
    rehearse: ["Rehearse a model comparison", rehearsal],
    evidence: [
      "Inspect Lean evidence",
      () =>
        "<p>Source snapshot · no local proof replay in this interface. Carrier periodicity applies to the coherent carrier alone. The optical design bounds require their stated hypotheses. Neither guarantee establishes calibration or empirical validity.</p>" +
        "<p>Aristotle reports 27 proved and five open records across three runs. Three termination claims and two external bridges remain open. The reports omit Rust proof bodies. Inspect each report below.</p>" +
        Object.entries({ ...data.reports, ...data.lean })
          .map(
            ([file, src]) =>
              `<details class="row"><summary>${file}</summary><pre class="record">${src.replaceAll("&", "&amp;").replaceAll("<", "&lt;")}</pre></details>`,
          )
          .join(""),
    ],
    guide: [
      "What can the double slit tell us about light?",
      () =>
        '<p>Two apertures can produce bright and dark bands. Could a different explanation predict the same spatial profile? Follow the investigation at the selected settings.</p><div class="rows">' +
        steps
          .map(
            (s, i) =>
              `<button class="row" data-step="${i}"><b>${s}</b>${["Inspect the predicted detector image", "Derive the fringe scale", "Trace a vulnerable assumption", "Find a distinguishing setup", "Read the conditional Lean statements", "Freeze predictions and challenge every model"][i]}</button>`,
          )
          .join("") +
        "</div>",
    ],
  };
  return sections[kind];
}
function wireExtra(kind) {
  if (kind === "operations") {
    const c = cases[selected],
      traces = data.operations[JSON.stringify(c.setup)],
      fault = byId("fault");
    const replay = () => {
      const run = c.prediction && traces?.[fault.value];
      byId("trace").textContent = run
        ? JSON.stringify(run, null, 2)
        : c.prediction
          ? "No Rust trace in this build."
          : "Withheld: " + c.decision.reasons.join(", ");
      if (run) log("Policy replay " + fault.value + " · " + run.status);
    };
    fault.onchange = replay;
    replay();
  }
  if (kind === "rehearse") wireStudy();
  if (kind === "search") {
    byId("rival").onchange = (e) => {
      rival = Number(e.target.value);
      refreshOverview();
      openModal("search");
    };
    byId("resetGrid").onclick = () => {
      gridIndex = null;
      cases.splice(0, 4, ...data.candidates.slice(0, 4));
      select(0, true);
      closeModal();
    };
  }
  document
    .querySelectorAll("[data-grid]")
    .forEach((b) => (b.onclick = () => chooseGrid(Number(b.dataset.grid))));
  document.querySelectorAll("[data-probe]").forEach(
    (b) =>
      (b.onclick = () => {
        closeModal();
        select(Number(b.dataset.probe), true);
        document.querySelector('[data-lens="test"]').click();
      }),
  );
  document.querySelectorAll("[data-step]").forEach(
    (b) =>
      (b.onclick = () => {
        const i = Number(b.dataset.step);
        if (!i) {
          closeModal();
          changeView("field");
        } else
          openModal(
            ["", "theory", "atlas", "search", "evidence", "rehearse"][i],
          );
      }),
  );
}

const narratives = {
  0: [
    "Is interference the best explanation?",
    "Coherent superposition predicts an oscillatory cross term and a diffraction envelope. This is the baseline conditional prediction.",
    "The source, slit geometry, detector response and coherent scalar optical approximation are shared.",
    "A calibrated, independent detector profile inconsistent with the frozen prediction would challenge this model or its auxiliary assumptions.",
  ],
  1: [
    "Remove the interference term",
    "Set visibility V = 0. This is an incoherent intensity model, a limited proxy for independent contributions rather than a complete particle theory.",
    "The aperture envelope, source wavelength, propagation and detector sampling stay fixed.",
    "Resolved fringes under validated conditions discriminate against this no-cross-term model. Absence of fringes alone cannot establish a particle-only theory.",
  ],
  2: [
    "Reduce the cross term",
    "Set visibility V = 0.5. Fringe contrast falls without changing the underlying carrier scale.",
    "The geometric carrier frequency, aperture envelope and detector sampling are fixed.",
    "A calibrated visibility measurement and independently characterised source coherence can assess this alternative.",
  ],
  3: [
    "Alter the phase law",
    "Multiply the carrier frequency by 1.25. This is a phenomenological rival, not a derived fundamental theory.",
    "The slit envelope, wavelength, geometry and detector calibration stay fixed.",
    "Measure fringe spacing and compare against the independently registered geometry. A conflicting spacing could challenge the phase relation or the calibration.",
  ],
  4: [
    "Detune the wavelength",
    "Change the wavelength to 533 nm. This changes the predicted optical scale.",
    "Slit geometry and sampling remain fixed; wavelength must be independently measured.",
    "Compare the prediction with new measurements at the new source setting. Do not overlay the reference from a different setup.",
  ],
  5: [
    "Vary the slit spacing",
    "Change the slit separation to 252 μm. The predicted carrier spacing changes.",
    "Wavelength, propagation distance, slit width and pitch remain fixed.",
    "Verify the aperture separation before comparing a new measured profile. Geometry errors could mimic a theory failure.",
  ],
  6: [
    "Exceed the motion envelope",
    "The requested rail distance is 3,981 mm. The declared admissibility checks reject travel.",
    "The theoretical equation is not falsified by a mechanically inadmissible request.",
    "A different physical rig and validated travel envelope are required. No prediction is admitted for this configuration.",
  ],
  7: [
    "Introduce environmental jitter",
    "The profile averages two displaced intensity evaluations at ±80 μm. This is a deliberately simple jitter model.",
    "The nominal apparatus, carrier law and envelope stay fixed.",
    "Characterise vibration independently. A contrast mismatch may be due to environmental motion rather than the theory.",
  ],
  8: [
    "Shift detector alignment",
    "Offset the detector by −150 μm. The predicted mean signal moves relative to the pixel coordinate.",
    "The optical model and nominal geometry remain fixed.",
    "Independently calibrate the detector origin before attributing profile displacement to a model failure.",
  ],
  9: [
    "Exceed the offset envelope",
    "The detector offset exceeds the declared ±500 μm bound.",
    "The underlying optical model remains untested.",
    "Re-centre and calibrate the detector or revise the validated envelope before empirical comparison.",
  ],
  10: [
    "Question numerical adequacy",
    "A single quadrature sample is not accepted for pixel integration. The numerical support is unresolved.",
    "The optical law and requested setup remain unchanged.",
    "Establish numerical convergence before using the model prediction as a comparator.",
  ],
  11: [
    "Audit units at the boundary",
    "The supplied detector pitch in nanometres conflicts with the micrometre-scale setup.",
    "A software encoding error is distinct from an optical theory failure.",
    "Fix the unit contract and independently validate the detector pitch.",
  ],
  12: [
    "Remove calibration evidence",
    "The selected setup declares calibration absent. Admission is blocked.",
    "The optical law is unchanged, but the measurement chain is not qualified.",
    "Acquire calibration evidence before treating a measured discrepancy as informative.",
  ],
};
function narrative(c) {
  return (
    narratives[c.id] || [
      "Probe detector alignment",
      "Set detector offset to " +
        c.profile.offset_um +
        " μm. " +
        (c.decision.status === "admissible"
          ? "The shift is inside the declared offset envelope."
          : "The requested shift exceeds the declared offset envelope."),
      "The optical law and nominal geometry are unchanged.",
      "Check the detector origin independently. " +
        (c.prediction
          ? "Compare the frozen profile after calibration."
          : "No predicted profile is admitted until the alignment constraint is met."),
    ]
  );
}
function match(c) {
  return (
    filter === "all" ||
    (filter === "model" && ["control", "model"].includes(c.category)) ||
    (filter === "apparatus" && !["model", "control"].includes(c.category)) ||
    (filter === "blocked" && c.decision.status === "inadmissible")
  );
}
function renderList() {
  $("cases").innerHTML = cases
    .filter(match)
    .map(
      (c) =>
        `<button data-case="${c.id}" class="${selected === c.id ? "selected" : ""}" aria-pressed="${selected === c.id}"><span class="case-id">${pad(c.id)}</span><span class="case-name">${name(c)}<small>${cats[c.category]}</small></span><span class="dot ${cls(c)}" title="${status(c)}"></span></button>`,
    )
    .join("");
  document
    .querySelectorAll("[data-case]")
    .forEach((b) => (b.onclick = () => select(Number(b.dataset.case))));
}
function renderOrbit() {
  document.querySelectorAll(".orbital-node").forEach((e) => e.remove());
  cases.forEach((c, i) => {
    let t = Math.PI * 0.83 + (i / (cases.length - 1)) * Math.PI * 1.34;
    let b = document.createElement("button");
    b.className =
      "orbital-node " + cls(c) + (i === selected ? " selected" : "");
    b.style.left = 50 + 47.5 * Math.cos(t) + "%";
    b.style.top = 53 + 40 * Math.sin(t) + "%";
    b.title = pad(i) + " · " + name(c) + " · " + status(c);
    b.setAttribute("aria-label", b.title);
    b.setAttribute("aria-pressed", i === selected);
    b.onclick = () => select(i, true);
    $("orbit").append(b);
  });
  $("orbital-index").textContent = pad(selected) + " / 24";
}
function statement(title, txt) {
  return `<div class="statement"><div class="label">${title}</div><p>${txt}</p></div>`;
}
function renderLens() {
  let c = cases[selected],
    n = narrative(c),
    statusText = c.prediction
      ? "Prediction admitted"
      : c.decision.status === "unresolved"
        ? "Numerical support unresolved"
        : "Prediction withheld";
  let top = `<div class="statusline ${cls(c)}"><span class="dot"></span>${statusText}</div>`;
  if (lens === "claim")
    $("lens").innerHTML =
      top +
      `<h3>${n[0]}</h3><p>${n[1]}</p><div class="equation">I(x) ∝ sinc²(αx)<br>· [1 + V cos(2βx)]<span>α = πa/(λL) · β = πfd/(λL)</span></div>` +
      statement("What remains fixed", n[2]) +
      `<div class="callout"><div class="label">Not yet established</div><p>Admissibility and conditional maths do not establish a physical explanation.</p></div>`;
  if (lens === "test")
    $("lens").innerHTML =
      top +
      `<h3>How could this fail?</h3><p>${n[3]}</p>` +
      statement("Shared assumptions", n[2]) +
      statement(
        "Falsification boundary",
        "Freeze the rival model, noise assumptions and selection rule before measuring. A mismatch identifies a conflict in the tested conjunction of assumptions.",
      ) +
      `<div class="callout"><div class="label">Empirical uncertainty</div><p>No measured profile or independently validated instrument calibration is supplied here.</p></div>`;
  if (lens === "method")
    $("lens").innerHTML =
      top +
      `<h3>From claim to executable test</h3><div class="methods"><div class="method"><div class="label">Specification</div><b>Declared settings</b><p>λ ${c.setup.wave_nm} nm · L ${c.setup.rail_mm} mm · d ${c.setup.centres_um} μm.</p></div><div class="method"><div class="label">Execution</div><b class="${cls(c)}">${status(c)} · ${data.verification}</b><p>${c.decision.reasons.length ? "Reason: " + c.decision.reasons.join(", ") + "." : "Declared software admission checks accepted."}</p></div><div class="method"><div class="label">Orchestration</div><b>Evidence contract</b><p>Freeze candidate → validate instruments → acquire independent data → compare.</p></div></div>` +
      statement(
        "Aristotle boundary",
        "Formal verification is a backbone for device and workflow contracts. The assurance jobs are not rerun by this investigation.",
      ) +
      `<button class="secondary" data-open="method">Inspect methodology ↗</button>`;
}
function refreshOverview() {
  overview(data, cases, cases[selected], rival, i => {
    select(i, true);
  }, narrative(cases[selected]), setupEqual);
}
function select(i, fromOrbit = false) {
  if (i > 0 && i < 4) rival = i;
  selected = i;
  let c = cases[i];
  log("Selected " + name(c));
  if (fromOrbit && !match(c)) {
    filter = "all";
    document
      .querySelectorAll("[data-filter]")
      .forEach((b) =>
        b.classList.toggle("active", b.dataset.filter === filter),
      );
  }
  const active = document.activeElement;
  renderList();
  const node = document.querySelector('[data-case="' + i + '"]');
  if (node && active.matches("[data-case]")) node.focus({preventScroll:true});
  refreshOverview();
  $("activeCase").textContent = pad(i) + " · " + name(c);
  $("benchCaption").textContent = "Illustration  ·  Open " + name(c) + " in 3D ↗";
  renderOrbit();
  if (active.matches(".orbital-node"))
    $("orbit").querySelector(".selected")?.focus({preventScroll:true});
  renderLens();
  $("stage-title").textContent = name(c);
  $("case-category").textContent = "03 · " + cats[c.category] + " / " + pad(c.id);
  $("m-wave").textContent = c.setup.wave_nm + " nm";
  $("m-slit").textContent = c.setup.centres_um + " μm";
  $("m-rail").textContent = c.setup.rail_mm.toLocaleString() + " mm";
  $("m-vis").textContent = c.profile.visibility_pct + "%";
  $("empty-graph").hidden = !!c.prediction;
  $("empty-graph").textContent =
    "No admitted prediction · " + c.decision.reasons.join(", ");
  $("reflegend").style.display =
    c.id !== 0 && setupEqual(c, cases[0]) && c.prediction ? "" : "none";
  $("chart-compare").textContent =
    c.id === 0
      ? "Reference control"
      : !c.prediction
        ? "Withheld"
        : setupEqual(c, cases[0])
          ? "Identical setup comparison"
          : "Changed setup · no overlay";
  $("chart-note").textContent = c.prediction
    ? "600 integrated pixel means · relative brightness"
    : "Admission check · " + status(c);
  drawGraph();
  drawGraph($("mini"));
  drawField();
  updateScene(c);
}
document.querySelectorAll("[data-filter]").forEach(
  (b) =>
    (b.onclick = () => {
      filter = b.dataset.filter;
      document
        .querySelectorAll("[data-filter]")
        .forEach((x) => x.classList.toggle("active", x === b));
      renderList();
    }),
);
document.querySelectorAll("[data-lens]").forEach(
  (b) =>
    (b.onclick = () => {
      lens = b.dataset.lens;
      document
        .querySelectorAll("[data-lens]")
        .forEach((x) => x.classList.toggle("active", x === b));
      renderLens();
    }),
);

function fitCanvas(el) {
  let box = el.getBoundingClientRect(),
    dpr = Math.min(devicePixelRatio || 1, 2),
    w = Math.max(1, box.width),
    h = Math.max(1, box.height);
  el.width = Math.round(w * dpr);
  el.height = Math.round(h * dpr);
  let ctx = el.getContext("2d");
  ctx.scale(dpr, dpr);
  return { ctx, w, h };
}
function drawGraph(canvas = $("chart")) {
  let { ctx, w, h } = fitCanvas(canvas),
    c = cases[selected];
  let x0 = 37,
    y0 = 9,
    x1 = w - 10,
    y1 = h - 24,
    span = x1 - x0,
    ht = y1 - y0;
  if (ht < 5 || span < 5) return;
  ctx.font = "10px PlexMono,monospace";
  ctx.fillStyle = "#a6bdbc";
  ctx.strokeStyle = "#355052";
  ctx.lineWidth = 1;
  for (let k = 0; k <= 2; k++) {
    let y = y0 + (k * ht) / 2;
    ctx.beginPath();
    ctx.moveTo(x0, y);
    ctx.lineTo(x1, y);
    ctx.stroke();
    ctx.textAlign = "right";
    ctx.fillText((1 - k * 0.5).toFixed(1), x0 - 7, y + 3);
  }
  for (let k = 0; k <= 6; k++) {
    let x = x0 + (k * span) / 6;
    ctx.beginPath();
    ctx.moveTo(x, y0);
    ctx.lineTo(x, y1);
    ctx.stroke();
    ctx.textAlign = "center";
    ctx.fillText((k * 5 - 15).toString(), x, y1 + 14);
  }
  ctx.textAlign = "right";
  ctx.fillText("mm", x1, y1 + 23);
  if (!c.prediction) return;
  const draw = (values, color, fill) => {
    ctx.beginPath();
    values.forEach((v, i) => {
      let x = x0 + (i / (values.length - 1)) * span,
        y = y1 - v * ht;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    if (fill) {
      ctx.lineTo(x1, y1);
      ctx.lineTo(x0, y1);
      ctx.closePath();
      let gradient = ctx.createLinearGradient(0, y0, 0, y1);
      gradient.addColorStop(0, "#bce8cb30");
      gradient.addColorStop(1, "#bce8cb03");
      ctx.fillStyle = gradient;
      ctx.fill();
      return;
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.6;
    ctx.stroke();
  };
  draw(c.prediction, "", true);
  if (c.id !== 0 && setupEqual(c, cases[0]))
    draw(cases[0].prediction, "#b5a98c", false);
  draw(c.prediction, "#bce8cb", false);
}
function drawField() {
  if (view !== "field") return;
  let { ctx, w, h } = fitCanvas($("field-canvas")),
    c = cases[selected];
  ctx.fillStyle = "#0d1d20";
  ctx.fillRect(0, 0, w, h);
  if (!c.prediction) {
    ctx.fillStyle = "#e7c387";
    ctx.font = "13px PlexMono";
    ctx.textAlign = "center";
    ctx.fillText("PREDICTION WITHHELD", w / 2, h / 2);
    return;
  }
  const p = c.prediction;
  let y = h * 0.13,
    bh = h * 0.64;
  let grd = ctx.createLinearGradient(0, y, 0, y + bh);
  grd.addColorStop(0, "#0009");
  grd.addColorStop(0.35, "#0000");
  grd.addColorStop(0.65, "#0000");
  grd.addColorStop(1, "#0009");
  for (let i = 0; i < p.length; i++) {
    let v = Math.sqrt(Math.max(0, p[i]));
    ctx.fillStyle = `rgb(${Math.floor(8 + 155 * v)},${Math.floor(23 + 206 * v)},${Math.floor(24 + 162 * v)})`;
    ctx.fillRect(
      w * 0.06 + (i / p.length) * w * 0.88,
      y,
      (w * 0.88) / p.length + 1,
      bh,
    );
  }
  ctx.fillStyle = grd;
  ctx.fillRect(w * 0.06, y, w * 0.88, bh);
  ctx.fillStyle = "#b6cbc6";
  ctx.font = "11px PlexMono";
  ctx.textAlign = "center";
  for (let i = 0; i < 7; i++)
    ctx.fillText(i * 5 - 15 + " mm", w * 0.06 + (i / 6) * w * 0.88, h * 0.84);
}

let scene,
  camera,
  renderer,
  controls,
  root,
  laser,
  slit,
  detector,
  rays,
  screenTex,
  screenCanvas,
  screenMesh,
  dirty = true;
const vec = (x, y, z) => new THREE.Vector3(x, y, z);
function initScene() {
  try {
    const holder = $("stage");
    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(35, 1, 0.1, 120);
    renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.6));
    renderer.setClearColor(0, 0);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.22;
    holder.appendChild(renderer.domElement);
    let env = new RoomEnvironment(),
      pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(env, 0.05).texture;
    scene.environmentIntensity = 0.68;
    env.dispose();
    pmrem.dispose();
    scene.add(new THREE.HemisphereLight(0xd8eee7, 0x283b39, 1.25));
    let main = new THREE.DirectionalLight(0xffebcb, 3.4);
    main.position.set(-4, 9, 6);
    main.castShadow = true;
    main.shadow.mapSize.set(1024, 1024);
    Object.assign(main.shadow.camera, {
      left: -6,
      right: 6,
      top: 6,
      bottom: -6,
      near: 0.1,
      far: 30,
    });
    main.shadow.bias = -0.0004;
    scene.add(main);
    let back = new THREE.DirectionalLight(0x99cfff, 2.6);
    back.position.set(4, 5, -5);
    scene.add(back);
    root = new THREE.Group();
    scene.add(root);
    const mat = (color, metal = 0.35, rough = 0.42, extra = {}) =>
      new THREE.MeshStandardMaterial({
        color,
        metalness: metal,
        roughness: rough,
        ...extra,
      });
    const metal = mat(0xa5b5bf, 0.83, 0.34),
      dark = mat(0x243c40, 0.65, 0.35),
      black = mat(0x152529, 0.35, 0.5),
      silver = mat(0xb8c7c2, 0.7, 0.28),
      brass = mat(0xe4a048, 0.8, 0.28),
      lens = mat(0x164636, 0.35, 0.12),
      mint = mat(0x91f5ba, 0.18, 0.3, {
        emissive: 0x52c78a,
        emissiveIntensity: 1.35,
      }),
      hole = mat(0x101f21, 0.15, 0.8);
    // Deterministic directional grain on machined parts. No texture downloads.
    const grain = new Uint8Array(256 * 256);
    let seed = 42;
    for (let i = 0; i < grain.length; i++) {
      seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
      grain[i] = 125 + (seed >>> 26) + 46 * Math.sin(8.13 * (i >> 8));
    }
    const finish = new THREE.DataTexture(grain, 256, 256, THREE.RedFormat);
    finish.wrapS = finish.wrapT = THREE.RepeatWrapping;
    finish.repeat.set(0.65, 3);
    finish.generateMipmaps = true;
    finish.minFilter = THREE.LinearMipmapLinearFilter;
    finish.magFilter = THREE.LinearFilter;
    finish.needsUpdate = true;
    for (const surface of [silver, metal, brass]) {
      surface.bumpMap = finish;
      surface.bumpScale = 0.002;
    }
    const mesh = (g, m, x, y, z, parent = root) => {
      let o = new THREE.Mesh(g, m);
      o.position.set(x, y, z);
      o.castShadow = true;
      o.receiveShadow = true;
      parent.add(o);
      return o;
    };
    const box = (w, h, d, m, x, y, z, p = root, r = 0.045) =>
      mesh(
        new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 3, h / 3, d / 3)),
        m,
        x,
        y,
        z,
        p,
      );
    const cyl = (rt, rb, h, m, x, y, z, p = root, axis = "y") => {
      let o = mesh(new THREE.CylinderGeometry(rt, rb, h, 64), m, x, y, z, p);
      if (axis === "x") o.rotation.z = Math.PI / 2;
      if (axis === "z") o.rotation.x = Math.PI / 2;
      return o;
    };
    const screw = (x, y, z, p = root) => {
      cyl(0.045, 0.045, 0.026, silver, x, y, z, p);
      box(0.056, 0.005, 0.009, black, x, y + 0.017, z, p, 0.001);
    };
    const torus = (r, t, m, x, y, z, p = root, axis = "y") => {
      let o = mesh(new THREE.TorusGeometry(r, t, 9, 70), m, x, y, z, p);
      if (axis === "y") o.rotation.x = Math.PI / 2;
      if (axis === "x") o.rotation.y = Math.PI / 2;
      return o;
    };
    // Circular instrument platform, with a fine calibrated rim and an actual optical breadboard.
    let base = cyl(4.82, 4.88, 0.28, dark, 0, -0.29, 0);
    base.scale.z = 0.7;
    let cap = cyl(4.76, 4.76, 0.09, mat(0x273a3c, 0.7, 0.37), 0, -0.12, 0);
    cap.scale.z = 0.7;
    let rubber = cyl(4.9, 4.82, 0.055, black, 0, -0.46, 0);
    rubber.scale.z = 0.7;
    let ring = torus(4.63, 0.012, silver, 0, -0.065, 0);
    ring.scale.y = 0.7;
    for (let i = 0; i < 100; i++) {
      let a = (i / 100) * Math.PI * 2,
        r = 4.61,
        tick = box(
          i % 5 === 0 ? 0.095 : 0.044,
          0.009,
          0.018,
          i % 5 === 0 ? brass : black,
          r * Math.cos(a),
          -0.064,
          r * 0.7 * Math.sin(a),
          root,
          0.002,
        );
      tick.rotation.y = -a;
    }
    box(8.3, 0.13, 2.18, dark, 0, 0.015, 0, root, 0.07);
    box(8.18, 0.07, 2.07, metal, 0, 0.1, 0, root, 0.04);
    for (let j = 0; j < 6; j++)
      for (let i = 0; i < 25; i++) {
        let x = -3.93 + i * 0.326,
          z = -0.88 + j * 0.35;
        cyl(0.02, 0.02, 0.006, hole, x, 0.138, z);
      }
    // Rail system and mounting sleds.
    for (let z of [-0.48, 0.48]) {
      box(7.88, 0.11, 0.14, silver, 0, 0.19, z);
      box(7.86, 0.025, 0.045, black, 0, 0.253, z);
    }
    for (let i = 0; i < 15; i++)
      box(0.015, 0.008, 0.11, brass, -3.5 + i * 0.5, 0.268, -0.6, root, 0.001);
    function mount(x, w, p) {
      let g = new THREE.Group();
      g.position.x = x;
      p.add(g);
      box(w, 0.14, 1.45, dark, 0, 0.32, 0, g, 0.065);
      box(w * 0.86, 0.09, 1.23, silver, 0, 0.42, 0, g, 0.03);
      for (let a of [-1, 1])
        for (let b of [-1, 1]) screw(a * w * 0.37, 0.475, b * 0.51, g);
      return g;
    }
    laser = new THREE.Group();
    root.add(laser);
    laser.position.x = -3.1;
    let lm = mount(0, 1.85, laser);
    box(1.48, 0.22, 0.95, black, 0, 0.56, 0, lm);
    box(0.82, 0.53, 0.63, dark, -0.12, 0.81, 0, lm);
    cyl(0.39, 0.39, 1.55, dark, -0.12, 1.18, 0, lm, "x");
    cyl(0.37, 0.37, 0.21, metal, -0.87, 1.18, 0, lm, "x");
    for (let i = 0; i < 8; i++)
      cyl(0.42, 0.42, 0.064, metal, -0.72 + i * 0.135, 1.18, 0, lm, "x");
    cyl(0.33, 0.33, 0.32, silver, 0.74, 1.18, 0, lm, "x");
    cyl(0.27, 0.27, 0.15, black, 0.94, 1.18, 0, lm, "x");
    torus(0.205, 0.028, brass, 1.02, 1.18, 0, lm, "x");
    cyl(0.17, 0.17, 0.018, lens, 1.04, 1.18, 0, lm, "x");
    cyl(0.051, 0.051, 0.025, mint, 1.055, 1.18, 0, lm, "x");
    // Strain relief and braided power lead on the rear of the source.
    cyl(0.14, 0.14, 0.18, brass, -1.04, 1.18, 0, lm, "x");
    const lead = new THREE.CatmullRomCurve3([
      [-1.1,1.18,0],[-1.42,1.14,0.12],[-1.48,0.65,0.4],
      [-1.22,0.16,0.74],[-0.85,0.09,1.19],[0.1,0.05,1.42],
    ].map(a => new THREE.Vector3(...a)));
    mesh(new THREE.TubeGeometry(lead,48,0.048,12,false),black,0,0,0,lm);
    for (let i=0;i<5;i++) torus(0.068,0.016,dark,-1.14-i*0.026,1.18,0,lm,"x");
    const spill = new THREE.PointLight(0x60ffc0,0.32,1.5);
    spill.position.set(1.23,1.18,0);
    lm.add(spill);
    // Slit plate with twin illuminated narrow openings (magnified).
    slit = new THREE.Group();
    root.add(slit);
    slit.position.x = -0.52;
    let sm = mount(0, 0.87, slit);
    box(0.42, 0.52, 0.56, dark, 0, 0.69, 0, sm);
    box(0.22, 1.47, 1.5, black, 0, 1.36, 0, sm, 0.08);
    box(0.1, 1.24, 1.23, silver, -0.145, 1.36, 0, sm, 0.055);
    box(0.025, 0.79, 0.83, dark, -0.207, 1.2, 0, sm);
    for (let z of [-0.13, 0.13]) {
      box(0.028, 0.55, 0.025, hole, -0.229, 1.18, z, sm, 0.001);
      box(0.015, 0.48, 0.011, mint, -0.248, 1.18, z, sm, 0.001);
    }
    for (let z of [-0.43, 0.43])
      for (let y of [0.86, 1.84])
        cyl(0.045, 0.045, 0.026, brass, -0.218, y, z, sm, "x");
    // Detector: precision sensor package; real predicted detector signal used as its screen texture.
    detector = new THREE.Group();
    root.add(detector);
    detector.position.x = 3.13;
    let dm = mount(0, 1.05, detector);
    box(0.5, 0.55, 0.73, dark, 0, 0.7, 0, dm);
    box(0.43, 1.77, 2.2, black, 0, 1.38, 0, dm, 0.11);
    box(0.13, 1.57, 1.99, metal, -0.26, 1.38, 0, dm, 0.07);
    box(0.035, 1.32, 1.78, black, -0.34, 1.38, 0, dm, 0.032);
    screenCanvas = document.createElement("canvas");
    screenCanvas.width = 768;
    screenCanvas.height = 256;
    screenTex = new THREE.CanvasTexture(screenCanvas);
    screenTex.colorSpace = THREE.SRGBColorSpace;
    screenTex.anisotropy = 4;
    let screenMat = new THREE.MeshBasicMaterial({
      map: screenTex,
      toneMapped: false,
      side: THREE.DoubleSide,
    });
    screenMesh = mesh(
      new THREE.PlaneGeometry(1.65, 1.15),
      screenMat,
      -0.362,
      1.38,
      0,
      dm,
    );
    screenMesh.rotation.y = -Math.PI / 2;
    screenMesh.castShadow = false;
    for (let z of [-0.98, 0.98])
      for (let y of [0.68, 2.07])
        cyl(0.035, 0.035, 0.018, brass, -0.335, y, z, dm, "x");
    box(0.15, 0.058, 0.4, black, 0, 2.29, 0, dm);
    box(0.08, 0.012, 0.12, mint, 0, 2.325, 0, dm, 0.004);
    // Instrument inscriptions on mounted plates.
    function plaque(text, x, y, z, w, p) {
      let cv = document.createElement("canvas");
      cv.width = 512;
      cv.height = 94;
      let ctx = cv.getContext("2d");
      ctx.fillStyle = "#233638";
      ctx.fillRect(0, 0, 512, 94);
      ctx.strokeStyle = "#78958a";
      ctx.lineWidth = 4;
      ctx.strokeRect(4, 4, 504, 86);
      ctx.font = "500 40px Arial";
      ctx.fillStyle = "#d6e4d9";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(text, 256, 47);
      let tex = new THREE.CanvasTexture(cv);
      tex.colorSpace = THREE.SRGBColorSpace;
      let m = new THREE.Mesh(
        new THREE.PlaneGeometry(w, (w * 94) / 512),
        new THREE.MeshBasicMaterial({
          map: tex,
          toneMapped: false,
          side: THREE.DoubleSide,
        }),
      );
      m.position.set(x, y, z);
      p.add(m);
    }
    plaque("LASER SOURCE", -0.1, 0.67, 0.483, 1.2, laser);
    plaque("DOUBLE SLIT", 0, 0.57, 0.73, 0.73, slit);
    plaque("CCD ARRAY", 0, 0.55, 0.71, 0.84, detector);
    rays = new THREE.Group();
    root.add(rays);
    controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.enablePan = false;
    controls.minDistance = 8;
    controls.maxDistance = 24;
    controls.minPolarAngle = 0.22;
    controls.maxPolarAngle = 1.43;
    controls.target.set(0, 0.55, 0);
    camera.position.set(-5, 6.1, 10.2);
    controls.update();
    controls.addEventListener("change", () => (dirty = true));
    function resize() {
      let b = holder.getBoundingClientRect();
      if (b.width < 2 || b.height < 2) return;
      renderer.setSize(b.width, b.height, false);
      camera.aspect = b.width / b.height;
      camera.zoom = Math.min(1.18, camera.aspect * 0.7);
      camera.updateProjectionMatrix();
      dirty = true;
    }
    new ResizeObserver(resize).observe(holder);
    resize();
    renderer.domElement.addEventListener("webglcontextlost", (e) => {
      e.preventDefault();
      holder.innerHTML =
        '<div style="padding:70px;text-align:center">3D renderer unavailable. Detector view remains usable.</div>';
    });
    function frame() {
      requestAnimationFrame(frame);
      if (view !== "field") {
        controls.update();
        if (dirty) {
          renderer.render(scene, camera);
          dirty = false;
        }
      }
    }
    frame();
  } catch (err) {
    console.error("3D initialization", err);
    $("stage").innerHTML =
      '<div style="padding:76px 30px;text-align:center;color:#bce8cb">3D rendering is unavailable in this browser. Select Detector to inspect the synthetic response.</div>';
  }
}
function updateScene(c) {
  if (!renderer || !rays) return;
  const dist = c.setup.rail_mm / 990;
  detector.position.x =
    3.13 + Math.max(-0.38, Math.min(0.48, (dist - 1) * 0.8));
  detector.position.z = Math.max(
    -0.21,
    Math.min(0.21, c.profile.offset_um / 2300),
  );
  for (let child of [...rays.children]) {
    rays.remove(child);
    child.geometry?.dispose();
    child.material?.dispose();
  }
  const addRay = (a, b, color, opacity, r) => {
    let mid = a.clone().add(b).multiplyScalar(0.5),
      dir = b.clone().sub(a);
    let mesh = new THREE.Mesh(
      new THREE.CylinderGeometry(r, r, dir.length(), 12),
      new THREE.MeshBasicMaterial({
        color,
        transparent: true,
        opacity,
        depthWrite: false,
        toneMapped: false,
      }),
    );
    mesh.position.copy(mid);
    mesh.quaternion.setFromUnitVectors(vec(0, 1, 0), dir.normalize());
    rays.add(mesh);
  };
  if (c.prediction) {
    addRay(vec(-2.01, 1.18, 0), vec(-0.75, 1.18, 0), 0xb9ffcb, 0.83, 0.018);
    for (let z of [-0.13, 0.13]) {
      addRay(
        vec(-0.26, 1.18, z),
        vec(detector.position.x - 0.39, 1.18, z * 0.5 + detector.position.z),
        0xa4f9bb,
        0.52,
        0.012,
      );
      for (let k = -3; k <= 3; k++)
        if (k !== 0) {
          addRay(
            vec(-0.26, 1.18, z),
            vec(
              detector.position.x - 0.39,
              1.38,
              k * 0.22 + detector.position.z,
            ),
            0x89f6a6,
            0.09,
            0.008,
          );
        }
    }
  }
  let ctx = screenCanvas.getContext("2d"),
    w = screenCanvas.width,
    h = screenCanvas.height;
  ctx.fillStyle = "#142b2b";
  ctx.fillRect(0, 0, w, h);
  if (c.prediction)
    for (let i = 0; i < c.prediction.length; i++) {
      let v = Math.sqrt(c.prediction[i]);
      ctx.fillStyle = `rgb(${Math.floor(8 + 175 * v)},${Math.floor(21 + 220 * v)},${Math.floor(22 + 166 * v)})`;
      ctx.fillRect(
        (i / c.prediction.length) * w,
        0,
        Math.ceil(w / c.prediction.length) + 1,
        h,
      );
    }
  let grad = ctx.createLinearGradient(0, 0, 0, h);
  grad.addColorStop(0, "#08191b80");
  grad.addColorStop(0.27, "#08191b00");
  grad.addColorStop(0.73, "#08191b00");
  grad.addColorStop(1, "#08191b80");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);
  screenTex.needsUpdate = true;
  dirty = true;
}
function changeView(v) {
  view = v;
  document
    .querySelectorAll("[data-view]")
    .forEach((x) => x.classList.toggle("active", x.dataset.view === v));
  $("stage").classList.toggle("hidden", v === "field");
  $("field").classList.toggle("visible", v === "field");
  $("orbit").classList.toggle("disabled", v === "field");
  if (v === "field") {
    drawField();
    return;
  }
  if (camera) {
    camera.position.copy(v === "top" ? vec(-0.1, 16, 0.7) : vec(-5, 6.1, 10.2));
    controls.target.set(0, 0.55, 0);
    controls.update();
    dirty = true;
  }
}
document
  .querySelectorAll("[data-view]")
  .forEach((b) => (b.onclick = () => changeView(b.dataset.view)));
const source = "https://github.com/Sudo-RR/Socrates/blob/main/young/";
const link = (file, text) =>
  `<a class="source-link" href="${source + file}" target="_blank" rel="noopener">${text} ↗</a>`;
function openModal(kind) {
  if (kind === "investigation") kind = "guide";
  if ($("modal").hidden) focusBefore = document.activeElement;
  let c = cases[selected],
    n = narrative(c),
    contents = "";
  $("dialog-label").textContent = "Socrates / " + kind;
  if (kind === "plot") {
    $("dialog-title").textContent = name(c);
    contents = c.prediction
      ? '<p>Predicted relative intensity · position in mm · ' + $("chart-compare").textContent + '</p><canvas id="largePlot" style="width:100%;height:40vh"></canvas><p>' + n[3] + '</p>'
      : '<p>' + $("empty-graph").textContent + '</p>';
  } else if (kind === "discovery") {
    $("dialog-title").textContent = "How did the evidence change?";
    contents = replayFrame;
  } else if (extra(kind)) {
    const [title, render] = extra(kind);
    $("dialog-title").textContent = title;
    contents = render();
  } else if (kind === "theory") {
    $("dialog-title").textContent = "Conditional theory, not physical truth";
    contents = `<p>Lean formalises mathematical consequences under explicit hypotheses. The theory remains open to empirical challenge. Current intervention group: ${cats[c.category].toLowerCase()}.</p><div class="rows"><div class="row"><b>Carrier scale</b><div class="equation">Δx = λL / d<span>FAR-FIELD CARRIER SPACING · NOT THE WHOLE ENVELOPE</span></div><p>At the selected geometry, the nominal reference scale is ${((c.setup.wave_nm * c.setup.rail_mm) / c.setup.centres_um / 1000).toFixed(3)} mm. A phase-law intervention changes the modelled carrier scale.</p>${link("theory/Envelope.lean", "Envelope.lean")}</div><div class="row"><b>Robust design conditions</b><p><code>Young.robust_design</code> establishes <code>4 * p ≤ period wave l d ∧ 5 * period wave l d ≤ b</code> given endpoint and sampling hypotheses. This applies to the coherent spacing study, not every profile alternative. <code>Young.fringe_period</code> proves periodicity of the carrier, not the envelope.</p>${link("theory/Optics.lean", "Optics.lean")}</div><div class="row"><b>Competing explanations</b><p>The 25-case catalogue includes a no-cross-term proxy, reduced visibility and a perturbed phase law. A complete particle theory, a longitudinal-wave field model or a quantum measurement model needs separate assumptions, dynamics and testable predictions. These are research directions, not implemented alternatives in this investigation.</p></div></div>`;
  } else if (kind === "method") {
    $("dialog-title").textContent = "Experiment as Code";
    contents = `<p>The workflow keeps the mathematical hypothesis, executable protocol, software verification and external instruments distinct.</p><div class="rows"><div class="row"><div class="label">Specification</div><b>Declare the experiment</b><p>Candidate ${pad(c.id)} · ${name(c)}. Freeze geometry, model parameters, expected observable, instrument envelope and comparison criteria.</p>${link("admission.py", "Admission contract")}</div><div class="row"><div class="label">Execution</div><b>Check the apparatus contract</b><p class="${cls(c)}">${status(c)} · ${c.decision.reasons.join(", ") || "No rejected checks"}.</p><p>Aristotle verifies formalised specifications and software properties. This UI shows the repository campaign decision (B1), not a new Aristotle verification result. The repository records an extracted contract from the January 1 Aristotle run; the downloaded Rust proof bodies are absent, so executable correspondence remains outside local replay.</p><a class="source-link" href="https://aristotle.harmonic.fun/projects/e2f9d141-2356-59e1-8c8e-d6d641087f54" target="_blank" rel="noopener">Aristotle project evidence ↗</a>${link("theory/Protocol.lean", "Protocol.lean")}</div><div class="row"><div class="label">Orchestration</div><b>Coordinate the evidence chain</b><p>Validate settings and calibration, generate the model profile, record the case and run provenance, hand off to independent empirical measurement, then compare using a frozen rule. This investigation does not command hardware.</p>${link("LANDSCAPE.md", "Landscape methodology")}</div></div>`;
  } else if (kind === "hypotheses") {
    $("dialog-title").textContent = "Extend the space of rival explanations";
    contents = `<p>These are research proposals, not completed simulations. Each needs an explicit mathematical model, a discriminating observable, a valid apparatus and a frozen comparison rule before entering the campaign.</p><div class="rows"><div class="row"><div class="label pending">Current proxy available</div><b>Independent particle contributions</b><p>The V = 0 case removes the interference term and retains a shared aperture envelope. A full particle-only theory would require its own propagation and detector model, rather than merely suppressing the cross term.</p><button class="secondary" id="proxy">Inspect no-cross-term proxy ↗</button></div><div class="row"><div class="label pending">Model design required</div><b>Longitudinal vs transverse light</b><p>Scalar spatial fringes alone need not discriminate these models. A proposed experiment should introduce polarization-selective elements and independently validate their response, then derive distinct predictions from vector field dynamics.</p></div><div class="row"><div class="label pending">Model and measurement design required</div><b>Quantum measurement and single-event statistics</b><p>Compare explicit models of event distributions, coherence and which-path information. Distinguish an accumulated spatial profile from the statistics of individual detections.</p></div></div>`;
  } else if (kind === "sources") {
    $("dialog-title").textContent = "Research foundations";
    contents = `<p>Socrates combines approaches to experiment design, model exploration, autonomous criticism and reproducible experimental architecture.</p><div class="rows">${[
      [
        "Designing physics experiments with artificial intelligence",
        "AI-assisted experimental design",
        "https://www.nature.com/articles/s41586-026-10898-6",
      ],
      [
        "Agentic Exploration of Physics Models",
        "Exploration of model space",
        "https://journals.aps.org/prx/abstract/10.1103/xnqc-q6nt",
      ],
      [
        "Socratic agents for autonomous scientific discovery",
        "Structured criticism and rival hypotheses",
        "https://arxiv.org/abs/2606.26722",
      ],
      [
        "Experiment-as-Code Labs",
        "Executable experimental architecture",
        "https://arxiv.org/abs/2605.04375",
      ],
    ]
      .map(
        ([a, b, url]) =>
          `<div class="row"><b>${a}</b><p>${b}</p><a class="source-link" href="${url}" target="_blank" rel="noopener">Read paper ↗</a></div>`,
      )
      .join("")}</div>`;
  } else {
    $("dialog-title").textContent = "Prepare a frozen empirical record";
    contents = `<p>Record the selected candidate without treating synthetic output as data from nature. The receiving lab must establish calibration, an uncertainty model, independent observations and an agreed selection rule.</p><div class="row"><div class="statusline ${cls(c)}"><span class="dot"></span>${status(c)} · candidate ${pad(c.id)}</div><b>${name(c)}</b><p>${n[3]}</p></div><details><summary>Assumption ledger · independent checks</summary>${Object.entries(
      ledger,
    )
      .map(([k, v]) => `<p><b>${k}</b> · ${v}</p>`)
      .join(
        "",
      )}</details><p>This case export documents the current selection. The <a class="source-link" target="_blank" rel="noopener" href="physical-lab.html#workflow-11">digest-bound experimental protocol</a> uses a separate design chosen by information gain. Verify its geometry before use.</p><pre class="record" id="record"></pre><div class="actions"><button class="primary" id="export">Export case record (JSON) <span>↓</span></button><button class="secondary" id="copy">Copy JSON</button></div>`;
  }
  $("dialog-content").innerHTML = contents;
  wireExtra(kind);
  if (kind === "discovery") wireReplay(data.discovery);
  $("modal").hidden = false;
  if ($("largePlot")) drawGraph($("largePlot"));
  $("close").focus();
  if (kind === "hypotheses")
    $("proxy").onclick = () => {
      closeModal();
      select(1, true);
    };
  if (kind === "handover") {
    let record = {
      format: data.format,
      origin: data.origin,
      physical_authority: false,
      verification: data.verification,
      seed: data.seed,
      source_sha256: data.sha256,
      objective: data.objective,
      comparison: data.comparison,
      candidate: c,
      empirical_state: "pending; no independent acquisition",
      independentChecks: ledger,
      operationalReplays: c.prediction
        ? (data.operations[JSON.stringify(c.setup)] ?? null)
        : null,
      searchGrid: c.key ? gridIndex : null,
      history: historyLog.slice(),
    };
    let json = JSON.stringify(record, null, 2);
    $("record").textContent = JSON.stringify(
      {
        ...record,
        candidate: {
          ...c,
          prediction: c.prediction
            ? `[${c.prediction.length} synthetic pixel means included in export]`
            : null,
        },
      },
      null,
      2,
    );
    $("export").onclick = () => {
      let a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([json], { type: "application/json" }),
      );
      a.download = "socrates-case-" + pad(c.id) + ".json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
    $("copy").onclick = async () => {
      try {
        await navigator.clipboard.writeText(json);
        $("copy").textContent = "Copied";
      } catch {
        let t = document.createElement("textarea");
        t.value = json;
        document.body.append(t);
        t.select();
        document.execCommand("copy");
        t.remove();
        $("copy").textContent = "Copied";
      }
    };
  }
}
function closeModal() {
  $("modal").hidden = true;
  focusBefore?.focus();
}
$("close").onclick = closeModal;
$("modal").onclick = (e) => {
  if (e.target === $("modal")) closeModal();
};
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("modal").hidden) closeModal();
  if (e.key === "Tab" && !$("modal").hidden) {
    let f = [...$("modal").querySelectorAll("button,a,input,select,summary")],
      first = f[0],
      last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  }
});
document.addEventListener("click", (e) => {
  let b = e.target.closest("[data-open]");
  if (b) openModal(b.dataset.open);
});
$("zoomPlot").onclick = $("chart").onclick = () => openModal("plot");
// Ambient parallax only. No scientific input is bound to pointer movement.
const dome = document.querySelector(".cosmos");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
function parallax(x = 0, y = 0) {
  dome.style.setProperty("--dx", x + "px");
  dome.style.setProperty("--dy", y + "px");
}
dome.addEventListener("pointermove", e => {
  if (reduced.matches || e.pointerType === "touch") return;
  const rect = dome.getBoundingClientRect();
  parallax(24*((e.clientX-rect.left)/rect.width-.5),18*((e.clientY-rect.top)/rect.height-.5));
});
dome.addEventListener("pointerleave", () => parallax());
reduced.addEventListener("change", () => parallax());
select(2);
// Keep WebGL environment-map generation off the initial navigation path.
// The case may have changed before the instrument enters view.
const benchObserver = new IntersectionObserver(entries => {
  if (!entries.some(entry => entry.isIntersecting)) return;
  benchObserver.disconnect();
  initScene();
  if (renderer && rays) {
    updateScene(cases[selected]);
    changeView(view);
  }
}, { rootMargin: "80px" });
benchObserver.observe(document.querySelector(".atlas"));
new ResizeObserver(() => {
  drawGraph();
  drawGraph($("mini"));
  drawField();
}).observe($("chart").parentElement);
window.addEventListener("resize", () => {
  drawGraph();
  drawGraph($("mini"));
  drawField();
  if (!$("modal").hidden && $("largePlot")) drawGraph($("largePlot"));
});
document.fonts.ready.then(() => {
  drawGraph();
  drawGraph($("mini"));
  drawField();
  if (!$("modal").hidden && $("largePlot")) drawGraph($("largePlot"));
});
