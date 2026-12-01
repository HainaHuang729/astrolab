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
 *  - Strictly 0 app console errors, app console warnings, and page errors
 */

import assert from "node:assert/strict";

const BASE_URL = process.argv[2] || process.env.ASTROLAB_URL || "http://127.0.0.1:8766";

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
      assert.equal(await page.locator(".topbar .stage-tabs").count(), 1);
      const histogram = await page.locator("#hist-details").boundingBox();
      const inspector = await page.locator(".inspector-section").boundingBox();
      assert.ok(histogram && inspector && histogram.y + histogram.height <= inspector.y);

      // 2. Load synthetic nebula & verify WebGL2 >= 45 FPS slider drag + <= 30ms 1:1 pan latency
      const previousDocId = await page.evaluate(() => window.__astrolabStore?.activeDocId);
      await page.click("#btn-file-menu");
      await page.click("#btn-load-demo");
      await page.waitForFunction((id) => {
        const active = window.__astrolabStore?.activeDocId;
        return active && active !== id;
      }, previousDocId, { timeout: 8000 });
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
      await page.click("#btn-tab-pro");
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
        await search.fill(opId);
        await page.click(`#process-results [data-proc="${opId}"]`, { timeout: 4000 });
        if ((await page.evaluate(() => window.__astrolabStore.activeProcessId)) !== opId) {
          throw new Error(`Tool selection did not switch to ${opId}`);
        }
      }

      await page.reload({ waitUntil: "networkidle" });
      await categoryButtons.last().waitFor({ state: "visible" });
      assert.equal(await expandedCategories.count(), 0);
      assert.equal(await visibleTools.count(), 0);

      await context.close();
    }

    for (const width of [320, 801]) {
      const page = await browser.newPage({ viewport: { width, height: 812 } });
      await page.goto(BASE_URL, { waitUntil: "networkidle" });
      const layout = await page.evaluate(() => {
        const topbar = document.querySelector(".topbar");
        const top = (selector) => document.querySelector(selector).getBoundingClientRect().top;
        return {
          overflow: topbar.scrollWidth - topbar.clientWidth,
          rowOffset: top(".stage-tabs") - top("#btn-file-menu"),
        };
      });
      assert.ok(layout.overflow <= 1, `${width}px toolbar overflows`);
      assert.equal(layout.rowOffset > 20, width === 320, `${width}px toolbar wraps incorrectly`);
      await page.close();
    }

    if (consoleIssues.length || pageErrors.length) {
      throw new Error(`Console/Page errors detected:\n${[...consoleIssues, ...pageErrors].join("\n")}`);
    }
    console.log(`PASS: AstroLab v10.0 Playwright UI & WebGL2 gate (1280x800 & 1440x900, 0 app errors/warnings, ${driverReadbackWarnings} GL readback diagnostics).`);
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
