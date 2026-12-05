/** REST & SSE API client for AstroLab v9.0 backend. */

async function requestJSON(url, options = {}) {
  const res = await fetch(url, options);
  if (!res.ok) {
    let msg = `请求失败 (${res.status})`;
    try {
      const err = await res.json();
      if (err && err.detail) {
        msg = Array.isArray(err.detail)
          ? err.detail.map((d) => d.msg || JSON.stringify(d)).join("; ")
          : typeof err.detail === "string"
            ? err.detail
            : JSON.stringify(err.detail);
      }
    } catch (_) {
      // ignore non-JSON errors
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  listDocuments: () => requestJSON("/api/documents"),

  uploadDocument: (file, rawMode = "astro_linear") => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("raw_mode", rawMode);
    return requestJSON("/api/documents/upload", { method: "POST", body: fd });
  },

  switchRawMode: (docId, rawMode) =>
    requestJSON(`/api/documents/${docId}/raw-mode`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ raw_mode: rawMode }),
    }),

  createDemoDocument: (sample = "nebula") =>
    requestJSON(`/api/documents/demo?sample=${encodeURIComponent(sample)}`, { method: "POST" }),

  getDocument: (docId) => requestJSON(`/api/documents/${docId}`),

  getDocumentQuality: (docId) => requestJSON(`/api/documents/${docId}/quality`),

  getDocumentRecipe: (docId) => requestJSON(`/api/documents/${docId}/recipe`),

  getRecipe: (docId) => requestJSON(`/api/documents/${docId}/recipe`),

  deleteDocument: (docId) =>
    requestJSON(`/api/documents/${docId}`, { method: "DELETE" }),

  duplicateDocument: (docId) =>
    requestJSON(`/api/documents/${docId}/duplicate`, { method: "POST" }),

  undo: (docId) =>
    requestJSON(`/api/documents/${docId}/undo`, { method: "POST" }),

  redo: (docId) =>
    requestJSON(`/api/documents/${docId}/redo`, { method: "POST" }),

  jumpHistory: (docId, idx) =>
    requestJSON(`/api/documents/${docId}/history/${idx}`, { method: "POST" }),

  toggleHistoryStep: (docId, idx) =>
    requestJSON(`/api/documents/${docId}/history/${idx}/toggle`, { method: "POST" }),

  editHistoryStep: (docId, idx, params) =>
    requestJSON(`/api/documents/${docId}/history/${idx}/edit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ params }),
    }),

  deleteHistoryStep: (docId, idx) =>
    requestJSON(`/api/documents/${docId}/history/${idx}`, { method: "DELETE" }),

  getHistogram: (docId, xMin = 0, xMax = 1) =>
    requestJSON(`/api/documents/${docId}/histogram?x_min=${encodeURIComponent(xMin)}&x_max=${encodeURIComponent(xMax)}`),

  probePixel: (docId, x, y) =>
    requestJSON(`/api/documents/${docId}/probe?x=${x}&y=${y}`),

  updateSTF: (docId, payload) =>
    requestJSON(`/api/documents/${docId}/stf`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  bakeSTF: (docId) =>
    requestJSON(`/api/documents/${docId}/stf/apply`, { method: "POST" }),

  previewUrl: (docId, version = "current", nonce = Date.now()) =>
    `/api/documents/${docId}/preview?version=${encodeURIComponent(version)}&t=${nonce}`,

  exportUrl: (docId, fmt, applyStf, iccProfile = "srgb") =>
    `/api/documents/${docId}/export?fmt=${encodeURIComponent(fmt)}&apply_stf=${applyStf ? "true" : "false"}&icc_profile=${encodeURIComponent(iccProfile)}`,

  // --- Virtual Snapshots & Batch Export (v9.0) ---

  listSnapshots: (docId) => requestJSON(`/api/documents/${docId}/snapshots`),

  createSnapshot: (docId, name, viewportAdjust = null) =>
    requestJSON(`/api/documents/${docId}/snapshots`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, viewport_adjust: viewportAdjust }),
    }),

  restoreSnapshot: (docId, snapId) =>
    requestJSON(`/api/documents/${docId}/snapshots/${encodeURIComponent(snapId)}/restore`, {
      method: "POST",
    }),

  forkSnapshot: (docId, snapId) =>
    requestJSON(`/api/documents/${docId}/snapshots/${encodeURIComponent(snapId)}/fork`, {
      method: "POST",
    }),

  deleteSnapshot: (docId, snapId) =>
    requestJSON(`/api/documents/${docId}/snapshots/${encodeURIComponent(snapId)}`, {
      method: "DELETE",
    }),

  batchExportSnapshotsBlob: async (docId, payload) => {
    const res = await fetch(`/api/documents/${docId}/snapshots/batch-export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let detail = `批量导出失败 (${res.status})`;
      try {
        const j = await res.json();
        if (j?.detail) detail = j.detail;
      } catch (_) {}
      throw new Error(detail);
    }
    return res.blob();
  },

  // --- Async Job Queue & SSE Real-Time Progress (v9.0) ---

  submitJob: (payload) =>
    requestJSON("/api/jobs/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  submitStackingUploadJob: (formData) =>
    requestJSON("/api/jobs/stacking-upload", {
      method: "POST",
      body: formData,
    }),

  getJob: (jobId) => requestJSON(`/api/jobs/${encodeURIComponent(jobId)}`),

  cancelJob: (jobId) =>
    requestJSON(`/api/jobs/${encodeURIComponent(jobId)}/cancel`, {
      method: "POST",
    }),

  jobDownloadUrl: (jobId) => `/api/jobs/${encodeURIComponent(jobId)}/download`,

  watchJobSSE: (jobId, onUpdate) =>
    new Promise((resolve, reject) => {
      const es = new EventSource(`/api/jobs/${encodeURIComponent(jobId)}/events`);
      let settled = false;
      const finish = (fn, arg) => {
        if (settled) return;
        settled = true;
        es.close();
        fn(arg);
      };

      const handlePayload = (e) => {
        try {
          const data = JSON.parse(e.data);
          if (onUpdate) onUpdate(data);
          if (data.status === "completed") {
            finish(resolve, data);
          } else if (data.status === "cancelled") {
            const err = new Error("任务已取消");
            err.cancelled = true;
            finish(reject, err);
          } else if (data.status === "failed") {
            finish(reject, new Error(data.error || "后台任务执行失败"));
          }
        } catch (_) {}
      };

      for (const evName of ["queued", "progress", "completed", "cancelled", "error"]) {
        es.addEventListener(evName, handlePayload);
      }
      es.onerror = async () => {
        if (settled) return;
        try {
          const st = await requestJSON(`/api/jobs/${encodeURIComponent(jobId)}`);
          if (onUpdate) onUpdate(st);
          if (st.status === "completed") finish(resolve, st);
          else if (st.status === "cancelled") {
            const err = new Error("任务已取消");
            err.cancelled = true;
            finish(reject, err);
          } else if (st.status === "failed") {
            finish(reject, new Error(st.error || "后台任务执行失败"));
          }
        } catch (pollErr) {
          finish(reject, pollErr);
        }
      };
    }),

  runWithJobHUD: async (submitFn, fallbackTitle = "后台任务") => {
    const bar = document.getElementById("job-progress-bar");
    const titleEl = document.getElementById("job-title-text");
    const stageEl = document.getElementById("job-stage-text");
    const pctEl = document.getElementById("job-pct-text");
    const elapsedEl = document.getElementById("job-elapsed-text");
    const fillEl = document.getElementById("job-progress-fill");
    const cancelBtn = document.getElementById("btn-job-cancel");

    const snap = await submitFn();
    const jobId = snap.job_id || snap.id;
    const t0 = performance.now();

    const syncHud = (data) => {
      if (!bar) return;
      bar.classList.remove("hidden");
      const pct = Math.max(0, Math.min(100, Math.round((Number(data.progress) || 0) * 100)));
      if (titleEl) titleEl.textContent = data.title || fallbackTitle;
      if (stageEl) {
        stageEl.textContent = data.detail ? `${data.stage || "处理中"} · ${data.detail}` : (data.stage || "处理中...");
      }
      if (pctEl) pctEl.textContent = `${pct}%`;
      if (fillEl) fillEl.style.width = `${pct}%`;
      if (elapsedEl) {
        const elSec = data.elapsed_s != null ? Number(data.elapsed_s) : (performance.now() - t0) / 1000.0;
        elapsedEl.textContent = `${elSec.toFixed(1)}s`;
      }
    };

    syncHud(snap);
    if (cancelBtn) {
      cancelBtn.disabled = false;
      cancelBtn.textContent = "取消";
      cancelBtn.onclick = async () => {
        cancelBtn.disabled = true;
        cancelBtn.textContent = "取消中...";
        try {
          await requestJSON(`/api/jobs/${encodeURIComponent(jobId)}/cancel`, { method: "POST" });
        } catch (_) {}
      };
    }

    const tick = setInterval(() => {
      if (elapsedEl) {
        elapsedEl.textContent = `${((performance.now() - t0) / 1000.0).toFixed(1)}s`;
      }
    }, 100);

    try {
      const done = await api.watchJobSSE(jobId, syncHud);
      const out = done.result ? { ...done.result, _jobId: jobId, _jobSnap: done } : { _jobId: jobId, _jobSnap: done };
      return out;
    } finally {
      clearInterval(tick);
      if (bar) bar.classList.add("hidden");
      if (cancelBtn) cancelBtn.onclick = null;
    }
  },

  // --- Local Parametric / Semantic Masks & Standard Processes ---

  attachLocalMask: (docId, spec, inverted = false, showOverlay = true, enabled = true) =>
    requestJSON("/api/processes/mask/local", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        doc_id: docId,
        spec,
        enabled,
        inverted,
        show_overlay: showOverlay,
      }),
    }),

  runProcess: (endpoint, payload) =>
    requestJSON(`/api/processes/${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getCatalog: () => requestJSON("/api/processes/catalog"),

  runGenericProcess: (docId, op, params) =>
    requestJSON("/api/processes/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doc_id: docId, op, params }),
    }),

  previewGenericProcess: async (docId, op, params, maxDim = 900, previewRoi = null) => {
    const body = { doc_id: docId, op, params, max_dim: maxDim };
    if (previewRoi) body.preview_roi = previewRoi;
    const res = await fetch("/api/processes/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(`实时预览失败 (${res.status})`);
    return res.blob();
  },

  getDynamicPsf: (docId) =>
    requestJSON("/api/processes/dynamic-psf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doc_id: docId }),
    }),

  runBenchmark: () => requestJSON("/api/benchmark/run", { method: "POST" }),

  blinkInspect: (files) => {
    const fd = new FormData();
    for (const f of files) fd.append("files", f);
    return requestJSON("/api/blink/inspect", { method: "POST", body: fd });
  },

  getAstrometryCatalog: () => requestJSON("/api/astrometry/catalog"),

  solveAstrometry: (payload) =>
    requestJSON("/api/astrometry/solve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getAnnotations: (docId, layers = null) => {
    if (!layers) return requestJSON(`/api/astrometry/annotations/${docId}`);
    const cats = ["messier", "caldwell_ngc", "sharpless", "barnard", "custom"].filter((k) => layers[k] !== false).join(",");
    const q = new URLSearchParams({
      grid: layers.grid !== false ? "true" : "false",
      stars: layers.stars !== false ? "true" : "false",
      compass: layers.compass !== false ? "true" : "false",
      catalogs: cats,
    });
    return requestJSON(`/api/astrometry/annotations/${docId}?${q.toString()}`);
  },

  queryGaia: (docId, radiusDeg = 0.8) =>
    requestJSON(`/api/astrometry/gaia-query/${docId}?radius_deg=${radiusDeg}`, { method: "POST" }),

  getCatalogDbStats: () => requestJSON("/api/catalog/db/stats"),

  importCatalogCsv: (file, catalogName = "custom", kind = "stars") => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("catalog_name", catalogName);
    fd.append("kind", kind);
    return requestJSON("/api/catalog/db/import-csv", { method: "POST", body: fd });
  },

  clearCustomCatalog: (catalogName = "custom") =>
    requestJSON(`/api/catalog/db/custom?catalog_name=${encodeURIComponent(catalogName)}`, { method: "DELETE" }),

  exportAnnotatedUrl: (docId, layers = null, nameplate = false) => {
    const cats = layers
      ? ["messier", "caldwell_ngc", "sharpless", "barnard", "custom"].filter((k) => layers[k] !== false).join(",")
      : "messier,caldwell_ngc,sharpless,barnard,custom";
    const q = new URLSearchParams({
      catalogs: cats,
      grid: layers?.grid !== false ? "true" : "false",
      stars: layers?.stars !== false ? "true" : "false",
      compass: layers?.compass !== false ? "true" : "false",
      nameplate: nameplate ? "true" : "false",
    });
    return `/api/documents/${docId}/export-annotated?${q.toString()}`;
  },

  stitchMosaicForm: (formData) =>
    requestJSON("/api/mosaic/stitch", { method: "POST", body: formData }),

  hdrCompose: (payload) =>
    requestJSON("/api/hdr/compose", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  hdrDemo: () => requestJSON("/api/hdr/demo", { method: "POST" }),

  cometAlign: (payload) =>
    requestJSON("/api/comet/align", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  cometDemo: () => requestJSON("/api/comet/demo", { method: "POST" }),

  dynamicAlign: (payload) =>
    requestJSON("/api/align/dynamic", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  measureDistance: (payload) =>
    requestJSON("/api/astrometry/measure", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  cacheStats: () => requestJSON("/api/system/cache"),

  aberrationInspector: (docId, tileSize = 128) =>
    requestJSON(`/api/diagnostics/aberration/${docId}?tile_size=${tileSize}`, { method: "POST" }),

  tiltHeatmapUrl: (docId, nonce = Date.now()) =>
    `/api/diagnostics/tilt-heatmap/${docId}?t=${nonce}`,

  smartAdvisor: (docId) => requestJSON(`/api/diagnostics/advisor/${docId}`),

  aiStatus: () => requestJSON("/api/ai/status"),

  aiUploadModel: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return requestJSON("/api/ai/models/upload", { method: "POST", body: fd });
  },

  aiDeleteModel: (name) =>
    requestJSON(`/api/ai/models/${encodeURIComponent(name)}`, { method: "DELETE" }),

  aiRun: (payload) =>
    requestJSON("/api/ai/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getAccelStatus: () => requestJSON("/api/system/accel"),

  pickLocalPath: (mode = "file", prompt = "选择天文图像") =>
    requestJSON("/api/system/pick-path", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode, prompt }),
    }),

  buildMacApp: (outputDir = null) =>
    requestJSON("/api/system/build-app", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ output_dir: outputDir }),
    }),

  blinkInspectLocal: (directory) =>
    requestJSON("/api/blink/inspect-local", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ directory }),
    }),

  blinkTimelapseBlob: async (payload) => {
    const res = await fetch("/api/blink/timelapse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const msg = await res.text();
      throw new Error(msg || "延时 GIF 导出失败");
    }
    return res.blob();
  },

  starAlign: (payload) =>
    requestJSON("/api/align/star", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  nsgNormalize: (payload) =>
    requestJSON("/api/align/nsg", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  updateHeader: (docId, payload) =>
    requestJSON(`/api/documents/${docId}/header`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  openLocalFile: (path, rawMode = "astro_linear") =>
    requestJSON("/api/documents/open-local", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path, raw_mode: rawMode }),
    }),

  scanLocalDir: (directory) =>
    requestJSON("/api/documents/scan-local-dir", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ directory }),
    }),

  runLocalWbpp: (payload) =>
    requestJSON("/api/stacking/wbpp-local", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  runMosaicDemo: (featherPx = 48, matchGradients = true, blendMode = "feather") =>
    requestJSON(
      `/api/mosaic/demo?feather_px=${featherPx}&match_gradients=${matchGradients ? "true" : "false"}&blend_mode=${encodeURIComponent(blendMode)}`,
      { method: "POST" }
    ),

  projectSaveUrl: (docId) => `/api/documents/${docId}/project/save`,

  loadProjectFile: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return requestJSON("/api/documents/project/load", { method: "POST", body: fd });
  },

  runBatchApply: (docIds, steps) =>
    requestJSON("/api/batch/apply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doc_ids: docIds, steps }),
    }),

  getMgcSurveys: () => requestJSON("/api/mgc/surveys"),

  runMgc: (payload) =>
    requestJSON("/api/processes/mgc", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  runSpfc: (payload) =>
    requestJSON("/api/processes/spfc", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  runContinuumBlend: (payload) =>
    requestJSON("/api/processes/continuum-blend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  runImageBlend: (payload) =>
    requestJSON("/api/processes/image-blend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  starProbe: (docId, x, y, boxRadius = 15) =>
    requestJSON("/api/diagnostics/star-probe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doc_id: docId, x, y, box_radius: boxRadius }),
    }),

  aiHub: () => requestJSON("/api/ai/hub"),

  aiDownloadModel: (payload) =>
    requestJSON("/api/ai/models/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  luckyStackUpload: (formData) =>
    requestJSON("/api/v95/lucky/stack", { method: "POST", body: formData }),

  luckyStackDemo: (keepFraction = 0.30, apSize = 40) =>
    requestJSON(`/api/v95/lucky/demo?keep_fraction=${keepFraction}&ap_size=${apSize}`, { method: "POST" }),

  starscapeStackUpload: (formData) =>
    requestJSON("/api/v95/starscape/dual-stack", { method: "POST", body: formData }),

  starscapeStackDocs: (payload) =>
    requestJSON("/api/v95/starscape/from-docs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  starscapeStackDemo: () =>
    requestJSON("/api/v95/starscape/demo", { method: "POST" }),

  nightscapeComposite: (payload) =>
    requestJSON("/api/v95/nightscape/composite", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  listGaiaPacks: () => requestJSON("/api/v95/gaia-packs"),

  installGaiaPack: (packId, starCount = 1200) =>
    requestJSON("/api/v95/gaia-packs/install", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pack_id: packId, star_count: starCount }),
    }),

  getGpuV10Info: () => requestJSON("/api/v10/gpu/info"),

  runStackingForm: (formData) =>
    requestJSON("/api/stacking/run", { method: "POST", body: formData }),

  runStackingDemo: (params = {}) => {
    const q = new URLSearchParams({
      integration_method: params.method || "winsorized_sigma",
      sigma_low: String(params.sigma_low ?? 2.8),
      sigma_high: String(params.sigma_high ?? 2.8),
      dark_optimization: params.dark_optimization ? "true" : "false",
      do_local_norm: params.do_local_norm ? "true" : "false",
      drizzle_scale: String(params.drizzle_scale ?? 1),
      use_quality_weights: params.use_quality_weights === false ? "false" : "true",
    });
    return requestJSON(`/api/stacking/demo?${q.toString()}`, { method: "POST" });
  },
};
