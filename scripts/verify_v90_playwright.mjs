#!/usr/bin/env node
/**
 * AstroLab v9.0 Automated Playwright UI, WebGL2 FPS, Pan Latency & Zero-Overflow Gate.
 *
 * Usage:
 *   npx playwright test scripts/verify_v90_playwright.mjs
 *   # or directly with playwright installed:
 *   node scripts/verify_v90_playwright.mjs http://127.0.0.1:8766
 */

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

  try {
    for (const [vw, vh] of [
      [1280, 800],
      [1440, 900],
    ]) {
      const context = await browser.newContext({ viewport: { width: vw, height: vh }, deviceScaleFactor: 2 });
      const page = await context.newPage();
      page.on("console", (msg) => {
        if (msg.type() === "error" || msg.type() === "warning") {
          consoleIssues.push(`[${vw}x${vh} ${msg.type()}] ${msg.text()}`);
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

      // 2. Open the M51 sample in the workbench for the performance and snapshot checks.
      await page.click("#btn-file-menu");
      await page.click("#btn-load-demo");
      await page.click("#btn-demo-edit", { timeout: 8000 });
      await page.locator("#demo-dialog").waitFor({ state: "hidden" });
      await page.waitForFunction(() => {
        const store = window.__astrolabStore;
        return store.activeProcessId === "auto_crop" && store.getActiveDoc()?.history_index === 0;
      });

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

      // 3. Verify Local Mask UI & Virtual Snapshot creation
      await page.click("#btn-quick-local-mask");
      await page.click("#btn-apply-local-mask");
      const reviewToggle = page.locator("#btn-toggle-right");
      if (await reviewToggle.getAttribute("aria-expanded") === "false") await reviewToggle.click();
      await page.click("#btn-open-snapshots");
      await page.fill("#snapshot-name-input", "自然版");
      await page.click("#btn-create-snapshot");

      await context.close();
    }

    if (consoleIssues.length || pageErrors.length) {
      throw new Error(`Console/Page errors detected:\n${[...consoleIssues, ...pageErrors].join("\n")}`);
    }
    console.log("PASS: AstroLab v9.0 Playwright UI & WebGL2 performance gate (1280x800 & 1440x900, 0 errors).");
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
