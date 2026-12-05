/** Main AstroLab v9.0 darkroom application controller. */

import { api } from "./api.js?v=workflow-demo";
import { initBlinkModal } from "./blink.js";
import { initCommandPalette } from "./command_palette.js?v=canvas-shell-1";
import { CurvesEditor } from "./curves.js";
import { renderHistogram } from "./histogram.js";
import {
  DEVELOP_STEPS,
  EDIT_STEPS,
  PRESET_CARDS,
  PROCESS_CATEGORIES,
  filterProcessCategories,
  findStepForProcess,
  getProcessMeta,
  isStepCompleted,
} from "./process_catalog.js";
import { initStackingModal } from "./stacking.js";
import { showToast, store } from "./store.js";
import { ViewportController } from "./viewport.js?v=dbe-sampling";

let viewport = null;
let curvesEditor = null;
let catalogMap = {};
let astrometryCatalog = [];
let editingStepState = null;
let livePreviewTimer = null;
const compactLayout = matchMedia("(max-width: 900px)");

// Heavy operators routed through the v9.0 Async Task Queue + SSE Progress & Cancel HUD
const ASYNC_PROCESS_OPS = new Set([
  "bxt_lite",
  "linear_dehaze",
  "multiscale_tgv",
  "spatially_variant_deconv",
  "dynamic_psf_deconv",
  "deconv",
  "mmt",
  "tgv_denoise",
  "hdrmt",
]);

function docSelectOptions(allowNone = false) {
  const opts = allowNone ? [`<option value="">无</option>`] : [];
  for (const d of store.documents) {
    opts.push(`<option value="${d.id}">${d.name} (${d.width}×${d.height})</option>`);
  }
  return opts.join("");
}

function sliderField(id, label, min, max, step, value, fmt = (v) => v) {
  return `
    <div class="param-group">
      <div class="param-header">
        <label for="${id}">${label}</label>
        <span id="${id}-val" class="mono muted">${fmt(value)}</span>
      </div>
      <input id="${id}" type="range" min="${min}" max="${max}" step="${step}" value="${value}" />
    </div>
  `;
}

function bindSliderReadout(id, fmt = (v) => v) {
  const el = document.getElementById(id);
  const valEl = document.getElementById(`${id}-val`);
  if (!el || !valEl) return;
  el.addEventListener("input", () => {
    valEl.textContent = fmt(parseFloat(el.value));
  });
}

function buildCurrentLocalMaskSpec() {
  const mode = store.localMaskMode || "linear_gradient";
  if (mode === "radial") {
    return {
      type: "radial",
      cx: store.localRadial.cx,
      cy: store.localRadial.cy,
      rx: store.localRadial.rx,
      ry: store.localRadial.ry,
      angle_deg: store.localRadial.angle_deg,
      feather: store.localRadial.feather,
      inside: true,
    };
  }
  if (mode === "sky_ground") {
    return {
      type: "sky_ground",
      target: store.localSky.target,
      feather_px: store.localSky.feather_px,
      horizon_bias: store.localSky.horizon_bias,
      refine_treeline: Boolean(store.localSky.refine_treeline),
    };
  }
  return {
    type: "linear_gradient",
    x1: store.localGrad.x1,
    y1: store.localGrad.y1,
    x2: store.localGrad.x2,
    y2: store.localGrad.y2,
    feather: store.localGrad.feather,
  };
}

async function applyCurrentLocalMask(showOverlayOverride = null) {
  const doc = store.getActiveDoc();
  if (!doc) return;
  const invChk = document.getElementById("lm-invert");
  const ovChk = document.getElementById("lm-overlay");
  const inverted = invChk ? invChk.checked : Boolean(doc.mask_inverted);
  const showOverlay =
    showOverlayOverride !== null
      ? Boolean(showOverlayOverride)
      : ovChk
        ? ovChk.checked
        : true;
  try {
    const res = await api.attachLocalMask(doc.id, buildCurrentLocalMaskSpec(), inverted, showOverlay, true);
    store.upsertDocument(res.document);
    updateTopbarControls();
    await viewport.loadPreview(false);
    const stEl = document.getElementById("lm-status-pill");
    if (stEl) stEl.textContent = `已激活 (${store.localMaskMode}${inverted ? " · 反选" : ""})`;
  } catch (err) {
    showToast(err.message, "error");
  }
}

function syncDocLocalMaskToStore(doc) {
  if (!doc || !doc.mask_spec) return;
  const sp = doc.mask_spec;
  const kind = String(sp.type || sp.mode || "").toLowerCase();
  if (kind === "linear_gradient" || kind === "gradient") {
    store.localMaskMode = "linear_gradient";
    store.localGrad = {
      x1: Number(sp.x1 ?? 0.5),
      y1: Number(sp.y1 ?? 0.18),
      x2: Number(sp.x2 ?? 0.5),
      y2: Number(sp.y2 ?? 0.68),
      feather: Number(sp.feather ?? 0.85),
    };
  } else if (kind === "radial") {
    store.localMaskMode = "radial";
    store.localRadial = {
      cx: Number(sp.cx ?? 0.5),
      cy: Number(sp.cy ?? 0.5),
      rx: Number(sp.rx ?? 0.3),
      ry: Number(sp.ry ?? 0.24),
      angle_deg: Number(sp.angle_deg ?? 0),
      feather: Number(sp.feather ?? 0.4),
    };
  } else if (kind === "sky_ground" || kind === "sky" || kind === "ground") {
    store.localMaskMode = "sky_ground";
    store.localSky = {
      target: sp.target || "sky",
      feather_px: Number(sp.feather_px ?? 14),
      horizon_bias: Number(sp.horizon_bias ?? 0),
      refine_treeline: Boolean(sp.refine_treeline ?? false),
    };
  }
}

let inspectorDocumentId = null;

async function refreshWorkspace(fitIfNewDoc = false) {
  const active = store.getActiveDoc();
  const documentChanged = (active?.id ?? null) !== inspectorDocumentId;
  if (documentChanged) store.dbeSamples = [];
  if (!active?.history_index && (store.splitMode || store.blinkActive)) {
    store.splitMode = false;
    store.blinkActive = false;
    document.getElementById("blink-badge").classList.add("hidden");
    viewport.draw();
  }
  const emptyEl = document.getElementById("viewport-empty");
  if (emptyEl) emptyEl.classList.toggle("hidden", Boolean(active));
  const metaEl = document.getElementById("canvas-doc-meta");
  if (metaEl) {
    if (active) {
      const rawTag = active.header?.RAW_MODE ? ` · ${active.header.RAW_MODE}` : "";
      metaEl.textContent = `${active.width} × ${active.height} px${rawTag}`;
    } else {
      metaEl.textContent = "未打开图像";
    }
  }

  if (active && store.compareSnapshotId) {
    const stillExists = (active.snapshots || []).some((s) => s.id === store.compareSnapshotId);
    if (!stillExists) store.compareSnapshotId = null;
  } else if (!active) {
    store.compareSnapshotId = null;
  }

  renderDocuments();
  renderSnapshots();
  renderHistory();
  renderExifCard();
  updateTopbarControls();
  renderWorkflowStepBar();
  syncManualStfControls();
  syncGpuAdjustControls();
  if (documentChanged) {
    clearTimeout(livePreviewTimer);
    viewport.clearLivePreview();
    renderInspector();
  }

  if (active) {
    try {
      store.histogramData = await api.getHistogram(active.id, 0.0, 1.0 / (store.histZoom || 1));
    } catch (_) {
      store.histogramData = null;
    }
    if (store.wcsOverlay) {
      try {
        store.wcsAnnotations = await api.getAnnotations(active.id, store.wcsLayers);
      } catch (_) {
        store.wcsAnnotations = null;
      }
    } else {
      store.wcsAnnotations = null;
    }
    renderHistogram();
    if (curvesEditor) curvesEditor.draw();
    await viewport.loadPreview(fitIfNewDoc);
  } else {
    store.histogramData = null;
    store.wcsAnnotations = null;
    renderHistogram();
    await viewport.loadPreview(false);
  }
}

function renderExifCard() {
  const detailsEl = document.getElementById("exif-card-details");
  const badgeEl = document.getElementById("exif-raw-badge");
  const bodyEl = document.getElementById("exif-card-body");
  if (!detailsEl || !bodyEl) return;

  const doc = store.getActiveDoc();
  const ex = doc?.exif;
  const cameraName = ex ? (ex.instrument || [ex.make, ex.model].filter(Boolean).join(" ").trim()) : "";
  const fNum = ex ? (ex.aperture_f ?? ex.f_number) : null;
  const pixUm = ex ? (ex.pixel_pitch_um ?? ex.pixel_um) : null;
  const hasUsefulExif =
    ex &&
    Boolean(
      cameraName ||
        ex.lens ||
        ex.focal_mm ||
        fNum ||
        ex.shutter ||
        ex.iso ||
        ex.raw_mode ||
        ex.bayer_pattern
    );

  if (!doc || !hasUsefulExif) {
    detailsEl.classList.add("hidden");
    bodyEl.innerHTML = "";
    return;
  }

  detailsEl.classList.remove("hidden");
  const rawModeRaw = String(ex.raw_mode || doc.header?.RAW_MODE || "").toUpperCase();
  const curMode =
    rawModeRaw === "PHOTO_WB"
      ? "photo_wb"
      : rawModeRaw === "CFA"
        ? "cfa"
        : "astro_linear";

  if (badgeEl) {
    badgeEl.textContent =
      curMode === "photo_wb" ? "摄影色彩" : curMode === "cfa" ? "原始 CFA" : rawModeRaw ? "天文线性" : "EXIF";
  }

  const cells = [
    ["机型", cameraName || "—"],
    ["镜头", ex.lens || "—"],
    ["焦距", ex.focal_mm ? `${ex.focal_mm} mm` : "—"],
    ["光圈", fNum ? `f/${fNum}` : "—"],
    ["快门", ex.shutter || "—"],
    ["感光", ex.iso ? `ISO ${ex.iso}` : "—"],
    ["阵列", ex.bayer_pattern || (doc.channels === 1 ? "Mono" : "RGB")],
    ["像元", pixUm ? `${pixUm} μm` : "—"],
  ];

  const redecodeHtml = doc.can_redecode_raw
    ? `<div class="raw-mode-pills">
        <button type="button" class="mini-btn ${curMode === "astro_linear" ? "active" : ""}" data-raw-switch="astro_linear" title="无白平衡纯线性光子响应">天文线性</button>
        <button type="button" class="mini-btn ${curMode === "photo_wb" ? "active" : ""}" data-raw-switch="photo_wb" title="相机拍摄白平衡 + 色彩矩阵校正">摄影色彩</button>
        <button type="button" class="mini-btn ${curMode === "cfa" ? "active" : ""}" data-raw-switch="cfa" title="未插值原始 2D Bayer 拜耳阵列">原始 CFA</button>
      </div>`
    : "";

  const wcsBtnHtml = ex.focal_mm
    ? `<button id="btn-exif-to-wcs" type="button" class="mini-btn" style="width:100%;padding:4px 6px;">将 EXIF 焦距 (${ex.focal_mm}mm) 带入 WCS 盲解 ›</button>`
    : "";

  bodyEl.innerHTML = `
    <div class="exif-grid">
      ${cells
        .map(
          ([k, v]) =>
            `<div class="exif-cell" title="${k}: ${v}"><span class="k">${k}</span><span class="mono">${v}</span></div>`
        )
        .join("")}
    </div>
    ${redecodeHtml}
    ${wcsBtnHtml}
  `;

  bodyEl.querySelectorAll("[data-raw-switch]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const nextMode = btn.dataset.rawSwitch;
      if (!doc || nextMode === curMode) return;
      btn.disabled = true;
      try {
        const res = await api.switchRawMode(doc.id, nextMode);
        store.rawImportMode = nextMode;
        const topSel = document.getElementById("raw-import-mode");
        if (topSel) topSel.value = nextMode;
        viewport?.webgl?.clearDocCaches(doc.id);
        store.upsertDocument(res.document);
        await refreshWorkspace(false);
        renderInspector();
        showToast(`已重解码为 ${nextMode === "photo_wb" ? "摄影色彩管理 (相机 WB)" : nextMode === "cfa" ? "原始 CFA" : "天文纯线性"}`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });
  });

  document.getElementById("btn-exif-to-wcs")?.addEventListener("click", () => {
    if (store.workspaceTab !== "pro") applyWorkspaceTab("pro");
    selectProcess("astrometry");
    showToast(`已将焦距 ${ex.focal_mm}mm 自动填入 WCS 求解器`);
  });
}

function renderSnapshots() {
  const listEl = document.getElementById("snapshot-list");
  const countEl = document.getElementById("snapshot-count");
  const expBtn = document.getElementById("btn-batch-export-snapshots");
  const createBtn = document.getElementById("btn-create-snapshot");
  if (!listEl || !countEl) return;

  const doc = store.getActiveDoc();
  const snaps = doc?.snapshots || [];
  countEl.textContent = String(snaps.length);
  if (createBtn) createBtn.disabled = !doc;
  if (expBtn) expBtn.disabled = !doc || snaps.length === 0;

  if (!doc) {
    listEl.innerHTML = `<div class="empty-hint">打开图像后可保存快照。</div>`;
    return;
  }
  if (!snaps.length) {
    listEl.innerHTML = `<div class="empty-hint">暂无快照</div>`;
    return;
  }

  listEl.innerHTML = snaps
    .map((s) => {
      const isComp = store.compareSnapshotId === s.id;
      return `
      <div class="snap-item ${isComp ? "comparing" : ""}" data-snap-id="${s.id}">
        <div class="snap-meta">
          <div class="snap-name" title="${s.name}">${s.name}</div>
          <div class="snap-sub mono">${s.step_count} 步 · ${s.width}×${s.height}</div>
        </div>
        <div class="snap-actions">
          <button class="mini-btn ${isComp ? "active" : ""}" data-sact="compare" data-sid="${s.id}" title="左右 1:1 同步缩放并排审片">${isComp ? "退出并排" : "并排"}</button>
          <button class="mini-btn" data-sact="restore" data-sid="${s.id}" title="切换到此快照版本">切换</button>
          <button class="mini-btn" data-sact="fork" data-sid="${s.id}" title="派生为独立图像文档">派生</button>
          <button class="mini-btn" data-sact="delete" data-sid="${s.id}" title="删除此快照">×</button>
        </div>
      </div>`;
    })
    .join("");

  listEl.querySelectorAll("button[data-sact]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const sid = btn.dataset.sid;
      const act = btn.dataset.sact;
      if (!doc || !sid) return;
      try {
        if (act === "compare") {
          store.compareSnapshotId = store.compareSnapshotId === sid ? null : sid;
          if (store.compareSnapshotId) store.splitMode = false;
          updateTopbarControls();
          renderSnapshots();
          await viewport.loadPreview(false);
          showToast(
            store.compareSnapshotId
              ? "已开启 A/B 双图同步 1:1 并排审片（滚轮与拖拽左右联动）"
              : "已退出双图并排审片"
          );
        } else if (act === "restore") {
          const res = await api.restoreSnapshot(doc.id, sid);
          store.upsertDocument(res.document);
          if (res.snapshot?.viewport_adjust && Object.keys(res.snapshot.viewport_adjust).length) {
            store.displayAdjust = { ...store.displayAdjust, ...res.snapshot.viewport_adjust };
            viewport?.updateShaderAdjustments(store.displayAdjust);
          }
          await refreshWorkspace(false);
          showToast(`已切换至快照「${res.snapshot.name}」`);
        } else if (act === "fork") {
          const res = await api.forkSnapshot(doc.id, sid);
          store.upsertDocument(res.document);
          renderDocuments();
          showToast(`已派生独立文档：${res.document.name}`);
        } else if (act === "delete") {
          if (store.compareSnapshotId === sid) store.compareSnapshotId = null;
          const res = await api.deleteSnapshot(doc.id, sid);
          store.upsertDocument(res.document);
          await refreshWorkspace(false);
        }
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

function syncManualStfControls() {
  const doc = store.getActiveDoc();
  const shEl = document.getElementById("stf-sl-shadows");
  const mtEl = document.getElementById("stf-sl-midtones");
  const hiEl = document.getElementById("stf-sl-highlights");
  const shVal = document.getElementById("stf-sl-shadows-val");
  const mtVal = document.getElementById("stf-sl-midtones-val");
  const hiVal = document.getElementById("stf-sl-highlights-val");
  if (!shEl || !mtEl || !hiEl) return;
  const disabled = !doc;
  shEl.disabled = disabled;
  mtEl.disabled = disabled;
  hiEl.disabled = disabled;
  const resetBtn = document.getElementById("btn-stf-auto-reset");
  if (resetBtn) resetBtn.disabled = disabled;
  if (!doc || !doc.stf_params) return;
  const chIdx = store.stfChannel === "ALL" ? 0 : Math.min(2, parseInt(store.stfChannel, 10) || 0);
  const sh = Number(doc.stf_params.shadows?.[chIdx] ?? doc.stf_params.shadows?.[0] ?? 0);
  const mt = Number(doc.stf_params.midtones?.[chIdx] ?? doc.stf_params.midtones?.[0] ?? 0.5);
  const hi = Number(doc.stf_params.highlights?.[chIdx] ?? doc.stf_params.highlights?.[0] ?? 1);
  shEl.value = String(Math.max(0, Math.min(0.5, sh)));
  mtEl.value = String(Math.max(0.002, Math.min(0.998, mt)));
  hiEl.value = String(Math.max(0.5, Math.min(1.0, hi)));
  if (shVal) shVal.textContent = sh.toFixed(3);
  if (mtVal) mtVal.textContent = mt.toFixed(3);
  if (hiVal) hiVal.textContent = hi.toFixed(3);
}

function syncGpuAdjustControls() {
  const doc = store.getActiveDoc();
  const adj = store.displayAdjust;
  for (const [id, key, fmt] of [
    ["gpu-sl-ev", "ev", (v) => (v >= 0 ? `+${v.toFixed(2)}` : v.toFixed(2))],
    ["gpu-sl-wb-temp", "wbTemp", (v) => v.toFixed(2)],
    ["gpu-sl-wb-tint", "wbTint", (v) => v.toFixed(2)],
    ["gpu-sl-contrast", "contrast", (v) => v.toFixed(2)],
  ]) {
    const el = document.getElementById(id);
    const valEl = document.getElementById(`${id}-val`);
    if (el) {
      el.disabled = !doc;
      el.value = String(adj[key] ?? 0);
    }
    if (valEl) valEl.textContent = fmt(Number(adj[key] ?? 0));
  }
}

function renderDbeSampleCount() {
  const count = String(store.dbeSamples.length);
  const inspector = document.getElementById("dbe-count");
  if (inspector) inspector.textContent = count;
  const canvasCount = document.getElementById("dbe-canvas-count");
  const label = `${count} 个采样点`;
  if (canvasCount.textContent !== label) canvasCount.textContent = label;
}

function updateTopbarControls() {
  const doc = store.getActiveDoc();
  const stfBtn = document.getElementById("btn-stf-toggle");
  const linkBtn = document.getElementById("btn-stf-link");
  const bakeBtn = document.getElementById("btn-stf-bake");
  const splitBtn = document.getElementById("btn-split-toggle");
  const maskBtn = document.getElementById("btn-mask-overlay");
  const quickMaskBtn = document.getElementById("btn-quick-local-mask");
  const presetBtn = document.getElementById("btn-preset-popover");
  const wcsBtn = document.getElementById("btn-wcs-overlay");
  const undoBtn = document.getElementById("btn-undo");
  const redoBtn = document.getElementById("btn-redo");
  const exportBtn = document.getElementById("btn-export-modal");
  const saveRecipeBtn = document.getElementById("btn-save-recipe");
  const saveProjBtn = document.getElementById("btn-save-project");
  const syncViewBtn = document.getElementById("btn-sync-view");

  const hasMask = Boolean(doc && (doc.has_active_mask || doc.mask_doc_id || doc.mask_spec));

  stfBtn.classList.toggle("active", Boolean(doc && doc.stf_enabled));
  linkBtn.classList.toggle("active", Boolean(doc && doc.stf_linked));
  splitBtn.classList.toggle("active", store.splitMode);
  maskBtn.classList.toggle("active", Boolean(doc && doc.mask_show_overlay));
  if (quickMaskBtn) {
    quickMaskBtn.classList.toggle("active", Boolean(store.activeProcessId === "local_mask" || hasMask));
    quickMaskBtn.disabled = !doc;
  }
  stfBtn.setAttribute("aria-pressed", String(Boolean(doc && doc.stf_enabled)));
  splitBtn.setAttribute("aria-pressed", String(store.splitMode));
  presetBtn.disabled = !doc;
  document.getElementById("btn-footer-history").disabled = !doc;
  document.getElementById("btn-view-menu").disabled = !doc;
  document.getElementById("btn-zoom-fit").disabled = !doc;
  document.getElementById("btn-zoom-100").disabled = !doc;
  if (syncViewBtn) syncViewBtn.classList.toggle("active", Boolean(store.syncView));
  if (wcsBtn) {
    wcsBtn.classList.toggle("active", Boolean(doc && store.wcsOverlay));
    wcsBtn.disabled = !doc;
  }

  stfBtn.disabled = !doc;
  linkBtn.disabled = !doc;
  bakeBtn.disabled = !doc || !doc.stf_enabled;
  splitBtn.disabled = !doc || doc.history_index === 0;
  maskBtn.disabled = !hasMask;
  undoBtn.disabled = !doc || doc.history_index <= 0;
  redoBtn.disabled = !doc || doc.history_index >= doc.history.length - 1;
  exportBtn.disabled = !doc;
  if (saveRecipeBtn) saveRecipeBtn.disabled = !doc || doc.history_index <= 0;
  document.getElementById("btn-open-recipe").disabled = !doc;
  document.getElementById("btn-open-batch").disabled = !doc;
  if (saveProjBtn) saveProjBtn.disabled = !doc;

  const dbeActive = Boolean(doc && store.activeProcessId === "dbe");
  document.getElementById("dbe-hint-banner").classList.toggle("hidden", !dbeActive);
  document.getElementById("dbe-canvas-tools").classList.toggle("hidden", !dbeActive);
  if (dbeActive) renderDbeSampleCount();
  const roiBanner = document.getElementById("roi-hint-banner");
  if (roiBanner) {
    roiBanner.classList.toggle("hidden", !(doc && store.roiMode));
  }
  const cloneBanner = document.getElementById("clone-hint-banner");
  if (cloneBanner) {
    cloneBanner.classList.toggle("hidden", !(doc && store.activeProcessId === "clone_stamp"));
  }
  const rulerBtn = document.getElementById("btn-ruler-mode");
  if (rulerBtn) {
    rulerBtn.classList.toggle("active", Boolean(doc && store.rulerMode));
    rulerBtn.disabled = !doc;
  }
  const rulerBanner = document.getElementById("ruler-hint-banner");
  if (rulerBanner) {
    rulerBanner.classList.toggle("hidden", !(doc && store.rulerMode));
  }
  const gameBanner = document.getElementById("game-hint-banner");
  if (gameBanner) {
    gameBanner.classList.toggle("hidden", !(doc && store.activeProcessId === "mask" && store.gameMode));
  }
  const localMaskBanner = document.getElementById("local-mask-banner");
  if (localMaskBanner) {
    localMaskBanner.classList.toggle(
      "hidden",
      !(doc && store.activeProcessId === "local_mask" && store.localMaskMode !== "sky_ground")
    );
  }
  const prBtn = document.getElementById("btn-preview-roi");
  if (prBtn) {
    prBtn.classList.toggle("active", Boolean(doc && (store.previewRoiMode || store.previewRoi)));
    prBtn.disabled = !doc;
  }
  const prBanner = document.getElementById("preview-roi-banner");
  if (prBanner) {
    prBanner.classList.toggle("hidden", !(doc && store.previewRoiMode));
  }
  const loupeBtn = document.getElementById("btn-loupe-toggle");
  if (loupeBtn) {
    loupeBtn.classList.toggle("active", Boolean(doc && store.loupeZoom > 0));
    loupeBtn.disabled = !doc;
    loupeBtn.textContent = store.loupeZoom > 0 ? `${store.loupeZoom}×镜` : "放大镜";
  }
  const psfBtn = document.getElementById("btn-psf-probe");
  if (psfBtn) {
    psfBtn.classList.toggle("active", Boolean(doc && store.psfProbeMode));
    psfBtn.disabled = !doc;
  }
  const psfBanner = document.getElementById("psf-probe-banner");
  if (psfBanner) {
    psfBanner.classList.toggle("hidden", !(doc && store.psfProbeMode));
  }
  if (linkBtn) {
    linkBtn.textContent = doc && doc.stf_linked ? "✓ STF 三通道联动" : "STF 三通道联动";
  }
}

function selectProcess(pid) {
  store.activeProcessId = pid;
  store.workspaceTools[store.workspaceTab] = pid;
  store.roiMode = false;
  store.gameMode = false;
  clearTimeout(livePreviewTimer);
  if (pid === "local_mask") {
    syncDocLocalMaskToStore(store.getActiveDoc());
  }
  viewport?.clearLivePreview();
  renderWorkflowStepBar();
  renderProcessExplorer();
  renderInspector();
  updateTopbarControls();
  if (pid === "dbe" && compactLayout.matches && store.getActiveDoc()) showDbeCanvas();
  viewport?.draw();
}

function renderPresetCards() {
  const grid = document.getElementById("preset-grid");
  if (!grid) return;
  grid.innerHTML = PRESET_CARDS.map(
    (p) => `
    <button type="button" class="preset-card" data-preset="${p.id}" title="${p.sub}">
      <span class="preset-swatch" style="background:${p.gradient};"></span>
      <span class="preset-meta">
        <div class="preset-name">${p.name}</div>
        <div class="preset-sub">${p.sub}</div>
      </span>
    </button>`
  ).join("");

  grid.querySelectorAll(".preset-card").forEach((card) => {
    card.addEventListener("click", async () => {
      const doc = store.getActiveDoc();
      if (!doc) return showToast("请先打开或加载示例图像", "warn");
      document.getElementById("preset-popover")?.classList.add("hidden");
      document.getElementById("btn-preset-popover")?.setAttribute("aria-expanded", "false");
      const preset = card.dataset.preset;
      card.disabled = true;
      const status = document.getElementById("status-message");
      if (status) status.textContent = "正在执行预设...";
      try {
        if (preset === "quick_clean") {
          await api.runGenericProcess(doc.id, "auto_crop", { threshold: 0.0002, margin_px: 2 });
          const res2 = await api.runProcess("gradient-correction", {
            doc_id: doc.id,
            scale: 4.0,
            smoothness: 0.6,
            structure_protection: 0.8,
            correction: "subtract",
          });
          store.upsertDocument(res2.document);
          await refreshWorkspace(true);
          renderInspector();
          showToast("已完成裁边与多尺度去光害");
        } else {
          const presetTitle = PRESET_CARDS.find((x) => x.id === preset)?.name || preset;
          const res = await api.runWithJobHUD(
            () => api.submitJob({ kind: "auto_pipeline", doc_id: doc.id, params: { preset }, title: `一键预设：${presetTitle}` }),
            `一键预设：${presetTitle}`
          );
          store.upsertDocument(res.document);
          await refreshWorkspace(false);
          renderInspector();
          showToast(`已完成预设「${presetTitle}」`);
        }
        if (status) status.textContent = "";
      } catch (err) {
        if (!err?.cancelled) showToast(err.message, "error");
      } finally {
        card.disabled = false;
      }
    });
  });
}

function renderStepGroup(tab, stepList) {
  const stepperEl = document.getElementById(`${tab}-stepper`);
  const subEl = document.getElementById(`${tab}-subtools`);
  if (!stepperEl || !subEl) return null;
  const doc = store.getActiveDoc();
  const pid = store.workspaceTools[tab];
  const curStep = findStepForProcess(tab, pid);
  const focusedStep = stepperEl.contains(document.activeElement) ? document.activeElement.dataset.stepId : null;
  const focusedTool = subEl.contains(document.activeElement) ? document.activeElement.dataset.proc : null;

  stepperEl.innerHTML = stepList
    .map((step) => {
      const active = step.id === curStep.id;
      const done = isStepCompleted(step, doc);
      const cls = ["step-pill", active ? "active" : "", done ? "done" : ""].filter(Boolean).join(" ");
      const numText = done ? "✓" : String(step.num);
      return `<button type="button" class="${cls}" data-step-id="${step.id}" aria-current="${active ? "step" : "false"}"><span class="step-num mono" aria-label="${done ? "已应用" : `第 ${step.num} 步`}">${numText}</span><span>${step.label}</span></button>`;
    })
    .join("");

  stepperEl.querySelectorAll(".step-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetStep = stepList.find((s) => s.id === btn.dataset.stepId);
      if (!targetStep) return;
      const currentMatch = targetStep.tools.find((t) => t.id === store.activeProcessId);
      selectProcess((currentMatch || targetStep.tools[0]).id);
    });
  });

  if (curStep.tools.length > 1) {
    subEl.classList.remove("hidden");
    subEl.innerHTML = curStep.tools
      .map(
        (t) =>
          `<button type="button" class="subtool-pill ${pid === t.id ? "active" : ""}" aria-pressed="${pid === t.id}" data-proc="${t.id}">${t.label}</button>`
      )
      .join("");
    subEl.querySelectorAll(".subtool-pill").forEach((btn) => {
      btn.addEventListener("click", () => selectProcess(btn.dataset.proc));
    });
  } else {
    subEl.classList.add("hidden");
    subEl.innerHTML = "";
  }
  if (focusedStep) stepperEl.querySelector(`[data-step-id="${focusedStep}"]`)?.focus();
  if (focusedTool) subEl.querySelector(`[data-proc="${focusedTool}"]`)?.focus();
  return curStep;
}

function renderWorkflowStepBar() {
  const devCur = renderStepGroup("develop", DEVELOP_STEPS);
  const editCur = renderStepGroup("edit", EDIT_STEPS);
  renderPipelineRail();

  const doc = store.getActiveDoc();
  const hintEl = document.getElementById("stretch-stage-hint");
  if (hintEl) {
    const stretched = isStepCompleted(EDIT_STEPS[0], doc);
    hintEl.textContent = doc ? (stretched ? "已应用拉伸" : "暂无拉伸记录") : "";
    hintEl.classList.toggle("ready", stretched);
  }

  const footer = document.getElementById("step-nav-footer");
  if (footer) {
    footer.classList.toggle("hidden", store.workspaceTab === "pro");
  }
  const activeList = store.workspaceTab === "edit" ? EDIT_STEPS : DEVELOP_STEPS;
  const curStep = store.workspaceTab === "edit" ? editCur : devCur;
  if (!curStep) return;
  const idx = activeList.findIndex((s) => s.id === curStep.id);

  const progEl = document.getElementById("step-progress-text");
  if (progEl) progEl.textContent = `${idx + 1} / ${activeList.length}`;

  const prevBtn = document.getElementById("btn-step-prev");
  if (prevBtn) prevBtn.disabled = store.workspaceTab === "develop" && idx <= 0;

  const nextBtn = document.getElementById("btn-step-next");
  if (nextBtn) {
    const isLast = idx >= activeList.length - 1;
    nextBtn.classList.toggle("cta-stage", isLast);
    nextBtn.disabled = store.workspaceTab === "edit" && isLast && !doc;
    if (store.workspaceTab === "develop" && isLast) {
      nextBtn.textContent = "进入编辑 ›";
    } else if (store.workspaceTab === "edit" && isLast) {
      nextBtn.textContent = "导出图像 ›";
    } else {
      nextBtn.textContent = "下一步 ›";
    }
  }
}

// ---------------------------------------------------------------------------
// Canvas shell: pipeline rail, tool library drawer, ⌘K palette, focus mode
// ---------------------------------------------------------------------------

// The guided pipeline: stacking → 8 processing steps → export. Each processing
// step is bound to its first (recommended) tool; alternatives live in the library.
const PIPELINE = [
  { id: "stack", label: "叠加", endpoint: true, action: "btn-open-stacking" },
  ...DEVELOP_STEPS.map((step) => ({ id: step.id, label: step.label, tab: "develop", step })),
  ...EDIT_STEPS.map((step) => ({ id: step.id, label: step.label, tab: "edit", step })),
  { id: "export", label: "导出", endpoint: true, action: "btn-export-modal" },
];
const PROCESSING_STEPS = PIPELINE.filter((p) => p.step);
let commandPalette = null;

function currentPipelineStep() {
  if (store.workspaceTab === "pro") return null;
  const list = store.workspaceTab === "edit" ? EDIT_STEPS : DEVELOP_STEPS;
  const step = findStepForProcess(store.workspaceTab, store.workspaceTools[store.workspaceTab]);
  return list.includes(step) ? step.id : null;
}

function renderPipelineRail() {
  const rail = document.getElementById("pipeline-rail");
  if (!rail) return;
  const doc = store.getActiveDoc();
  const current = store.leftPanelOpen ? currentPipelineStep() : null;
  const focused = rail.contains(document.activeElement) ? document.activeElement.dataset.rail : null;
  let keyIndex = 0;
  rail.innerHTML = `<div class="rail-track"><span class="rail-prog"></span>${PIPELINE.map((p) => {
    const done = p.step ? isStepCompleted(p.step, doc) : false;
    const key = p.step ? String(++keyIndex) : "";
    const cls = ["rail-step", p.endpoint ? "endpoint" : "", done ? "done" : ""].filter(Boolean).join(" ");
    const title = p.step ? `${p.label}：${p.step.tools[0].label}（${key}）` : p.label;
    return `<button type="button" class="${cls}" data-rail="${p.id}" title="${title}" aria-current="${p.id === current ? "step" : "false"}"><span class="rail-dot" aria-hidden="true"></span><span class="rail-label">${p.label}</span><span class="rail-key" aria-hidden="true">${key}</span></button>`;
  }).join("")}</div>`;
  const buttons = [...rail.querySelectorAll(".rail-step")];
  const track = rail.querySelector(".rail-track");
  const center = (b) => b.offsetLeft + b.offsetWidth / 2;
  if (buttons.length) {
    const x0 = center(buttons[0]);
    track.style.setProperty("--rail-x0", `${x0}px`);
    // progress line reaches the furthest completed (or current) step
    let last = -1;
    buttons.forEach((b, i) => {
      if (b.classList.contains("done") || b.getAttribute("aria-current") === "step") last = i;
    });
    track.style.setProperty("--rail-w", last > 0 ? `${center(buttons[last]) - x0}px` : "0px");
  }
  if (focused) rail.querySelector(`[data-rail="${focused}"]`)?.focus();
  syncSheetHeader();
}

function categoryForTool(pid) {
  return PROCESS_CATEGORIES.find((c) => c.groups.some((g) => g.items.some((i) => i.id === pid))) || null;
}

// Sheet header: which pipeline step this is, a way to the alternatives, and the next step.
function syncSheetHeader() {
  const badge = document.getElementById("sheet-step-badge");
  const next = document.getElementById("btn-sheet-next");
  if (!badge || !next) return;
  const stepId = currentPipelineStep();
  const index = PROCESSING_STEPS.findIndex((p) => p.id === stepId);
  if (index >= 0) {
    badge.hidden = false;
    badge.classList.remove("library");
    badge.textContent = `${index + 1} · ${PROCESSING_STEPS[index].label}`;
    const following = PIPELINE[PIPELINE.findIndex((p) => p.id === stepId) + 1];
    next.hidden = !following;
    if (following) {
      next.textContent = `下一步：${following.label} ›`;
      next.dataset.rail = following.id;
    }
  } else {
    const category = categoryForTool(store.activeProcessId);
    badge.hidden = !category;
    badge.classList.add("library");
    badge.textContent = category ? `工具库 · ${category.title}` : "";
    next.hidden = true;
  }
  syncSheetMaskBar();
}

// Sheet mask bar. The backend keeps one active mask per image; every process
// that respects masks blends its result through it until the mask is removed.
const SHEET_MASKS = [
  { id: "off", label: "整张图" },
  { id: "stars", label: "保护星点", create: { mode: "star" }, inverted: true, suffix: "_StarMask" },
  { id: "bright", label: "仅亮部", create: { mode: "luminance" }, inverted: false, suffix: "_LumMask" },
  { id: "ha", label: "仅 Ha 红区", create: { mode: "color", hue_preset: "red_ha" }, inverted: false, suffix: "_ColorMask_red_ha" },
  { id: "shape", label: "形状…" },
];
let sheetMaskBusy = false;

function currentSheetMask(doc) {
  if (!doc?.has_active_mask) return "off";
  if (doc.mask_spec) return "shape";
  const maskDoc = store.documents.find((d) => d.id === doc.mask_doc_id);
  const hit = SHEET_MASKS.find((m) => m.suffix && maskDoc?.name?.endsWith(m.suffix));
  return hit ? hit.id : "shape";
}

function syncSheetMaskBar() {
  const bar = document.getElementById("sheet-mask-bar");
  if (!bar) return;
  const doc = store.getActiveDoc();
  if (!doc || store.activeProcessId === "local_mask") {
    bar.hidden = true;
    return;
  }
  const kind = currentSheetMask(doc);
  bar.hidden = false;
  bar.classList.toggle("active", kind !== "off");
  const note = kind === "off"
    ? "应用时作用于整张图"
    : `应用时只改动蒙版区域${doc.mask_show_overlay ? "，红色为不受影响的区域" : ""}`;
  bar.innerHTML = `
    <span class="cs-mask-label">作用范围</span>
    <span class="cs-mask-seg">${SHEET_MASKS.map((m) =>
      `<button type="button" data-mask="${m.id}" aria-pressed="${m.id === kind}" ${sheetMaskBusy ? "disabled" : ""}>${m.label}</button>`
    ).join("")}</span>
    ${kind === "off" ? "" : `
      <label><input type="checkbox" data-mask-opt="invert" ${doc.mask_inverted ? "checked" : ""} ${sheetMaskBusy ? "disabled" : ""}/> 反选</label>
      <label><input type="checkbox" data-mask-opt="overlay" ${doc.mask_show_overlay ? "checked" : ""} ${sheetMaskBusy ? "disabled" : ""}/> 红色显示</label>`}
    <span class="cs-mask-note" role="status">${sheetMaskBusy ? "正在生成蒙版…" : note}</span>`;
}

async function runSheetMask(task) {
  const doc = store.getActiveDoc();
  if (!doc || sheetMaskBusy) return;
  sheetMaskBusy = true;
  syncSheetMaskBar();
  try {
    const res = await task(doc);
    for (const d of [res?.document, res?.target_document, res?.mask_document]) if (d) store.upsertDocument(d);
    store.activeDocId = doc.id;
    await refreshWorkspace(false);
    await viewport?.loadPreview(false);
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    sheetMaskBusy = false;
    syncSheetMaskBar();
  }
}

function chooseSheetMask(id) {
  const doc = store.getActiveDoc();
  if (!doc) return showToast("请先打开一张图像", "warn");
  const choice = SHEET_MASKS.find((m) => m.id === id);
  if (!choice || id === currentSheetMask(doc)) return;
  if (id === "shape") {
    // gradient / radial / sky-ground masks are drawn with on-canvas handles in the mask tool
    openToolFromAnywhere("local_mask");
    return;
  }
  if (id === "off") {
    runSheetMask((d) => api.runProcess("mask/detach", { doc_id: d.id }));
    return;
  }
  runSheetMask(async (d) => {
    const created = await api.runProcess("mask/create", { doc_id: d.id, ...choice.create, auto_attach: true });
    if (created.mask_document) store.upsertDocument(created.mask_document);
    const attached = await api.runProcess("mask/attach", {
      doc_id: d.id,
      mask_doc_id: created.mask_document.id,
      enabled: true,
      inverted: choice.inverted,
      show_overlay: true,
    });
    return { ...attached, mask_document: created.mask_document };
  });
}

function setSheetMaskOption(option, value) {
  runSheetMask((d) => api.runProcess("mask/attach", {
    doc_id: d.id,
    enabled: true,
    inverted: option === "invert" ? value : Boolean(d.mask_inverted),
    show_overlay: option === "overlay" ? value : Boolean(d.mask_show_overlay),
  }));
}

function openAlternatives() {
  const category = categoryForTool(store.activeProcessId);
  store.processSearch = "";
  const search = document.getElementById("process-search");
  if (search) search.value = "";
  store.processCategory = category?.id ?? null;
  setLibraryOpen(true);
  renderProcessExplorer(true);
}

function setSheetOpen(open) {
  setWorkbenchDock("left", open);
}

function openPipelineStep(id) {
  const entry = PIPELINE.find((p) => p.id === id);
  if (!entry) return;
  if (entry.action) {
    const btn = document.getElementById(entry.action);
    if (btn?.disabled) return showToast(store.getActiveDoc() ? "当前图像暂不能执行此操作" : "请先打开图像", "warn");
    btn?.click();
    return;
  }
  setLibraryOpen(false);
  // clicking the step that is already open collapses its sheet
  const already = store.leftPanelOpen && store.workspaceTab === entry.tab && currentPipelineStep() === entry.id;
  if (already) {
    setSheetOpen(false);
    return;
  }
  if (store.workspaceTab !== entry.tab) applyWorkspaceTab(entry.tab, false);
  selectProcess(entry.step.tools[0].id);
  setSheetOpen(true);
}

function openToolFromAnywhere(pid) {
  const owner = PROCESSING_STEPS.find((p) => p.step.tools.some((t) => t.id === pid));
  if (owner && owner.step.tools[0].id === pid) {
    if (store.workspaceTab !== owner.tab) applyWorkspaceTab(owner.tab, false);
  } else if (store.workspaceTab !== "pro") {
    applyWorkspaceTab("pro", false);
  }
  setLibraryOpen(false);
  selectProcess(pid);
  // On narrow screens DBE samples are placed on a clear canvas; selectProcess
  // has already collapsed the sheet for it.
  if (!(pid === "dbe" && compactLayout.matches)) setSheetOpen(true);
}

function setLibraryOpen(open) {
  const dock = document.getElementById("library-dock");
  const btn = document.getElementById("btn-toggle-library");
  if (!dock) return;
  // Browsing the library replaces the current sheet; picking a tool reopens it.
  if (open && store.leftPanelOpen) setSheetOpen(false);
  if (open && store.workspaceTab !== "pro") applyWorkspaceTab("pro", false);
  document.body.classList.toggle("library-open", open);
  dock.inert = !open;
  btn?.setAttribute("aria-expanded", String(open));
  if (open) {
    renderProcessExplorer();
    requestAnimationFrame(() => document.getElementById("process-search")?.focus());
  }
}

function setFocusMode(on) {
  document.body.classList.toggle("focus-mode", on);
  let hint = document.querySelector(".cs-focus-hint");
  if (on) {
    if (!hint) {
      hint = document.createElement("div");
      hint.className = "cs-focus-hint";
      document.body.appendChild(hint);
    }
    hint.textContent = "专注模式 · 按 F 或 Esc 退出";
    hint.style.opacity = "1";
    clearTimeout(setFocusMode.timer);
    setFocusMode.timer = setTimeout(() => (hint.style.opacity = "0"), 1800);
  } else {
    hint?.remove();
  }
  syncShellMetrics();
}

function syncShellMetrics() {
  requestAnimationFrame(() => {
    const workbench = document.getElementById("workbench");
    const container = document.getElementById("viewport-container");
    if (!workbench || !container) return;
    const bottom = workbench.getBoundingClientRect().bottom - container.getBoundingClientRect().bottom;
    workbench.style.setProperty("--cs-bottom", `${Math.max(0, Math.round(bottom))}px`);
    renderPipelineRail();
    viewport?.resizeCanvas();
  });
}

function paletteCommands() {
  const cmds = [];
  let n = 0;
  for (const p of PIPELINE) {
    cmds.push({
      group: "处理流程",
      label: p.label,
      detail: p.step ? p.step.tools[0].label : p.id === "stack" ? "WBPP 校准与叠加" : "导出当前图像",
      key: p.step ? String(++n) : "",
      run: () => openPipelineStep(p.id),
    });
  }
  for (const category of PROCESS_CATEGORIES) {
    for (const group of category.groups) {
      for (const item of group.items) {
        cmds.push({
          group: category.title,
          label: item.name,
          detail: group.title,
          keywords: `${item.keywords || ""} ${item.tag || ""} ${item.id}`,
          run: () => {
            if (item.action) {
              const btn = document.getElementById(item.action);
              if (btn?.disabled) return showToast("请先打开图像", "warn");
              return btn?.click();
            }
            openToolFromAnywhere(item.id);
          },
        });
      }
    }
  }
  const click = (id) => () => document.getElementById(id)?.click();
  cmds.push(
    { group: "文件", label: "打开图像…", detail: "FITS · XISF · TIFF · RAW", key: "", run: click("btn-open-image") },
    { group: "文件", label: "打开工程…", detail: ".astrolab", run: click("btn-open-project") },
    { group: "文件", label: "保存工程", run: click("btn-save-project") },
    { group: "文件", label: "试用示例", detail: "M51 漩涡星系", run: click("btn-empty-demo") },
    { group: "文件", label: "导出图像…", run: click("btn-export-modal") },
    { group: "视图", label: "图像、快照与历史", detail: "左侧抽屉", run: click("btn-toggle-right") },
    { group: "视图", label: "工具库", detail: "右侧抽屉", key: "T", run: () => setLibraryOpen(!document.body.classList.contains("library-open")) },
    { group: "视图", label: "显示 / 隐藏直方图", key: "H", run: () => document.body.classList.toggle("hud-hidden") },
    { group: "视图", label: "专注模式", detail: "只显示画面", key: "F", run: () => setFocusMode(true) },
    { group: "视图", label: "适应窗口", run: click("btn-zoom-fit") },
    { group: "视图", label: "原始像素 1:1", run: click("btn-zoom-100") },
    { group: "视图", label: "左右分屏对比", run: click("btn-split-toggle") },
    { group: "视图", label: "自动屏幕拉伸 STF", key: "A", run: click("btn-stf-toggle") },
    { group: "视图", label: "WCS 天球星图", run: click("btn-wcs-overlay") },
    { group: "视图", label: "PSF 测光探针", run: click("btn-psf-probe") },
    { group: "编辑", label: "撤销", key: "⌘Z", run: click("btn-undo") },
    { group: "编辑", label: "重做", key: "⇧⌘Z", run: click("btn-redo") },
    { group: "快照", label: "保存快照", detail: "记住当前版本", run: () => { setWorkbenchDock("right", true); selectReviewTab("snapshots"); document.getElementById("snapshot-name-input")?.focus(); } },
    { group: "快照", label: "查看快照", run: () => { setWorkbenchDock("right", true); selectReviewTab("snapshots"); } },
    { group: "快照", label: "查看历史记录", run: () => { setWorkbenchDock("right", true); selectReviewTab("history"); } },
  );
  return cmds;
}

function initCanvasShell() {
  commandPalette = initCommandPalette({ getCommands: paletteCommands, onRun: (cmd) => cmd.run() });

  document.getElementById("pipeline-rail")?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-rail]");
    if (btn) openPipelineStep(btn.dataset.rail);
  });
  document.getElementById("btn-command-palette")?.addEventListener("click", () => commandPalette.open());
  document.getElementById("btn-toggle-library")?.addEventListener("click", () =>
    setLibraryOpen(!document.body.classList.contains("library-open"))
  );
  document.getElementById("btn-library-close")?.addEventListener("click", () => setLibraryOpen(false));
  document.getElementById("btn-sheet-close")?.addEventListener("click", () => setSheetOpen(false));
  document.getElementById("btn-sheet-alternatives")?.addEventListener("click", openAlternatives);
  const maskBar = document.getElementById("sheet-mask-bar");
  maskBar?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-mask]");
    if (btn) chooseSheetMask(btn.dataset.mask);
  });
  maskBar?.addEventListener("change", (e) => {
    const opt = e.target.dataset?.maskOpt;
    if (opt) setSheetMaskOption(opt, e.target.checked);
  });
  document.getElementById("btn-sheet-next")?.addEventListener("click", (e) => {
    const target = e.currentTarget.dataset.rail;
    if (target) openPipelineStep(target);
  });

  window.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "k") {
      e.preventDefault();
      commandPalette.isOpen() ? commandPalette.close() : commandPalette.open();
      return;
    }
    if (commandPalette.isOpen()) return;
    const tag = document.activeElement?.tagName;
    const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || document.activeElement?.isContentEditable;
    if (e.key === "Escape") {
      if (document.querySelector(".modal-backdrop:not(.hidden), dialog[open]")) return;
      if (document.body.classList.contains("library-open")) setLibraryOpen(false);
      else if (store.rightDrawerOpen) setWorkbenchDock("right", false);
      else if (store.leftPanelOpen) setSheetOpen(false);
      else if (document.body.classList.contains("focus-mode")) setFocusMode(false);
      else return;
      e.preventDefault();
      return;
    }
    if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
    if (document.querySelector(".modal-backdrop:not(.hidden), dialog[open]")) return;
    const k = e.key.toLowerCase();
    if (/^[1-8]$/.test(e.key)) {
      const entry = PROCESSING_STEPS[Number(e.key) - 1];
      if (entry) {
        e.preventDefault();
        openPipelineStep(entry.id);
      }
    } else if (k === "t") {
      e.preventDefault();
      setLibraryOpen(!document.body.classList.contains("library-open"));
    } else if (k === "h") {
      e.preventDefault();
      document.body.classList.toggle("hud-hidden");
    } else if (k === "f") {
      e.preventDefault();
      setFocusMode(!document.body.classList.contains("focus-mode"));
    }
  });

  window.addEventListener("resize", syncShellMetrics);
  // the canvas container shrinks when the image tabs or DBE tools appear below it
  new ResizeObserver(syncShellMetrics).observe(document.getElementById("viewport-container"));
  syncShellMetrics();
}

function applyWorkspaceTab(tab, persist = true) {
  const next = tab === "edit" || tab === "pro" ? tab : "develop";
  store.workspaceTab = next;
  if (store.activeProcessId !== store.workspaceTools[next]) {
    store.activeProcessId = store.workspaceTools[next];
    store.roiMode = false;
    clearTimeout(livePreviewTimer);
    viewport?.clearLivePreview();
  }
  if (persist) {
    setWorkbenchDock("left", true);
    try {
      localStorage.setItem("astrolab_workspace_tab", next);
    } catch (_) {}
  }
  document.body.classList.remove("tab-develop", "tab-edit", "tab-pro", "mode-pro");
  document.body.classList.add(`tab-${next}`);
  if (next === "pro") document.body.classList.add("mode-pro");

  for (const key of ["develop", "edit", "pro"]) {
    const btn = document.getElementById(`btn-tab-${key}`);
    const panel = document.getElementById(`tab-${key}-panel`);
    if (btn) {
      btn.classList.toggle("active", key === next);
      btn.setAttribute("aria-selected", String(key === next));
      btn.tabIndex = key === next ? 0 : -1;
    }
    if (panel) panel.classList.toggle("hidden", key !== next);
  }

  renderWorkflowStepBar();
  renderProcessExplorer();
  renderInspector();
  updateTopbarControls();
  viewport?.draw();
}

async function openQualityModal(docId) {
  const modal = document.getElementById("quality-modal");
  const titleEl = document.getElementById("quality-modal-title");
  const bodyEl = document.getElementById("quality-modal-body");
  modal.classList.remove("hidden");
  bodyEl.innerHTML = `<div class="muted">正在分析星点与图像质量...</div>`;
  try {
    const res = await api.getDocumentQuality(docId);
    const q = res.quality;
    titleEl.textContent = `图像质量与元数据 — ${res.name}`;
    const hdrRows = Object.entries(res.header || {})
      .slice(0, 30)
      .map(([k, v]) => `<tr><td class="mono">${k}</td><td class="mono">${v}</td></tr>`)
      .join("");
    bodyEl.innerHTML = `
      <div class="quality-grid">
        <div class="quality-stat"><div class="q-label">检测星点数</div><div class="q-val mono">${q.star_count}</div></div>
        <div class="quality-stat"><div class="q-label">中位 FWHM (px)</div><div class="q-val mono">${q.median_fwhm}</div></div>
        <div class="quality-stat"><div class="q-label">星点拉线 Eccentricity</div><div class="q-val mono">${q.median_eccentricity}</div></div>
        <div class="quality-stat"><div class="q-label">背景噪声 MAD / σ</div><div class="q-val mono">${q.noise_mad} / ${q.sigma_lum ?? "—"}</div></div>
        <div class="quality-stat"><div class="q-label">定量信噪比 SNR</div><div class="q-val mono">${q.snr_db ?? "—"} dB</div></div>
        <div class="quality-stat"><div class="q-label">Moffat β / 边角像场斜率</div><div class="q-val mono">β=${q.moffat_beta ?? "—"} · ${q.corner_tilt_pct ?? 0}%</div></div>
      </div>
      <div class="section-header" style="border:1px solid var(--border-hair);border-radius:4px 4px 0 0;">
        <span>FITS / 元数据头编辑器 (可写)</span>
        <span class="mono muted">${res.width}×${res.height} · ${res.channels === 1 ? "Mono" : "RGB"}</span>
      </div>
      <div class="table-wrap" style="max-height:175px;border:1px solid var(--border-hair);border-top:none;">
        <table class="diag-table">
          <tbody id="fits-hdr-tbody">${hdrRows || '<tr><td colspan="2" class="muted">无额外 FITS 头信息</td></tr>'}</tbody>
        </table>
      </div>
      <div style="display:flex;gap:6px;margin-top:8px;align-items:center;">
        <input id="hdr-edit-key" type="text" placeholder="关键字 (如 FILTER)" style="width:120px;font-size:11.5px;" />
        <input id="hdr-edit-val" type="text" placeholder="数值 (如 Ha)" style="flex:1;font-size:11.5px;" />
        <button id="btn-hdr-save" class="btn btn-amber" style="padding:4px 10px;">写入 FITS 头</button>
      </div>
    `;
    document.getElementById("btn-hdr-save")?.addEventListener("click", async () => {
      const k = document.getElementById("hdr-edit-key").value.trim().toUpperCase();
      const v = document.getElementById("hdr-edit-val").value.trim();
      if (!k) return showToast("请输入 FITS 关键字名称", "warn");
      try {
        const up = await api.updateHeader(docId, { set_keys: { [k]: v }, delete_keys: [] });
        store.upsertDocument(up.document);
        renderDocuments();
        renderExifCard();
        showToast(`已写入 FITS 头 ${k}=${v}`);
        await openQualityModal(docId);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  } catch (err) {
    bodyEl.innerHTML = `<div style="color:var(--accent-red)">读取失败: ${err.message}</div>`;
  }
}

async function selectWorkspaceDocument(id) {
  if (id === store.activeDocId) return;
  store.activeDocId = id;
  store.compareSnapshotId = null;
  store.roi = null;
  store.cloneSource = null;
  store.cloneStrokes = [];
  store.wcsAnnotations = null;
  await refreshWorkspace(true);
}

async function closeWorkspaceDocument(id) {
  await api.deleteDocument(id);
  viewport?.webgl?.clearDocCaches(id);
  store.documents = store.documents.filter((doc) => doc.id !== id);
  if (store.activeDocId === id) store.activeDocId = store.documents[0]?.id || null;
  await refreshWorkspace(true);
}

function renderCanvasDocTabs() {
  const bar = document.getElementById("canvas-doc-tabs");
  if (!bar) return;
  if (!store.documents.length) {
    bar.classList.add("hidden");
    bar.innerHTML = "";
    return;
  }
  bar.classList.remove("hidden");
  bar.replaceChildren(...store.documents.map((doc) => {
    const active = doc.id === store.activeDocId;
    const item = document.createElement("div");
    item.className = `canvas-doc-tab${active ? " active" : ""}`;
    item.dataset.docId = doc.id;

    const select = document.createElement("button");
    select.type = "button";
    select.className = "canvas-doc-name";
    select.textContent = doc.name;
    select.title = doc.name;
    select.setAttribute("aria-pressed", String(active));
    select.addEventListener("click", async () => {
      if (active) return;
      await selectWorkspaceDocument(doc.id);
      bar.querySelector(`[data-doc-id="${doc.id}"] .canvas-doc-name`)?.focus();
    });

    const close = document.createElement("button");
    close.type = "button";
    close.className = "canvas-doc-close";
    close.textContent = "×";
    close.setAttribute("aria-label", `关闭 ${doc.name}`);
    close.addEventListener("click", async () => {
      try {
        await closeWorkspaceDocument(doc.id);
        if (!active) renderInspector();
        (bar.querySelector(".canvas-doc-tab.active .canvas-doc-name") ?? document.getElementById("btn-open-image")).focus();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
    item.append(select, close);
    return item;
  }));
}

function renderDocuments() {
  document.getElementById("doc-count").textContent = String(store.documents.length);
  renderCanvasDocTabs();
  renderReviewImages();
}

function renderReviewImages() {
  if (!store.rightDrawerOpen || store.reviewTab !== "images") return;
  const list = document.getElementById("document-list");
  const template = document.getElementById("document-card-template");
  document.getElementById("review-image-summary").textContent = `${store.documents.length} 张图像`;
  if (!store.documents.length) {
    list.innerHTML = `<div class="empty-hint">暂未打开图像</div>`;
    return;
  }
  list.querySelector(".empty-hint")?.remove();
  const cards = new Map(Array.from(list.children, (item) => [item.dataset.docId, item]));
  for (const [index, doc] of store.documents.entries()) {
    const card = cards.get(doc.id) ?? template.content.firstElementChild.cloneNode(true);
    const active = doc.id === store.activeDocId;
    card.dataset.docId = doc.id;
    card.classList.toggle("active", active);
    card.setAttribute("aria-label", doc.name);
    const select = card.querySelector(".doc-select");
    select.setAttribute("aria-pressed", String(active));
    const mask = doc.has_active_mask ? " · 遮罩" : "";
    select.title = `${doc.name} · ${doc.width}×${doc.height} · ${doc.channels === 1 ? "Mono" : "RGB"}${mask}`;
    card.querySelector(".doc-name").textContent = doc.name;
    const preview = card.querySelector("img");
    const displayRevision = doc.stf_enabled ? JSON.stringify(doc.stf_params) : "linear";
    const nonce = encodeURIComponent(`${doc.revision}-${displayRevision}`);
    const src = `${api.previewUrl(doc.id, "current", nonce)}&max_dim=256&show_mask=0`;
    if (preview.getAttribute("src") !== src) preview.src = src;
    if (list.children[index] !== card) list.insertBefore(card, list.children[index] ?? null);
    cards.delete(doc.id);
  }
  for (const card of cards.values()) card.remove();
}

function initReviewImages() {
  const list = document.getElementById("document-list");
  list.addEventListener("click", async (event) => {
    const button = event.target.closest("button");
    const id = button?.closest(".doc-item")?.dataset.docId;
    if (!id) return;
    try {
      if (button.classList.contains("doc-select")) {
        await selectWorkspaceDocument(id);
      } else if (button.dataset.action === "info") {
        await openQualityModal(id);
      } else if (button.dataset.action === "dup") {
        const res = await api.duplicateDocument(id);
        store.upsertDocument(res.document);
        await selectWorkspaceDocument(res.document.id);
      } else if (button.dataset.action === "close") {
        await closeWorkspaceDocument(id);
        (list.querySelector(".doc-item.active .doc-select") ?? document.getElementById("btn-open-image")).focus();
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

function openEditStepModal(doc, entry) {
  const modal = document.getElementById("edit-step-modal");
  const titleEl = document.getElementById("edit-step-title");
  const bodyEl = document.getElementById("edit-step-body");
  if (!modal || !titleEl || !bodyEl) return;

  editingStepState = { docId: doc.id, index: entry.index, op: entry.op, params: entry.params || {} };
  titleEl.textContent = `编辑步骤 #${entry.index} — ${entry.label}`;

  const spec = catalogMap[entry.op];
  const params = entry.params || {};
  const editableEntries = Object.entries(params).filter(
    ([, v]) => typeof v === "number" || typeof v === "boolean" || typeof v === "string"
  );

  if (spec && Array.isArray(spec.params)) {
    bodyEl.innerHTML = spec.params
      .map((p) => {
        const fid = `edit-step-${p.name}`;
        const cur = params[p.name] !== undefined ? params[p.name] : p.default;
        if (p.type === "float" || p.type === "int") {
          const fmt = p.type === "int" ? (v) => String(Math.round(v)) : (v) => Number(v).toFixed(p.step && p.step < 0.01 ? 3 : 2);
          return sliderField(fid, p.label, p.min ?? 0, p.max ?? 1, p.step ?? 0.05, cur, fmt);
        }
        if (p.type === "bool") {
          return `<div class="checkbox-row"><label><input id="${fid}" type="checkbox" ${cur ? "checked" : ""} /> ${p.label}</label></div>`;
        }
        if (p.type === "select") {
          const opts = (p.options || [])
            .map((o) => `<option value="${o.value}" ${String(o.value) === String(cur) ? "selected" : ""}>${o.label}</option>`)
            .join("");
          return `<div class="param-row"><label>${p.label}</label><select id="${fid}">${opts}</select></div>`;
        }
        return "";
      })
      .join("");
    editingStepState.spec = spec;
    for (const p of spec.params) {
      if (p.type === "float" || p.type === "int") {
        const fmt = p.type === "int" ? (v) => String(Math.round(v)) : (v) => Number(v).toFixed(p.step && p.step < 0.01 ? 3 : 2);
        bindSliderReadout(`edit-step-${p.name}`, fmt);
      }
    }
  } else if (editableEntries.length > 0) {
    editingStepState.spec = null;
    bodyEl.innerHTML = editableEntries
      .map(([k, v]) => {
        const fid = `edit-raw-${k}`;
        if (typeof v === "boolean") {
          return `<div class="checkbox-row"><label><input id="${fid}" type="checkbox" ${v ? "checked" : ""} /> ${k}</label></div>`;
        }
        if (typeof v === "number") {
          const step = Number.isInteger(v) ? "1" : "0.05";
          return `<div class="param-row"><label>${k}</label><input id="${fid}" type="number" step="${step}" value="${v}" /></div>`;
        }
        return `<div class="param-row"><label>${k}</label><input id="${fid}" type="text" value="${String(v)}" /></div>`;
      })
      .join("");
  } else {
    editingStepState.spec = null;
    bodyEl.innerHTML = `<div class="muted">该步骤暂无可直接编辑的标量参数</div>`;
  }
  modal.classList.remove("hidden");
}

function renderHistory() {
  const list = document.getElementById("history-list");
  const countEl = document.getElementById("history-count");
  const footHistBtn = document.getElementById("btn-footer-history");
  const doc = store.getActiveDoc();
  if (!doc) {
    countEl.textContent = "0";
    if (footHistBtn) footHistBtn.textContent = "历史";
    list.innerHTML = `<div class="empty-hint">无历史步骤</div>`;
    return;
  }
  countEl.textContent = String(doc.history.length);
  if (footHistBtn) footHistBtn.textContent = `历史 ${doc.history_index}`;
  list.innerHTML = doc.history
    .map((h) => {
      const cls = [
        h.index === doc.history_index ? "active" : h.index > doc.history_index ? "future" : "",
        h.enabled === false ? "muted-step" : "",
      ]
        .filter(Boolean)
        .join(" ");
      const canReplay = h.index > 0 && Boolean(h.op);
      const canEdit =
        canReplay &&
        h.params &&
        Object.values(h.params).some(
          (v) => typeof v === "number" || typeof v === "boolean" || typeof v === "string"
        );
      const maskMark = h.has_mask ? ` <span class="muted mono" style="font-size:10px;">[M]</span>` : "";
      const actionsHtml =
        h.index > 0
          ? `<div class="hist-actions">
              ${canReplay ? `<button class="icon-btn" data-hact="toggle" data-idx="${h.index}" title="${h.enabled === false ? "启用此步" : "暂时跳过此步"}">${h.enabled === false ? "○" : "👁"}</button>` : ""}
              ${canEdit ? `<button class="icon-btn" data-hact="edit" data-idx="${h.index}" title="修改参数并重算下游">✎</button>` : ""}
              <button class="icon-btn" data-hact="delete" data-idx="${h.index}" title="删除此步并重算下游">×</button>
            </div>`
          : `<span class="mono muted">#0</span>`;
      return `<div class="hist-item ${cls}" data-idx="${h.index}">
        <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${h.label}${maskMark}</span>
        ${actionsHtml}
      </div>`;
    })
    .join("");

  list.querySelectorAll(".hist-item").forEach((el) => {
    el.addEventListener("click", async (e) => {
      const actBtn = e.target.closest("button[data-hact]");
      if (actBtn) {
        e.stopPropagation();
        const idx = parseInt(actBtn.dataset.idx, 10);
        const hact = actBtn.dataset.hact;
        try {
          if (hact === "toggle") {
            const res = await api.toggleHistoryStep(doc.id, idx);
            store.upsertDocument(res.document);
            await refreshWorkspace(false);
            showToast(`步骤 #${idx} 已重算管线`);
          } else if (hact === "delete") {
            const res = await api.deleteHistoryStep(doc.id, idx);
            store.upsertDocument(res.document);
            await refreshWorkspace(false);
            showToast(`已删除步骤 #${idx} 并重算下游`);
          } else if (hact === "edit") {
            const entry = doc.history.find((item) => item.index === idx);
            if (entry) openEditStepModal(doc, entry);
          }
        } catch (err) {
          showToast(err.message, "error");
        }
        return;
      }
      const idx = parseInt(el.dataset.idx, 10);
      const res = await api.jumpHistory(doc.id, idx);
      store.upsertDocument(res.document);
      await refreshWorkspace(false);
    });
  });
}

function renderProcessExplorer(resetScroll = false) {
  if (store.workspaceTab !== "pro") return;

  const container = document.getElementById("process-explorer");
  const categoryList = document.getElementById("process-categories");
  const results = document.getElementById("process-results");
  const search = document.getElementById("process-search");
  const chosen = store.processCategory;
  const category = PROCESS_CATEGORIES.find(({ id }) => id === chosen);
  const globalSearch = !category && Boolean(store.processSearch.trim());
  const previousScroll = container.scrollTop;
  const focusedTool = container.contains(document.activeElement) ? document.activeElement.dataset.proc : null;

  categoryList.hidden = globalSearch;
  results.hidden = !globalSearch;
  results.replaceChildren();

  let selectedButton = null;
  let destination = globalSearch ? results : null;
  for (const button of categoryList.querySelectorAll(".process-category-toggle")) {
    const expanded = button.dataset.category === chosen;
    const panel = document.getElementById(button.getAttribute("aria-controls"));
    button.setAttribute("aria-expanded", String(expanded));
    panel.hidden = !expanded;
    panel.replaceChildren();
    if (expanded) {
      selectedButton = button;
      destination = panel;
    }
  }
  search.placeholder = category ? `搜索${category.title}` : "搜索工具（/）";

  const renderItems = (section, title, items) => {
    const heading = document.createElement("h3");
    heading.className = "process-cat-title";
    heading.textContent = title;
    section.append(heading);

    for (const tool of items) {
      const button = document.createElement("button");
      const active = store.activeProcessId === tool.id;
      button.type = "button";
      button.className = `process-btn${active ? " active" : ""}`;
      button.dataset.proc = tool.id;
      button.textContent = tool.name;
      button.title = tool.name;
      // mark the tools the pipeline rail uses as each step's recommended algorithm
      const railIndex = PROCESSING_STEPS.findIndex((p) => p.step.tools[0].id === tool.id);
      if (railIndex >= 0) {
        const tag = document.createElement("span");
        tag.className = "cs-rail-tag";
        tag.textContent = `流程 ${railIndex + 1}`;
        button.append(tag);
        button.title = `${tool.name}（流程第 ${railIndex + 1} 步默认算法）`;
      }
      if (!tool.action) button.setAttribute("aria-pressed", String(active));
      button.addEventListener("click", () => {
        if (!tool.action) {
          openToolFromAnywhere(tool.id);
          return;
        }
        const action = document.getElementById(tool.action);
        if (action.disabled) {
          showToast(store.getActiveDoc() ? "当前图像尚未启用此功能" : "请先打开图像", "warn");
          return;
        }
        action.click();
      });
      section.append(button);
    }
  };

  let count = 0;
  if (destination) {
    const matches = filterProcessCategories(chosen ?? "all", store.processSearch);
    for (const result of matches) {
      if (category) {
        for (const group of result.groups) renderItems(destination, group.title, group.items);
      } else {
        const section = document.createElement("section");
        section.className = "process-cat";
        renderItems(section, result.title, result.groups.flatMap((group) => group.items));
        destination.append(section);
      }
      for (const group of result.groups) count += group.items.length;
    }
    if (!count) {
      const empty = document.createElement("p");
      empty.className = "empty-hint";
      empty.textContent = category ? "本类无结果。" : "未找到匹配工具。";
      destination.append(empty);
    }
  }
  const countLabel = document.getElementById("process-tier-summary");
  const countText = destination ? `${count} 项` : "";
  if (countLabel.textContent !== countText) countLabel.textContent = countText;
  if (resetScroll && selectedButton) {
    selectedButton.scrollIntoView({ block: "start", inline: "nearest" });
  } else {
    container.scrollTop = resetScroll ? 0 : previousScroll;
  }
  if (focusedTool && !resetScroll) {
    container.querySelector(`[data-proc="${CSS.escape(focusedTool)}"]`)?.focus({ preventScroll: true });
  }
}

function initProcessLibrary() {
  const categoryList = document.getElementById("process-categories");
  for (const category of PROCESS_CATEGORIES) {
    const section = document.createElement("section");
    section.className = "process-category";
    const button = document.createElement("button");
    button.type = "button";
    button.id = `process-category-${category.id}`;
    button.className = "process-category-toggle";
    button.dataset.category = category.id;
    button.textContent = category.title;
    const panel = document.createElement("div");
    panel.id = `process-category-panel-${category.id}`;
    panel.className = "process-category-panel";
    panel.hidden = true;
    panel.setAttribute("role", "group");
    panel.setAttribute("aria-labelledby", button.id);
    button.setAttribute("aria-controls", panel.id);
    button.setAttribute("aria-expanded", "false");
    button.addEventListener("click", () => {
      store.processCategory = store.processCategory === category.id ? null : category.id;
      renderProcessExplorer(Boolean(store.processCategory || store.processSearch.trim()));
    });
    section.append(button, panel);
    categoryList.append(section);
  }

  const search = document.getElementById("process-search");
  search.addEventListener("input", () => {
    store.processSearch = search.value;
    renderProcessExplorer(true);
  });
  search.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.isComposing) return;
    const matches = document.querySelectorAll("#process-explorer .process-btn");
    if (matches.length === 1) matches[0].click();
  });
}

async function execProcess(btnEl, endpoint, payload, postCb) {
  const doc = store.getActiveDoc();
  if (!doc && !endpoint.startsWith("channel-combine") && !endpoint.startsWith("star-recombine")) {
    showToast("请先打开或加载一张图像", "warn");
    return;
  }
  if (doc && payload && typeof payload === "object" && payload.doc_id == null && !endpoint.startsWith("channel-combine") && !endpoint.startsWith("star-recombine")) {
    payload.doc_id = doc.id;
  }
  if (btnEl) btnEl.disabled = true;
  const status = document.getElementById("status-message");
  if (status) status.textContent = "正在计算处理...";
  try {
    const res = await api.runProcess(endpoint, payload);
    if (res.document) {
      store.upsertDocument(res.document);
      store.activeDocId = res.document.id;
    }
    if (res.created_documents) {
      for (const cd of res.created_documents) store.upsertDocument(cd);
    }
    if (res.mask_document) store.upsertDocument(res.mask_document);
    if (res.target_document) store.upsertDocument(res.target_document);
    if (postCb) postCb(res);
    await refreshWorkspace(Boolean(res.created_new));
    renderInspector();
    if (status) status.textContent = "处理完成 — 按住空格键可对比处理前后";
  } catch (err) {
    showToast(err.message, "error");
    if (status) status.textContent = `错误: ${err.message}`;
  } finally {
    if (btnEl) btnEl.disabled = false;
  }
}

function roiSelectorBlock() {
  const txt = store.roi
    ? `x=${store.roi.x}, y=${store.roi.y}, ${store.roi.w}×${store.roi.h}`
    : "自动检测暗空背景";
  return `
    <div class="param-row">
      <label>背景参考选区 (ROI): <span id="roi-readout" class="mono muted">${txt}</span></label>
      <div class="action-bar">
        <button id="btn-pick-roi" class="btn btn-cyan">${store.roiMode ? "请在画布拖拽..." : "框选背景区域"}</button>
        <button id="btn-clear-roi" class="btn btn-subtle">清除选区</button>
      </div>
    </div>
  `;
}

function bindRoiButtons() {
  document.getElementById("btn-pick-roi")?.addEventListener("click", () => {
    if (!store.getActiveDoc()) return showToast("请先打开图像", "warn");
    store.roiMode = !store.roiMode;
    updateTopbarControls();
    renderInspector();
  });
  document.getElementById("btn-clear-roi")?.addEventListener("click", () => {
    store.roi = null;
    store.roiMode = false;
    updateTopbarControls();
    renderInspector();
    viewport.draw();
  });
}

function renderInspector() {
  const titleEl = document.getElementById("inspector-title");
  const tierEl = document.getElementById("inspector-tier-badge");
  const body = document.getElementById("inspector-body");
  const pid = store.activeProcessId;
  const doc = store.getActiveDoc();
  inspectorDocumentId = doc?.id ?? null;
  curvesEditor = null;

  const meta = getProcessMeta(pid);
  titleEl.textContent = meta?.name ?? "处理参数面板";
  if (tierEl) {
    const stageLabel = meta?.stage === "linear" ? "线性" : meta?.stage === "nonlinear" ? "非线性" : "通用";
    const tierLabel = meta?.tier === "basic" ? "基础" : "专业";
    const phase = `${stageLabel} · ${tierLabel}`;
    tierEl.textContent = store.workspaceTab === "pro" ? meta?.categoryTitle ?? phase : phase;
    tierEl.title = phase;
    tierEl.classList.toggle("pro", store.workspaceTab !== "pro" && meta?.tier === "pro");
  }

  // --- v9.0 Smart Local Masks (Gradient / Radial / Sky-Ground Horizon) ---
  if (pid === "local_mask") {
    const mode = store.localMaskMode || "linear_gradient";
    const hasMask = Boolean(doc && doc.has_active_mask);
    const g = store.localGrad;
    const r = store.localRadial;
    const sk = store.localSky;

    body.innerHTML = `
      <div class="param-row">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <label for="lm-mode-sel">遮罩类型</label>
          <span id="lm-status-pill" class="tier-pill mono">${hasMask ? "已绑定生效" : "未绑定"}</span>
        </div>
        <select id="lm-mode-sel">
          <option value="linear_gradient" ${mode === "linear_gradient" ? "selected" : ""}>线性渐变</option>
          <option value="radial" ${mode === "radial" ? "selected" : ""}>径向椭圆</option>
          <option value="sky_ground" ${mode === "sky_ground" ? "selected" : ""}>天空 / 地景</option>
        </select>
      </div>

      <div id="lm-grad-box" class="${mode === "linear_gradient" ? "" : "hidden"}" style="display:flex;flex-direction:column;gap:7px;">
        <div class="preset-row">
          <button type="button" class="mini-btn lm-grad-preset" data-gp="sky_down">天空向下渐变</button>
          <button type="button" class="mini-btn lm-grad-preset" data-gp="ground_up">地景/远海向上</button>
          <button type="button" class="mini-btn lm-grad-preset" data-gp="left_right">左侧→右侧</button>
        </div>
        ${sliderField("lm-g-y1", "100% 作用起点 Y", 0.0, 1.0, 0.01, g.y1, (v) => v.toFixed(2))}
        ${sliderField("lm-g-y2", "0% 保护终点 Y", 0.0, 1.0, 0.01, g.y2, (v) => v.toFixed(2))}
        ${sliderField("lm-g-feather", "过渡带羽化柔和度", 0.05, 1.0, 0.02, g.feather, (v) => v.toFixed(2))}
      </div>

      <div id="lm-rad-box" class="${mode === "radial" ? "" : "hidden"}" style="display:flex;flex-direction:column;gap:7px;">
        ${sliderField("lm-r-rx", "水平半轴 Rx", 0.05, 0.90, 0.01, r.rx, (v) => v.toFixed(2))}
        ${sliderField("lm-r-ry", "垂直半轴 Ry", 0.05, 0.90, 0.01, r.ry, (v) => v.toFixed(2))}
        ${sliderField("lm-r-ang", "旋转倾角 (°)", -90, 90, 2, r.angle_deg, (v) => `${Math.round(v)}°`)}
        ${sliderField("lm-r-feather", "边缘羽化宽度", 0.05, 0.90, 0.02, r.feather, (v) => v.toFixed(2))}
      </div>

      <div id="lm-sky-box" class="${mode === "sky_ground" ? "" : "hidden"}" style="display:flex;flex-direction:column;gap:7px;">
        <div class="param-row">
          <label for="lm-sky-target">作用范围</label>
          <select id="lm-sky-target">
            <option value="sky" ${sk.target === "sky" ? "selected" : ""}>天空</option>
            <option value="ground" ${sk.target === "ground" ? "selected" : ""}>地景</option>
          </select>
        </div>
        ${sliderField("lm-sky-feather", "地平线羽化过渡 (px)", 0, 60, 1, sk.feather_px, (v) => `${Math.round(v)} px`)}
        ${sliderField("lm-sky-bias", "地平线上下微调偏移", -0.25, 0.25, 0.01, sk.horizon_bias, (v) => v.toFixed(2))}
        <div class="checkbox-row">
          <label><input id="lm-sky-refine" type="checkbox" ${sk.refine_treeline ? "checked" : ""} /> sRGB 树冠轮廓精细抠图（防逆光灰边）</label>
        </div>
      </div>

      <div class="checkbox-row">
        <label><input id="lm-invert" type="checkbox" ${doc?.mask_inverted ? "checked" : ""} /> 反选遮罩区域</label>
        <label><input id="lm-overlay" type="checkbox" ${doc ? (doc.mask_show_overlay || !doc.has_active_mask ? "checked" : "") : "checked"} /> 以红色显示保护区</label>
      </div>

      <div class="action-bar">
        <button id="btn-apply-local-mask" class="btn btn-amber">激活分区遮罩</button>
        <button id="btn-detach-local-mask" class="btn btn-subtle" ${!hasMask ? "disabled" : ""}>解除遮罩</button>
      </div>`;

    bindSliderReadout("lm-g-y1", (v) => v.toFixed(2));
    bindSliderReadout("lm-g-y2", (v) => v.toFixed(2));
    bindSliderReadout("lm-g-feather", (v) => v.toFixed(2));
    bindSliderReadout("lm-r-rx", (v) => v.toFixed(2));
    bindSliderReadout("lm-r-ry", (v) => v.toFixed(2));
    bindSliderReadout("lm-r-ang", (v) => `${Math.round(v)}°`);
    bindSliderReadout("lm-r-feather", (v) => v.toFixed(2));
    bindSliderReadout("lm-sky-feather", (v) => `${Math.round(v)} px`);
    bindSliderReadout("lm-sky-bias", (v) => v.toFixed(2));

    document.getElementById("lm-mode-sel")?.addEventListener("change", (e) => {
      store.localMaskMode = e.target.value;
      updateTopbarControls();
      renderInspector();
      viewport?.draw();
    });

    body.querySelectorAll(".lm-grad-preset").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const gp = btn.dataset.gp;
        if (gp === "sky_down") store.localGrad = { x1: 0.5, y1: 0.16, x2: 0.5, y2: 0.66, feather: 0.85 };
        else if (gp === "ground_up") store.localGrad = { x1: 0.5, y1: 0.85, x2: 0.5, y2: 0.42, feather: 0.85 };
        else if (gp === "left_right") store.localGrad = { x1: 0.18, y1: 0.5, x2: 0.78, y2: 0.5, feather: 0.85 };
        renderInspector();
        viewport?.draw();
        if (doc) await applyCurrentLocalMask();
      });
    });

    document.getElementById("lm-g-y1")?.addEventListener("input", (e) => {
      store.localGrad.y1 = parseFloat(e.target.value);
      viewport?.draw();
    });
    document.getElementById("lm-g-y2")?.addEventListener("input", (e) => {
      store.localGrad.y2 = parseFloat(e.target.value);
      viewport?.draw();
    });
    document.getElementById("lm-g-feather")?.addEventListener("input", (e) => {
      store.localGrad.feather = parseFloat(e.target.value);
      viewport?.draw();
    });

    document.getElementById("lm-r-rx")?.addEventListener("input", (e) => {
      store.localRadial.rx = parseFloat(e.target.value);
      viewport?.draw();
    });
    document.getElementById("lm-r-ry")?.addEventListener("input", (e) => {
      store.localRadial.ry = parseFloat(e.target.value);
      viewport?.draw();
    });
    document.getElementById("lm-r-ang")?.addEventListener("input", (e) => {
      store.localRadial.angle_deg = parseFloat(e.target.value);
      viewport?.draw();
    });
    document.getElementById("lm-r-feather")?.addEventListener("input", (e) => {
      store.localRadial.feather = parseFloat(e.target.value);
      viewport?.draw();
    });

    document.getElementById("lm-sky-target")?.addEventListener("change", (e) => {
      store.localSky.target = e.target.value;
    });
    document.getElementById("lm-sky-feather")?.addEventListener("input", (e) => {
      store.localSky.feather_px = parseFloat(e.target.value);
    });
    document.getElementById("lm-sky-bias")?.addEventListener("input", (e) => {
      store.localSky.horizon_bias = parseFloat(e.target.value);
    });
    document.getElementById("lm-sky-refine")?.addEventListener("change", (e) => {
      store.localSky.refine_treeline = Boolean(e.target.checked);
    });

    document.getElementById("lm-invert")?.addEventListener("change", () => {
      if (doc && doc.has_active_mask) applyCurrentLocalMask();
    });
    document.getElementById("lm-overlay")?.addEventListener("change", (e) => {
      if (doc && doc.has_active_mask) applyCurrentLocalMask(e.target.checked);
    });

    document.getElementById("btn-apply-local-mask")?.addEventListener("click", async (e) => {
      if (!doc) return showToast("请先打开一张图像", "warn");
      e.target.disabled = true;
      try {
        await applyCurrentLocalMask();
        renderDocuments();
        renderInspector();
        showToast("分区遮罩已激活 — 后续去雾/拉伸/降噪将严格仅作用于非红区");
      } finally {
        e.target.disabled = false;
      }
    });

    document.getElementById("btn-detach-local-mask")?.addEventListener("click", (e) => {
      if (!doc) return;
      execProcess(e.target, "mask/detach", { doc_id: doc.id }, () => {
        showToast("已解除分区遮罩");
      });
    });
    return;
  }

  if (pid === "gc") {
    body.innerHTML = `
      ${sliderField("gc-scale", "梯度空间尺度 (Scale)", 1.0, 8.0, 0.5, 4.0, (v) => v.toFixed(1))}
      ${sliderField("gc-smooth", "TPS 平滑度", 0.1, 2.5, 0.1, 0.6, (v) => v.toFixed(1))}
      ${sliderField("gc-prot", "星云/星点结构保护", 0.2, 1.4, 0.1, 0.8, (v) => v.toFixed(1))}
      <div class="param-row">
        <label>校正方式</label>
        <select id="gc-corr">
          <option value="subtract">减去光害梯度 (最常用)</option>
          <option value="divide">除以暗角梯度</option>
        </select>
      </div>
      <div class="checkbox-row">
        <label><input id="gc-protect-ground" type="checkbox" /> 保护地景（仅对天空采样去光害）</label>
        <label><input id="gc-bg-doc" type="checkbox" /> 输出提取的背景梯度图</label>
      </div>
      <div class="action-bar">
        <button id="btn-run-gc" class="btn btn-amber">应用 GC 去光害</button>
      </div>`;
    bindSliderReadout("gc-scale", (v) => v.toFixed(1));
    bindSliderReadout("gc-smooth", (v) => v.toFixed(1));
    bindSliderReadout("gc-prot", (v) => v.toFixed(1));
    document.getElementById("btn-run-gc").addEventListener("click", (e) => {
      execProcess(e.target, "gradient-correction", {
        doc_id: doc?.id,
        scale: parseFloat(document.getElementById("gc-scale").value),
        smoothness: parseFloat(document.getElementById("gc-smooth").value),
        structure_protection: parseFloat(document.getElementById("gc-prot").value),
        correction: document.getElementById("gc-corr").value,
        protect_ground: document.getElementById("gc-protect-ground").checked,
        create_bg_model: document.getElementById("gc-bg-doc").checked,
      });
    });
    return;
  }

  if (pid === "mgc") {
    const refOpts = [
      ...store.documents
        .filter((d) => !doc || d.id !== doc.id)
        .map((d) => `<option value="${d.id}">${d.name} (${d.width}×${d.height})</option>`),
      ...(doc ? [`<option value="${doc.id}">当前图像自身 (${doc.name})</option>`] : []),
    ].join("");
    body.innerHTML = `
      <div class="param-row">
        <label>参考底图来源</label>
        <select id="mgc-ref-mode">
          <option value="local_doc">工作区图像</option>
          <option value="hips">CDS HiPS 巡天（需 WCS）</option>
        </select>
      </div>
      <div id="mgc-local-wrap" class="param-row">
        <label>选择参考底图文档</label>
        <select id="mgc-ref-doc">${refOpts || `<option value="">暂无参考文档</option>`}</select>
      </div>
      <div id="mgc-hips-wrap" class="param-row hidden">
        <label>全天巡天数据源 (HiPS Survey)</label>
        <select id="mgc-survey">
          <option value="dss2_color">CDS DSS2 Color 全天彩色巡天</option>
          <option value="panstarrs_color">Pan-STARRS DR1 (Dec 北于 -30°)</option>
          <option value="dss2_red">CDS DSS2 Red 红光单色巡天</option>
        </select>
      </div>
      ${sliderField("mgc-scale", "梯度空间平滑尺度", 0.1, 1.0, 0.05, 0.35, (v) => v.toFixed(2))}
      ${sliderField("mgc-sep", "高通结构分离权重", 0.1, 1.2, 0.05, 0.65, (v) => v.toFixed(2))}
      ${sliderField("mgc-amount", "扣除混合强度", 0.1, 1.5, 0.05, 1.0, (v) => v.toFixed(2))}
      <div class="checkbox-row"><label><input id="mgc-edge-prot" type="checkbox" checked /> 启用马赛克黑边/无效区保护</label></div>
      <div class="checkbox-row"><label><input id="mgc-grad-doc" type="checkbox" /> 输出提取的光害梯度模型图</label></div>
      <div class="action-bar">
        <button id="btn-run-mgc" class="btn btn-amber">执行 MGC 参考去光害</button>
      </div>`;
    bindSliderReadout("mgc-scale", (v) => v.toFixed(2));
    bindSliderReadout("mgc-sep", (v) => v.toFixed(2));
    bindSliderReadout("mgc-amount", (v) => v.toFixed(2));
    document.getElementById("mgc-ref-mode").addEventListener("change", (e) => {
      const isHips = e.target.value === "hips";
      document.getElementById("mgc-local-wrap").classList.toggle("hidden", isHips);
      document.getElementById("mgc-hips-wrap").classList.toggle("hidden", !isHips);
    });
    document.getElementById("btn-run-mgc").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先打开一张图像", "warn");
      const mode = document.getElementById("mgc-ref-mode").value;
      const refDocId = mode === "local_doc" ? document.getElementById("mgc-ref-doc").value : null;
      const survey = mode === "hips" ? document.getElementById("mgc-survey").value : null;
      if (mode === "local_doc" && !refDocId) return showToast("请先打开或选择参考图像", "warn");
      e.target.disabled = true;
      try {
        const res = await api.runMgc({
          doc_id: doc.id,
          reference_doc_id: refDocId || null,
          survey,
          gradient_scale: parseFloat(document.getElementById("mgc-scale").value),
          structure_separation: parseFloat(document.getElementById("mgc-sep").value),
          amount: parseFloat(document.getElementById("mgc-amount").value),
          edge_protect: document.getElementById("mgc-edge-prot").checked,
          create_gradient_doc: document.getElementById("mgc-grad-doc").checked,
        });
        store.upsertDocument(res.document);
        if (res.gradient_doc) store.upsertDocument(res.gradient_doc);
        await refreshWorkspace(Boolean(res.gradient_doc));
        showToast(`MGC 完成 (${res.mgc_info.reference_source} · 梯度降低 ${res.mgc_info.gradient_reduction_pct}%)`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "spfc") {
    body.innerHTML = `
      <div class="param-row">
        <label>白点光谱参考</label>
        <select id="spfc-white">
          <option value="G2V">G2V 太阳型恒星 (通用默认)</option>
          <option value="AverageSpiral">Average Spiral 平均漩涡星系</option>
          <option value="PhotonicD65">D65 光子白点</option>
        </select>
      </div>
      <div class="param-row">
        <label>传感器量子效率曲线</label>
        <select id="spfc-sensor">
          <option value="generic_osc">Sony IMX533 / IMX571 / IMX2600 OSC</option>
          <option value="sony_imx585">Sony IMX585 (红感增强)</option>
          <option value="mono_rgb">Mono LRGB 滤镜轮</option>
          <option value="photon_flux">理想光子计数响应</option>
        </select>
      </div>
      ${sliderField("spfc-bg", "背景采样亮度上限", 0.05, 0.5, 0.02, 0.25, (v) => v.toFixed(2))}
      ${sliderField("spfc-scale", "目标通量倍率", 0.2, 3.0, 0.05, 1.0, (v) => v.toFixed(2))}
      <div class="action-bar">
        <button id="btn-run-spfc" class="btn btn-amber">执行 SPFC 通量定标</button>
      </div>
      <div style="margin-top:6px;padding:6px;border:1px solid var(--border-hair);border-radius:4px;background:var(--bg-well);">
        <div id="spfc-metrics" class="mono muted" style="font-size:11px;margin-bottom:4px;">运行 SPFC 查看星表测光回归曲线</div>
        <canvas id="spfc-scatter-canvas" width="260" height="145" style="width:100%;height:145px;display:block;"></canvas>
      </div>`;
    bindSliderReadout("spfc-bg", (v) => v.toFixed(2));
    bindSliderReadout("spfc-scale", (v) => v.toFixed(2));

    const drawSpfcChart = (info) => {
      const cvs = document.getElementById("spfc-scatter-canvas");
      const metaEl = document.getElementById("spfc-metrics");
      if (!cvs || !info) return;
      const ctx = cvs.getContext("2d");
      const cw = cvs.width;
      const ch = cvs.height;
      ctx.clearRect(0, 0, cw, ch);
      ctx.fillStyle = "#22262C";
      ctx.fillRect(0, 0, cw, ch);
      const pts = info.scatter_points || [];
      if (metaEl) {
        metaEl.textContent = `${info.calibration_mode} · ${info.stars_used}星 · R²=[${(info.r2_per_channel || []).join(",")}] · ZP=${info.zero_point_mag}m`;
      }
      if (!pts.length) return;
      const lx = pts.map((p) => Math.log10(Math.max(p.f_cat, 1e-4)));
      const ly = pts.map((p) => Math.log10(Math.max(p.f_meas, 1e-4)));
      const minX = Math.min(...lx) - 0.15;
      const maxX = Math.max(...lx) + 0.15;
      const minY = Math.min(...ly) - 0.15;
      const maxY = Math.max(...ly) + 0.15;
      const sx = (v) => 16 + ((v - minX) / Math.max(maxX - minX, 0.1)) * (cw - 26);
      const sy = (v) => ch - 14 - ((v - minY) / Math.max(maxY - minY, 0.1)) * (ch - 24);
      ctx.strokeStyle = "rgba(218, 216, 212, 0.25)";
      ctx.beginPath();
      ctx.moveTo(16, ch - 14);
      ctx.lineTo(cw - 10, 10);
      ctx.stroke();
      const chCol = { R: "#f07178", G: "#80cbc4", B: "#82aaff", L: "#E1A95F" };
      for (let i = 0; i < pts.length; i++) {
        ctx.fillStyle = chCol[pts[i].channel] || "#E1A95F";
        ctx.beginPath();
        ctx.arc(sx(lx[i]), sy(ly[i]), 2.6, 0, Math.PI * 2);
        ctx.fill();
      }
    };

    document.getElementById("btn-run-spfc").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先打开一张图像", "warn");
      e.target.disabled = true;
      try {
        const res = await api.runSpfc({
          doc_id: doc.id,
          white_ref: document.getElementById("spfc-white").value,
          sensor_profile: document.getElementById("spfc-sensor").value,
          bg_upper_limit: parseFloat(document.getElementById("spfc-bg").value),
          target_flux_scale: parseFloat(document.getElementById("spfc-scale").value),
        });
        store.upsertDocument(res.document);
        drawSpfcChart(res.spfc);
        await refreshWorkspace(false);
        showToast(`SPFC 定标完成 (${res.spfc.calibration_mode} · R²=${res.spfc.r2_per_channel[0]})`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "spcc") {
    body.innerHTML = `
      <div class="param-row">
        <label>白点光谱基准 (White Reference)</label>
        <select id="spcc-wr">
          <option value="G2V" selected>G2V 太阳型恒星 (通用默认)</option>
          <option value="spiral_galaxy">平均旋涡星系光谱</option>
          <option value="photon_flux">Photon Flux 均衡</option>
        </select>
      </div>
      <div class="param-row">
        <label>传感器/滤镜曲线</label>
        <select id="spcc-sp">
          <option value="generic_osc" selected>通用彩色天文相机 (OSC)</option>
          <option value="sony_imx571">Sony IMX571 / IMX533 / IMX585</option>
          <option value="dslr_uvir">普通数码单反 + UV/IR Cut</option>
          <option value="broadband_lrgb">单色 LRGB 宽带滤镜</option>
        </select>
      </div>
      ${roiSelectorBlock()}
      ${sliderField("spcc-upper", "背景暗空亮度上限", 0.05, 0.6, 0.02, 0.25, (v) => v.toFixed(2))}
      <div class="action-bar">
        <button id="btn-run-spcc" class="btn btn-amber">执行 SPCC 色彩校准</button>
      </div>`;
    bindSliderReadout("spcc-upper", (v) => v.toFixed(2));
    bindRoiButtons();
    document.getElementById("btn-run-spcc").addEventListener("click", (e) => {
      execProcess(
        e.target,
        "spcc",
        {
          doc_id: doc?.id,
          white_ref: document.getElementById("spcc-wr").value,
          sensor_profile: document.getElementById("spcc-sp").value,
          bg_roi: store.roi,
          bg_upper_limit: parseFloat(document.getElementById("spcc-upper").value),
        },
        (res) => {
          if (res.calibration) {
            const c = res.calibration;
            showToast(`SPCC 完成: 参考 ${c.stars_used} 颗星, RGB 增益 [${c.gains.join(", ")}]`);
          }
        }
      );
    });
    return;
  }

  if (pid === "nbn") {
    body.innerHTML = `
      <div class="param-row">
        <label>色板模式 (假设输入 R/G/B 已对应 SII/Ha/OIII 或 Ha/OIII/OIII)</label>
        <select id="nbn-pal">
          <option value="SHO" selected>SHO (经典哈勃金蓝色板)</option>
          <option value="HOO">HOO (双窄带自然红青)</option>
          <option value="HSO">HSO (Ha-SII-OIII)</option>
          <option value="Foraxx">Foraxx (动态非线性色板)</option>
        </select>
      </div>
      ${sliderField("nbn-oiii", "OIII 通道增益", 0.4, 3.0, 0.05, 1.4, (v) => v.toFixed(2))}
      ${sliderField("nbn-sii", "SII 通道增益", 0.4, 3.0, 0.05, 1.2, (v) => v.toFixed(2))}
      ${sliderField("nbn-ha", "Ha 通道增益", 0.4, 2.5, 0.05, 1.0, (v) => v.toFixed(2))}
      ${sliderField("nbn-scnr", "绿噪抑制 (SCNR)", 0.0, 1.0, 0.05, 0.75, (v) => v.toFixed(2))}
      ${sliderField("nbn-hp", "高光防过曝压缩", 0.0, 1.0, 0.05, 0.6, (v) => v.toFixed(2))}
      <div class="param-row">
        <label>亮度注入</label>
        <select id="nbn-lum">
          <option value="off">关闭</option>
          <option value="Ha">以 Ha 作为细节亮度层</option>
        </select>
      </div>
      <div class="action-bar">
        <button id="btn-run-nbn" class="btn btn-amber">应用 NBN 窄带标准化</button>
      </div>`;
    ["nbn-oiii", "nbn-sii", "nbn-ha", "nbn-scnr", "nbn-hp"].forEach((id) =>
      bindSliderReadout(id, (v) => v.toFixed(2))
    );
    document.getElementById("btn-run-nbn").addEventListener("click", (e) => {
      execProcess(e.target, "nbn", {
        doc_id: doc?.id,
        palette: document.getElementById("nbn-pal").value,
        oiii_boost: parseFloat(document.getElementById("nbn-oiii").value),
        sii_boost: parseFloat(document.getElementById("nbn-sii").value),
        ha_boost: parseFloat(document.getElementById("nbn-ha").value),
        scnr_amount: parseFloat(document.getElementById("nbn-scnr").value),
        highlight_protect: parseFloat(document.getElementById("nbn-hp").value),
        lightness_mode: document.getElementById("nbn-lum").value,
      });
    });
    return;
  }

  if (pid === "mas") {
    body.innerHTML = `
      ${sliderField("mas-bg", "目标背景亮度", 0.08, 0.35, 0.01, 0.20, (v) => v.toFixed(2))}
      ${sliderField("mas-agg", "拉伸强度 (Aggressiveness)", 0.1, 1.0, 0.05, 0.65, (v) => v.toFixed(2))}
      ${sliderField("mas-hp", "多尺度高光保护", 0.0, 1.0, 0.05, 0.75, (v) => v.toFixed(2))}
      ${sliderField("mas-cp", "星点保色比例", 0.0, 1.0, 0.05, 0.80, (v) => v.toFixed(2))}
      <div class="action-bar">
        <button id="btn-run-mas" class="btn btn-amber">应用 MAS 自适应拉伸</button>
      </div>`;
    ["mas-bg", "mas-agg", "mas-hp", "mas-cp"].forEach((id) =>
      bindSliderReadout(id, (v) => v.toFixed(2))
    );
    document.getElementById("btn-run-mas").addEventListener("click", (e) => {
      execProcess(e.target, "mas", {
        doc_id: doc?.id,
        target_bg: parseFloat(document.getElementById("mas-bg").value),
        aggressiveness: parseFloat(document.getElementById("mas-agg").value),
        highlight_protect: parseFloat(document.getElementById("mas-hp").value),
        color_preserve: parseFloat(document.getElementById("mas-cp").value),
      });
    });
    return;
  }

  if (pid === "star_sep") {
    body.innerHTML = `
      ${sliderField("sep-sens", "星点检测灵敏度 (σ, 越低抓越暗星)", 1.8, 7.0, 0.2, 3.5, (v) => v.toFixed(1))}
      ${sliderField("sep-rad", "星芒晕斑扩展半径 (px)", 1, 7, 1, 3)}
      ${sliderField("sep-edge-rad", "边缘彗差扩大摘星半径 (px, 0=关闭)", 0, 12, 1, 0)}
      <div class="action-bar">
        <button id="btn-run-sep" class="btn btn-amber">分离 Starless + Stars</button>
      </div>
      <hr style="border:none;border-top:1px solid var(--border-hair);width:100%" />
      <div class="param-row"><label>Starless 无星图层</label><select id="rec-sl">${docSelectOptions()}</select></div>
      <div class="param-row"><label>Stars 星点图层</label><select id="rec-st">${docSelectOptions()}</select></div>
      ${sliderField("rec-str", "回填星点强度", 0.1, 1.5, 0.05, 1.0, (v) => v.toFixed(2))}
      <div class="action-bar">
        <button id="btn-run-rec" class="btn btn-cyan">Screen 混合回填</button>
      </div>`;
    bindSliderReadout("sep-sens", (v) => v.toFixed(1));
    bindSliderReadout("sep-rad");
    bindSliderReadout("sep-edge-rad");
    bindSliderReadout("rec-str", (v) => v.toFixed(2));
    const slDoc = store.documents.find((d) => d.name.endsWith("_Starless"));
    const stDoc = store.documents.find((d) => d.name.endsWith("_Stars"));
    if (slDoc) document.getElementById("rec-sl").value = slDoc.id;
    if (stDoc) document.getElementById("rec-st").value = stDoc.id;

    document.getElementById("btn-run-sep").addEventListener("click", (e) => {
      const sourceId = doc?.id;
      execProcess(
        e.target,
        "star-separate",
        {
          doc_id: sourceId,
          sensitivity: parseFloat(document.getElementById("sep-sens").value),
          halo_radius: parseInt(document.getElementById("sep-rad").value, 10),
          edge_halo_radius: parseInt(document.getElementById("sep-edge-rad").value, 10),
        },
        () => {
          // Stay on the source image so its pipeline progress stays visible;
          // the two layers are added to the image list and the recombine pickers.
          if (sourceId && store.documents.some((d) => d.id === sourceId)) store.activeDocId = sourceId;
          showToast("已生成 Starless 与 Stars 两个图层，可在「图像与历史」中查看");
        }
      );
    });
    document.getElementById("btn-run-rec").addEventListener("click", (e) => {
      const slId = document.getElementById("rec-sl").value;
      const stId = document.getElementById("rec-st").value;
      if (!slId || !stId) return showToast("请选择 Starless 与 Stars 图层", "warn");
      execProcess(e.target, "star-recombine", {
        starless_doc_id: slId,
        stars_doc_id: stId,
        star_strength: parseFloat(document.getElementById("rec-str").value),
      });
    });
    return;
  }

  if (pid === "abe") {
    body.innerHTML = `
      ${sliderField("abe-deg", "多项式阶数", 1, 4, 1, 2)}
      ${sliderField("abe-rad", "采样框半径 (px)", 4, 40, 2, 12)}
      ${sliderField("abe-tol", "暗背景容差 (MAD σ)", 0.5, 4.0, 0.1, 1.5, (v) => v.toFixed(1))}
      <div class="param-row">
        <label>校正方式</label>
        <select id="abe-corr">
          <option value="subtract">减去梯度 (光害/天光)</option>
          <option value="divide">除以梯度 (暗角平坦化)</option>
        </select>
      </div>
      <div class="checkbox-row">
        <label><input id="abe-bg-doc" type="checkbox" /> 输出拟合背景模型图</label>
      </div>
      <div class="action-bar">
        <button id="btn-run-abe" class="btn btn-amber">应用 ABE</button>
      </div>`;
    bindSliderReadout("abe-deg");
    bindSliderReadout("abe-rad");
    bindSliderReadout("abe-tol", (v) => v.toFixed(1));
    document.getElementById("btn-run-abe").addEventListener("click", (e) => {
      execProcess(e.target, "abe", {
        doc_id: doc?.id,
        degree: parseInt(document.getElementById("abe-deg").value, 10),
        box_radius: parseInt(document.getElementById("abe-rad").value, 10),
        tolerance: parseFloat(document.getElementById("abe-tol").value),
        correction: document.getElementById("abe-corr").value,
        create_bg_model: document.getElementById("abe-bg-doc").checked,
      });
    });
    return;
  }

  if (pid === "dbe") {
    body.innerHTML = `
      <div class="param-row">
        <span class="muted"><strong id="dbe-count" class="mono">${store.dbeSamples.length}</strong> 个采样点</span>
      </div>
      <div class="action-bar">
        <button id="btn-dbe-pick" type="button" class="btn btn-amber"${doc ? "" : " disabled"}>画布取样</button>
        <button id="btn-dbe-auto" class="btn btn-cyan">自动采样</button>
        <button id="btn-dbe-clear" class="btn btn-subtle">清空点位</button>
      </div>
      ${sliderField("dbe-rad", "采样半径 (px)", 4, 40, 2, store.dbeRadius)}
      ${sliderField("dbe-smooth", "TPS 平滑因子", 0.0, 3.0, 0.1, 0.5, (v) => v.toFixed(1))}
      <div class="param-row">
        <label>插值模型</label>
        <select id="dbe-method">
          <option value="tps">Thin Plate Spline (薄板样条)</option>
          <option value="poly">2D 多项式拟合</option>
        </select>
      </div>
      <div class="param-row">
        <label>校正方式</label>
        <select id="dbe-corr">
          <option value="subtract">减去背景</option>
          <option value="divide">除以背景</option>
        </select>
      </div>
      <div class="checkbox-row">
        <label><input id="dbe-bg-doc" type="checkbox" /> 输出拟合背景模型</label>
      </div>
      <div class="action-bar">
        <button id="btn-run-dbe" class="btn btn-amber">应用 DBE</button>
      </div>`;
    bindSliderReadout("dbe-rad");
    bindSliderReadout("dbe-smooth", (v) => v.toFixed(1));
    document.getElementById("dbe-rad").addEventListener("input", (e) => {
      store.dbeRadius = parseInt(e.target.value, 10);
      viewport.draw();
    });
    document.getElementById("btn-dbe-pick").addEventListener("click", showDbeCanvas);
    const autoButton = document.getElementById("btn-dbe-auto");
    autoButton.addEventListener("click", async () => {
      if (!doc) return showToast("请先打开图像", "warn");
      const previousSamples = store.dbeSamples;
      autoButton.disabled = true;
      try {
        const res = await api.runProcess("dbe/auto-samples", {
          doc_id: doc.id,
          box_radius: store.dbeRadius,
        });
        if (store.activeDocId !== doc.id || store.dbeSamples !== previousSamples) return;
        store.dbeSamples = res.samples || [];
        renderDbeSampleCount();
        viewport.draw();
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        autoButton.disabled = false;
      }
    });
    document.getElementById("btn-dbe-clear").addEventListener("click", () => {
      store.dbeSamples = [];
      renderDbeSampleCount();
      viewport.draw();
    });
    document.getElementById("btn-run-dbe").addEventListener("click", (e) => {
      execProcess(e.target, "dbe", {
        doc_id: doc?.id,
        samples: store.dbeSamples,
        sample_radius: store.dbeRadius,
        smoothing: parseFloat(document.getElementById("dbe-smooth").value),
        method: document.getElementById("dbe-method").value,
        correction: document.getElementById("dbe-corr").value,
        create_bg_model: document.getElementById("dbe-bg-doc").checked,
      });
    });
    return;
  }

  if (pid === "bg_neutral") {
    body.innerHTML = `
      ${roiSelectorBlock()}
      ${sliderField("bn-upper", "背景亮度上限", 0.02, 0.8, 0.02, 0.25, (v) => v.toFixed(2))}
      <div class="action-bar">
        <button id="btn-run-bn" class="btn btn-amber">执行背景中和</button>
      </div>`;
    bindSliderReadout("bn-upper", (v) => v.toFixed(2));
    bindRoiButtons();
    document.getElementById("btn-run-bn").addEventListener("click", (e) => {
      execProcess(e.target, "background-neutralization", {
        doc_id: doc?.id,
        upper_limit: parseFloat(document.getElementById("bn-upper").value),
        roi: store.roi,
      });
    });
    return;
  }

  if (pid === "color_calib") {
    body.innerHTML = `
      ${sliderField("cc-white", "白点参考分位数 (%)", 90.0, 99.8, 0.2, 99.2, (v) => v.toFixed(1))}
      ${sliderField("cc-upper", "背景像素上限", 0.02, 0.8, 0.02, 0.25, (v) => v.toFixed(2))}
      <div class="action-bar">
        <button id="btn-run-cc" class="btn btn-amber">执行色彩校准</button>
      </div>`;
    bindSliderReadout("cc-white", (v) => v.toFixed(1));
    bindSliderReadout("cc-upper", (v) => v.toFixed(2));
    document.getElementById("btn-run-cc").addEventListener("click", (e) => {
      execProcess(e.target, "color-calibration", {
        doc_id: doc?.id,
        white_percentile: parseFloat(document.getElementById("cc-white").value),
        upper_limit: parseFloat(document.getElementById("cc-upper").value),
      });
    });
    return;
  }

  if (pid === "scnr") {
    body.innerHTML = `
      <div class="param-row">
        <label>目标抑制通道</label>
        <select id="scnr-ch">
          <option value="G" selected>Green (绿色 — 最常用)</option>
          <option value="R">Red (红色)</option>
          <option value="B">Blue (蓝色)</option>
        </select>
      </div>
      <div class="param-row">
        <label>保护方法</label>
        <select id="scnr-method">
          <option value="average_neutral" selected>Average Neutral</option>
          <option value="maximum_neutral">Maximum Neutral</option>
          <option value="minimum_neutral">Minimum Neutral</option>
        </select>
      </div>
      ${sliderField("scnr-amt", "抑制强度", 0.0, 1.0, 0.05, 1.0, (v) => v.toFixed(2))}
      <div class="action-bar">
        <button id="btn-run-scnr" class="btn btn-amber">应用 SCNR</button>
      </div>`;
    bindSliderReadout("scnr-amt", (v) => v.toFixed(2));
    document.getElementById("btn-run-scnr").addEventListener("click", (e) => {
      execProcess(e.target, "scnr", {
        doc_id: doc?.id,
        channel: document.getElementById("scnr-ch").value,
        method: document.getElementById("scnr-method").value,
        amount: parseFloat(document.getElementById("scnr-amt").value),
      });
    });
    return;
  }

  if (pid === "channels") {
    body.innerHTML = `
      <div class="param-row">
        <label>通道拆分（将当前图拆分为独立单色通道文档）</label>
        <div class="action-bar">
          <button id="btn-split-rgb" class="btn btn-cyan">拆分 RGB</button>
          <button id="btn-split-lab" class="btn btn-cyan">拆分 CIE Lab</button>
          <button id="btn-split-hsv" class="btn btn-subtle">拆分 HSV</button>
          <button id="btn-split-l" class="btn btn-subtle">亮度 L</button>
        </div>
      </div>
      <hr style="border:none;border-top:1px solid var(--border-hair);width:100%" />
      <div class="param-row">
        <label>合成色彩空间</label>
        <select id="comb-space">
          <option value="RGB" selected>RGB / LRGB / 窄带 (SHO·HOO)</option>
          <option value="LAB">CIE L*a*b* 重组 (CIE_L + a + b)</option>
          <option value="HSV">HSV 重组 (H + S + V)</option>
        </select>
      </div>
      <div class="param-row"><label>C1 (Red / CIE_L / H)</label><select id="comb-r">${docSelectOptions()}</select></div>
      <div class="param-row"><label>C2 (Green / CIE_a / S)</label><select id="comb-g">${docSelectOptions()}</select></div>
      <div class="param-row"><label>C3 (Blue / CIE_b / V)</label><select id="comb-b">${docSelectOptions()}</select></div>
      <div class="param-row"><label>Luminance (L, 仅 RGB/LRGB)</label><select id="comb-l">${docSelectOptions(true)}</select></div>
      ${sliderField("comb-lw", "Luminance 融合权重", 0.1, 1.0, 0.05, 0.7, (v) => v.toFixed(2))}
      <div class="param-row"><label>输出名称</label><input id="comb-name" type="text" value="Channels_Combined" /></div>
      <div class="action-bar">
        <button id="btn-run-combine" class="btn btn-amber">合成新图像</button>
      </div>`;
    bindSliderReadout("comb-lw", (v) => v.toFixed(2));
    document.getElementById("btn-split-rgb").addEventListener("click", (e) => {
      execProcess(e.target, "channel-extract", { doc_id: doc?.id, mode: "RGB" }, (res) => {
        showToast(`已拆分为 ${res.created_documents.length} 个 RGB 通道文档`);
      });
    });
    document.getElementById("btn-split-lab").addEventListener("click", (e) => {
      execProcess(e.target, "channel-extract", { doc_id: doc?.id, mode: "LAB" }, (res) => {
        showToast(`已拆分为 ${res.created_documents.length} 个 CIE L*a*b* 通道文档`);
      });
    });
    document.getElementById("btn-split-hsv").addEventListener("click", (e) => {
      execProcess(e.target, "channel-extract", { doc_id: doc?.id, mode: "HSV" }, (res) => {
        showToast(`已拆分为 ${res.created_documents.length} 个 HSV 通道文档`);
      });
    });
    document.getElementById("btn-split-l").addEventListener("click", (e) => {
      execProcess(e.target, "channel-extract", { doc_id: doc?.id, mode: "L" }, () => {
        showToast("已提取亮度 L 文档");
      });
    });
    document.getElementById("btn-run-combine").addEventListener("click", (e) => {
      const rId = document.getElementById("comb-r").value;
      const gId = document.getElementById("comb-g").value;
      const bId = document.getElementById("comb-b").value;
      if (!rId || !gId || !bId) return showToast("请选择 3 个源通道文档", "warn");
      execProcess(e.target, "channel-combine", {
        r_doc_id: rId,
        g_doc_id: gId,
        b_doc_id: bId,
        l_doc_id: document.getElementById("comb-l").value || null,
        l_weight: parseFloat(document.getElementById("comb-lw").value),
        space: document.getElementById("comb-space").value,
        name: document.getElementById("comb-name").value,
      });
    });
    return;
  }

  if (pid === "histogram") {
    body.innerHTML = `
      <div class="param-row">
        <label>目标通道</label>
        <select id="ht-ch">
          <option value="RGB">RGB / K</option>
          <option value="R">Red</option>
          <option value="G">Green</option>
          <option value="B">Blue</option>
        </select>
      </div>
      ${sliderField("ht-sh", "黑场裁切 (Shadows)", 0.0, 0.5, 0.002, 0.0, (v) => v.toFixed(3))}
      ${sliderField("ht-mt", "中间调 MTF (Midtones)", 0.005, 0.995, 0.005, 0.25, (v) => v.toFixed(3))}
      ${sliderField("ht-hi", "白场 (Highlights)", 0.5, 1.0, 0.005, 1.0, (v) => v.toFixed(3))}
      <div class="action-bar">
        <button id="btn-ht-from-stf" class="btn btn-cyan">导入当前 STF 参数</button>
        <button id="btn-run-ht" class="btn btn-amber">应用直方图变换</button>
      </div>`;
    bindSliderReadout("ht-sh", (v) => v.toFixed(3));
    bindSliderReadout("ht-mt", (v) => v.toFixed(3));
    bindSliderReadout("ht-hi", (v) => v.toFixed(3));
    document.getElementById("btn-ht-from-stf").addEventListener("click", () => {
      if (!doc || !doc.stf_params) return;
      const sh = doc.stf_params.shadows[0] || 0;
      const mt = doc.stf_params.midtones[0] || 0.5;
      const hi = doc.stf_params.highlights[0] || 1;
      document.getElementById("ht-sh").value = sh;
      document.getElementById("ht-mt").value = mt;
      document.getElementById("ht-hi").value = hi;
      document.getElementById("ht-sh-val").textContent = sh.toFixed(3);
      document.getElementById("ht-mt-val").textContent = mt.toFixed(3);
      document.getElementById("ht-hi-val").textContent = hi.toFixed(3);
    });
    document.getElementById("btn-run-ht").addEventListener("click", (e) => {
      execProcess(e.target, "histogram", {
        doc_id: doc?.id,
        channel: document.getElementById("ht-ch").value,
        shadows: parseFloat(document.getElementById("ht-sh").value),
        midtones: parseFloat(document.getElementById("ht-mt").value),
        highlights: parseFloat(document.getElementById("ht-hi").value),
      });
    });
    return;
  }

  if (pid === "curves") {
    body.innerHTML = `
      <div class="param-row">
        <label>曲线通道</label>
        <select id="curves-ch">
          <option value="RGB">RGB / K</option>
          <option value="L">Luminance (保色亮度)</option>
          <option value="S">Saturation (饱和度)</option>
          <option value="R">Red</option>
          <option value="G">Green</option>
          <option value="B">Blue</option>
        </select>
      </div>
      <div class="curves-canvas-wrap">
        <canvas id="curves-canvas" width="292" height="210"></canvas>
      </div>
      <div class="preset-row">
        <button id="btn-curve-s" class="mini-btn">S 对比度</button>
        <button id="btn-curve-lift" class="mini-btn">暗部提亮</button>
        <button id="btn-curve-reset" class="mini-btn">重置线性</button>
      </div>
      <div class="action-bar">
        <button id="btn-run-curves" class="btn btn-amber">应用曲线</button>
      </div>
      <span class="muted">单击空白加点，双击删除非端点。</span>`;
    curvesEditor = new CurvesEditor(document.getElementById("curves-canvas"));
    document.getElementById("btn-curve-s").addEventListener("click", () => curvesEditor.setPreset("s_curve"));
    document.getElementById("btn-curve-lift").addEventListener("click", () => curvesEditor.setPreset("lift_mid"));
    document.getElementById("btn-curve-reset").addEventListener("click", () => curvesEditor.reset());
    document.getElementById("btn-run-curves").addEventListener("click", (e) => {
      execProcess(e.target, "curves", {
        doc_id: doc?.id,
        channel: document.getElementById("curves-ch").value,
        points: curvesEditor.points,
      });
    });
    return;
  }

  if (pid === "arcsinh") {
    body.innerHTML = `
      ${sliderField("as-factor", "拉伸系数 (Stretch Factor)", 1, 200, 1, 25)}
      ${sliderField("as-bp", "黑点裁切 (Black Point)", 0.0, 0.2, 0.002, 0.0, (v) => v.toFixed(3))}
      <div class="checkbox-row">
        <label><input id="as-lum" type="checkbox" checked /> Rec.709 人眼亮度加权</label>
      </div>
      <div class="action-bar">
        <button id="btn-run-as" class="btn btn-amber">应用 Arcsinh 拉伸</button>
      </div>`;
    bindSliderReadout("as-factor");
    bindSliderReadout("as-bp", (v) => v.toFixed(3));
    document.getElementById("btn-run-as").addEventListener("click", (e) => {
      execProcess(e.target, "arcsinh", {
        doc_id: doc?.id,
        stretch_factor: parseFloat(document.getElementById("as-factor").value),
        black_point: parseFloat(document.getElementById("as-bp").value),
        human_luminance: document.getElementById("as-lum").checked,
      });
    });
    return;
  }

  if (pid === "ghs") {
    body.innerHTML = `
      ${sliderField("ghs-d", "拉伸强度 D", 0.0, 10.0, 0.1, 2.5, (v) => v.toFixed(1))}
      ${sliderField("ghs-b", "局部聚焦 b (Local Intensity)", -0.8, 8.0, 0.1, 1.2, (v) => v.toFixed(1))}
      ${sliderField("ghs-sp", "对称枢轴 SP (Symmetry Point)", 0.0, 0.8, 0.005, 0.05, (v) => v.toFixed(3))}
      ${sliderField("ghs-lp", "暗部保护 LP", 0.0, 0.5, 0.005, 0.0, (v) => v.toFixed(3))}
      ${sliderField("ghs-hp", "高光保护 HP", 0.5, 1.0, 0.01, 1.0, (v) => v.toFixed(2))}
      <div class="action-bar">
        <button id="btn-run-ghs" class="btn btn-amber">应用 GHS 拉伸</button>
      </div>`;
    bindSliderReadout("ghs-d", (v) => v.toFixed(1));
    bindSliderReadout("ghs-b", (v) => v.toFixed(1));
    bindSliderReadout("ghs-sp", (v) => v.toFixed(3));
    bindSliderReadout("ghs-lp", (v) => v.toFixed(3));
    bindSliderReadout("ghs-hp", (v) => v.toFixed(2));
    document.getElementById("btn-run-ghs").addEventListener("click", (e) => {
      execProcess(e.target, "ghs", {
        doc_id: doc?.id,
        D: parseFloat(document.getElementById("ghs-d").value),
        b: parseFloat(document.getElementById("ghs-b").value),
        SP: parseFloat(document.getElementById("ghs-sp").value),
        LP: parseFloat(document.getElementById("ghs-lp").value),
        HP: parseFloat(document.getElementById("ghs-hp").value),
      });
    });
    return;
  }

  if (pid === "hdrmt") {
    body.innerHTML = `
      ${sliderField("hdr-layers", "小波层数 (Layers)", 3, 8, 1, 6)}
      ${sliderField("hdr-iters", "迭代次数", 1, 4, 1, 1)}
      ${sliderField("hdr-amt", "融合强度", 0.1, 1.0, 0.05, 0.65, (v) => v.toFixed(2))}
      <div class="checkbox-row">
        <label><input id="hdr-lum" type="checkbox" checked /> 仅作用于亮度 (保护色彩)</label>
      </div>
      <div class="action-bar">
        <button id="btn-run-hdr" class="btn btn-amber">应用 HDRMT</button>
      </div>`;
    bindSliderReadout("hdr-layers");
    bindSliderReadout("hdr-iters");
    bindSliderReadout("hdr-amt", (v) => v.toFixed(2));
    document.getElementById("btn-run-hdr").addEventListener("click", (e) => {
      execProcess(e.target, "hdrmt", {
        doc_id: doc?.id,
        n_layers: parseInt(document.getElementById("hdr-layers").value, 10),
        iterations: parseInt(document.getElementById("hdr-iters").value, 10),
        amount: parseFloat(document.getElementById("hdr-amt").value),
        lightness_only: document.getElementById("hdr-lum").checked,
      });
    });
    return;
  }

  if (pid === "lhe") {
    body.innerHTML = `
      ${sliderField("lhe-rad", "核半径 (px)", 16, 200, 8, 64)}
      ${sliderField("lhe-lim", "对比度限制", 1.1, 6.0, 0.1, 2.0, (v) => v.toFixed(1))}
      ${sliderField("lhe-amt", "混合比例", 0.05, 1.0, 0.05, 0.45, (v) => v.toFixed(2))}
      <div class="action-bar">
        <button id="btn-run-lhe" class="btn btn-amber">应用 LHE</button>
      </div>`;
    bindSliderReadout("lhe-rad");
    bindSliderReadout("lhe-lim", (v) => v.toFixed(1));
    bindSliderReadout("lhe-amt", (v) => v.toFixed(2));
    document.getElementById("btn-run-lhe").addEventListener("click", (e) => {
      execProcess(e.target, "lhe", {
        doc_id: doc?.id,
        kernel_radius: parseInt(document.getElementById("lhe-rad").value, 10),
        contrast_limit: parseFloat(document.getElementById("lhe-lim").value),
        amount: parseFloat(document.getElementById("lhe-amt").value),
      });
    });
    return;
  }

  if (pid === "pixelmath") {
    body.innerHTML = `
      <div class="preset-row">
        <button class="mini-btn pm-preset" data-expr="mtf(0.18, $T)">MTF 拉伸</button>
        <button class="mini-btn pm-preset" data-expr="~(~$T * ~$T)">Screen 提亮</button>
        <button class="mini-btn pm-preset" data-expr="iif($T > med($T), $T * 1.15, $T * 0.9)">条件增强</button>
      </div>
      <div class="checkbox-row">
        <label><input id="pm-single" type="checkbox" checked /> 使用统一 RGB/K 表达式</label>
      </div>
      <span class="muted">$T 为当前图像。</span>
      <div id="pm-single-wrap" class="param-row">
        <label for="pm-expr-rgb">RGB / K 表达式</label>
        <textarea id="pm-expr-rgb" class="code-input">$T</textarea>
      </div>
      <div id="pm-split-wrap" class="hidden" style="display:flex;flex-direction:column;gap:6px;">
        <div class="param-row"><label>R</label><input id="pm-expr-r" class="mono" type="text" value="$T[0]" /></div>
        <div class="param-row"><label>G</label><input id="pm-expr-g" class="mono" type="text" value="$T[1]" /></div>
        <div class="param-row"><label>B</label><input id="pm-expr-b" class="mono" type="text" value="$T[2]" /></div>
      </div>
      <div class="checkbox-row">
        <label><input id="pm-new" type="checkbox" /> 输出为新图像文档</label>
      </div>
      <div class="action-bar">
        <button id="btn-run-pm" class="btn btn-amber">执行 PixelMath</button>
      </div>`;
    const singleChk = document.getElementById("pm-single");
    singleChk.addEventListener("change", () => {
      document.getElementById("pm-single-wrap").classList.toggle("hidden", !singleChk.checked);
      document.getElementById("pm-split-wrap").classList.toggle("hidden", singleChk.checked);
    });
    body.querySelectorAll(".pm-preset").forEach((b) => {
      b.addEventListener("click", () => {
        document.getElementById("pm-expr-rgb").value = b.dataset.expr;
      });
    });
    document.getElementById("btn-run-pm").addEventListener("click", (e) => {
      execProcess(e.target, "pixelmath", {
        doc_id: doc?.id,
        use_single: singleChk.checked,
        expr_rgb: document.getElementById("pm-expr-rgb").value,
        expr_r: document.getElementById("pm-expr-r").value,
        expr_g: document.getElementById("pm-expr-g").value,
        expr_b: document.getElementById("pm-expr-b").value,
        create_new: document.getElementById("pm-new").checked,
      });
    });
    return;
  }

  if (pid === "astrometry") {
    const sum = store.astrometrySummary || { messier: 110, caldwell_ngc: 65, sharpless: 35, barnard: 25, photometric_stars: 165 };
    const catOpts = [
      `<option value="">自动 / 四星盲解或 FITS 头</option>`,
      ...astrometryCatalog.map(
        (o) => `<option value="${o.id}">${o.id} — ${o.cn_name} (${o.type})</option>`
      ),
    ].join("");
    const wcsHeaderRa = doc?.header?.CRVAL1 ? `${Number(doc.header.CRVAL1).toFixed(4)}°` : "未解算";
    const wcsHeaderDec = doc?.header?.CRVAL2 ? `${Number(doc.header.CRVAL2).toFixed(4)}°` : "未解算";
    const autoFocal = doc?.exif?.focal_mm ?? doc?.header?.FOCALLEN ?? 400;
    const autoPixel = doc?.exif?.pixel_pitch_um ?? doc?.exif?.pixel_um ?? doc?.header?.XPIXSZ ?? 3.76;
    const hasExifOptics = Boolean(doc?.exif?.focal_mm || doc?.header?.FOCALLEN);
    const layerDefs = [
      ["messier", `Messier (${sum.messier})`],
      ["caldwell_ngc", `Caldwell/NGC (${sum.caldwell_ngc})`],
      ["sharpless", `Sharpless Sh2 (${sum.sharpless})`],
      ["barnard", `暗星云 B/LDN (${sum.barnard})`],
      ["custom", "自定义 CSV/SQLite 星表"],
      ["stars", `光度星表 (${sum.photometric_stars})`],
      ["grid", "RA/Dec 天球网格"],
      ["compass", "N-E 指北针与比例尺"],
    ];
    body.innerHTML = `
      <div id="ast-db-stats" class="mono muted" style="font-size:11px;">正在读取本地 SQLite 星表统计...</div>
      <div class="param-row">
        <label>当前图像天球中心 (CRVAL1/2 · ${doc?.header?.CTYPE1 || "TAN"})</label>
        <div class="mono muted">RA: ${wcsHeaderRa} · Dec: ${wcsHeaderDec}</div>
      </div>
      <div class="param-row">
        <label>目标天体（可选）</label>
        <select id="ast-object-hint">${catOpts}</select>
      </div>
      ${hasExifOptics ? `<div class="mono" style="font-size:10.5px;color:var(--accent-green);">已从图像读取焦距信息</div>` : ""}
      <div class="param-row-2">
        <div><label>镜头/望远镜焦距 (mm)</label><input id="ast-focal" type="number" step="1" value="${autoFocal}" /></div>
        <div><label>像元尺寸 (μm)</label><input id="ast-pixel" type="number" step="0.01" value="${autoPixel}" /></div>
      </div>
      <div class="param-row-2">
        <div><label>手动 RA (° 可选)</label><input id="ast-ra" type="number" step="0.01" placeholder="留空自动" /></div>
        <div><label>手动 Dec (° 可选)</label><input id="ast-dec" type="number" step="0.01" placeholder="留空自动" /></div>
      </div>
      <div class="checkbox-row">
        <label><input id="ast-blind" type="checkbox" /> 优先四星盲解 (Quad-Hash)</label>
        <label><input id="ast-sip" type="checkbox" /> 拟合 TAN-SIP 镜头畸变</label>
      </div>
      <div class="action-bar">
        <button id="btn-run-solve" class="btn btn-amber">求解 WCS 并开启星图</button>
      </div>
      <hr style="border:none;border-top:1px solid var(--border-hair);width:100%" />
      <div class="param-row">
        <label>导入自定义 CSV 星表 (含 name,ra,dec,mag,bv 列)</label>
        <div style="display:flex;gap:4px;align-items:center;">
          <select id="ast-csv-kind" style="width:92px;"><option value="stars">恒星 Stars</option><option value="dso">深空 DSO</option></select>
          <input id="ast-csv-file" type="file" accept=".csv,.txt" style="flex:1;font-size:11px;" />
          <button id="btn-ast-csv-clear" class="mini-btn" title="清除自定义 CSV 条目">清空</button>
        </div>
      </div>
      <div class="param-row">
        <label>星表叠加图层过滤</label>
        <div class="checkbox-row" style="gap:6px 10px;">
          ${layerDefs
            .map(
              ([k, lbl]) =>
                `<label><input type="checkbox" class="ast-layer-chk" data-layer="${k}" ${store.wcsLayers[k] !== false ? "checked" : ""} /> ${lbl}</label>`
            )
            .join("")}
        </div>
      </div>
      <div class="checkbox-row"><label><input id="ast-nameplate" type="checkbox" /> 导出烧录图附加天文馆铭牌底框</label></div>
      <div class="action-bar">
        <button id="btn-gaia-query" class="btn btn-cyan">在线 Gaia 查询</button>
        <button id="btn-export-annotated" class="btn btn-subtle">导出烧录星图 PNG</button>
      </div>`;

    const refreshDbStats = async () => {
      try {
        const dbSt = await api.getCatalogDbStats();
        const el = document.getElementById("ast-db-stats");
        if (el) el.textContent = `SQLite: ${dbSt.total_stars} 星 / ${dbSt.total_dso} 深空天体 (${dbSt.size_kb} KB)`;
      } catch (_) {}
    };
    refreshDbStats();

    document.getElementById("ast-csv-file").addEventListener("change", async (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      try {
        const kind = document.getElementById("ast-csv-kind").value;
        const res = await api.importCatalogCsv(f, "custom", kind);
        await refreshDbStats();
        if (doc && store.wcsOverlay) {
          store.wcsAnnotations = await api.getAnnotations(doc.id, store.wcsLayers);
          viewport.draw();
        }
        showToast(`CSV 导入完成 (+${res.imported} 条, 跳过 ${res.skipped} 条)`);
      } catch (err) {
        showToast(err.message, "error");
      }
      e.target.value = "";
    });

    document.getElementById("btn-ast-csv-clear").addEventListener("click", async () => {
      try {
        const res = await api.clearCustomCatalog("custom");
        await refreshDbStats();
        showToast(`已清理自定义 CSV 星表 (-${res.deleted_stars} 星 / -${res.deleted_dso} DSO)`);
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    document.querySelectorAll(".ast-layer-chk").forEach((chk) => {
      chk.addEventListener("change", async () => {
        store.wcsLayers[chk.dataset.layer] = chk.checked;
        if (doc && store.wcsOverlay) {
          store.wcsAnnotations = await api.getAnnotations(doc.id, store.wcsLayers);
          viewport.draw();
        }
      });
    });

    document.getElementById("btn-gaia-query").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先打开或加载图像", "warn");
      const btn = e.target;
      btn.disabled = true;
      try {
        const res = await api.queryGaia(doc.id);
        await refreshDbStats();
        showToast(`星表检索完成 (${res.source}): 返回 ${res.count} 颗带色指数恒星`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });

    document.getElementById("btn-export-annotated").addEventListener("click", () => {
      if (!doc) return showToast("请先打开或加载图像", "warn");
      const np = Boolean(document.getElementById("ast-nameplate")?.checked);
      window.location.href = api.exportAnnotatedUrl(doc.id, store.wcsLayers, np);
      showToast(np ? "正在导出含天文馆铭牌与星图烧录的 PNG" : "正在导出含矢量星图烧录的 PNG 成片");
    });

    document.getElementById("btn-run-solve").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先打开或加载图像", "warn");
      const btn = e.target;
      btn.disabled = true;
      try {
        const raVal = document.getElementById("ast-ra").value.trim();
        const decVal = document.getElementById("ast-dec").value.trim();
        const isBlind = document.getElementById("ast-blind").checked;
        const hintVal = document.getElementById("ast-object-hint").value;
        const focalInput = parseFloat(document.getElementById("ast-focal").value);
        const pixelInput = parseFloat(document.getElementById("ast-pixel").value);
        const res = await api.solveAstrometry({
          doc_id: doc.id,
          object_hint: isBlind ? (hintVal || null) : (hintVal || doc.header?.OBJECT || "M42"),
          ra_deg: raVal === "" ? null : parseFloat(raVal),
          dec_deg: decVal === "" ? null : parseFloat(decVal),
          focal_mm: Number.isFinite(focalInput) && focalInput > 0 ? focalInput : null,
          pixel_um: Number.isFinite(pixelInput) && pixelInput > 0 ? pixelInput : null,
          blind: isBlind,
          fit_sip: document.getElementById("ast-sip").checked,
        });
        store.upsertDocument(res.document);
        store.wcsOverlay = true;
        store.wcsAnnotations = await api.getAnnotations(doc.id, store.wcsLayers);
        await refreshWorkspace(false);
        renderInspector();
        const count = store.wcsAnnotations?.objects?.length || 0;
        showToast(`WCS (${res.solve.solver_engine}) 完成 · ${res.solve.pixel_scale_arcsec}"/px · 标注 ${count} 天体`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });
    return;
  }

  if (pid === "clone_stamp") {
    const srcText = store.cloneSource
      ? `(${store.cloneSource.x}, ${store.cloneSource.y})`
      : "未设置 (请在画布 Shift+点击 取样)";
    body.innerHTML = `
      <div class="param-row">
        <label>当前克隆源点：<span id="clone-source-readout" class="mono muted">${srcText}</span></label>
        <div class="mono muted">已绘制笔触数：<span id="clone-stroke-count">${store.cloneStrokes.length}</span></div>
      </div>
      ${sliderField("cs-radius", "画笔半径 (px)", 4, 64, 1, store.cloneRadius)}
      ${sliderField("cs-opacity", "不透明度", 0.1, 1.0, 0.05, store.cloneOpacity, (v) => v.toFixed(2))}
      ${sliderField("cs-soft", "边缘羽化", 0.1, 1.0, 0.05, store.cloneSoftness, (v) => v.toFixed(2))}
      <div class="action-bar">
        <button id="btn-cs-pick" class="btn btn-cyan">${store.clonePickingSource ? "请在画布点击源点..." : "重设取样源点"}</button>
        <button id="btn-cs-undo-stroke" class="btn btn-subtle">撤销上笔</button>
        <button id="btn-cs-clear" class="btn btn-subtle">清空</button>
      </div>
      <div class="action-bar">
        <button id="btn-run-cs" class="btn btn-amber">应用 CloneStamp 修补</button>
      </div>`;
    bindSliderReadout("cs-radius");
    bindSliderReadout("cs-opacity", (v) => v.toFixed(2));
    bindSliderReadout("cs-soft", (v) => v.toFixed(2));
    document.getElementById("cs-radius").addEventListener("input", (e) => {
      store.cloneRadius = parseInt(e.target.value, 10);
      viewport.draw();
    });
    document.getElementById("cs-opacity").addEventListener("input", (e) => {
      store.cloneOpacity = parseFloat(e.target.value);
    });
    document.getElementById("cs-soft").addEventListener("input", (e) => {
      store.cloneSoftness = parseFloat(e.target.value);
    });
    document.getElementById("btn-cs-pick").addEventListener("click", () => {
      store.clonePickingSource = true;
      renderInspector();
    });
    document.getElementById("btn-cs-undo-stroke").addEventListener("click", () => {
      store.cloneStrokes.pop();
      document.getElementById("clone-stroke-count").textContent = String(store.cloneStrokes.length);
      viewport.draw();
    });
    document.getElementById("btn-cs-clear").addEventListener("click", () => {
      store.cloneStrokes = [];
      document.getElementById("clone-stroke-count").textContent = "0";
      viewport.draw();
    });
    document.getElementById("btn-run-cs").addEventListener("click", (e) => {
      if (!store.cloneStrokes.length) {
        return showToast("请先在画布 Shift+点击 取样后涂抹目标区域", "warn");
      }
      const strokes = [...store.cloneStrokes];
      execProcess(e.target, "clone-stamp", { doc_id: doc?.id, strokes }, () => {
        store.cloneStrokes = [];
      });
    });
    return;
  }

  if (pid === "mask") {
    body.innerHTML = `
      <div class="param-row">
        <label>生成蒙版类型</label>
        <select id="mask-mode">
          <option value="star">StarMask (小波星点蒙版)</option>
          <option value="range">RangeSelection (亮度范围蒙版)</option>
          <option value="color">ColorMask (色相选区蒙版)</option>
          <option value="sky_ground">SkyGround (天地/树冠遮罩)</option>
          <option value="game">GAME 几何椭圆蒙版</option>
          <option value="luminance">Luminance (亮度蒙版)</option>
        </select>
      </div>
      <div id="mask-star-opts">
        ${sliderField("mk-sigma", "星点检测阈值 (σ)", 1.5, 8.0, 0.5, 4.0, (v) => v.toFixed(1))}
        ${sliderField("mk-dilate", "膨胀半径 (px)", 0, 5, 1, 2)}
        ${sliderField("mk-blur", "羽化平滑 (σ)", 0.5, 6.0, 0.5, 2.0, (v) => v.toFixed(1))}
      </div>
      <div id="mask-range-opts" class="hidden">
        ${sliderField("mk-low", "亮度下限", 0.0, 0.9, 0.02, 0.2, (v) => v.toFixed(2))}
        ${sliderField("mk-high", "亮度上限", 0.1, 1.0, 0.02, 1.0, (v) => v.toFixed(2))}
        ${sliderField("mk-fuzz", "过渡羽化", 0.02, 0.4, 0.02, 0.1, (v) => v.toFixed(2))}
      </div>
      <div id="mask-color-opts" class="hidden">
        <div class="param-row">
          <label>目标色相预设</label>
          <select id="mk-hue-preset">
            <option value="red_ha">Ha 氢α 红 (0°)</option>
            <option value="red_ha_diffuse">Ha 弥散红区 (防误染暖金)</option>
            <option value="gold_sii">SII / 琥珀金 (35°)</option>
            <option value="green">绿色通道 (120°)</option>
            <option value="cyan_oiii">OIII 青蓝 (195°)</option>
            <option value="blue">纯蓝 (235°)</option>
            <option value="magenta">品红 (305°)</option>
            <option value="custom">自定义色相角</option>
          </select>
        </div>
        ${sliderField("mk-hue-center", "中心色相角 (°)", 0, 360, 5, 0)}
        ${sliderField("mk-hue-width", "色相容差宽度 (°)", 10, 120, 5, 35)}
        ${sliderField("mk-min-sat", "最低饱和度门限", 0.02, 0.6, 0.02, 0.12, (v) => v.toFixed(2))}
      </div>
      <div id="mask-sky-opts" class="hidden">
        <div class="param-row">
          <label>作用区域</label>
          <select id="mk-sky-target">
            <option value="sky">天空区域 (保护地景)</option>
            <option value="ground">地景森林 (保护星空)</option>
          </select>
        </div>
        ${sliderField("mk-sky-feather", "地平线羽化 (px)", 2, 48, 2, 12, (v) => `${Math.round(v)} px`)}
        ${sliderField("mk-sky-bias", "地平线偏移", -0.25, 0.25, 0.02, 0.0, (v) => v.toFixed(2))}
        <div class="checkbox-row">
          <label><input id="mk-sky-refine" type="checkbox" checked /> sRGB 树冠精细抠图</label>
        </div>
      </div>
      <div id="mask-game-opts" class="hidden">
        <div class="param-row">
          <label>GAME 渐变模式</label>
          <select id="mk-game-mode">
            <option value="gradient">平滑高斯渐变 (Gradient)</option>
            <option value="binary">边界羽化二值 (Binary)</option>
            <option value="brightness">联合图像亮度调制 (Brightness)</option>
          </select>
        </div>
        ${sliderField("mk-game-angle", "椭圆倾角 (°)", -90, 90, 5, store.gameAngle || 0)}
        ${sliderField("mk-game-feather", "边缘羽化系数", 0.05, 0.9, 0.05, store.gameFeather || 0.35, (v) => v.toFixed(2))}
        <div class="action-bar">
          <button id="btn-game-toggle" class="btn btn-cyan">${store.gameMode ? "停止画布绘制" : "开启画布拖拽椭圆"}</button>
          <button id="btn-game-clear" class="btn btn-subtle">清除椭圆</button>
          <span class="mono muted">已绘 <span id="mk-game-count">${store.gameEllipses.length}</span></span>
        </div>
      </div>
      <div class="action-bar">
        <button id="btn-create-mask" class="btn btn-amber">生成并绑定蒙版</button>
      </div>
      <hr style="border:none;border-top:1px solid var(--border-hair);width:100%" />
      <div class="param-row">
        <label>当前图像绑定状态：${doc && doc.has_active_mask ? "已绑定" : "未绑定"}</label>
      </div>
      <div class="action-bar">
        <button id="btn-invert-mask" class="btn btn-cyan" ${!doc || !doc.has_active_mask ? "disabled" : ""}>反转蒙版 (${doc && doc.mask_inverted ? "已反转" : "正常"})</button>
        <button id="btn-detach-mask" class="btn btn-subtle" ${!doc || !doc.has_active_mask ? "disabled" : ""}>解除蒙版</button>
      </div>`;
    bindSliderReadout("mk-sigma", (v) => v.toFixed(1));
    bindSliderReadout("mk-dilate");
    bindSliderReadout("mk-blur", (v) => v.toFixed(1));
    bindSliderReadout("mk-low", (v) => v.toFixed(2));
    bindSliderReadout("mk-high", (v) => v.toFixed(2));
    bindSliderReadout("mk-fuzz", (v) => v.toFixed(2));
    bindSliderReadout("mk-hue-center");
    bindSliderReadout("mk-hue-width");
    bindSliderReadout("mk-min-sat", (v) => v.toFixed(2));
    bindSliderReadout("mk-game-angle");
    bindSliderReadout("mk-game-feather", (v) => v.toFixed(2));
    bindSliderReadout("mk-sky-feather", (v) => `${Math.round(v)} px`);
    bindSliderReadout("mk-sky-bias", (v) => v.toFixed(2));
    document.getElementById("mk-game-angle")?.addEventListener("input", (e) => {
      store.gameAngle = parseFloat(e.target.value);
    });
    document.getElementById("mk-game-feather")?.addEventListener("input", (e) => {
      store.gameFeather = parseFloat(e.target.value);
    });
    const modeSel = document.getElementById("mask-mode");
    modeSel.addEventListener("change", () => {
      document.getElementById("mask-star-opts").classList.toggle("hidden", modeSel.value !== "star");
      document.getElementById("mask-range-opts").classList.toggle("hidden", modeSel.value !== "range");
      document.getElementById("mask-color-opts").classList.toggle("hidden", modeSel.value !== "color");
      document.getElementById("mask-sky-opts").classList.toggle("hidden", modeSel.value !== "sky_ground");
      document.getElementById("mask-game-opts").classList.toggle("hidden", modeSel.value !== "game");
      store.gameMode = modeSel.value === "game";
      updateTopbarControls();
      const tBtn = document.getElementById("btn-game-toggle");
      if (tBtn) tBtn.textContent = store.gameMode ? "停止画布绘制" : "开启画布拖拽椭圆";
      viewport.draw();
    });
    document.getElementById("btn-game-toggle")?.addEventListener("click", (e) => {
      store.gameMode = !store.gameMode;
      e.target.textContent = store.gameMode ? "停止画布绘制" : "开启画布拖拽椭圆";
      updateTopbarControls();
    });
    document.getElementById("btn-game-clear")?.addEventListener("click", () => {
      store.gameEllipses = [];
      const cnt = document.getElementById("mk-game-count");
      if (cnt) cnt.textContent = "0";
      viewport.draw();
    });
    document.getElementById("btn-create-mask").addEventListener("click", (e) => {
      const ellipsesPayload =
        modeSel.value === "game" && store.gameEllipses.length > 0
          ? store.gameEllipses
          : modeSel.value === "game"
            ? [{ cx: 0.5, cy: 0.5, rx: 0.28, ry: 0.22, angle_deg: store.gameAngle || 0, feather: store.gameFeather || 0.35 }]
            : null;
      execProcess(e.target, "mask/create", {
        doc_id: doc?.id,
        mode: modeSel.value,
        threshold_sigma: parseFloat(document.getElementById("mk-sigma").value),
        dilate_radius: parseInt(document.getElementById("mk-dilate").value, 10),
        blur_sigma: parseFloat(document.getElementById("mk-blur").value),
        low: parseFloat(document.getElementById("mk-low").value),
        high: parseFloat(document.getElementById("mk-high").value),
        fuzziness: parseFloat(document.getElementById("mk-fuzz").value),
        hue_preset: document.getElementById("mk-hue-preset").value,
        hue_center: parseFloat(document.getElementById("mk-hue-center").value),
        hue_width: parseFloat(document.getElementById("mk-hue-width").value),
        min_sat: parseFloat(document.getElementById("mk-min-sat").value),
        sky_target: document.getElementById("mk-sky-target")?.value || "sky",
        feather_px: parseFloat(document.getElementById("mk-sky-feather")?.value || 12),
        horizon_bias: parseFloat(document.getElementById("mk-sky-bias")?.value || 0),
        refine_treeline: Boolean(document.getElementById("mk-sky-refine")?.checked),
        game_mode: document.getElementById("mk-game-mode")?.value || "gradient",
        ellipses: ellipsesPayload,
        auto_attach: true,
      }, () => {
        store.gameMode = false;
      });
    });
    document.getElementById("btn-invert-mask")?.addEventListener("click", async (e) => {
      if (!doc || !doc.has_active_mask) return;
      if (doc.mask_spec) {
        const res = await api.attachLocalMask(doc.id, doc.mask_spec, !doc.mask_inverted, doc.mask_show_overlay, true);
        store.upsertDocument(res.document);
        await refreshWorkspace(false);
        renderInspector();
      } else if (doc.mask_doc_id) {
        execProcess(e.target, "mask/attach", {
          doc_id: doc.id,
          mask_doc_id: doc.mask_doc_id,
          enabled: true,
          inverted: !doc.mask_inverted,
          show_overlay: doc.mask_show_overlay,
        });
      }
    });
    document.getElementById("btn-detach-mask")?.addEventListener("click", (e) => {
      if (!doc) return;
      execProcess(e.target, "mask/detach", { doc_id: doc.id });
    });
    return;
  }

  if (pid === "mlt") {
    const defaults = [
      { sigma: 3.0, amount: 0.75, bias: 0.0 },
      { sigma: 2.0, amount: 0.5, bias: 0.0 },
      { sigma: 1.2, amount: 0.3, bias: 0.05 },
      { sigma: 0.6, amount: 0.15, bias: 0.05 },
    ];
    body.innerHTML = `
      ${defaults
        .map(
          (l, idx) => `
        <div class="layer-card">
          <div class="param-header">
            <strong>尺度层 ${idx + 1} (${1 << idx} px)</strong>
            <label><input id="mlt-en-${idx}" type="checkbox" checked /> 启用</label>
          </div>
          <div class="param-row-2">
            <div><label>阈值 σ</label><input id="mlt-s-${idx}" type="number" step="0.2" value="${l.sigma}" /></div>
            <div><label>降噪强度</label><input id="mlt-a-${idx}" type="number" step="0.05" min="0" max="1" value="${l.amount}" /></div>
          </div>
        </div>`
        )
        .join("")}
      <div class="action-bar">
        <button id="btn-run-mlt" class="btn btn-amber">应用 MLT 小波降噪</button>
      </div>`;
    document.getElementById("btn-run-mlt").addEventListener("click", (e) => {
      const layers = defaults.map((d, idx) => ({
        enabled: document.getElementById(`mlt-en-${idx}`).checked,
        sigma: parseFloat(document.getElementById(`mlt-s-${idx}`).value),
        amount: parseFloat(document.getElementById(`mlt-a-${idx}`).value),
        bias: d.bias,
      }));
      execProcess(e.target, "mlt", { doc_id: doc?.id, layers });
    });
    return;
  }

  if (pid === "deconv") {
    body.innerHTML = `
      ${sliderField("dc-sigma", "PSF 高斯半径 (σ)", 0.5, 3.5, 0.1, 1.4, (v) => v.toFixed(1))}
      ${sliderField("dc-iters", "RL 迭代次数", 2, 30, 1, 10)}
      ${sliderField("dc-dering", "防振铃抑制 (Deringing)", 0.0, 0.08, 0.005, 0.01, (v) => v.toFixed(3))}
      <div class="checkbox-row">
        <label><input id="dc-lum" type="checkbox" checked /> 仅在亮度通道锐化</label>
      </div>
      <div class="action-bar">
        <button id="btn-run-dc" class="btn btn-amber">应用反卷积锐化</button>
      </div>`;
    bindSliderReadout("dc-sigma", (v) => v.toFixed(1));
    bindSliderReadout("dc-iters");
    bindSliderReadout("dc-dering", (v) => v.toFixed(3));
    document.getElementById("btn-run-dc").addEventListener("click", (e) => {
      execProcess(e.target, "deconvolution", {
        doc_id: doc?.id,
        psf_sigma: parseFloat(document.getElementById("dc-sigma").value),
        iterations: parseInt(document.getElementById("dc-iters").value, 10),
        deringing: parseFloat(document.getElementById("dc-dering").value),
        luminance_only: document.getElementById("dc-lum").checked,
      });
    });
    return;
  }

  if (pid === "star_reduce") {
    body.innerHTML = `
      ${sliderField("sr-str", "缩星混合强度", 0.05, 1.0, 0.05, 0.45, (v) => v.toFixed(2))}
      ${sliderField("sr-rad", "腐蚀核半径 (px)", 1, 5, 1, 2)}
      ${sliderField("sr-sig", "星点检测阈值 (σ)", 2.0, 8.0, 0.5, 4.0, (v) => v.toFixed(1))}
      <div class="action-bar">
        <button id="btn-run-sr" class="btn btn-amber">应用缩星</button>
      </div>`;
    bindSliderReadout("sr-str", (v) => v.toFixed(2));
    bindSliderReadout("sr-rad");
    bindSliderReadout("sr-sig", (v) => v.toFixed(1));
    document.getElementById("btn-run-sr").addEventListener("click", (e) => {
      execProcess(e.target, "star-reduction", {
        doc_id: doc?.id,
        strength: parseFloat(document.getElementById("sr-str").value),
        radius: parseInt(document.getElementById("sr-rad").value, 10),
        threshold_sigma: parseFloat(document.getElementById("sr-sig").value),
      });
    });
    return;
  }

  if (pid === "hdr_comp") {
    const docChecks = store.documents.length
      ? store.documents.map((d) => `<label><input class="hdr-doc-chk" type="checkbox" value="${d.id}" checked /> ${d.name} (${d.width}×${d.height})</label>`).join("")
      : `<div class="empty-hint">请打开长曝光和短曝光图像。</div>`;
    body.innerHTML = `
      <div class="param-row"><label>勾选参与融合的不同曝光文档 (≥2 帧)</label><div style="display:flex;flex-direction:column;gap:4px;">${docChecks}</div></div>
      ${sliderField("hdr-comp-thr", "过曝替换门限", 0.50, 0.95, 0.02, 0.80, (v) => v.toFixed(2))}
      ${sliderField("hdr-comp-sm", "过渡掩膜羽化 (σ)", 1.0, 10.0, 0.5, 3.0, (v) => v.toFixed(1))}
      <div class="action-bar">
        <button id="btn-demo-hdr" class="btn btn-cyan">生成 M42 长/短曝光演示并融合</button>
        <button id="btn-run-hdr-comp" class="btn btn-amber">执行 HDR 线性融合</button>
      </div>`;
    bindSliderReadout("hdr-comp-thr", (v) => v.toFixed(2));
    bindSliderReadout("hdr-comp-sm", (v) => v.toFixed(1));
    document.getElementById("btn-demo-hdr").addEventListener("click", async (e) => {
      e.target.disabled = true;
      try {
        const res = await api.hdrDemo();
        for (const s of res.source_docs || []) store.upsertDocument(s);
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        renderInspector();
        showToast(`HDRComposition 演示完成 · 动态范围增益 ${res.hdr_info.dynamic_range_gain}x`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    document.getElementById("btn-run-hdr-comp").addEventListener("click", async (e) => {
      const ids = Array.from(document.querySelectorAll(".hdr-doc-chk:checked")).map((c) => c.value);
      if (ids.length < 2) return showToast("请至少勾选 2 个图像文档", "warn");
      e.target.disabled = true;
      try {
        const res = await api.hdrCompose({
          doc_ids: ids,
          binarizing_threshold: parseFloat(document.getElementById("hdr-comp-thr").value),
          mask_smoothness: parseFloat(document.getElementById("hdr-comp-sm").value),
        });
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        showToast(`HDRComposition 完成 · 增益 ${res.hdr_info.dynamic_range_gain}x`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "lucky_imaging") {
    body.innerHTML = `
      <div class="param-row">
        <label>上传行星录像 (.SER / .AVI / .MP4) 或多张连拍帧</label>
        <input id="lucky-files" type="file" multiple accept=".ser,.avi,.mp4,.mov,.fit,.fits,.fts,.tif,.tiff,.png,.arw,.cr3,.nef,.dng" />
      </div>
      ${sliderField("lucky-keep", "挑选最清晰帧比例 (Top %)", 0.10, 0.90, 0.05, 0.30, (v) => `${Math.round(v * 100)}%`)}
      ${sliderField("lucky-ap", "局部对齐网格尺寸 AP (px)", 24, 96, 8, 40, (v) => `${Math.round(v)} px`)}
      ${sliderField("lucky-denoise", "首层小波抑噪阈值 (σ)", 0.0, 2.0, 0.05, 0.65, (v) => v.toFixed(2))}
      <div class="checkbox-row"><label><input id="lucky-rgb" type="checkbox" checked /> 自动亚像素对齐 RGB 大气色散</label></div>
      <div class="action-bar">
        <button id="btn-demo-lucky" class="btn btn-cyan">运行 50 帧木星幸运成像演示</button>
        <button id="btn-run-lucky" class="btn btn-amber">开始 AP 叠加</button>
      </div>`;
    bindSliderReadout("lucky-keep", (v) => `${Math.round(v * 100)}%`);
    bindSliderReadout("lucky-ap", (v) => `${Math.round(v)} px`);
    bindSliderReadout("lucky-denoise", (v) => v.toFixed(2));
    document.getElementById("btn-demo-lucky").addEventListener("click", async (e) => {
      e.target.disabled = true;
      try {
        const keep = parseFloat(document.getElementById("lucky-keep").value);
        const ap = parseInt(document.getElementById("lucky-ap").value, 10);
        const res = await api.luckyStackDemo(keep, ap);
        if (res.single_comparison_doc) store.upsertDocument(res.single_comparison_doc);
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        showToast(`幸运成像演示完成 · AP=${res.lucky_info.ap_count} · 高频 MTF 增益 ${res.lucky_info.mtf_gain}×`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    document.getElementById("btn-run-lucky").addEventListener("click", async (e) => {
      const files = document.getElementById("lucky-files")?.files;
      if (!files || !files.length) return showToast("请选择 .SER 视频或多张高速连拍图像", "warn");
      const fd = new FormData();
      for (const f of files) fd.append("files", f);
      fd.append("keep_fraction", document.getElementById("lucky-keep").value);
      fd.append("ap_size", document.getElementById("lucky-ap").value);
      fd.append("denoise_sigma", document.getElementById("lucky-denoise").value);
      fd.append("rgb_align", document.getElementById("lucky-rgb").checked ? "true" : "false");
      e.target.disabled = true;
      try {
        const res = await api.luckyStackUpload(fd);
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        showToast(`幸运成像完成 · 精选 ${res.lucky_info.kept_frames}/${res.lucky_info.total_frames} 帧 · MTF ${res.lucky_info.mtf_gain}×`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "starscape_stack") {
    const docChecks = store.documents.length
      ? store.documents.map((d) => `<label><input class="ss-doc-chk" type="checkbox" value="${d.id}" checked /> ${d.name} (${d.width}×${d.height})</label>`).join("")
      : `<div class="empty-hint">暂无工作区图像</div>`;
    const docOpts = store.documents.length
      ? store.documents.map((d) => `<option value="${d.id}">${d.name} (${d.width}×${d.height})</option>`).join("")
      : `<option value="">暂无文档</option>`;
    body.innerHTML = `
      <div class="param-row">
        <label>上传三脚架固定机位星野序列帧 (≥2 张)</label>
        <input id="ss-files" type="file" multiple accept=".fit,.fits,.fts,.xisf,.tif,.tiff,.png,.arw,.cr3,.nef,.raf,.dng" />
      </div>
      <div class="param-row"><label>或勾选当前已打开序列帧</label><div style="display:flex;flex-direction:column;gap:4px;max-height:95px;overflow:auto;">${docChecks}</div></div>
      ${sliderField("ss-feather", "地平线羽化过渡宽度 (px)", 2, 48, 2, 12, (v) => `${Math.round(v)} px`)}
      ${sliderField("ss-bias", "地平线自动检测偏移", -0.25, 0.25, 0.02, 0.0, (v) => v.toFixed(2))}
      ${sliderField("ss-sigma", "Winsorized Sigma 飞机剔除", 1.8, 4.0, 0.2, 2.6, (v) => v.toFixed(1))}
      <div class="action-bar">
        <button id="btn-demo-starscape" class="btn btn-cyan">运行 10 帧银河山脊双栈演示</button>
        <button id="btn-run-starscape" class="btn btn-amber">执行星野双栈</button>
      </div>
      <hr style="border-color:rgba(255,255,255,0.1);margin:12px 0;" />
      <div style="font-size:12px;font-weight:600;margin-bottom:6px;">星野天地合成（树冠 sRGB 抠图 + 人物灯笼三帧）</div>
      <div class="param-row-2">
        <div><label>天空帧</label><select id="nc-sky-doc">${docOpts}</select></div>
        <div><label>前景/森林帧</label><select id="nc-ground-doc">${docOpts}</select></div>
      </div>
      <div class="param-row">
        <label>人物/灯笼补光帧（可选）</label>
        <select id="nc-subject-doc"><option value="">无（仅双帧天地合成）</option>${store.documents.length ? docOpts : ""}</select>
      </div>
      ${sliderField("nc-canopy-clamp", "树冠天光溢色单调钳位", 0.0, 1.0, 0.05, 0.85, (v) => v.toFixed(2))}
      ${sliderField("nc-forest-denoise", "暗部森林噪点清理", 0.0, 1.0, 0.05, 0.65, (v) => v.toFixed(2))}
      ${sliderField("nc-horizon-veil", "近地平线连续大气薄雾", 0.0, 0.40, 0.02, 0.12, (v) => v.toFixed(2))}
      ${sliderField("nc-pitch-offset", "竖直仰拍全景接片偏移 (px)", 0, 2400, 10, 0, (v) => `${Math.round(v)} px`)}
      <div class="param-row">
        <label>人物实景椭圆区域 cx,cy,rx,ry（留空仅下方 Lighten）</label>
        <input id="nc-subject-ellipse" type="text" placeholder="如 0.50,0.80,0.06,0.12 或点击画布拖拽" />
      </div>
      <div class="action-bar">
        <button id="btn-nc-pick-ellipse" type="button" class="btn btn-cyan">${store.gameMode ? "停止画布框选" : "画布拖拽框选人物"}</button>
        <button id="btn-nc-clear-ellipse" type="button" class="btn btn-subtle">清除</button>
        <button id="btn-run-nightscape-composite" class="btn btn-amber">执行天地合成</button>
      </div>`;
    bindSliderReadout("ss-feather", (v) => `${Math.round(v)} px`);
    bindSliderReadout("ss-bias", (v) => v.toFixed(2));
    bindSliderReadout("ss-sigma", (v) => v.toFixed(1));
    bindSliderReadout("nc-canopy-clamp", (v) => v.toFixed(2));
    bindSliderReadout("nc-forest-denoise", (v) => v.toFixed(2));
    bindSliderReadout("nc-horizon-veil", (v) => v.toFixed(2));
    bindSliderReadout("nc-pitch-offset", (v) => `${Math.round(v)} px`);
    if (store.documents.length >= 2) {
      document.getElementById("nc-ground-doc").selectedIndex = 1;
    }
    document.getElementById("btn-nc-pick-ellipse")?.addEventListener("click", (e) => {
      store.gameMode = !store.gameMode;
      if (store.gameMode) {
        store.gameEllipses = [];
        showToast("请在画布上按住左键拖拽框选人物区域");
      }
      e.target.textContent = store.gameMode ? "停止画布框选" : "画布拖拽框选人物";
      updateTopbarControls();
      viewport?.draw();
    });
    document.getElementById("btn-nc-clear-ellipse")?.addEventListener("click", () => {
      store.gameMode = false;
      store.gameEllipses = [];
      const inp = document.getElementById("nc-subject-ellipse");
      if (inp) inp.value = "";
      const pickBtn = document.getElementById("btn-nc-pick-ellipse");
      if (pickBtn) pickBtn.textContent = "画布拖拽框选人物";
      updateTopbarControls();
      viewport?.draw();
    });
    document.getElementById("btn-run-nightscape-composite").addEventListener("click", async (e) => {
      const skyId = document.getElementById("nc-sky-doc").value;
      const gndId = document.getElementById("nc-ground-doc").value;
      const subjId = document.getElementById("nc-subject-doc").value || null;
      if (!skyId || !gndId) return showToast("请先打开天空帧与地景帧文档", "warn");
      const rawEll = (document.getElementById("nc-subject-ellipse").value || "").trim();
      let subjectEllipse = null;
      if (rawEll) {
        const parts = rawEll.split(/[,，\s]+/).map(Number);
        if (parts.length !== 4 || parts.some((v) => !Number.isFinite(v))) {
          return showToast("人物椭圆格式应为 cx,cy,rx,ry，例如 0.50,0.80,0.06,0.12", "warn");
        }
        subjectEllipse = { cx: parts[0], cy: parts[1], rx: parts[2], ry: parts[3], feather: 0.25 };
      }
      e.target.disabled = true;
      try {
        const res = await api.nightscapeComposite({
          sky_doc_id: skyId,
          ground_doc_id: gndId,
          subject_doc_id: subjId,
          canopy_clamp: parseFloat(document.getElementById("nc-canopy-clamp").value),
          forest_denoise: parseFloat(document.getElementById("nc-forest-denoise").value),
          horizon_veil: parseFloat(document.getElementById("nc-horizon-veil").value),
          pitch_offset: parseInt(document.getElementById("nc-pitch-offset").value, 10),
          subject_ellipse: subjectEllipse,
        });
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        showToast(`天地合成完成 · 接片偏移 ${res.composite_info.effective_pitch_offset}px`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    document.getElementById("btn-demo-starscape").addEventListener("click", async (e) => {
      e.target.disabled = true;
      try {
        const res = await api.starscapeStackDemo();
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        showToast(`星野双栈演示完成 · 星空偏心率 ${res.dual_stack_info.sky_eccentricity}`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    document.getElementById("btn-run-starscape").addEventListener("click", async (e) => {
      const files = document.getElementById("ss-files")?.files;
      const feather = parseFloat(document.getElementById("ss-feather").value);
      const bias = parseFloat(document.getElementById("ss-bias").value);
      const sigma = parseFloat(document.getElementById("ss-sigma").value);
      e.target.disabled = true;
      try {
        let res;
        if (files && files.length >= 2) {
          const fd = new FormData();
          for (const f of files) fd.append("files", f);
          fd.append("feather_px", String(feather));
          fd.append("horizon_bias", String(bias));
          fd.append("sigma_clip", String(sigma));
          res = await api.starscapeStackUpload(fd);
        } else {
          const ids = Array.from(document.querySelectorAll(".ss-doc-chk:checked")).map((c) => c.value);
          if (ids.length < 2) return showToast("请上传至少 2 张星野帧或勾选 ≥2 个已打开文档", "warn");
          res = await api.starscapeStackDocs({ doc_ids: ids, feather_px: feather, horizon_bias: bias, sigma_clip: sigma });
        }
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        showToast(`星野双栈完成 · 偏心率 ${res.dual_stack_info.sky_eccentricity}`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "comet_align") {
    const docChecks = store.documents.length
      ? store.documents.map((d) => `<label><input class="comet-doc-chk" type="checkbox" value="${d.id}" /> ${d.name} (${d.width}×${d.height})</label>`).join("")
      : `<div class="empty-hint">请打开至少 3 帧彗星图像。</div>`;
    body.innerHTML = `
      <div class="param-row"><label>勾选时间序彗星帧 (≥3 帧)</label><div style="display:flex;flex-direction:column;gap:4px;">${docChecks}</div></div>
      <div class="param-row-2">
        <div><label>首帧彗核 X,Y (留空自动)</label><input id="comet-start" type="text" placeholder="如 92,145" /></div>
        <div><label>末帧彗核 X,Y (留空自动)</label><input id="comet-end" type="text" placeholder="如 156,109" /></div>
      </div>
      <div class="checkbox-row"><label><input id="comet-star-sub" type="checkbox" checked /> 对齐彗核时扣除静止背景星点防星轨拖尾</label></div>
      <div class="action-bar">
        <button id="btn-demo-comet" class="btn btn-cyan">运行 5 帧移动彗星演示</button>
        <button id="btn-run-comet" class="btn btn-amber">执行彗星分离叠加</button>
      </div>`;
    const parsePair = (txt) => {
      const m = (txt || "").trim().split(/[,，\s]+/);
      return m.length === 2 && Number.isFinite(Number(m[0])) && Number.isFinite(Number(m[1]))
        ? [Number(m[0]), Number(m[1])]
        : null;
    };
    document.getElementById("btn-demo-comet").addEventListener("click", async (e) => {
      e.target.disabled = true;
      try {
        const res = await api.cometDemo();
        store.upsertDocument(res.stars_doc);
        store.upsertDocument(res.comet_doc);
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        renderInspector();
        showToast(`彗星分离叠加完成：生成仅星点 / 仅彗星 / 无痕合成图`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    document.getElementById("btn-run-comet").addEventListener("click", async (e) => {
      const ids = Array.from(document.querySelectorAll(".comet-doc-chk:checked")).map((c) => c.value);
      if (ids.length < 3) return showToast("请至少勾选 3 个时间序列帧", "warn");
      e.target.disabled = true;
      try {
        const res = await api.cometAlign({
          doc_ids: ids,
          start_xy: parsePair(document.getElementById("comet-start").value),
          end_xy: parsePair(document.getElementById("comet-end").value),
          star_subtract: document.getElementById("comet-star-sub").checked,
        });
        store.upsertDocument(res.stars_doc);
        store.upsertDocument(res.comet_doc);
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        showToast("CometAlignment 叠加完成");
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "dynamic_align") {
    body.innerHTML = `
      <div class="param-row">
        <label>参考基准图像 (Reference)</label>
        <select id="dyn-ref-doc">${docSelectOptions(false)}</select>
      </div>
      <div class="param-row">
        <label>几何变换模型</label>
        <select id="dyn-mode">
          <option value="similarity">2D 相似变换 (旋转+等比缩放+平移)</option>
          <option value="affine">Affine 仿射变换 (含剪切)</option>
          <option value="homography">Homography 投影单应 (≥4点)</option>
          <option value="tps">2D TPS 非刚性样条微调</option>
        </select>
      </div>
      <div class="param-row">
        <label>控制点配对 (每行: 源x,源y -&gt; 目标x,目标y，至少 3 对)</label>
        <textarea id="dyn-points" class="code-input" rows="5">100,100 -> 108,96
220,100 -> 228,96
160,200 -> 168,196
220,200 -> 228,196</textarea>
      </div>
      <div class="action-bar">
        <button id="btn-run-dynalign" class="btn btn-amber">执行控制点配准</button>
      </div>`;
    document.getElementById("btn-run-dynalign").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先选择待配准目标图像", "warn");
      const refId = document.getElementById("dyn-ref-doc").value;
      const mode = document.getElementById("dyn-mode").value;
      const lines = document.getElementById("dyn-points").value.split(/\n+/).map((s) => s.trim()).filter(Boolean);
      const srcPts = [];
      const dstPts = [];
      for (const ln of lines) {
        const parts = ln.split(/->|=>/);
        if (parts.length !== 2) continue;
        const a = parts[0].split(/[,\s]+/).map(Number);
        const b = parts[1].split(/[,\s]+/).map(Number);
        if (a.length >= 2 && b.length >= 2 && a.every(Number.isFinite) && b.every(Number.isFinite)) {
          srcPts.push([a[0], a[1]]);
          dstPts.push([b[0], b[1]]);
        }
      }
      if (srcPts.length < 3) return showToast("至少需要 3 对有效控制点坐标", "warn");
      e.target.disabled = true;
      try {
        const res = await api.dynamicAlign({
          target_doc_id: doc.id,
          reference_doc_id: refId,
          src_points: srcPts,
          dst_points: dstPts,
          mode,
        });
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        showToast(`DynamicAlignment 完成 (${res.align_info.mode} · RMS=${res.align_info.rms_px}px)`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "star_align") {
    body.innerHTML = `
      <div class="param-row">
        <label>对齐目标参考图像 (Reference)</label>
        <select id="sa-ref-doc">${docSelectOptions(false)}</select>
      </div>
      <div class="checkbox-row"><label><input id="sa-tps" type="checkbox" /> 启用 2D TPS 非刚性边角畸变纠偏</label></div>
      <div class="action-bar">
        <button id="btn-run-staralign" class="btn btn-amber">执行跨通道配准</button>
      </div>`;
    document.getElementById("btn-run-staralign").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先选择待对齐目标文档", "warn");
      e.target.disabled = true;
      try {
        const res = await api.starAlign({
          target_doc_id: doc.id,
          reference_doc_id: document.getElementById("sa-ref-doc").value,
          distortion_correction: document.getElementById("sa-tps").checked,
        });
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        const inf = res.align_info;
        showToast(`StarAlignment 完成 · 匹配 ${inf.matched_stars} 星 (dx=${inf.dx.toFixed(2)}, dy=${inf.dy.toFixed(2)})`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "nsg") {
    body.innerHTML = `
      <div class="param-row">
        <label>测光与梯度参考图像 (Reference)</label>
        <select id="nsg-ref-doc">${docSelectOptions(false)}</select>
      </div>
      ${sliderField("nsg-grid", "平滑梯度采样网格", 2, 6, 1, 3)}
      <div class="action-bar">
        <button id="btn-run-nsg" class="btn btn-amber">执行 NSG 测光对齐</button>
      </div>`;
    bindSliderReadout("nsg-grid");
    document.getElementById("btn-run-nsg").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先选择待对齐文档", "warn");
      e.target.disabled = true;
      try {
        const res = await api.nsgNormalize({
          target_doc_id: doc.id,
          reference_doc_id: document.getElementById("nsg-ref-doc").value,
          grid_n: parseInt(document.getElementById("nsg-grid").value, 10),
        });
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        showToast(`NSG 对齐完成 · 匹配星点 ${res.nsg_info.matched_stars} · Scales=[${res.nsg_info.scales.join(",")}]`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "local_open") {
    const iconHtml = store.processIcons.length
      ? store.processIcons
          .map(
            (ic, idx) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:4px 6px;border:1px solid var(--border-hair);border-radius:4px;margin-top:4px;background:var(--bg-well);">
            <span class="mono" style="font-size:11px;">${ic.name} (${ic.steps.length}步)</span>
            <div style="display:flex;gap:4px;">
              <button class="mini-btn ic-apply" data-ic="${idx}">应用到当前图</button>
              <button class="mini-btn ic-del" data-ic="${idx}">×</button>
            </div>
          </div>`
          )
          .join("")
      : `<div class="empty-hint">暂无工艺图标</div>`;
    body.innerHTML = `
      <div id="accel-status-box" class="mono muted" style="font-size:11px;padding:6px 8px;border:1px solid var(--border-hair);border-radius:4px;background:var(--bg-well);">正在检测 Apple Silicon Numba / CoreML 引擎...</div>
      <div class="param-row">
        <label>本地图像绝对路径（FITS / XISF / TIFF / 26 种相机 RAW）</label>
        <div style="display:flex;gap:4px;">
          <input id="local-file-path" type="text" placeholder="/Users/.../DSC03315.ARW" style="flex:1;" />
          <button id="btn-pick-local-file" class="mini-btn" title="通过 macOS Finder 挑文件">📂 Finder</button>
        </div>
      </div>
      <div class="action-bar">
        <button id="btn-open-local-file" class="btn btn-cyan">直接从本地磁盘打开</button>
        <button id="btn-build-macos-app" class="btn btn-subtle">生成 AstroLab.app</button>
      </div>
      <hr style="border:none;border-top:1px solid var(--border-hair);width:100%" />
      <div class="param-row">
        <label>保存当前文档历史链为桌面工艺图标 (Process Icon)</label>
        <div style="display:flex;gap:6px;">
          <input id="pi-icon-name" type="text" placeholder="工艺名称（如：双窄带星云标准）" style="flex:1;" />
          <button id="btn-save-icon" class="btn btn-amber">保存图标</button>
        </div>
      </div>
      <div id="pi-icon-list">${iconHtml}</div>`;

    api.getAccelStatus()
      .then((acc) => {
        const el = document.getElementById("accel-status-box");
        if (el) {
          el.textContent = `Apple Silicon 加速: Numba ${acc.numba_threads} 线程 (${acc.kernels.length} 并行核) · CoreML: ${acc.coreml_available ? "就绪" : "CPU"} · 缓存图层: ${acc.cache?.cached_frames ?? 0}`;
        }
      })
      .catch(() => {});

    document.getElementById("btn-pick-local-file").addEventListener("click", async () => {
      try {
        const res = await api.pickLocalPath("file", "选择本地 FITS / XISF / TIFF / RAW 图像");
        if (res.path) document.getElementById("local-file-path").value = res.path;
        else if (res.supported === false) showToast("非 macOS 系统请手动输入本地路径", "warn");
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    document.getElementById("btn-build-macos-app").addEventListener("click", async (e) => {
      e.target.disabled = true;
      try {
        const res = await api.buildMacApp();
        showToast(`macOS 桌面应用已生成：${res.app_path}`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    document.getElementById("btn-open-local-file").addEventListener("click", async (e) => {
      const p = document.getElementById("local-file-path").value.trim();
      if (!p) return showToast("请输入本地文件路径", "warn");
      e.target.disabled = true;
      try {
        const res = await api.openLocalFile(p, store.rawImportMode);
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        renderInspector();
        showToast(`已从本地零上传打开: ${res.document.name}`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    document.getElementById("btn-save-icon").addEventListener("click", () => {
      if (!doc || doc.history_index <= 0) return showToast("当前图像尚无已执行步骤可保存", "warn");
      const name = document.getElementById("pi-icon-name").value.trim() || `${doc.name.split(".")[0]}_Icon`;
      const steps = doc.history
        .slice(1, doc.history_index + 1)
        .filter((h) => h.op && h.enabled)
        .map((h) => ({ op: h.op, label: h.label, params: h.params }));
      if (!steps.length) return showToast("未检测到可复用的标准化步骤", "warn");
      store.processIcons.push({ name, steps });
      localStorage.setItem("astrolab_process_icons_v65", JSON.stringify(store.processIcons));
      renderInspector();
      showToast(`已保存工艺图标「${name}」`);
    });
    body.querySelectorAll(".ic-apply").forEach((b) => {
      b.addEventListener("click", async () => {
        if (!doc) return showToast("请先选择目标图像", "warn");
        const ic = store.processIcons[parseInt(b.dataset.ic, 10)];
        if (!ic) return;
        b.disabled = true;
        try {
          const res = await api.runBatchApply([doc.id], ic.steps);
          for (const d of res.documents || []) store.upsertDocument(d);
          await refreshWorkspace(false);
          showToast(`已应用工艺图标「${ic.name}」`);
        } catch (err) {
          showToast(err.message, "error");
        } finally {
          b.disabled = false;
        }
      });
    });
    body.querySelectorAll(".ic-del").forEach((b) => {
      b.addEventListener("click", () => {
        store.processIcons.splice(parseInt(b.dataset.ic, 10), 1);
        localStorage.setItem("astrolab_process_icons_v65", JSON.stringify(store.processIcons));
        renderInspector();
      });
    });
    return;
  }

  if (pid === "aberration") {
    const hmSrc = doc ? api.tiltHeatmapUrl(doc.id, Date.now()) : "";
    body.innerHTML = `
      <div class="param-row">
        <label>九宫格单区尺寸 (px)</label>
        <select id="ab-tile-size">
          <option value="96">96 × 96 px</option>
          <option value="128" selected>128 × 128 px</option>
          <option value="192">192 × 192 px</option>
        </select>
      </div>
      <div class="action-bar">
        <button id="btn-run-aberration" class="btn btn-cyan">生成 3×3 像场拼图</button>
        <button id="btn-run-advisor" class="btn btn-amber">运行智能诊断顾问</button>
      </div>
      <div id="tilt-heatmap-wrap" style="margin-top:8px;${doc ? "" : "display:none;"}">
        <div class="muted" style="font-size:11px;margin-bottom:4px;">全画幅 Moffat FWHM / Tilt 热力图：</div>
        <img id="tilt-heatmap-img" src="${hmSrc}" alt="FWHM Tilt Heatmap" style="width:100%;border-radius:4px;border:1px solid var(--border-hair);background:#14161A;" />
      </div>
      <div id="advisor-report" class="param-row" style="margin-top:8px;"></div>`;

    document.getElementById("btn-run-aberration").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先打开一张图像", "warn");
      e.target.disabled = true;
      try {
        const ts = parseInt(document.getElementById("ab-tile-size").value, 10);
        const res = await api.aberrationInspector(doc.id, ts);
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(true);
        const ab = res.aberration;
        showToast(`3×3 像场拼图生成完成 · 中心 FWHM=${ab.center_fwhm}px · 倾斜=${ab.corner_tilt_pct}%`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });

    document.getElementById("btn-run-advisor").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先打开一张图像", "warn");
      e.target.disabled = true;
      const repEl = document.getElementById("advisor-report");
      try {
        const hmEl = document.getElementById("tilt-heatmap-img");
        if (hmEl) hmEl.src = api.tiltHeatmapUrl(doc.id, Date.now());
        const adv = await api.smartAdvisor(doc.id);
        const fHtml = (adv.findings || [])
          .map((f) => `<div style="font-size:11.5px;margin:3px 0;"><strong>[${f.severity.toUpperCase()}] ${f.title}</strong>：${f.detail}</div>`)
          .join("");
        const recHtml = (adv.recommended_pipeline || [])
          .map((r, i) => `<div class="mono muted" style="font-size:11px;">${i + 1}. ${r.label} — ${r.reason}</div>`)
          .join("");
        repEl.innerHTML = `
          <div style="padding:8px;border:1px solid var(--border-hair);border-radius:4px;background:var(--bg-well);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <strong>综合诊断评分：${adv.overall_score}/100</strong>
              <span class="mono muted">${adv.is_linear ? "线性底图" : "已拉伸"} · SNR=${adv.metrics.snr_db}dB</span>
            </div>
            <div style="font-size:11.5px;color:#E1A95F;margin-bottom:6px;">${adv.metrics.backfocus_diagnosis}</div>
            ${fHtml}
            <hr style="border:none;border-top:1px solid var(--border-hair);margin:6px 0;" />
            <div style="font-size:11.5px;margin-bottom:4px;">推荐处理步骤：</div>
            ${recHtml}
            <div class="action-bar" style="margin-top:6px;">
              <button id="btn-apply-advisor" class="btn btn-amber">一键执行首步建议</button>
            </div>
          </div>`;
        document.getElementById("btn-apply-advisor")?.addEventListener("click", async (btnEv) => {
          const firstRec = (adv.recommended_pipeline || [])[0];
          if (!firstRec) return;
          btnEv.target.disabled = true;
          try {
            const runRes = await api.runGenericProcess(doc.id, firstRec.op, firstRec.params || {});
            store.upsertDocument(runRes.document);
            await refreshWorkspace(false);
            showToast(`已执行智能建议：${firstRec.label}`);
          } catch (err) {
            showToast(err.message, "error");
          } finally {
            btnEv.target.disabled = false;
          }
        });
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "continuum_blend") {
    const docOpts = docSelectOptions(false);
    body.innerHTML = `
      <div class="param-row">
        <label>窄带源文档 (Ha / SII / OIII)</label>
        <select id="cb-ha-doc">${docOpts}</select>
      </div>
      ${sliderField("cb-k-scale", "连续谱系数 k (0 = 自动OLS回归)", 0.0, 2.5, 0.05, 0.0, (v) => v <= 0 ? "自动" : v.toFixed(2))}
      ${sliderField("cb-ha-boost", "净发红/发射线注入增益 (ha_boost)", 0.0, 2.0, 0.05, 0.85, (v) => v.toFixed(2))}
      ${sliderField("cb-hb-ratio", "伴随 Hβ 蓝绿微弱补偿 (hb_ratio)", 0.0, 0.5, 0.02, 0.15, (v) => v.toFixed(2))}
      ${sliderField("cb-bg-sigma", "背景噪声抑噪阈值 (σ)", 0.0, 4.0, 0.1, 1.2, (v) => v.toFixed(1))}
      <div class="checkbox-row"><label><input id="cb-protect-stars" type="checkbox" checked /> 高亮星核防过曝保护</label></div>
      <div class="checkbox-row"><label><input id="cb-create-clean" type="checkbox" /> 同时生成独立 Clean Ha-ContSub 文档</label></div>
      <div class="action-bar">
        <button id="btn-run-continuum" class="btn btn-amber">执行连续谱扣除与注入</button>
      </div>`;
    bindSliderReadout("cb-k-scale", (v) => v <= 0 ? "自动" : v.toFixed(2));
    bindSliderReadout("cb-ha-boost", (v) => v.toFixed(2));
    bindSliderReadout("cb-hb-ratio", (v) => v.toFixed(2));
    bindSliderReadout("cb-bg-sigma", (v) => v.toFixed(1));
    document.getElementById("btn-run-continuum").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先打开主 RGB 文档", "warn");
      const haId = document.getElementById("cb-ha-doc").value;
      if (!haId) return showToast("请选择窄带源文档", "warn");
      e.target.disabled = true;
      try {
        const res = await api.runContinuumBlend({
          rgb_doc_id: doc.id,
          ha_doc_id: haId,
          k_scale: parseFloat(document.getElementById("cb-k-scale").value),
          ha_boost: parseFloat(document.getElementById("cb-ha-boost").value),
          hb_ratio: parseFloat(document.getElementById("cb-hb-ratio").value),
          bg_threshold_sigma: parseFloat(document.getElementById("cb-bg-sigma").value),
          protect_stars: document.getElementById("cb-protect-stars").checked,
          create_ha_pure_doc: document.getElementById("cb-create-clean").checked,
        });
        store.upsertDocument(res.document);
        if (res.ha_pure_doc) store.upsertDocument(res.ha_pure_doc);
        store.activeDocId = res.document.id;
        await refreshWorkspace(false);
        showToast(`Ha 连续谱增强完成 (k=${res.info.k_used}, 纯Ha均值 ${res.info.ha_flux_mean})`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "image_blend") {
    const docOpts = docSelectOptions(false);
    body.innerHTML = `
      <div class="param-row">
        <label>叠加顶层文档 (Top Layer)</label>
        <select id="ib-top-doc">${docOpts}</select>
      </div>
      <div class="param-row">
        <label>混合模式 (Blend Mode)</label>
        <select id="ib-mode">
          <option value="screen" selected>Screen (滤色 — 无损回填星点/云气)</option>
          <option value="add">Add (线性相加)</option>
          <option value="soft_light">Soft Light (柔光增加通透反差)</option>
          <option value="overlay">Overlay (叠加对比)</option>
          <option value="multiply">Multiply (正片叠底压暗)</option>
          <option value="lighten">Lighten (变亮最大值)</option>
          <option value="darken">Darken (变暗最小值)</option>
          <option value="luminance">Luminance (仅替换 Rec.709 明度)</option>
          <option value="color">Color (仅保留色相/饱和度)</option>
          <option value="normal">Normal (线性透明度交叉混合)</option>
        </select>
      </div>
      ${sliderField("ib-opacity", "不透明度 (Opacity)", 0.0, 1.0, 0.05, 0.75, (v) => v.toFixed(2))}
      <div class="checkbox-row"><label><input id="ib-invert-top" type="checkbox" /> 混合前先反相顶层图像</label></div>
      <div class="checkbox-row"><label><input id="ib-protect-bg" type="checkbox" /> 暗空背景低通抑制保护</label></div>
      <div class="action-bar">
        <button id="btn-run-image-blend" class="btn btn-amber">应用 ImageBlend 混合</button>
      </div>`;
    bindSliderReadout("ib-opacity", (v) => v.toFixed(2));
    document.getElementById("btn-run-image-blend").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先打开底层文档", "warn");
      const topId = document.getElementById("ib-top-doc").value;
      if (!topId) return showToast("请选择叠加顶层文档", "warn");
      e.target.disabled = true;
      try {
        const res = await api.runImageBlend({
          base_doc_id: doc.id,
          blend_doc_id: topId,
          mode: document.getElementById("ib-mode").value,
          opacity: parseFloat(document.getElementById("ib-opacity").value),
          invert_top: document.getElementById("ib-invert-top").checked,
          protect_bg: document.getElementById("ib-protect-bg").checked,
        });
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(false);
        showToast("ImageBlend 图层混合完成");
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  if (pid === "ai_onnx") {
    body.innerHTML = `
      <div id="ai-rt-status" class="mono muted" style="font-size:11px;">正在检测 ONNX Runtime 环境...</div>
      <div class="param-row">
        <label>模型生态预设配置 (Model Profile)</label>
        <select id="ai-profile-select">
          <option value="starnet_v2">StarNet++ v2 线性预拉伸去星</option>
          <option value="graxpert_denoise">GraXpert AI Denoise 降噪</option>
          <option value="graxpert_bg">GraXpert AI Background 去光害</option>
          <option value="custom" selected>自定义 ONNX 模型直通</option>
        </select>
      </div>
      <div class="param-row">
        <label>开源 AI 模型仓库一键下载 (Open-Source Hub)</label>
        <div style="display:flex;gap:4px;">
          <select id="ai-hub-select" style="flex:1;"></select>
          <button id="btn-ai-hub-download" class="mini-btn" title="下载选中或自定义 URL 的开源 .onnx 权重到本地 models/">下载</button>
        </div>
        <input id="ai-hub-url" type="text" placeholder="或输入直链 https://.../model.onnx" style="margin-top:4px;font-size:11px;" />
      </div>
      <div class="param-row">
        <label>上传自定义 .onnx 模型（本地保存至 models/）</label>
        <input id="ai-onnx-file" type="file" accept=".onnx" />
      </div>
      <div class="param-row">
        <label>模型引擎选择</label>
        <div style="display:flex;gap:4px;">
          <select id="ai-model-select" style="flex:1;"><option value="builtin">内置 32-bit 分块平滑宿主 (Builtin Tiled)</option></select>
          <button id="btn-ai-del-model" class="mini-btn" title="删除选中的自定义模型">删除</button>
        </div>
      </div>
      <div class="param-row">
        <label>推理任务类型</label>
        <select id="ai-task-select">
          <option value="starless">AI 无损去星 (Starless)</option>
          <option value="denoise">深度多尺度降噪 (Denoise)</option>
          <option value="bg_extract">大尺度光害剥离 (Background Extract)</option>
          <option value="custom">自定义 ONNX 模型直通 (Custom .onnx)</option>
        </select>
      </div>
      ${sliderField("ai-tile-size", "滑窗分块尺寸 (px)", 64, 512, 32, 256)}
      ${sliderField("ai-overlap", "羽化重叠宽度 (px)", 16, 96, 8, 32)}
      ${sliderField("ai-blend", "混合比例", 0.1, 1.0, 0.05, 1.0, (v) => v.toFixed(2))}
      <div class="checkbox-row"><label><input id="ai-pre-stretch" type="checkbox" checked /> 线性数据自动 MTF 预拉伸 → 推理 → 无损逆还原</label></div>
      <div class="checkbox-row"><label><input id="ai-coreml" type="checkbox" checked /> 优先启用 Apple Silicon CoreML 加速</label></div>
      <div class="checkbox-row"><label><input id="ai-create-new" type="checkbox" /> 输出为新图像文档</label></div>
      <div class="action-bar">
        <button id="btn-run-ai" class="btn btn-amber">执行分块 AI 推理</button>
      </div>`;

    bindSliderReadout("ai-tile-size");
    bindSliderReadout("ai-overlap");
    bindSliderReadout("ai-blend", (v) => v.toFixed(2));

    let aiProfiles = {};
    document.getElementById("ai-profile-select").addEventListener("change", (e) => {
      const p = aiProfiles[e.target.value];
      if (!p) return;
      document.getElementById("ai-task-select").value = p.task || "custom";
      document.getElementById("ai-pre-stretch").checked = Boolean(p.pre_stretch);
    });

    const refreshAiStatus = async () => {
      try {
        const [st, hub] = await Promise.all([api.aiStatus(), api.aiHub()]);
        aiProfiles = st.profiles || {};
        const stEl = document.getElementById("ai-rt-status");
        if (stEl) {
          stEl.textContent = st.available
            ? `ONNX Runtime ${st.version} · ${st.coreml_available ? "CoreML 就绪" : "CPU"}`
            : "ONNX Runtime 未安装";
        }
        const hubSel = document.getElementById("ai-hub-select");
        if (hubSel && hub?.hub) {
          const installedSet = new Set((st.models || []).map((im) => im.name));
          hubSel.innerHTML = hub.hub
            .map((m) => `<option value="${m.id}">${m.name}${installedSet.has(m.filename) ? " [已下载]" : ""}</option>`)
            .join("");
        }
        const sel = document.getElementById("ai-model-select");
        if (sel) {
          const cur = sel.value;
          sel.innerHTML = `<option value="builtin">内置 32-bit 分块宿主 (Builtin Tiled)</option>` +
            (st.models || []).map((m) => `<option value="${m.name}">${m.name} (${m.size_kb} KB)</option>`).join("");
          if ([...sel.options].some((o) => o.value === cur)) sel.value = cur;
        }
      } catch (_) {}
    };
    refreshAiStatus();

    document.getElementById("btn-ai-hub-download")?.addEventListener("click", async (e) => {
      const customUrl = document.getElementById("ai-hub-url")?.value.trim();
      const modelId = document.getElementById("ai-hub-select")?.value;
      e.target.disabled = true;
      try {
        const res = await api.aiDownloadModel(customUrl ? { url: customUrl } : { model_id: modelId });
        await refreshAiStatus();
        const sel = document.getElementById("ai-model-select");
        if (sel && res.model?.name) sel.value = res.model.name;
        showToast(`模型 ${res.model.name} 下载完成 (${res.model.size_kb} KB)`);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });

    document.getElementById("btn-ai-del-model").addEventListener("click", async () => {
      const sel = document.getElementById("ai-model-select");
      if (!sel || sel.value === "builtin") return showToast("无法删除内置模型宿主", "warn");
      try {
        await api.aiDeleteModel(sel.value);
        await refreshAiStatus();
        showToast("已删除自定义 ONNX 模型");
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    document.getElementById("ai-onnx-file").addEventListener("change", async (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      try {
        const up = await api.aiUploadModel(f);
        await refreshAiStatus();
        const sel = document.getElementById("ai-model-select");
        if (sel) sel.value = up.model.name;
        showToast(`模型 ${up.model.name} 加载成功`);
      } catch (err) {
        showToast(err.message, "error");
      }
      e.target.value = "";
    });

    document.getElementById("btn-run-ai").addEventListener("click", async (e) => {
      if (!doc) return showToast("请先打开一张图像", "warn");
      e.target.disabled = true;
      try {
        const aiParams = {
          task: document.getElementById("ai-task-select").value,
          model_name: document.getElementById("ai-model-select").value,
          profile: document.getElementById("ai-profile-select").value,
          tile_size: parseInt(document.getElementById("ai-tile-size").value, 10),
          overlap: parseInt(document.getElementById("ai-overlap").value, 10),
          blend_amount: parseFloat(document.getElementById("ai-blend").value),
          prefer_coreml: document.getElementById("ai-coreml").checked,
          pre_stretch: document.getElementById("ai-pre-stretch").checked,
          create_new: document.getElementById("ai-create-new").checked,
        };
        const res = await api.runWithJobHUD(
          () => api.submitJob({ kind: "ai_run", doc_id: doc.id, params: aiParams, title: `AI 分块推理 (${aiParams.task})` }),
          "ONNX / CoreML 分块推理"
        );
        store.upsertDocument(res.document);
        store.activeDocId = res.document.id;
        await refreshWorkspace(Boolean(res.created_new));
        showToast(`分块推理完成 (${res.ai_info.provider || res.ai_info.engine} · ${res.ai_info.tiles_run} 块${res.ai_info.pre_stretch ? " · MTF预拉伸" : ""})`);
      } catch (err) {
        if (!err?.cancelled) showToast(err.message, "error");
      } finally {
        e.target.disabled = false;
      }
    });
    return;
  }

  const spec = catalogMap[pid];
  if (spec) {
    renderSchemaInspector(spec, titleEl, body, doc);
  }
}

function renderSchemaInspector(spec, titleEl, body, doc) {
  titleEl.textContent = spec.name;

  const fieldsHtml = spec.params
    .map((p) => {
      const fid = `sch-${spec.id}-${p.name}`;
      if (p.type === "float" || p.type === "int") {
        const fmt = p.type === "int" ? (v) => String(Math.round(v)) : (v) => Number(v).toFixed(p.step && p.step < 0.01 ? 3 : 2);
        return sliderField(fid, p.label, p.min ?? 0, p.max ?? 1, p.step ?? 0.05, p.default, fmt);
      }
      if (p.type === "bool") {
        return `<div class="checkbox-row"><label><input id="${fid}" type="checkbox" ${p.default ? "checked" : ""} /> ${p.label}</label></div>`;
      }
      if (p.type === "select") {
        const opts = (p.options || [])
          .map((o) => `<option value="${o.value}" ${String(o.value) === String(p.default) ? "selected" : ""}>${o.label}</option>`)
          .join("");
        return `<div class="param-row"><label>${p.label}</label><select id="${fid}">${opts}</select></div>`;
      }
      return "";
    })
    .join("");

  const psfMeasureHtml =
    spec.id === "dynamic_psf_deconv"
      ? `<div class="action-bar"><button id="btn-measure-psf" class="btn btn-cyan">测量视场星点 PSF</button><span id="psf-readout" class="mono muted"></span></div>`
      : "";

  const localMaskQuickHtml =
    spec.id === "linear_dehaze"
      ? `<div class="action-bar"><button id="btn-dehaze-sky-mask" type="button" class="mini-btn" style="padding:4px 8px;">设置局部遮罩</button></div>`
      : "";

  body.innerHTML = `
    ${psfMeasureHtml}
    ${localMaskQuickHtml}
    ${fieldsHtml}
    <div class="checkbox-row">
      <label><input id="sch-live-preview" type="checkbox" ${doc ? "" : "disabled"} /> 实时预览</label>
    </div>
    <div class="action-bar">
      <button id="btn-run-schema" class="btn btn-amber" ${doc ? "" : "disabled"}>应用 ${spec.tag}</button>
    </div>`;

  document.getElementById("btn-dehaze-sky-mask")?.addEventListener("click", () => {
    selectProcess("local_mask");
  });

  const readParams = () => {
    const out = {};
    for (const p of spec.params) {
      const el = document.getElementById(`sch-${spec.id}-${p.name}`);
      if (!el) continue;
      if (p.type === "bool") out[p.name] = el.checked;
      else if (p.type === "int") out[p.name] = parseInt(el.value, 10);
      else if (p.type === "float") out[p.name] = parseFloat(el.value);
      else out[p.name] = el.value;
    }
    return out;
  };

  const triggerPreview = () => {
    const liveChk = document.getElementById("sch-live-preview");
    if (!liveChk || !liveChk.checked || !doc) return;
    clearTimeout(livePreviewTimer);
    livePreviewTimer = setTimeout(async () => {
      try {
        const blob = await api.previewGenericProcess(doc.id, spec.id, readParams(), 900, store.previewRoi);
        await viewport.setLivePreviewBlob(blob);
      } catch (err) {
        showToast(err.message, "error");
      }
    }, 150);
  };

  for (const p of spec.params) {
    const fid = `sch-${spec.id}-${p.name}`;
    const el = document.getElementById(fid);
    if (!el) continue;
    if (p.type === "float" || p.type === "int") {
      const fmt = p.type === "int" ? (v) => String(Math.round(v)) : (v) => Number(v).toFixed(p.step && p.step < 0.01 ? 3 : 2);
      bindSliderReadout(fid, fmt);
    }
    el.addEventListener("input", triggerPreview);
    el.addEventListener("change", triggerPreview);
  }

  document.getElementById("sch-live-preview")?.addEventListener("change", (e) => {
    if (e.target.checked) {
      if (!doc) {
        e.target.checked = false;
        return showToast("请先打开或加载图像", "warn");
      }
      triggerPreview();
    } else {
      viewport.clearLivePreview();
    }
  });

  document.getElementById("btn-measure-psf")?.addEventListener("click", async () => {
    if (!doc) return showToast("请先打开图像", "warn");
    const res = await api.getDynamicPsf(doc.id);
    const psf = res.psf;
    document.getElementById("psf-readout").textContent = `FWHM=${psf.median_fwhm}px · σ=${psf.psf_sigma} (${psf.star_count}星)`;
  });

  document.getElementById("btn-run-schema").addEventListener("click", async (e) => {
    if (!doc) return showToast("请先打开或加载图像", "warn");
    const btn = e.target;
    btn.disabled = true;
    const liveChk = document.getElementById("sch-live-preview");
    if (liveChk) liveChk.checked = false;
    viewport.clearLivePreview();
    try {
      const params = readParams();
      const useAsync = ASYNC_PROCESS_OPS.has(spec.id) || doc.width * doc.height >= 4_000_000;
      const res = useAsync
        ? await api.runWithJobHUD(
            () => api.submitJob({ kind: "process", doc_id: doc.id, op: spec.id, params, title: spec.name }),
            spec.name
          )
        : await api.runGenericProcess(doc.id, spec.id, params);
      store.upsertDocument(res.document);
      await refreshWorkspace(spec.id === "geometry");
      if (res.meta && res.meta.effective_sigma) {
        showToast(`${spec.name} 完成 (实测 PSF σ=${res.meta.effective_sigma})`);
      }
    } catch (err) {
      if (!err?.cancelled) showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });
}

function initWorkflowDemo() {
  const dialog = document.getElementById("demo-dialog");
  const triggers = [document.getElementById("btn-load-demo"), document.getElementById("btn-empty-demo")];
  const buttons = Array.from(dialog.querySelectorAll("[data-demo-step]"));
  const editButton = document.getElementById("btn-demo-edit");
  const effect = document.getElementById("demo-effect");
  const stages = [
    { name: "样片原图" },
    { name: "裁边后", effect: "AutoCrop 移除斜黑边", tab: "develop", tool: "auto_crop" },
    { name: "去光害后", effect: "GC 减弱背景亮度差与偏色", tab: "develop", tool: "gc" },
    { name: "拉伸后", effect: "MAS 提亮暗弱旋臂", tab: "edit", tool: "mas" },
  ];
  let demoDoc = null;
  let activeStep = 1;

  const showStep = (index) => {
    activeStep = index;
    for (const button of buttons) {
      const selected = Number(button.dataset.demoStep) === index;
      button.classList.toggle("active", selected);
      button.setAttribute("aria-pressed", String(selected));
    }
    effect.textContent = stages[index].effect;
    for (const [side, version] of [["before", index - 1], ["after", index]]) {
      const name = stages[version].name;
      const image = document.getElementById(`demo-${side}`);
      document.getElementById(`demo-${side}-label`).textContent = name;
      image.alt = `M51 漩涡星系 · ${name}`;
      image.src = `${api.previewUrl(demoDoc.id, `history:${version}`, demoDoc.revision)}&stf=0&max_dim=1040`;
    }
  };

  for (const button of buttons) {
    button.addEventListener("click", () => showStep(Number(button.dataset.demoStep)));
  }
  dialog.addEventListener("keydown", (event) => event.stopPropagation());
  dialog.addEventListener("close", () => {
    const { tab, tool } = stages[activeStep];
    const target = dialog.returnValue === "edit"
      ? document.querySelector(`#pipeline-rail [data-rail="${findStepForProcess(tab, tool).id}"]`)
      : document.getElementById("btn-file-menu");
    target?.focus({ preventScroll: true });
  });

  editButton.addEventListener("click", async () => {
    const step = activeStep;
    const { tab, tool } = stages[step];
    const docId = demoDoc.id;
    const controls = [editButton, ...buttons];
    for (const control of controls) control.disabled = true;
    try {
      const res = await api.jumpHistory(docId, step - 1);
      store.upsertDocument(res.document);
      if (store.activeDocId !== docId) return;
      if (dialog.open && demoDoc.id === docId) {
        store.workspaceTools[tab] = tool;
        applyWorkspaceTab(tab);
      }
      await refreshWorkspace(true);
      if (dialog.open && demoDoc.id === docId) dialog.close("edit");
    } catch (err) {
      if (dialog.open && demoDoc.id === docId) effect.textContent = err.message;
    } finally {
      for (const control of controls) control.disabled = false;
    }
  });

  const loadDemo = async () => {
    for (const trigger of triggers) trigger.disabled = true;
    try {
      const res = await api.createDemoDocument("m51");
      if (res.sample !== "m51") throw new Error("请重新启动 AstroLab 以加载 M51 示例。");
      demoDoc = res.document;
      store.upsertDocument(demoDoc);
      await selectWorkspaceDocument(demoDoc.id);
      showStep(1);
      dialog.returnValue = "";
      dialog.showModal();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      for (const trigger of triggers) trigger.disabled = false;
    }
  };
  for (const trigger of triggers) trigger.addEventListener("click", loadDemo);
}

async function handleFileUploads(files) {
  for (const f of files) {
    try {
      const res = await api.uploadDocument(f, store.rawImportMode);
      store.upsertDocument(res.document);
      store.activeDocId = res.document.id;
      showToast(`已打开 ${res.document.name}`);
    } catch (err) {
      showToast(err.message, "error");
    }
  }
  await refreshWorkspace(true);
}

function initWorkflowAndRecipes() {
  // Snapshots creation & batch ZIP export (v9.0)
  document.getElementById("btn-create-snapshot")?.addEventListener("click", async () => {
    const doc = store.getActiveDoc();
    if (!doc) return showToast("请先打开一张图像", "warn");
    const inp = document.getElementById("snapshot-name-input");
    const name = inp?.value?.trim() || `快照 #${(doc.snapshots?.length || 0) + 1}`;
    try {
      const res = await api.createSnapshot(doc.id, name, store.displayAdjust);
      if (inp) inp.value = "";
      store.upsertDocument(res.document);
      renderSnapshots();
      showToast(`已保存非破坏式快照「${res.snapshot.name}」`);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-batch-export-snapshots")?.addEventListener("click", async (e) => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    e.target.disabled = true;
    try {
      const blob = await api.batchExportSnapshotsBlob(doc.id, {
        fmt: "png",
        apply_stf: true,
        icc_profile: "srgb",
        include_current: true,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${doc.name.split(".")[0]}_snapshots.zip`;
      a.click();
      URL.revokeObjectURL(url);
      showToast("已打包导出全部快照与当前工作版本 (.zip)");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      e.target.disabled = false;
    }
  });

  // Save Recipe JSON
  document.getElementById("btn-save-recipe")?.addEventListener("click", async () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    try {
      const recipe = await api.getDocumentRecipe(doc.id);
      if (!recipe.steps || recipe.steps.length === 0) {
        return showToast("当前历史无可导出配方步骤", "warn");
      }
      const blob = new Blob([JSON.stringify(recipe, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${recipe.name || "astrolab_recipe"}.json`;
      a.click();
      URL.revokeObjectURL(url);
      showToast(`已保存 ${recipe.steps.length} 步处理配方（可用于 ./astrolab process 批处理）`);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Import & Replay Recipe JSON
  document.getElementById("recipe-upload-input").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    const doc = store.getActiveDoc();
    if (!doc) return showToast("请先打开一张目标图像", "warn");
    try {
      const parsed = JSON.parse(await file.text());
      const steps = Array.isArray(parsed) ? parsed : parsed.steps;
      if (!Array.isArray(steps) || !steps.length) {
        return showToast("配方 JSON 格式无效", "error");
      }
      const res = await api.runProcess("recipe/run", { doc_id: doc.id, steps });
      store.upsertDocument(res.document);
      await refreshWorkspace(false);
      showToast(`已成功回放配方 (${steps.length} 步)`);
    } catch (err) {
      showToast(`配方执行失败: ${err.message}`, "error");
    }
  });

  // Quality modal close
  document.getElementById("btn-close-quality").addEventListener("click", () => {
    document.getElementById("quality-modal").classList.add("hidden");
  });

  // Benchmark modal
  const bmModal = document.getElementById("benchmark-modal");
  document.getElementById("btn-open-benchmark")?.addEventListener("click", () => bmModal.classList.remove("hidden"));
  document.getElementById("btn-close-benchmark")?.addEventListener("click", () => bmModal.classList.add("hidden"));
  document.getElementById("btn-run-benchmark")?.addEventListener("click", async (e) => {
    const btn = e.target;
    const bodyEl = document.getElementById("benchmark-body");
    const sumEl = document.getElementById("benchmark-summary");
    btn.disabled = true;
    sumEl.textContent = "运行中…";
    try {
      const res = await api.runBenchmark();
      sumEl.textContent = `通过 ${res.passed}/${res.total} (${res.score_pct}%) · 总耗时 ${res.total_ms} ms`;
      sumEl.style.color = res.overall_pass ? "var(--accent-green)" : "var(--accent-red)";
      bodyEl.innerHTML = res.checks
        .map(
          (c) => `
        <tr>
          <td title="${c.detail}">${c.name}</td>
          <td class="${c.passed ? "badge-pass" : "badge-fail"}">${c.passed ? "PASS" : "FAIL"}</td>
          <td>${c.measured}</td>
          <td class="muted">${c.threshold}</td>
          <td>${c.elapsed_ms} ms</td>
        </tr>`
        )
        .join("");
    } catch (err) {
      sumEl.textContent = `运行失败: ${err.message}`;
    } finally {
      btn.disabled = false;
    }
  });

  // Mosaic modal
  const mosaicModal = document.getElementById("mosaic-modal");
  document.getElementById("btn-open-mosaic")?.addEventListener("click", () => mosaicModal.classList.remove("hidden"));
  document.getElementById("btn-close-mosaic")?.addEventListener("click", () => mosaicModal.classList.add("hidden"));
  document.getElementById("btn-demo-mosaic")?.addEventListener("click", async (e) => {
    const btn = e.target;
    const statusEl = document.getElementById("mosaic-status");
    const featherPx = parseInt(document.getElementById("mosaic-feather")?.value || "48", 10);
    const matchGrad = document.getElementById("mosaic-match")?.checked ?? true;
    const blendMode = document.getElementById("mosaic-blend")?.value || "feather";
    btn.disabled = true;
    statusEl.textContent = "正在拼接示例…";
    try {
      const res = await api.runWithJobHUD(
        () =>
          api.submitJob({
            kind: "mosaic_demo",
            params: { feather_px: featherPx, match_gradients: matchGrad, blend_mode: blendMode },
            title: "多面板马赛克拼接",
          }),
        "多面板马赛克拼接"
      );
      for (const pd of res.panel_docs || []) store.upsertDocument(pd);
      store.upsertDocument(res.document);
      store.activeDocId = res.document.id;
      mosaicModal.classList.add("hidden");
      await refreshWorkspace(true);
      renderInspector();
      showToast(`马赛克拼接完成 (${res.mosaic_info.width}×${res.mosaic_info.height} · ${blendMode})`);
    } catch (err) {
      if (err?.cancelled) {
        statusEl.textContent = "已取消马赛克拼接";
      } else {
        statusEl.textContent = `失败: ${err.message}`;
        showToast(err.message, "error");
      }
    } finally {
      btn.disabled = false;
    }
  });
  document.getElementById("btn-run-mosaic")?.addEventListener("click", async (e) => {
    const files = document.getElementById("mosaic-files")?.files;
    if (!files || files.length < 2) {
      return showToast("请至少选择 2 张有重叠区域的面板图像", "warn");
    }
    const btn = e.target;
    const statusEl = document.getElementById("mosaic-status");
    const fd = new FormData();
    for (const f of files) fd.append("panels", f);
    fd.append("feather_px", document.getElementById("mosaic-feather")?.value || "48");
    fd.append("match_gradients", document.getElementById("mosaic-match")?.checked ? "true" : "false");
    fd.append("blend_mode", document.getElementById("mosaic-blend")?.value || "feather");
    btn.disabled = true;
    statusEl.textContent = `正在配准并融合 ${files.length} 个面板...`;
    try {
      const res = await api.stitchMosaicForm(fd);
      store.upsertDocument(res.document);
      store.activeDocId = res.document.id;
      mosaicModal.classList.add("hidden");
      await refreshWorkspace(true);
      renderInspector();
      showToast(`马赛克拼接完成 (${res.mosaic_info.width}×${res.mosaic_info.height})`);
    } catch (err) {
      statusEl.textContent = `拼接失败: ${err.message}`;
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  // Save & Load .astrolab project files
  document.getElementById("btn-save-project")?.addEventListener("click", () => {
    const doc = store.getActiveDoc();
    if (!doc) return showToast("请先打开或生成图像", "warn");
    window.location.href = api.projectSaveUrl(doc.id);
    showToast("正在导出 .astrolab 工程归档（含完整历史、分区遮罩与虚拟快照）");
  });

  document.getElementById("project-upload-input")?.addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    try {
      const res = await api.loadProjectFile(file);
      store.upsertDocument(res.document);
      store.activeDocId = res.document.id;
      await refreshWorkspace(true);
      renderInspector();
      showToast(`已非破坏式恢复工程 ${res.document.name} (${res.document.history.length} 节点)`);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Batch Processing Container Modal
  const batchModal = document.getElementById("batch-modal");
  document.getElementById("btn-open-batch")?.addEventListener("click", () => {
    const listEl = document.getElementById("batch-doc-list");
    if (!store.documents.length) {
      listEl.innerHTML = `<div class="empty-hint">暂无已打开图像</div>`;
    } else {
      listEl.innerHTML = store.documents
        .map(
          (d) => `<label style="display:flex;align-items:center;gap:6px;padding:3px 2px;cursor:pointer;">
            <input type="checkbox" class="batch-doc-chk" value="${d.id}" checked />
            <span>${d.name}</span>
            <span class="mono muted">(${d.width}×${d.height})</span>
          </label>`
        )
        .join("");
    }
    batchModal.classList.remove("hidden");
  });
  document.getElementById("btn-close-batch")?.addEventListener("click", () => batchModal.classList.add("hidden"));
  document.getElementById("btn-run-batch")?.addEventListener("click", async (e) => {
    const docIds = Array.from(document.querySelectorAll(".batch-doc-chk:checked")).map((el) => el.value);
    if (!docIds.length) return showToast("请至少勾选 1 个目标图像", "warn");
    const src = document.getElementById("batch-source").value;
    const btn = e.target;
    btn.disabled = true;
    try {
      let steps = [];
      if (src === "current_recipe") {
        const active = store.getActiveDoc();
        if (!active) throw new Error("当前没有活动图像可提取配方");
        const rec = await api.getRecipe(active.id);
        steps = rec.steps || [];
      } else {
        const presetId = src.split(":")[1];
        const presetMap = {
          broadband_nebula: [
            { op: "gradient_correction", label: "GC 自动去光害", params: { scale: 4.0, smoothness: 0.6, structure_protection: 0.8 } },
            { op: "spcc", label: "SPCC 光谱色彩校准", params: { white_ref: "G2V", sensor_profile: "generic_osc" } },
            { op: "mas", label: "MAS 自适应拉伸", params: { target_bg: 0.2, aggressiveness: 0.65, highlight_protect: 0.75, color_preserve: 0.85 } },
          ],
          narrowband_sho: [
            { op: "gradient_correction", label: "GC 自动去光害", params: { scale: 4.0, smoothness: 0.6, structure_protection: 0.8 } },
            { op: "nbn", label: "NBN (SHO)", params: { palette: "SHO", oiii_boost: 1.45, sii_boost: 1.25 } },
            { op: "mas", label: "MAS 自适应拉伸", params: { target_bg: 0.18, aggressiveness: 0.7 } },
          ],
          galaxy_detail: [
            { op: "gradient_correction", label: "GC 自动去光害", params: { scale: 4.0, smoothness: 0.6, structure_protection: 0.8 } },
            { op: "dynamic_psf_deconv", label: "DynamicPSF 反卷积", params: { iterations: 8, deringing: 0.015 } },
            { op: "mas", label: "MAS 自适应拉伸", params: { target_bg: 0.18, aggressiveness: 0.65 } },
          ],
          nightscape_milkyway: [
            { op: "gradient_correction", label: "护地 GC 去光害", params: { scale: 4.0, smoothness: 0.7, structure_protection: 0.85, protect_ground: true } },
            { op: "mas", label: "MAS 自适应拉伸", params: { target_bg: 0.18, aggressiveness: 0.60, highlight_protect: 0.80, color_preserve: 0.88 } },
            { op: "widefield_defringe", label: "广域星点去紫蓝边", params: { purple_strength: 0.85, blue_compress: 0.70, protect_ha: true, stars_only_mode: false } },
            { op: "round_edge_stars", label: "边缘星点彗差收圆", params: { strength: 0.80, inner_radius: 0.55, core_sigma: 1.2 } },
            { op: "thin_faint_stars", label: "暗碎星稀疏减星", params: { amount: 0.55, magnitude_pivot: 0.18 } },
            { op: "orton_dream_glow", label: "Orton 双尺度电影柔光", params: { amount: 0.22, radius_mid: 12.0, radius_wide: 30.0, star_bloom: 0.16 } },
          ],
        };
        steps = presetMap[presetId] || [];
      }
      if (!steps.length) throw new Error("所选处理链为空，请先执行一些操作或选择内置流程");
      const res = await api.runBatchApply(docIds, steps);
      for (const updated of res.documents || []) store.upsertDocument(updated);
      batchModal.classList.add("hidden");
      await refreshWorkspace(false);
      showToast(`批量容器已完成：成功处理 ${res.processed_count} 个文档 (${steps.length} 步)`);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  // Non-destructive history step edit modal
  const editStepModal = document.getElementById("edit-step-modal");
  document.getElementById("btn-close-edit-step")?.addEventListener("click", () => {
    editStepModal.classList.add("hidden");
    editingStepState = null;
  });
  document.getElementById("btn-apply-edit-step")?.addEventListener("click", async (e) => {
    if (!editingStepState) return;
    const btn = e.target;
    btn.disabled = true;
    const nextParams = { ...editingStepState.params };
    if (editingStepState.spec) {
      for (const p of editingStepState.spec.params) {
        const el = document.getElementById(`edit-step-${p.name}`);
        if (!el) continue;
        if (p.type === "bool") nextParams[p.name] = el.checked;
        else if (p.type === "int") nextParams[p.name] = parseInt(el.value, 10);
        else if (p.type === "float") nextParams[p.name] = parseFloat(el.value);
        else nextParams[p.name] = el.value;
      }
    } else {
      for (const [k, v] of Object.entries(editingStepState.params)) {
        const el = document.getElementById(`edit-raw-${k}`);
        if (!el) continue;
        if (typeof v === "boolean") nextParams[k] = el.checked;
        else if (typeof v === "number") nextParams[k] = Number.isInteger(v) ? parseInt(el.value, 10) : parseFloat(el.value);
        else if (typeof v === "string") nextParams[k] = el.value;
      }
    }
    try {
      const res = await api.editHistoryStep(editingStepState.docId, editingStepState.index, nextParams);
      store.upsertDocument(res.document);
      editStepModal.classList.add("hidden");
      editingStepState = null;
      await refreshWorkspace(false);
      showToast("参数已更新并重算所有下游步骤");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });
}

function setWorkbenchDock(side, open) {
  if (side === "left") store.leftPanelOpen = open;
  else store.rightDrawerOpen = open;
  if (open && compactLayout.matches) {
    if (side === "left") store.rightDrawerOpen = false;
    else store.leftPanelOpen = false;
  }

  const workbench = document.getElementById("workbench");
  workbench.classList.toggle("left-collapsed", !store.leftPanelOpen);
  workbench.classList.toggle("right-open", store.rightDrawerOpen);
  for (const [toggleId, panelId, visible] of [
    ["btn-toggle-left", "processing-dock", store.leftPanelOpen],
    ["btn-toggle-right", "review-dock", store.rightDrawerOpen],
  ]) {
    const toggle = document.getElementById(toggleId);
    toggle.classList.toggle("active", visible);
    toggle.setAttribute("aria-expanded", String(visible));
    document.getElementById(panelId).inert = !visible;
  }
  renderReviewImages();
  renderPipelineRail();
  requestAnimationFrame(() => viewport?.resizeCanvas());
}

function showDbeCanvas() {
  setWorkbenchDock("left", false);
  document.getElementById("btn-dbe-params").focus();
}

function selectReviewTab(name) {
  store.reviewTab = name;
  for (const tab of document.querySelectorAll("[data-review-tab]")) {
    const selected = tab.dataset.reviewTab === name;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    document.getElementById(tab.getAttribute("aria-controls")).classList.toggle("hidden", !selected);
  }
  renderReviewImages();
}

function bindTabKeys(tablist) {
  const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
  tablist.addEventListener("keydown", (event) => {
    const index = tabs.indexOf(event.target);
    if (index < 0) return;
    const indices = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: tabs.length - 1 };
    if (!Object.hasOwn(indices, event.key)) return;
    event.preventDefault();
    const next = tabs[(indices[event.key] + tabs.length) % tabs.length];
    next.click();
    next.focus();
  });
}

function bindToolbarMenu(triggerId) {
  const trigger = document.getElementById(triggerId);
  const panel = document.getElementById(trigger.getAttribute("aria-controls"));
  const setOpen = (open) => {
    panel.classList.toggle("hidden", !open);
    trigger.setAttribute("aria-expanded", String(open));
  };
  trigger.addEventListener("click", () => setOpen(panel.classList.contains("hidden")));
  panel.addEventListener("click", (event) => {
    if (event.target.closest(".more-item")) {
      setOpen(false);
      trigger.focus();
    }
  });
  document.addEventListener("click", (event) => {
    if (!trigger.parentElement.contains(event.target)) setOpen(false);
  });
  trigger.parentElement.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !panel.classList.contains("hidden")) {
      event.preventDefault();
      event.stopPropagation();
      setOpen(false);
      trigger.focus();
    }
  });
}

function initTopbarAndShortcuts() {
  for (const key of ["develop", "edit", "pro"]) {
    document.getElementById(`btn-tab-${key}`).addEventListener("click", () => applyWorkspaceTab(key));
  }
  bindTabKeys(document.querySelector(".stage-tabs"));
  bindTabKeys(document.querySelector(".review-tabs"));
  initReviewImages();
  for (const tab of document.querySelectorAll("[data-review-tab]")) {
    tab.addEventListener("click", () => selectReviewTab(tab.dataset.reviewTab));
  }
  for (const [button, input] of [
    ["btn-open-image", "file-upload-input"],
    ["btn-empty-open-image", "file-upload-input"],
    ["btn-open-project", "project-upload-input"],
    ["btn-open-recipe", "recipe-upload-input"],
  ]) {
    document.getElementById(button).addEventListener("click", () => document.getElementById(input).click());
  }
  for (const id of ["btn-file-menu", "btn-preset-popover", "btn-more-menu", "btn-view-menu"]) {
    bindToolbarMenu(id);
  }
  // canvas shell: the image starts unobstructed; panels open on demand
  setWorkbenchDock("left", false);
  setWorkbenchDock("right", false);
  compactLayout.addEventListener("change", ({ matches }) => {
    if (matches && store.leftPanelOpen && store.rightDrawerOpen) setWorkbenchDock("left", false);
  });

  for (const [side, panelId, toggleId] of [
    ["left", "processing-dock", "btn-toggle-left"],
    ["right", "review-dock", "btn-toggle-right"],
  ]) {
    document.getElementById(panelId).addEventListener("keydown", (event) => {
      if (event.key === "Escape" && compactLayout.matches) {
        setWorkbenchDock(side, false);
        document.getElementById(toggleId).focus();
      }
    });
  }

  const rawSel = document.getElementById("raw-import-mode");
  if (rawSel) {
    rawSel.value = store.rawImportMode;
    rawSel.addEventListener("change", (e) => {
      store.rawImportMode = e.target.value;
    });
  }

  // Topbar quick local mask & virtual snapshot triggers (v9.0)
  document.getElementById("btn-quick-local-mask")?.addEventListener("click", () => {
    const doc = store.getActiveDoc();
    if (!doc) return showToast("请先打开或加载一张图像", "warn");
    if (!store.leftPanelOpen) {
      document.getElementById("btn-toggle-left")?.click();
    }
    selectProcess("local_mask");
  });

  document.getElementById("btn-toggle-left").addEventListener("click", () => {
    setWorkbenchDock("left", !store.leftPanelOpen);
  });
  document.getElementById("btn-toggle-right").addEventListener("click", () => {
    setWorkbenchDock("right", !store.rightDrawerOpen);
  });
  document.getElementById("btn-dbe-params").addEventListener("click", () => {
    setWorkbenchDock("left", true);
    document.getElementById("btn-dbe-pick").focus();
  });
  document.getElementById("btn-footer-history").addEventListener("click", () => {
    setWorkbenchDock("right", true);
    selectReviewTab("history");
    document.getElementById("btn-review-history").focus();
  });

  document.getElementById("btn-step-prev")?.addEventListener("click", () => {
    const activeList = store.workspaceTab === "edit" ? EDIT_STEPS : DEVELOP_STEPS;
    const curStep = findStepForProcess(store.workspaceTab, store.activeProcessId);
    const idx = activeList.findIndex((s) => s.id === curStep.id);
    if (idx > 0) {
      selectProcess(activeList[idx - 1].tools[0].id);
    } else if (store.workspaceTab === "edit") {
      applyWorkspaceTab("develop");
      selectProcess(DEVELOP_STEPS[DEVELOP_STEPS.length - 1].tools[0].id);
    }
  });

  document.getElementById("btn-step-next")?.addEventListener("click", () => {
    const activeList = store.workspaceTab === "edit" ? EDIT_STEPS : DEVELOP_STEPS;
    const curStep = findStepForProcess(store.workspaceTab, store.activeProcessId);
    const idx = activeList.findIndex((s) => s.id === curStep.id);
    if (idx < activeList.length - 1) {
      selectProcess(activeList[idx + 1].tools[0].id);
    } else if (store.workspaceTab === "develop") {
      applyWorkspaceTab("edit");
      selectProcess(EDIT_STEPS[0].tools[0].id);
    } else if (store.workspaceTab === "edit") {
      const doc = store.getActiveDoc();
      if (!doc) return showToast("请先打开或生成图像", "warn");
      document.getElementById("btn-export-modal")?.click();
    }
  });

  document.getElementById("file-upload-input").addEventListener("change", (e) => {
    if (e.target.files.length) handleFileUploads(e.target.files);
    e.target.value = "";
  });

  initWorkflowDemo();

  document.getElementById("btn-zoom-fit").addEventListener("click", () => viewport.fitToScreen());
  document.getElementById("btn-zoom-100").addEventListener("click", () => viewport.zoom100());
  document.getElementById("btn-zoom-400")?.addEventListener("click", () => viewport.zoom400());
  document.getElementById("btn-sync-view")?.addEventListener("click", () => {
    store.syncView = !store.syncView;
    updateTopbarControls();
    showToast(store.syncView ? "已开启多文档同步缩放/平移对比" : "已关闭同步视图");
  });

  document.getElementById("btn-stf-toggle").addEventListener("click", async () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    const res = await api.updateSTF(doc.id, { enabled: !doc.stf_enabled, auto: !doc.stf_enabled });
    store.upsertDocument(res.document);
    await refreshWorkspace(false);
  });

  document.getElementById("btn-stf-link").addEventListener("click", async () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    const res = await api.updateSTF(doc.id, { linked: !doc.stf_linked, auto: true });
    store.upsertDocument(res.document);
    await refreshWorkspace(false);
  });

  document.getElementById("btn-stf-bake").addEventListener("click", async () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    const res = await api.bakeSTF(doc.id);
    store.upsertDocument(res.document);
    await refreshWorkspace(false);
    showToast("已将当前 STF 拉伸永久写入图像");
  });

  document.getElementById("btn-split-toggle").addEventListener("click", () => {
    const leavingSnapshot = Boolean(store.compareSnapshotId);
    store.compareSnapshotId = null;
    store.splitMode = !store.splitMode;
    updateTopbarControls();
    renderSnapshots();
    if (leavingSnapshot && viewport.fitMode) viewport.fitToScreen();
    else viewport.draw();
  });

  document.getElementById("btn-mask-overlay").addEventListener("click", async () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    if (doc.mask_spec) {
      const res = await api.attachLocalMask(
        doc.id,
        doc.mask_spec,
        doc.mask_inverted,
        !doc.mask_show_overlay,
        doc.mask_enabled
      );
      store.upsertDocument(res.document);
      await refreshWorkspace(false);
    } else if (doc.mask_doc_id) {
      const res = await api.runProcess("mask/attach", {
        doc_id: doc.id,
        mask_doc_id: doc.mask_doc_id,
        enabled: doc.mask_enabled,
        inverted: doc.mask_inverted,
        show_overlay: !doc.mask_show_overlay,
      });
      store.upsertDocument(res.document);
      await refreshWorkspace(false);
    }
  });

  document.getElementById("btn-wcs-overlay")?.addEventListener("click", async () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    store.wcsOverlay = !store.wcsOverlay;
    if (store.wcsOverlay) {
      try {
        const ann = await api.getAnnotations(doc.id, store.wcsLayers);
        store.wcsAnnotations = ann;
        if (!ann?.has_wcs) {
          store.wcsOverlay = false;
          showToast("当前图像尚无 WCS 坐标，请在左侧点击「WCS 天体测量与星图标注」求解", "warn");
        }
      } catch (err) {
        store.wcsOverlay = false;
        showToast(err.message, "error");
      }
    } else {
      store.wcsAnnotations = null;
    }
    updateTopbarControls();
    viewport.draw();
  });

  document.getElementById("btn-undo").addEventListener("click", async () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    const res = await api.undo(doc.id);
    store.upsertDocument(res.document);
    await refreshWorkspace(false);
  });

  document.getElementById("btn-redo").addEventListener("click", async () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    const res = await api.redo(doc.id);
    store.upsertDocument(res.document);
    await refreshWorkspace(false);
  });

  document.getElementById("btn-hist-log").addEventListener("click", (e) => {
    store.histLogScale = !store.histLogScale;
    e.target.classList.toggle("active", store.histLogScale);
    renderHistogram();
  });

  document.querySelectorAll("[data-hzoom]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const z = parseInt(btn.dataset.hzoom || "1", 10);
      store.histZoom = z;
      document.querySelectorAll("[data-hzoom]").forEach((b) => b.classList.toggle("active", b === btn));
      const doc = store.getActiveDoc();
      if (doc) {
        try {
          store.histogramData = await api.getHistogram(doc.id, 0.0, 1.0 / z);
          renderHistogram();
        } catch (_) {}
      }
    });
  });

  document.getElementById("stf-channel-sel")?.addEventListener("change", (e) => {
    store.stfChannel = e.target.value;
    syncManualStfControls();
  });

  // Zero-round-trip 60+ FPS WebGL2 STF slider evaluation + background debounced state sync
  let stfSliderTimer = null;
  const pushManualStf = () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    const sh = parseFloat(document.getElementById("stf-sl-shadows").value);
    const mt = parseFloat(document.getElementById("stf-sl-midtones").value);
    const hi = parseFloat(document.getElementById("stf-sl-highlights").value);
    document.getElementById("stf-sl-shadows-val").textContent = sh.toFixed(3);
    document.getElementById("stf-sl-midtones-val").textContent = mt.toFixed(3);
    document.getElementById("stf-sl-highlights-val").textContent = hi.toFixed(3);

    const curSh = [...(doc.stf_params?.shadows || [0, 0, 0])];
    const curMt = [...(doc.stf_params?.midtones || [0.5, 0.5, 0.5])];
    const curHi = [...(doc.stf_params?.highlights || [1, 1, 1])];
    const isLinked = store.stfChannel === "ALL";
    if (isLinked) {
      for (let i = 0; i < 3; i++) {
        curSh[i] = sh;
        curMt[i] = mt;
        curHi[i] = hi;
      }
    } else {
      const ci = parseInt(store.stfChannel, 10) || 0;
      curSh[ci] = sh;
      curMt[ci] = mt;
      curHi[ci] = hi;
    }
    doc.stf_enabled = true;
    doc.stf_linked = isLinked;
    doc.stf_params = { shadows: curSh, midtones: curMt, highlights: curHi };
    updateTopbarControls();
    viewport?.draw();

    clearTimeout(stfSliderTimer);
    stfSliderTimer = setTimeout(async () => {
      try {
        const res = await api.updateSTF(doc.id, {
          enabled: true,
          linked: isLinked,
          auto: false,
          stf_params: doc.stf_params,
        });
        store.upsertDocument(res.document);
        renderReviewImages();
        if (!viewport?.webgl?.available) {
          await viewport.loadPreview(false);
        }
      } catch (_) {}
    }, 200);
  };
  ["stf-sl-shadows", "stf-sl-midtones", "stf-sl-highlights"].forEach((id) => {
    document.getElementById(id)?.addEventListener("input", pushManualStf);
  });
  document.getElementById("btn-stf-auto-reset")?.addEventListener("click", async () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    const res = await api.updateSTF(doc.id, { enabled: true, auto: true });
    store.upsertDocument(res.document);
    renderReviewImages();
    syncManualStfControls();
    await viewport.loadPreview(false);
    showToast("已重置为 Auto-STF");
  });

  // WebGL2 Real-Time Display Adjustments (EV / WB Temp / Tint / Contrast)
  const pushGpuAdjust = () => {
    const ev = parseFloat(document.getElementById("gpu-sl-ev")?.value || "0");
    const wbTemp = parseFloat(document.getElementById("gpu-sl-wb-temp")?.value || "0");
    const wbTint = parseFloat(document.getElementById("gpu-sl-wb-tint")?.value || "0");
    const contrast = parseFloat(document.getElementById("gpu-sl-contrast")?.value || "0");
    store.displayAdjust = { ev, wbTemp, wbTint, contrast };
    const evVal = document.getElementById("gpu-sl-ev-val");
    const tVal = document.getElementById("gpu-sl-wb-temp-val");
    const tiVal = document.getElementById("gpu-sl-wb-tint-val");
    const cVal = document.getElementById("gpu-sl-contrast-val");
    if (evVal) evVal.textContent = ev >= 0 ? `+${ev.toFixed(2)}` : ev.toFixed(2);
    if (tVal) tVal.textContent = wbTemp.toFixed(2);
    if (tiVal) tiVal.textContent = wbTint.toFixed(2);
    if (cVal) cVal.textContent = contrast.toFixed(2);
    viewport?.updateShaderAdjustments(store.displayAdjust);
  };
  ["gpu-sl-ev", "gpu-sl-wb-temp", "gpu-sl-wb-tint", "gpu-sl-contrast"].forEach((id) => {
    document.getElementById(id)?.addEventListener("input", pushGpuAdjust);
  });
  document.getElementById("btn-gpu-adj-reset")?.addEventListener("click", () => {
    store.displayAdjust = { ev: 0, wbTemp: 0, wbTint: 0, contrast: 0 };
    syncGpuAdjustControls();
    viewport?.updateShaderAdjustments(store.displayAdjust);
  });

  document.getElementById("btn-preview-roi")?.addEventListener("click", () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    if (store.previewRoi && !store.previewRoiMode) {
      store.previewRoi = null;
      store.previewRoiMode = false;
      viewport.clearLivePreview();
      showToast("已清除 1:1 局部快测框");
    } else {
      store.previewRoiMode = !store.previewRoiMode;
    }
    updateTopbarControls();
    viewport.draw();
  });

  document.getElementById("btn-ruler-mode")?.addEventListener("click", () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    store.rulerMode = !store.rulerMode;
    if (!store.rulerMode) {
      store.rulerLine = null;
      store.rulerResult = null;
    }
    updateTopbarControls();
    viewport.draw();
  });

  document.getElementById("btn-loupe-toggle")?.addEventListener("click", () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    store.loupeZoom = store.loupeZoom === 0 ? 4 : store.loupeZoom === 4 ? 8 : 0;
    updateTopbarControls();
    viewport.draw();
    showToast(store.loupeZoom > 0 ? `已开启 ${store.loupeZoom}× 像素放大镜` : "已关闭像素放大镜");
  });

  document.getElementById("btn-psf-probe")?.addEventListener("click", () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    store.psfProbeMode = !store.psfProbeMode;
    updateTopbarControls();
    viewport.draw();
  });

  document.getElementById("btn-close-psf-probe")?.addEventListener("click", () => {
    document.getElementById("psf-probe-card")?.classList.add("hidden");
  });

  const expModal = document.getElementById("export-modal");
  const expTrigger = document.getElementById("btn-export-modal");
  const expFormat = document.getElementById("export-fmt");
  const expStfRow = document.getElementById("export-stf-row");
  const updateExportControls = () => {
    const doc = store.getActiveDoc();
    const fmt = expFormat.value;
    document.getElementById("export-icc-row").classList.toggle(
      "hidden", fmt === "fits" || fmt === "xisf" || doc?.channels !== 3
    );
    expStfRow.classList.toggle("hidden", !doc?.stf_enabled || !["png", "jpeg"].includes(fmt));
  };
  const closeExport = () => {
    expModal.classList.add("hidden");
    expTrigger.focus();
  };
  expTrigger.addEventListener("click", () => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    document.getElementById("export-image-name").textContent = doc.name;
    updateExportControls();
    expModal.classList.remove("hidden");
    expFormat.focus();
  });
  expFormat.addEventListener("change", updateExportControls);
  document.getElementById("btn-close-export").addEventListener("click", closeExport);
  expModal.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeExport();
  });
  document.getElementById("btn-confirm-export").addEventListener("click", async (e) => {
    const doc = store.getActiveDoc();
    if (!doc) return;
    const fmt = expFormat.value;
    const applyStf = !expStfRow.classList.contains("hidden") && document.getElementById("export-apply-stf").checked;
    const icc = document.getElementById("export-icc")?.value || "srgb";
    closeExport();
    e.target.disabled = true;
    try {
      const res = await api.runWithJobHUD(
        () =>
          api.submitJob({
            kind: "export",
            doc_id: doc.id,
            params: { fmt, apply_stf: applyStf, icc_profile: icc },
            title: `全尺寸导出 (${fmt.toUpperCase()})`,
          }),
        `全尺寸导出 (${fmt.toUpperCase()})`
      );
      if (res._jobId) {
        window.location.href = api.jobDownloadUrl(res._jobId);
      }
      showToast(`导出已就绪：${res.filename || doc.name}`);
    } catch (err) {
      if (!err?.cancelled) showToast(err.message, "error");
    } finally {
      e.target.disabled = false;
    }
  });

  const vc = document.getElementById("viewport-container");
  vc.addEventListener("dragover", (e) => e.preventDefault());
  vc.addEventListener("drop", (e) => {
    e.preventDefault();
    if (e.dataTransfer?.files?.length) handleFileUploads(e.dataTransfer.files);
  });

  window.addEventListener("keydown", async (e) => {
    const tag = document.activeElement?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

    if ((e.code === "Space" || e.key === "\\") && !e.repeat && tag !== "BUTTON") {
      const doc = store.getActiveDoc();
      if (doc && doc.history_index > 0) {
        e.preventDefault();
        store.blinkActive = true;
        document.getElementById("blink-badge").classList.remove("hidden");
        viewport.draw();
      }
    } else if (e.key === "/") {
      e.preventDefault();
      store.processCategory = null;
      setLibraryOpen(true);
    } else if (e.key === "a" || e.key === "A") {
      document.getElementById("btn-stf-toggle").click();
    } else if (e.key === "m" || e.key === "M") {
      document.getElementById("btn-quick-local-mask")?.click();
    } else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") {
      e.preventDefault();
      if (e.shiftKey) document.getElementById("btn-redo").click();
      else document.getElementById("btn-undo").click();
    }
  });

  window.addEventListener("keyup", (e) => {
    if ((e.code === "Space" || e.key === "\\") && store.blinkActive) {
      store.blinkActive = false;
      document.getElementById("blink-badge").classList.add("hidden");
      viewport.draw();
    }
  });
}

async function bootstrap() {
  viewport = new ViewportController(
    document.getElementById("viewport-canvas"),
    document.getElementById("viewport-container"),
    renderDbeSampleCount,
    () => {
      const el = document.getElementById("roi-readout");
      if (el && store.roi) {
        el.textContent = `x=${store.roi.x}, y=${store.roi.y}, ${store.roi.w}×${store.roi.h}`;
      }
      updateTopbarControls();
    },
    () => {
      const srcEl = document.getElementById("clone-source-readout");
      if (srcEl) {
        srcEl.textContent = store.cloneSource
          ? `(${store.cloneSource.x}, ${store.cloneSource.y})`
          : "未设置 (请在画布 Shift+点击 取样)";
      }
      const cntEl = document.getElementById("clone-stroke-count");
      if (cntEl) cntEl.textContent = String(store.cloneStrokes.length);
      const pickBtn = document.getElementById("btn-cs-pick");
      if (pickBtn) pickBtn.textContent = store.clonePickingSource ? "请在画布点击源点..." : "重设取样源点";
    },
    async (line) => {
      const doc = store.getActiveDoc();
      if (!doc || !line) return;
      try {
        store.rulerResult = await api.measureDistance({
          doc_id: doc.id,
          x1: line.x1,
          y1: line.y1,
          x2: line.x2,
          y2: line.y2,
        });
        viewport.draw();
        if (store.rulerResult.has_wcs) {
          showToast(`角距: ${store.rulerResult.arcmin}′ (${store.rulerResult.arcsec}″) · PA ${store.rulerResult.pa_deg}°`);
        }
      } catch (_) {}
    },
    () => {
      const cnt = document.getElementById("mk-game-count");
      if (cnt) cnt.textContent = String(store.gameEllipses.length);
      if (store.activeProcessId === "starscape_stack" && store.gameEllipses.length > 0) {
        const activeDoc = store.getActiveDoc();
        const ell = store.gameEllipses[store.gameEllipses.length - 1];
        store.gameEllipses = [ell];
        if (activeDoc && activeDoc.width > 0 && activeDoc.height > 0) {
          const inp = document.getElementById("nc-subject-ellipse");
          if (inp) {
            const cx = Math.max(0, Math.min(1, ell.cx / activeDoc.width)).toFixed(3);
            const cy = Math.max(0, Math.min(1, ell.cy / activeDoc.height)).toFixed(3);
            const rx = Math.max(0.01, Math.min(0.5, ell.rx / activeDoc.width)).toFixed(3);
            const ry = Math.max(0.01, Math.min(0.5, ell.ry / activeDoc.height)).toFixed(3);
            inp.value = `${cx},${cy},${rx},${ry}`;
          }
        }
      }
    },
    async (ix, iy) => {
      const doc = store.getActiveDoc();
      if (!doc) return;
      try {
        const res = await api.starProbe(doc.id, ix, iy, 15);
        const card = document.getElementById("psf-probe-card");
        const metricsEl = document.getElementById("psf-probe-metrics");
        const chart = document.getElementById("psf-probe-chart");
        if (card) card.classList.remove("hidden");
        if (metricsEl) {
          const satTag = res.saturated ? ` · <span style="color:#e26d6d;">饱和过曝</span>` : "";
          metricsEl.innerHTML = `质心 (${res.x}, ${res.y}) · FWHM <b>${res.fwhm}px</b> · 偏心率 <b>${res.eccentricity}</b><br/>Moffat β=${res.beta} · θ=${res.theta_deg}° · SNR ${res.snr} · ≈${res.est_mag}m${satTag}`;
        }
        if (chart && res.radial_profile?.length) {
          const c2 = chart.getContext("2d");
          const w = chart.width;
          const h = chart.height;
          c2.clearRect(0, 0, w, h);
          c2.fillStyle = "#14161A";
          c2.fillRect(0, 0, w, h);
          const pts = res.radial_profile;
          const maxR = Math.max(1, pts[pts.length - 1].r);
          c2.save();
          c2.strokeStyle = "#E1A95F";
          c2.lineWidth = 1.2;
          c2.setLineDash([3, 3]);
          c2.beginPath();
          pts.forEach((pt, idx) => {
            const px = 8 + (pt.r / maxR) * (w - 16);
            const py = h - 8 - Math.max(0, Math.min(1, pt.fit)) * (h - 16);
            if (idx === 0) c2.moveTo(px, py);
            else c2.lineTo(px, py);
          });
          c2.stroke();
          c2.restore();
          c2.strokeStyle = "#4ec9d4";
          c2.lineWidth = 1.6;
          c2.beginPath();
          pts.forEach((pt, idx) => {
            const px = 8 + (pt.r / maxR) * (w - 16);
            const py = h - 8 - Math.max(0, Math.min(1, pt.obs)) * (h - 16);
            if (idx === 0) c2.moveTo(px, py);
            else c2.lineTo(px, py);
          });
          c2.stroke();
        }
      } catch (err) {
        showToast(err.message, "error");
      }
    },
    async () => {
      // Interactive local mask handle drag completed on canvas
      if (store.activeProcessId === "local_mask") {
        renderInspector();
      }
      if (store.getActiveDoc()) {
        await applyCurrentLocalMask();
      }
    }
  );
  // exposes viewport on window for automated Playwright/CDP FPS & pan latency probes
  window.__astrolabViewport = viewport;
  window.__astrolabStore = store;

  renderPresetCards();
  initProcessLibrary();
  if (store.workspaceTab === "pro") store.workspaceTab = "develop";
  applyWorkspaceTab(store.workspaceTab, false);
  initTopbarAndShortcuts();
  initCanvasShell();
  initWorkflowAndRecipes();
  initBlinkModal();
  initStackingModal(async (fit) => {
    await refreshWorkspace(fit);
    renderInspector();
  });

  try {
    const [docRes, catRes, astRes] = await Promise.all([
      api.listDocuments(),
      api.getCatalog(),
      api.getAstrometryCatalog(),
    ]);
    for (const item of catRes.processes || []) {
      catalogMap[item.id] = item;
    }
    astrometryCatalog = astRes.objects || [];
    store.astrometrySummary = astRes.summary || null;
    store.documents = docRes.documents || [];
    if (store.documents.length > 0) {
      store.activeDocId = store.documents[0].id;
    }
    await refreshWorkspace(true);
    renderInspector();
  } catch (err) {
    showToast(`后端连接失败: ${err.message}`, "error");
  }
}

bootstrap();
