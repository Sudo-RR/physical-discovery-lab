const { chromium } = require("playwright-core"),
  ch = require("@sparticuz/chromium"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({
    args: ch.args,
    executablePath: await ch.executablePath(),
  });
  try {
    const p = await b.newPage({ viewport: { width: 1440, height: 1000 } }),
      errors = [];
    p.on("pageerror", (e) => {
      errors.push(e.message);
      console.error(e);
    });
    p.on("request", (r) => {
      if (/^https?:/.test(r.url())) errors.push(r.url());
    });
    // Use Playwright’s standard action timeout on software-rendered CI runners.
    p.setDefaultTimeout(30000);
    await p.goto("file://" + process.cwd() + "/socrates.html", {timeout: 30000});
    await p.locator("#model-2").waitFor();
    const data = await p.evaluate(() => window.CAMPAIGN);
    for (const id of [0, 1, 3, 2]) {
      const row = p.locator("#model-" + id);
      await row.focus();
      await p.keyboard.press("Enter");
      assert.equal(await row.getAttribute("aria-pressed"), "true");
      assert.equal(
        await p.innerText("#m-vis"),
        data.candidates[id].profile.visibility_pct + "%",
      );
      assert.equal(await p.evaluate(() => scrollY), 0);
      const points = await row.locator("polyline").getAttribute("points");
      const expected = data.candidates[id].prediction
        .map((v, i) => i + "," + (100 - 98 * v))
        .join(" ");
      assert.equal(points, expected);
    }
    assert.equal(await p.locator("#scores i").count(), 12);
    assert.equal(await p.locator("#scores .denied").count(), 3);
    await p.click(".plate");
    await p.locator("#stage canvas").waitFor({timeout: 30000});
    assert.equal(await p.innerText("#stage-title"), "Partial coherence");
    await p.click("[data-open=studio]");
    await p.locator("#dialog-content img").evaluate((img) => img.decode());
    await p.keyboard.press("Escape");
    await p.click("#zoomPlot");
    assert(await p.isVisible("#largePlot"));
    await p.keyboard.press("Escape");
    // Inspecting a probe or moving through the environment must not edit the study.
    const current = await p.innerText("#activeCase");
    const core = p.locator(".math > .physics > .empirical");
    assert.equal(await core.locator(".probe").count(), 6);
    await p.mouse.move(440, 350);
    await p.waitForFunction(
      () =>
        document.querySelector(".cosmos").style.getPropertyValue("--dx") !== "",
    );
    for (const probe of await core.locator(".probe").all()) {
      await probe.click();
      assert(await p.isVisible("#modal"));
      await p.keyboard.press("Escape");
      assert(await probe.evaluate((el) => el === document.activeElement));
    }
    assert.equal(await p.innerText("#activeCase"), current);
    const latencies = await p.evaluate(() =>
      [...document.querySelectorAll("[data-case]")].map((node) => {
        const start = performance.now();
        node.click();
        return performance.now() - start;
      }),
    );
    console.log("Max synchronous selection ms", Math.max(...latencies));
    for (const c of data.candidates) {
      await p.locator('[data-case="' + c.id + '"]').click();
      assert.equal(await p.locator("#empty-graph").isVisible(), !c.prediction);
      if (!c.prediction) {
        assert(!(await p.innerText("#difference")).includes("RMS gap"));
        assert(
          (await p.textContent("#decision")).includes(c.decision.reasons[0]),
        );
      }
    }
    await p.click("[data-open=search]");
    assert.equal(await p.locator("[data-grid]:disabled").count(), 3);
    await p.selectOption("#rival", "3");
    await p.locator('[data-grid="0"]').click();
    assert.equal(await p.innerText("#m-rail"), "750 mm");
    assert.equal(await p.innerText("#m-slit"), "180 μm");
    await p.click("[data-open=rehearse]");
    await p.click("#freezeStudy");
    assert.match(await p.innerText("#assessment"), /Inconclusive/);
    await p.selectOption("#outcome", "flat");
    assert.match(await p.innerText("#assessment"), /All tested/);
    await p.selectOption("#outcome", "0");
    assert.match(await p.innerText("#assessment"), /Only model 0/);
    await p.keyboard.press("Escape");
    await p.click('[data-case="4"]');
    assert.equal(await p.locator("#reflegend").isVisible(), false);
    await p.click("[data-open=rehearse]");
    assert.match(await p.innerText("#frozenSummary"), /750 mm/);
    await p.keyboard.press("Escape");
    await p.click("[data-open=evidence]");
    assert.match(await p.innerHTML("#dialog-content"), /robust_design/);
    await p.keyboard.press("Escape");
    await p.click("[data-open=platform]");
    assert.equal(await p.locator('a[href^="physical-lab"]').count(), 12);
    await p.keyboard.press("Escape");
    await p.click("[data-open=discovery]");
    const slide = async (id, value) =>
      p.locator(id).evaluate((node, v) => {
        node.value = v;
        node.dispatchEvent(new Event("input"));
      }, value);
    const events = data.discovery.events;
    const runs = {};
    for (const e of events) {
      const [s, b] = e.id.split("/");
      ((runs[s] ??= {})[b] ??= []).push(e);
    }
    assert(Object.keys(runs).length >= 10);
    for (const [scenario, backends] of Object.entries(runs)) {
      await p.selectOption("#chapter", scenario);
      for (const [backend, run] of Object.entries(backends)) {
        await p.selectOption("#backend", backend);
        for (const [i, e] of run.entries()) {
          await slide("#step", i);
          const shown = JSON.parse(await p.textContent("#provenance"));
          assert.equal(shown.id, e.id);
          assert.equal(shown.sha256, e.sha256);
          if (e.kind === "Observation")
            assert.equal(
              await p.locator("#reading circle").count(),
              e.data.values.length,
            );
          if (e.kind === "Decision" && e.data.status === "rejected")
            assert.match(
              await p.innerText("#reading"),
              new RegExp(e.data.reasons[0]),
            );
          if (e.id.endsWith("/evaluator"))
            assert.match(await p.innerText("#frame"), /revealed after the run/);
        }
        // Replay is deterministic: revisiting an entry shows the same record.
        await slide("#step", 0);
        const first = await p.textContent("#provenance");
        await slide("#step", run.length - 1);
        await slide("#step", 0);
        assert.equal(await p.textContent("#provenance"), first);
      }
    }
    await p.selectOption("#chapter", "S5-polarisation");
    const pruning = runs["S5-polarisation"]["shot-read"].findIndex((e) =>
      e.id.includes("/pruning/"),
    );
    if (pruning >= 0) {
      await slide("#step", pruning);
      assert(await p.isVisible("#reading svg"));
      await p.focus("#item");
      await p.keyboard.press("End");
      assert.match(await p.innerText("#itemtext"), /kept|rejected/);
    }
    await p.keyboard.press("Escape");
    await p.click("[data-open=rehearse]");
    assert.match(await p.innerText("#frozenSummary"), /750 mm/);
    await p.keyboard.press("Escape");
    await p.emulateMedia({ reducedMotion: "reduce" });
    await p.setViewportSize({ width: 390, height: 844 });
    await p.mouse.move(95, 240);
    await p.waitForFunction(
      () =>
        document.querySelector(".cosmos").style.getPropertyValue("--dx") ===
        "0px",
    );
    await core.locator("[data-open=handover]").click();
    assert(await p.isVisible("#export"));
    await p.keyboard.press("Escape");
    assert(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await p.click("[data-open=discovery]");
    await slide("#step", 4);
    assert(
      await p
        .locator(".dialog")
        .evaluate((e) => e.scrollWidth <= e.clientWidth + 1),
    );
    await p.keyboard.press("Escape");
    if (data.verification.includes("Rust")) {
      await p.click('[data-case="0"]');
      await p.click('[data-open="operations"]');
      assert.equal(JSON.parse(await p.innerText("#trace")).status, "completed");
      for (const fault of ["busy:0", "interlock:0", "budget"]) {
        await p.selectOption("#fault", fault);
        const trace = JSON.parse(await p.innerText("#trace"));
        assert.equal(trace.spent, 0);
        assert.notEqual(trace.status, "completed");
      }
    }
    assert.deepEqual(errors, []);
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
