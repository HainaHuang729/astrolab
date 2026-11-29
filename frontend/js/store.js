/** Reactive application store for AstroLab darkroom UI. */

export const store = {
  documents: [],
  activeDocId: null,
  activeProcessId: "gc",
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
  processSearch: "",
  collapsedCats: {},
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
