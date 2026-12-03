#!/usr/bin/env node
/**
 * AstroLab canvas-shell pipeline gate.
 *
 * Opens the M51 sample at its untouched original, then walks the 8-step
 * pipeline rail with the keyboard (1–8). For every step it checks that the
 * sheet shows the right step badge, applies the step's recommended tool and
 * waits for the result:
 *   - steps 1–7 must add a history entry and mark the rail step as done;
 *   - step 8 (星云融合 · star separation) must create the Starless and Stars layers
 *     while keeping the source image active, so steps 1–7 stay marked done.
 * Fails on any page error or console error.
 */

import assert from "node:assert/strict";

const BASE_URL = process.argv[2] || process.env.ASTROLAB_URL || "http://127.0.0.1:8766";
const STEPS = [
  ["crop", "裁边"],
  ["bg", "去光害"],
  ["color", "校色"],
  ["restore", "复原降噪"],
  ["stretch", "拉伸"],
  ["tone", "影调"],
  ["finish_color", "色彩"],
  ["blend", "星云融合"],
];

async function main() {
  let chromium;
  try {
    ({ chromium } = await import("playwright"));
  } catch (_) {
    console.error("Playwright package not found in current Node path. Install via `npm i -D playwright` to run browser gate.");
    process.exit(2);
  }

  const browser = await chromium.launch({ headless: true });
  const problems = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    page.on("pageerror", (err) => problems.push(`pageerror: ${err.message}`));
    page.on("console", (msg) => {
      if (msg.type() === "error") problems.push(`console.error: ${msg.text()}`);
    });
    await page.goto(BASE_URL, { waitUntil: "networkidle" });

    await page.click("#btn-file-menu");
    await page.click("#btn-load-demo");
    await page.locator("#demo-dialog").waitFor({ state: "visible" });
    await page.click('[data-demo-step="1"]');
    await page.click("#btn-demo-edit");
    await page.locator("#demo-dialog").waitFor({ state: "hidden" });
    await page.waitForFunction(() => window.__astrolabStore.getActiveDoc()?.history_index === 0);

    const store = (fn, arg) => page.evaluate(fn, arg);
    for (const [index, [id, label]] of STEPS.entries()) {
      const rail = page.locator(`#pipeline-rail [data-rail="${id}"]`);
      await page.evaluate(() => document.activeElement?.blur());
      // the demo hand-off already opened step 1; pressing its key again would collapse it
      if ((await rail.getAttribute("aria-current")) !== "step") await page.keyboard.press(String(index + 1));
      await page.locator(".dock-left").waitFor({ state: "visible" });
      assert.equal(await page.locator("#sheet-step-badge").innerText(), `${index + 1} · ${label}`);
      // the floating sheet must never cover the rail, even after image tabs appear
      const sheetBox = await page.locator(".dock-left").boundingBox();
      const railBox = await page.locator("#pipeline-rail").boundingBox();
      assert.ok(sheetBox.y + sheetBox.height <= railBox.y + 1, `sheet overlaps rail at step ${index + 1}`);

      const before = await store(() => ({
        history: window.__astrolabStore.getActiveDoc().history_index,
        docs: window.__astrolabStore.documents.length,
        active: window.__astrolabStore.activeDocId,
      }));
      await page.locator('#inspector-body [id^="btn-run-"]').first().click();

      if (id === "blend") {
        await page.waitForFunction((n) => window.__astrolabStore.documents.length >= n + 2, before.docs, { timeout: 90000 });
        const names = await store(() => window.__astrolabStore.documents.map((d) => d.name));
        assert.ok(names.some((n) => n.endsWith("_Starless")) && names.some((n) => n.endsWith("_Stars")), "star separation layers");
        // the source image stays active, so the earlier steps keep their completion marks
        await page.waitForFunction((a) => window.__astrolabStore.activeDocId === a, before.active);
        assert.equal(await page.locator("#pipeline-rail .rail-step.done").count(), 7);
      } else {
        await page.waitForFunction((h) => window.__astrolabStore.getActiveDoc().history_index > h, before.history, { timeout: 90000 });
        await page.waitForFunction((rid) => document.querySelector(`#pipeline-rail [data-rail="${rid}"]`)?.classList.contains("done"), id);
      }
      console.log(`  [PASS] ${index + 1} ${label}: ${await page.locator("#inspector-title").innerText()}`);
    }

    // "下一步" in the sheet header advances along the rail
    await page.keyboard.press("5");
    await page.locator("#btn-sheet-next").click();
    assert.equal(await page.locator('#pipeline-rail [data-rail="tone"]').getAttribute("aria-current"), "step");

    // "其他算法" opens the library on the category that holds the current tool
    await page.locator("#btn-sheet-alternatives").click();
    await page.locator("#library-dock").waitFor({ state: "visible" });
    assert.equal(await page.locator(".dock-left").isVisible(), false, "browsing the library closes the sheet");
    assert.equal(await page.locator('#process-categories [aria-expanded="true"]').count(), 1);
    assert.ok(await page.locator("#library-dock .cs-rail-tag").count() >= 1, "library marks the rail's default tools");
    await page.keyboard.press("Escape");

    // Mask bar: protect the stars, apply a step through the mask, then go back to the whole image.
    await page.evaluate(() => document.activeElement?.blur());
    await page.keyboard.press("7");
    const activeDoc = () => store(() => window.__astrolabStore.getActiveDoc());
    await page.locator('#sheet-mask-bar [data-mask="stars"]').click();
    await page.waitForFunction(() => window.__astrolabStore.getActiveDoc()?.has_active_mask === true, null, { timeout: 60000 });
    await page.locator('#sheet-mask-bar [data-mask="stars"][aria-pressed="true"]').waitFor();
    let doc = await activeDoc();
    assert.equal(doc.mask_inverted, true, "protecting stars inverts the star mask");
    const masked = doc.history_index;
    await page.locator('#inspector-body [id^="btn-run-"]').first().click();
    await page.waitForFunction((h) => window.__astrolabStore.getActiveDoc().history_index > h, masked, { timeout: 90000 });
    doc = await activeDoc();
    assert.equal(doc.history[doc.history_index].has_mask, true, "the masked step is recorded with its mask");
    await page.locator('#sheet-mask-bar [data-mask="off"]').click();
    await page.waitForFunction(() => window.__astrolabStore.getActiveDoc()?.has_active_mask === false, null, { timeout: 30000 });
    console.log("  [PASS] mask bar: 保护星点 → masked apply → 整张图");

    if (problems.length) throw new Error(`Page problems:\n${problems.join("\n")}`);
    console.log("PASS: AstroLab canvas-shell pipeline gate (8 rail steps applied, 0 page errors).");
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
