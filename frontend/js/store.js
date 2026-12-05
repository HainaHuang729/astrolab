/** Reactive application store for AstroLab darkroom UI. */

export const store = {
  documents: [],
  activeDocId: null,
  activeProcessId: "auto_crop",
  workspaceTools: { develop: "auto_crop", edit: "mas", pro: "auto_crop" },
  rawImportMode: "astro_linear", // astro_linear | photo_wb | cfa
  workspaceTab: (() => {
    try {
      const saved = localStorage.getItem("astrolab_workspace_tab");
      return saved === "edit" || saved === "pro" ? saved : "develop";
    } catch (_) {
      return "develop";
    }
  })(),
  leftPanelOpen: true,
  rightDrawerOpen: false,
  reviewTab: "images",
  processSearch: "",
  processCategory: null,
  histogramData: null,
  histLogScale: true,
  histZoom: 1,
  splitMode: false,
  splitPos: 0.5,
  blinkActive: false,
  dbeSamples: [],
  dbeRadius: 12,
  roiMode: false,
  roi: null,
  previewRoiMode: false,
  previewRoi: null,
  stfChannel: "ALL",
  displayAdjust: {
    ev: 0.0,
    wbTemp: 0.0,
    wbTint: 0.0,
    contrast: 0.0,
  },
  // Local parametric / semantic mask interactive state (v9.0)
  localMaskMode: "linear_gradient", // linear_gradient | radial | sky_ground
  localMaskEditHandles: false,
  localGrad: { x1: 0.5, y1: 0.18, x2: 0.5, y2: 0.68, feather: 0.85 },
  localRadial: { cx: 0.5, cy: 0.5, rx: 0.30, ry: 0.24, angle_deg: 0, feather: 0.40 },
  localSky: { target: "sky", feather_px: 14.0, horizon_bias: 0.0, refine_treeline: false },
  // Multi-version virtual snapshot comparison state (v9.0)
  compareSnapshotId: null, // when set, enables Side-by-Side 1:1 Sync Snapshot review
  activeJob: null,
  processIcons: (() => {
    try {
      return JSON.parse(localStorage.getItem("astrolab_process_icons_v65") || "[]");
    } catch (_) {
      return [];
    }
  })(),
  rulerMode: false,
  rulerLine: null,
  rulerResult: null,
  gameMode: false,
  gameEllipses: [],
  dynAlignPoints: [],
  wcsOverlay: false,
  wcsAnnotations: null,
  wcsLayers: {
    messier: true,
    caldwell_ngc: true,
    sharpless: true,
    barnard: true,
    custom: true,
    stars: true,
    grid: true,
    compass: true,
  },
  astrometrySummary: null,
  cloneSource: null,
  clonePickingSource: false,
  cloneRadius: 16,
  cloneOpacity: 1.0,
  cloneSoftness: 0.65,
  cloneStrokes: [],
  syncView: false,
  loupeZoom: 0,
  psfProbeMode: false,
  previewNonce: 1,

  getActiveDoc() {
    return this.documents.find((d) => d.id === this.activeDocId) || null;
  },

  upsertDocument(docSummary) {
    const idx = this.documents.findIndex((d) => d.id === docSummary.id);
    if (idx >= 0) {
      this.documents[idx] = docSummary;
    } else {
      this.documents.push(docSummary);
    }
  },
};

export function showToast(message, kind = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 3800);
}
