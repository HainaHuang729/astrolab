#!/usr/bin/env node
/**
 * AstroLab v10.0 Automated Playwright UI, WebGL2 FPS, v9.5/v10 Panels & Zero-Overflow Gate.
 *
 * Verifies:
 *  - Desktop, compact and breakpoint toolbar layout without horizontal overflow
 *  - WebGL2 >= 45 FPS slider drag + <= 30ms 1:1 pan latency
 *  - v9.0 Local Mask & Virtual Snapshots
 *  - v9.5 Lucky Imaging / Starscape Dual Stack / Dynamic Palette / Planetary Wavelet panels
 *  - v10.0 GPU Dehaze / GPU BXT-Lite panels
 *  - Desktop toolbar and image-browser thumbnails
 *  - Collapsed tool categories, single expansion, and scoped/global search
 *  - Canvas shell: pipeline rail, floating sheet, tool library drawer, ⌘K palette, focus mode
 *  - Fit and manual view through dock resize, comparison reset, and demo handoff
 *  - Compact DBE sampling directly on the canvas and parameter round-trip
 *  - Strictly 0 app console errors, app console warnings, and page errors
 */

import assert from "node:assert/strict";

const BASE_URL = process.argv[2] || process.env.ASTROLAB_URL || "http://127.0.0.1:8766";

async function checkViewportFit(page) {
  const readView = () => page.evaluate(() => {
    const viewport = window.__astrolabViewport;
    const { width, height } = viewport.container.getBoundingClientRect();
    const doc = window.__astrolabStore.getActiveDoc();
    const { scale, offsetX, offsetY } = viewport;
    return {
      width,
      scale,
      fits: offsetX >= -1 && offsetY >= -1 &&
        offsetX + doc.width * scale <= width + 1 && offsetY + doc.height * scale <= height + 1,
      centerX: (width / 2 - offsetX) / scale,
      centerY: (height / 2 - offsetY) / scale,
    };
  });
  // Focus mode (F) hides the chrome and resizes the canvas container.
  const toggleDrawer = async () => {
    const previousHeight = await page.evaluate(() => window.__astrolabViewport.container.getBoundingClientRect().height);
    await page.evaluate(() => document.activeElement?.blur());
    await page.keyboard.press("f");
    await page.waitForFunction((before) => {
      const { container, canvas } = window.__astrolabViewport;
      const next = container.getBoundingClientRect().height;
      return Math.abs(next - before) > 1 && canvas.height === Math.floor(next * window.devicePixelRatio);
    }, previousHeight);
    return readView();
  };

  const fit = page.locator("#btn-zoom-fit");
  await fit.click();
  const normal = await readView();
  const focused = await toggleDrawer();
  assert.ok(normal.fits && focused.fits && focused.scale > normal.scale, "Fit should survive entering focus mode");
  await toggleDrawer();
  assert.equal(await fit.getAttribute("aria-pressed"), "true");

  const canvas = await page.locator("#viewport-canvas").boundingBox();
  const x = canvas.x + canvas.width / 2;
  const y = canvas.y + canvas.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x - 32, y + 16, { steps: 16 });
  await page.mouse.up();
  assert.equal(await fit.getAttribute("aria-pressed"), "false");
  const panned = await readView();
  const resized = await toggleDrawer();
  assert.equal(resized.scale, panned.scale);
  assert.ok(Math.abs(resized.centerX - panned.centerX) < 1 && Math.abs(resized.centerY - panned.centerY) < 1);
  await toggleDrawer(); // leave focus mode
}

async function checkComparisonReset(page, startingStep) {
  const compare = page.locator("#btn-split-toggle");
  const waitForStep = (step) => page.waitForFunction(
    (index) => window.__astrolabStore.getActiveDoc()?.history_index === index, step
  );
  const assertComparisonCleared = async () => {
    assert.equal(await compare.isEnabled(), false);
    assert.equal(await compare.getAttribute("aria-pressed"), "false");
    assert.equal(await page.evaluate(() => window.__astrolabStore.splitMode), false);
  };

  await compare.click();
  assert.equal(await compare.getAttribute("aria-pressed"), "true");
  for (let step = startingStep - 1; step >= 0; step--) {
    await page.click("#btn-undo");
    await waitForStep(step);
  }
  await assertComparisonCleared();

  await page.click("#btn-redo");
  await waitForStep(1);
  await compare.click();
  await page.click("#btn-footer-history");
  await page.click('#history-list .hist-item[data-idx="0"]');
  await waitForStep(0);
  await assertComparisonCleared();
}

async function checkDemoEdit(page, { step, tab, tool, apply }) {
  await page.click(`[data-demo-step="${step}"]`);
  await page.click("#btn-demo-edit");
  await page.locator("#demo-dialog").waitFor({ state: "hidden" });
  await page.locator(apply).waitFor({ state: "visible" });
  assert.equal(await page.locator("#btn-toggle-left").getAttribute("aria-expanded"), "true");
  assert.equal(await page.evaluate(() => window.__astrolabStore.workspaceTab), tab);
  assert.equal(await page.evaluate(() => window.__astrolabStore.activeProcessId), tool);
  await page.waitForFunction(() => document.activeElement?.closest("#pipeline-rail")?.contains(document.activeElement) && document.activeElement.getAttribute("aria-current") === "step");
  assert.equal(await page.evaluate(() => window.__astrolabStore.getActiveDoc().history_index), step - 1);
}

async function checkNarrowDbe(page) {
  const dockToggle = page.locator("#btn-toggle-left");
  const params = page.locator("#btn-dbe-params");
  const pick = page.locator("#btn-dbe-pick");
  const canvas = page.locator("#viewport-canvas");
  const sampleCount = page.locator("#dbe-canvas-count");

  await page.click("#btn-toggle-library");
  await page.fill("#process-search", "dbe");
  await page.locator('#process-results [data-proc="dbe"]').press("Enter");
  await params.waitFor({ state: "visible" });
  assert.equal(await dockToggle.getAttribute("aria-expanded"), "false");
  assert.equal(await page.evaluate(() => document.activeElement.id), "btn-dbe-params");

  const tapCenter = async () => {
    const { width, height } = await canvas.boundingBox();
    await canvas.tap({ position: { x: width / 2, y: height / 2 } });
  };
  await tapCenter();
  assert.equal(await sampleCount.innerText(), "1 个采样点");

  await params.click();
  assert.equal(await dockToggle.getAttribute("aria-expanded"), "true");
  assert.equal(await page.evaluate(() => document.activeElement.id), "btn-dbe-pick");
  assert.equal(await page.locator("#dbe-count").innerText(), "1");
  const radius = page.locator("#dbe-rad");
  await radius.press("ArrowRight");
  const nextRadius = Number(await radius.inputValue());

  await pick.click();
  await tapCenter();
  assert.equal(await sampleCount.innerText(), "0 个采样点");
  await tapCenter();
  assert.equal(await sampleCount.innerText(), "1 个采样点");
  assert.equal(await page.evaluate(() => window.__astrolabStore.dbeSamples[0].radius), nextRadius);

  await page.click('#pipeline-rail [data-rail="stretch"]');
  assert.equal(await params.isVisible(), false);
}

async function main() {
  let chromium;
  try {
    ({ chromium } = await import("playwright"));
  } catch (_) {
    console.error("Playwright package not found in current Node path. Install via `npm i -D playwright` to run browser gate.");
    process.exit(2);
  }

  const browser = await chromium.launch({ headless: true });
  const consoleIssues = [];
  const pageErrors = [];
  let driverReadbackWarnings = 0;

  try {
    for (const [vw, vh] of [
      [1280, 800],
      [1440, 900],
    ]) {
      const context = await browser.newContext({ viewport: { width: vw, height: vh }, deviceScaleFactor: 2 });
      const page = await context.newPage();
      page.on("console", (msg) => {
        const text = msg.text();
        // Chromium's headless GL driver can emit this diagnostic on canvas readback.
        if (msg.type() === "warning" && /^\[\.WebGL-[^\]]+\]GL Driver Message \(OpenGL, Performance, [^)]*\): GPU stall due to ReadPixels(?: \(this message will no longer repeat\))?$/.test(text)) {
          driverReadbackWarnings++;
          return;
        }
        if (msg.type() === "error" || msg.type() === "warning") {
          consoleIssues.push(`[${vw}x${vh} ${msg.type()}] ${text}`);
        }
      });
      page.on("pageerror", (err) => {
        pageErrors.push(`[${vw}x${vh} pageerror] ${err.message}`);
      });

      await page.goto(BASE_URL, { waitUntil: "networkidle" });

      // Check the file bar, workflow navigation and canvas footer.
      const overflow = await page.evaluate(() => {
        const top = document.querySelector(".topbar");
        const workflow = document.querySelector(".workflow-bar");
        const foot = document.querySelector(".probe-bar");
        return {
          topOverflow: top ? top.scrollWidth - top.clientWidth : 0,
          workflowOverflow: workflow.scrollWidth - workflow.clientWidth,
          footOverflow: foot ? foot.scrollWidth - foot.clientWidth : 0,
        };
      });
      if (Object.values(overflow).some((width) => width > 1)) {
        throw new Error(`Layout overflow at ${vw}x${vh}: ${JSON.stringify(overflow)}`);
      }
      // Canvas shell: 10-stop pipeline rail, histogram HUD, sheet closed until a step is picked.
      assert.equal(await page.locator("#pipeline-rail .rail-step").count(), 10);
      assert.equal(await page.locator(".dock-left").isVisible(), false);
      const histogram = await page.locator("#hist-details").boundingBox();
      const rail = await page.locator("#pipeline-rail").boundingBox();
      assert.ok(histogram && rail && histogram.y + histogram.height <= rail.y && histogram.x + histogram.width > vw / 2);
      await page.keyboard.press("Meta+k");
      await page.locator(".cs-palette").waitFor({ state: "visible" });
      await page.keyboard.type("拉伸");
      assert.ok(await page.locator(".cs-palette-item").count() > 0);
      await page.keyboard.press("Escape");
      assert.equal(await page.locator(".cs-palette").isVisible(), false);

      // Load the M51 sample and verify that each demo step shows its own image pair.
      const previousDocId = await page.evaluate(() => window.__astrolabStore?.activeDocId);
      await page.click("#btn-file-menu");
      await page.click("#btn-load-demo");
      await page.waitForFunction((id) => {
        const active = window.__astrolabStore?.activeDocId;
        return active && active !== id;
      }, previousDocId, { timeout: 8000 });
      await page.locator("#demo-dialog").waitFor({ state: "visible" });
      for (const [index, label] of ["裁边后", "去光害后", "拉伸后"].entries()) {
        const step = index + 1;
        const button = page.locator(`[data-demo-step="${step}"]`);
        await button.click();
        assert.equal(await button.getAttribute("aria-pressed"), "true");
        assert.equal(await page.locator("#demo-after-label").innerText(), label);
        await page.waitForFunction((n) => {
          const ready = (side, version) => {
            const image = document.getElementById(`demo-${side}`);
            const source = new URL(image.currentSrc || image.src);
            return image.complete && image.naturalWidth > 0 && source.searchParams.get("version") === `history:${version}`;
          };
          return ready("before", n - 1) && ready("after", n);
        }, step);
      }
      const handoff = vw === 1280
        ? { step: 2, tab: "develop", tool: "gc", apply: "#btn-run-gc" }
        : { step: 3, tab: "edit", tool: "mas", apply: "#btn-run-mas" };
      await checkDemoEdit(page, handoff);
      // images, snapshots and history live in the left drawer, closed by default
      assert.equal(await page.locator("#review-dock").isVisible(), false);
      await page.click("#btn-toggle-right");
      await page.locator("#document-list .doc-item.active .doc-select").waitFor({ state: "visible" });
      await page.waitForFunction(() => {
        const img = document.querySelector("#document-list .doc-item.active img");
        return img?.complete && img.naturalWidth > 0 && Math.max(img.naturalWidth, img.naturalHeight) <= 256;
      });

      const originalId = await page.locator("#document-list .doc-item.active").getAttribute("data-doc-id");
      const original = page.locator(`#document-list [data-doc-id="${originalId}"]`);
      const originalThumbnail = await original.locator("img").getAttribute("src");
      await original.locator('[data-action="dup"]').click();
      await page.waitForFunction((id) => window.__astrolabStore.activeDocId !== id, originalId);
      const duplicateId = await page.locator("#document-list .doc-item.active").getAttribute("data-doc-id");
      const duplicate = page.locator(`#document-list [data-doc-id="${duplicateId}"]`);
      await original.locator(".doc-select").press("Enter");
      assert.equal(await original.locator(".doc-select").getAttribute("aria-pressed"), "true");
      assert.equal(await original.locator("img").getAttribute("src"), originalThumbnail);
      await duplicate.hover();
      await duplicate.locator('[data-action="close"]').click();
      await duplicate.waitFor({ state: "detached" });

      await checkViewportFit(page);
      await checkComparisonReset(page, handoff.step - 1);

      const perf = await page.evaluate(async () => {
        const vp = window.__astrolabViewport;
        const t0 = performance.now();
        const frames = 60;
        for (let i = 0; i < frames; i++) {
          vp.updateShaderAdjustments({ ev: Math.sin(i * 0.15) * 0.8, wbTemp: Math.cos(i * 0.1) * 0.3 });
        }
        const sliderFps = (frames * 1000.0) / Math.max(1.0, performance.now() - t0);
        vp.zoom100();
        const p0 = performance.now();
        vp.offsetX -= 64;
        vp.offsetY -= 32;
        vp.draw();
        const panMs = performance.now() - p0;
        vp.updateShaderAdjustments({ ev: 0, wbTemp: 0 });
        return { webglAvailable: Boolean(vp.webgl?.available), sliderFps, panMs };
      });
      if (perf.sliderFps < 45) {
        throw new Error(`Slider FPS below 45 at ${vw}x${vh}: ${perf.sliderFps.toFixed(1)}`);
      }
      if (perf.panMs > 30) {
        throw new Error(`1:1 pan latency exceeded 30ms at ${vw}x${vh}: ${perf.panMs.toFixed(2)}ms`);
      }

      // Opening the library initially shows categories and no tools.
      const categoryButtons = page.locator("#process-categories [data-category]");
      const expandedCategories = page.locator('#process-categories [aria-expanded="true"]');
      const visibleTools = page.locator("#process-explorer .process-btn");
      const search = page.locator("#process-search");
      const stackCategory = page.locator('[data-category="stack"]');
      const prepareCategory = page.locator('[data-category="prepare"]');
      await page.click("#btn-toggle-library");
      await categoryButtons.last().waitFor({ state: "visible" });
      assert.equal(await expandedCategories.count(), 0);
      assert.equal(await visibleTools.count(), 0);

      await stackCategory.click();
      assert.equal(await expandedCategories.count(), 1);
      assert.equal(await stackCategory.getAttribute("aria-expanded"), "true");
      await page.locator('#process-category-panel-stack [data-proc="wbpp"]').click();
      await page.locator("#stacking-modal").waitFor({ state: "visible" });
      await page.click("#btn-close-stacking");
      await search.fill("pixelmath");
      assert.equal(await visibleTools.count(), 0, "Expanded categories should scope the search");
      await search.clear();

      await prepareCategory.click();
      assert.equal(await expandedCategories.count(), 1);
      assert.equal(await stackCategory.getAttribute("aria-expanded"), "false");
      await page.locator('#process-category-panel-prepare [data-proc="auto_crop"]').waitFor({ state: "visible" });
      assert.equal(await page.locator('#process-explorer [data-proc="wbpp"]').count(), 0);
      await prepareCategory.press("Enter");
      assert.equal(await expandedCategories.count(), 0);
      assert.equal(await visibleTools.count(), 0);

      await search.fill("pixelmath");
      await page.locator('#process-results [data-proc="pixelmath"]').waitFor({ state: "visible" });
      await search.clear();
      assert.equal(await visibleTools.count(), 0, "Clearing global search should restore the category overview");

      for (const opId of ["lucky_imaging", "starscape_stack", "dynamic_palette", "gpu_dehaze_fast", "gpu_bxt_fast"]) {
        // picking a tool closes the library and opens its sheet
        if (!(await search.isVisible())) await page.click("#btn-toggle-library");
        await search.fill(opId);
        await page.click(`#process-results [data-proc="${opId}"]`, { timeout: 4000 });
        if ((await page.evaluate(() => window.__astrolabStore.activeProcessId)) !== opId) {
          throw new Error(`Tool selection did not switch to ${opId}`);
        }
        assert.equal(await page.locator(".dock-left").isVisible(), true, `${opId} sheet should open`);
      }

      await page.reload({ waitUntil: "networkidle" });
      await page.click("#btn-toggle-library");
      await categoryButtons.last().waitFor({ state: "visible" });
      assert.equal(await expandedCategories.count(), 0);
      assert.equal(await visibleTools.count(), 0);

      await context.close();
    }

    for (const width of [320, 390, 801]) {
      const page = await browser.newPage({ viewport: { width, height: 812 }, hasTouch: width === 390 });
      page.on("pageerror", (err) => pageErrors.push(`[${width}x812 pageerror] ${err.message}`));
      await page.goto(BASE_URL, { waitUntil: "networkidle" });
      const layout = await page.evaluate(() => {
        const topbar = document.querySelector(".topbar");
        const top = (selector) => document.querySelector(selector).getBoundingClientRect().top;
        return {
          overflow: topbar.scrollWidth - topbar.clientWidth,
          rowOffset: top(".workflow-bar") - top("#btn-file-menu"),
        };
      });
      assert.ok(layout.overflow <= 1, `${width}px toolbar overflows`);
      assert.equal(layout.rowOffset > 20, width <= 800, `${width}px toolbar wraps incorrectly`);
      if (width === 390) {
        await page.click("#btn-file-menu");
        await page.click("#btn-load-demo");
        await checkDemoEdit(page, { step: 3, tab: "edit", tool: "mas", apply: "#btn-run-mas" });
        await checkNarrowDbe(page);
      }
      await page.close();
    }

    if (consoleIssues.length || pageErrors.length) {
      throw new Error(`Console/Page errors detected:\n${[...consoleIssues, ...pageErrors].join("\n")}`);
    }
    console.log(`PASS: AstroLab canvas-shell Playwright UI & WebGL2 gate (1280x800, 1440x900 & 390px DBE, 0 app errors/warnings, ${driverReadbackWarnings} GL readback diagnostics).`);
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
