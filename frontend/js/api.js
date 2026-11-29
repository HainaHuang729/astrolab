/** REST API client for AstroLab backend. */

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

  uploadDocument: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return requestJSON("/api/documents/upload", { method: "POST", body: fd });
  },

  createDemoDocument: () =>
    requestJSON("/api/documents/demo", { method: "POST" }),

  getDocument: (docId) => requestJSON(`/api/documents/${docId}`),

  getDocumentQuality: (docId) => requestJSON(`/api/documents/${docId}/quality`),

  getDocumentRecipe: (docId) => requestJSON(`/api/documents/${docId}/recipe`),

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
    `/api/documents/${docId}/preview?version=${version}&t=${nonce}`,

  exportUrl: (docId, fmt, applyStf, iccProfile = "srgb") =>
    `/api/documents/${docId}/export?fmt=${encodeURIComponent(fmt)}&apply_stf=${applyStf ? "true" : "false"}&icc_profile=${encodeURIComponent(iccProfile)}`,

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

  openLocalFile: (path) =>
    requestJSON("/api/documents/open-local", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path }),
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
