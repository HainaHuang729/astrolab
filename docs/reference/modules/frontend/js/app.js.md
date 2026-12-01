# AstroLab reference for `frontend/js/app.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/app.js)

## `docSelectOptions`

```javascript
function docSelectOptions(allowNone = false)
```

Implementation excerpt

~~~javascript
const opts = allowNone ? [`<option value="">无</option>`] : [];
for (const d of store.documents) {
  opts.push(`<option value="${d.id}">${d.name} (${d.width}×${d.height})</option>`);
}
…
~~~

[Source](../../../../../frontend/js/app.js#L41-L47)

## `sliderField`

```javascript
function sliderField(id, label, min, max, step, value, fmt = (v) => v)
```

Implementation excerpt

~~~javascript
return `
  <div class="param-group">
    <div class="param-header">
      <label for="${id}">${label}</label>
…
~~~

[Source](../../../../../frontend/js/app.js#L49-L59)

## `bindSliderReadout`

```javascript
function bindSliderReadout(id, fmt = (v) => v)
```

Implementation excerpt

~~~javascript
const el = document.getElementById(id);
const valEl = document.getElementById(`${id}-val`);
if (!el || !valEl) return;
el.addEventListener("input", () => {
…
~~~

[Source](../../../../../frontend/js/app.js#L61-L68)

## `buildCurrentLocalMaskSpec`

```javascript
function buildCurrentLocalMaskSpec()
```

Implementation excerpt

~~~javascript
const mode = store.localMaskMode || "linear_gradient";
if (mode === "radial") {
  return {
    type: "radial",
…
~~~

[Source](../../../../../frontend/js/app.js#L70-L100)

## `applyCurrentLocalMask`

```javascript
async function applyCurrentLocalMask(showOverlayOverride = null)
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
if (!doc) return;
const invChk = document.getElementById("lm-invert");
const ovChk = document.getElementById("lm-overlay");
…
~~~

[Source](../../../../../frontend/js/app.js#L102-L124)

## `syncDocLocalMaskToStore`

```javascript
function syncDocLocalMaskToStore(doc)
```

Implementation excerpt

~~~javascript
if (!doc || !doc.mask_spec) return;
const sp = doc.mask_spec;
const kind = String(sp.type || sp.mode || "").toLowerCase();
if (kind === "linear_gradient" || kind === "gradient") {
…
~~~

[Source](../../../../../frontend/js/app.js#L126-L157)

## `refreshWorkspace`

```javascript
async function refreshWorkspace(fitIfNewDoc = false)
```

Implementation excerpt

~~~javascript
const active = store.getActiveDoc();
const emptyEl = document.getElementById("viewport-empty");
if (emptyEl) emptyEl.classList.toggle("hidden", Boolean(active));
const metaEl = document.getElementById("canvas-doc-meta");
…
~~~

[Source](../../../../../frontend/js/app.js#L161-L220)

## `renderExifCard`

```javascript
function renderExifCard()
```

Implementation excerpt

~~~javascript
const detailsEl = document.getElementById("exif-card-details");
const badgeEl = document.getElementById("exif-raw-badge");
const bodyEl = document.getElementById("exif-card-body");
if (!detailsEl || !bodyEl) return;
…
~~~

[Source](../../../../../frontend/js/app.js#L222-L330)

## `renderSnapshots`

```javascript
function renderSnapshots()
```

Implementation excerpt

~~~javascript
const listEl = document.getElementById("snapshot-list");
const countEl = document.getElementById("snapshot-count");
const expBtn = document.getElementById("btn-batch-export-snapshots");
const createBtn = document.getElementById("btn-create-snapshot");
…
~~~

[Source](../../../../../frontend/js/app.js#L332-L416)

## `syncManualStfControls`

```javascript
function syncManualStfControls()
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
const shEl = document.getElementById("stf-sl-shadows");
const mtEl = document.getElementById("stf-sl-midtones");
const hiEl = document.getElementById("stf-sl-highlights");
…
~~~

[Source](../../../../../frontend/js/app.js#L418-L444)

## `syncGpuAdjustControls`

```javascript
function syncGpuAdjustControls()
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
const adj = store.displayAdjust;
for (const [id, key, fmt] of [
  ["gpu-sl-ev", "ev", (v) => (v >= 0 ? `+${v.toFixed(2)}` : v.toFixed(2))],
…
~~~

[Source](../../../../../frontend/js/app.js#L446-L463)

## `updateTopbarControls`

```javascript
function updateTopbarControls()
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
const stfBtn = document.getElementById("btn-stf-toggle");
const linkBtn = document.getElementById("btn-stf-link");
const bakeBtn = document.getElementById("btn-stf-bake");
…
~~~

[Source](../../../../../frontend/js/app.js#L465-L577)

## `selectProcess`

```javascript
function selectProcess(pid)
```

Implementation excerpt

~~~javascript
store.activeProcessId = pid;
store.workspaceTools[store.workspaceTab] = pid;
store.roiMode = false;
clearTimeout(livePreviewTimer);
…
~~~

[Source](../../../../../frontend/js/app.js#L579-L593)

## `renderPresetCards`

```javascript
function renderPresetCards()
```

Implementation excerpt

~~~javascript
const grid = document.getElementById("preset-grid");
if (!grid) return;
grid.innerHTML = PRESET_CARDS.map(
  (p) => `
…
~~~

[Source](../../../../../frontend/js/app.js#L595-L652)

## `renderStepGroup`

```javascript
function renderStepGroup(tab, stepList)
```

Implementation excerpt

~~~javascript
const stepperEl = document.getElementById(`${tab}-stepper`);
const subEl = document.getElementById(`${tab}-subtools`);
if (!stepperEl || !subEl) return null;
const doc = store.getActiveDoc();
…
~~~

[Source](../../../../../frontend/js/app.js#L654-L701)

## `renderWorkflowStepBar`

```javascript
function renderWorkflowStepBar()
```

Implementation excerpt

~~~javascript
const devCur = renderStepGroup("develop", DEVELOP_STEPS);
const editCur = renderStepGroup("edit", EDIT_STEPS);

const doc = store.getActiveDoc();
…
~~~

[Source](../../../../../frontend/js/app.js#L703-L743)

## `applyWorkspaceTab`

```javascript
function applyWorkspaceTab(tab, persist = true)
```

Implementation excerpt

~~~javascript
const next = tab === "edit" || tab === "pro" ? tab : "develop";
store.workspaceTab = next;
if (store.activeProcessId !== store.workspaceTools[next]) {
  store.activeProcessId = store.workspaceTools[next];
…
~~~

[Source](../../../../../frontend/js/app.js#L745-L780)

## `openQualityModal`

```javascript
async function openQualityModal(docId)
```

Implementation excerpt

~~~javascript
const modal = document.getElementById("quality-modal");
const titleEl = document.getElementById("quality-modal-title");
const bodyEl = document.getElementById("quality-modal-body");
modal.classList.remove("hidden");
…
~~~

[Source](../../../../../frontend/js/app.js#L782-L838)

## `selectWorkspaceDocument`

```javascript
async function selectWorkspaceDocument(id)
```

Implementation excerpt

~~~javascript
if (id === store.activeDocId) return;
store.activeDocId = id;
store.compareSnapshotId = null;
store.dbeSamples = [];
…
~~~

[Source](../../../../../frontend/js/app.js#L840-L850)

## `closeWorkspaceDocument`

```javascript
async function closeWorkspaceDocument(id)
```

Implementation excerpt

~~~javascript
await api.deleteDocument(id);
viewport?.webgl?.clearDocCaches(id);
store.documents = store.documents.filter((doc) => doc.id !== id);
if (store.activeDocId === id) store.activeDocId = store.documents[0]?.id || null;
…
~~~

[Source](../../../../../frontend/js/app.js#L852-L858)

## `renderCanvasDocTabs`

```javascript
function renderCanvasDocTabs()
```

Implementation excerpt

~~~javascript
const bar = document.getElementById("canvas-doc-tabs");
if (!bar) return;
if (!store.documents.length) {
  bar.classList.add("hidden");
…
~~~

[Source](../../../../../frontend/js/app.js#L860-L904)

## `renderDocuments`

```javascript
function renderDocuments()
```

Implementation excerpt

~~~javascript
document.getElementById("doc-count").textContent = String(store.documents.length);
renderCanvasDocTabs();
renderReviewImages();
~~~

[Source](../../../../../frontend/js/app.js#L906-L910)

## `renderReviewImages`

```javascript
function renderReviewImages()
```

Implementation excerpt

~~~javascript
if (!store.rightDrawerOpen || store.reviewTab !== "images") return;
const list = document.getElementById("document-list");
const template = document.getElementById("document-card-template");
document.getElementById("review-image-summary").textContent = `${store.documents.length} 张图像`;
…
~~~

[Source](../../../../../frontend/js/app.js#L912-L943)

## `initReviewImages`

```javascript
function initReviewImages()
```

Implementation excerpt

~~~javascript
const list = document.getElementById("document-list");
list.addEventListener("click", async (event) => {
  const button = event.target.closest("button");
  const id = button?.closest(".doc-item")?.dataset.docId;
…
~~~

[Source](../../../../../frontend/js/app.js#L945-L968)

## `openEditStepModal`

```javascript
function openEditStepModal(doc, entry)
```

Implementation excerpt

~~~javascript
const modal = document.getElementById("edit-step-modal");
const titleEl = document.getElementById("edit-step-title");
const bodyEl = document.getElementById("edit-step-body");
if (!modal || !titleEl || !bodyEl) return;
…
~~~

[Source](../../../../../frontend/js/app.js#L970-L1033)

## `renderHistory`

```javascript
function renderHistory()
```

Implementation excerpt

~~~javascript
const list = document.getElementById("history-list");
const countEl = document.getElementById("history-count");
const footHistBtn = document.getElementById("btn-footer-history");
const doc = store.getActiveDoc();
…
~~~

[Source](../../../../../frontend/js/app.js#L1035-L1112)

## `renderProcessExplorer`

```javascript
function renderProcessExplorer(resetScroll = false)
```

Implementation excerpt

~~~javascript
if (store.workspaceTab !== "pro") return;

const container = document.getElementById("process-explorer");
const categoryList = document.getElementById("process-categories");
…
~~~

[Source](../../../../../frontend/js/app.js#L1114-L1209)

## `renderProcessExplorer.renderItems`

```javascript
renderItems = (section, title, items)
```

Implementation excerpt

~~~javascript
const heading = document.createElement("h3");
heading.className = "process-cat-title";
heading.textContent = title;
section.append(heading);
…
~~~

[Source](../../../../../frontend/js/app.js#L1146-L1175)

## `initProcessLibrary`

```javascript
function initProcessLibrary()
```

Implementation excerpt

~~~javascript
const categoryList = document.getElementById("process-categories");
for (const category of PROCESS_CATEGORIES) {
  const section = document.createElement("section");
  section.className = "process-category";
…
~~~

[Source](../../../../../frontend/js/app.js#L1211-L1248)

## `execProcess`

```javascript
async function execProcess(btnEl, endpoint, payload, postCb)
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
if (!doc && !endpoint.startsWith("channel-combine") && !endpoint.startsWith("star-recombine")) {
  showToast("请先打开或加载一张图像", "warn");
  return;
…
~~~

[Source](../../../../../frontend/js/app.js#L1250-L1283)

## `roiSelectorBlock`

```javascript
function roiSelectorBlock()
```

Implementation excerpt

~~~javascript
const txt = store.roi
  ? `x=${store.roi.x}, y=${store.roi.y}, ${store.roi.w}×${store.roi.h}`
  : "自动检测暗空背景";
return `
…
~~~

[Source](../../../../../frontend/js/app.js#L1285-L1298)

## `bindRoiButtons`

```javascript
function bindRoiButtons()
```

Implementation excerpt

~~~javascript
document.getElementById("btn-pick-roi")?.addEventListener("click", () => {
  if (!store.getActiveDoc()) return showToast("请先打开图像", "warn");
  store.roiMode = !store.roiMode;
  updateTopbarControls();
…
~~~

[Source](../../../../../frontend/js/app.js#L1300-L1314)

## `renderInspector`

```javascript
function renderInspector()
```

Implementation excerpt

~~~javascript
const titleEl = document.getElementById("inspector-title");
  const tierEl = document.getElementById("inspector-tier-badge");
  const body = document.getElementById("inspector-body");
  const pid = store.activeProcessId;
…
~~~

[Source](../../../../../frontend/js/app.js#L1316-L3683)

## `renderInspector.drawSpfcChart`

```javascript
drawSpfcChart = (info)
```

Implementation excerpt

~~~javascript
const cvs = document.getElementById("spfc-scatter-canvas");
const metaEl = document.getElementById("spfc-metrics");
if (!cvs || !info) return;
const ctx = cvs.getContext("2d");
…
~~~

[Source](../../../../../frontend/js/app.js#L1634-L1669)

## `renderInspector.drawSpfcChart.sx`

```javascript
sx = (v)
```

Implementation excerpt

~~~javascript
16 + ((v - minX) / Math.max(maxX - minX, 0.1)) * (cw - 26)
~~~

[Source](../../../../../frontend/js/app.js#L1655)

## `renderInspector.drawSpfcChart.sy`

```javascript
sy = (v)
```

Implementation excerpt

~~~javascript
ch - 14 - ((v - minY) / Math.max(maxY - minY, 0.1)) * (ch - 24)
~~~

[Source](../../../../../frontend/js/app.js#L1656)

## `renderInspector.refreshDbStats`

```javascript
refreshDbStats = async ()
```

Implementation excerpt

~~~javascript
try {
  const dbSt = await api.getCatalogDbStats();
  const el = document.getElementById("ast-db-stats");
  if (el) el.textContent = `SQLite: ${dbSt.total_stars} 星 / ${dbSt.total_dso} 深空天体 (${dbSt.size_kb} KB)`;
…
~~~

[Source](../../../../../frontend/js/app.js#L2406-L2412)

## `renderInspector.parsePair`

```javascript
parsePair = (txt)
```

Implementation excerpt

~~~javascript
const m = (txt || "").trim().split(/[,，\s]+/);
return m.length === 2 && Number.isFinite(Number(m[0])) && Number.isFinite(Number(m[1]))
  ? [Number(m[0]), Number(m[1])]
  : null;
~~~

[Source](../../../../../frontend/js/app.js#L3009-L3014)

## `renderInspector.refreshAiStatus`

```javascript
refreshAiStatus = async ()
```

Implementation excerpt

~~~javascript
try {
  const [st, hub] = await Promise.all([api.aiStatus(), api.aiHub()]);
  aiProfiles = st.profiles || {};
  const stEl = document.getElementById("ai-rt-status");
…
~~~

[Source](../../../../../frontend/js/app.js#L3575-L3600)

## `renderSchemaInspector`

```javascript
function renderSchemaInspector(spec, titleEl, body, doc)
```

Implementation excerpt

~~~javascript
titleEl.textContent = spec.name;

const fieldsHtml = spec.params
  .map((p) => {
…
~~~

[Source](../../../../../frontend/js/app.js#L3685-L3818)

## `renderSchemaInspector.readParams`

```javascript
readParams = ()
```

Implementation excerpt

~~~javascript
const out = {};
for (const p of spec.params) {
  const el = document.getElementById(`sch-${spec.id}-${p.name}`);
  if (!el) continue;
…
~~~

[Source](../../../../../frontend/js/app.js#L3733-L3744)

## `renderSchemaInspector.triggerPreview`

```javascript
triggerPreview = ()
```

Implementation excerpt

~~~javascript
const liveChk = document.getElementById("sch-live-preview");
if (!liveChk || !liveChk.checked || !doc) return;
clearTimeout(livePreviewTimer);
livePreviewTimer = setTimeout(async () => {
…
~~~

[Source](../../../../../frontend/js/app.js#L3746-L3758)

## `loadDemoNebula`

```javascript
async function loadDemoNebula()
```

Implementation excerpt

~~~javascript
const res = await api.createDemoDocument();
store.upsertDocument(res.document);
store.activeDocId = res.document.id;
await refreshWorkspace(true);
…
~~~

[Source](../../../../../frontend/js/app.js#L3820-L3826)

## `handleFileUploads`

```javascript
async function handleFileUploads(files)
```

Implementation excerpt

~~~javascript
for (const f of files) {
  try {
    const res = await api.uploadDocument(f, store.rawImportMode);
    store.upsertDocument(res.document);
…
~~~

[Source](../../../../../frontend/js/app.js#L3828-L3840)

## `initWorkflowAndRecipes`

```javascript
function initWorkflowAndRecipes()
```

Implementation excerpt

~~~javascript
// Snapshots creation & batch ZIP export (v9.0)
document.getElementById("btn-create-snapshot")?.addEventListener("click", async () => {
  const doc = store.getActiveDoc();
  if (!doc) return showToast("请先打开一张图像", "warn");
…
~~~

[Source](../../../../../frontend/js/app.js#L3842-L4170)

## `setWorkbenchDock`

```javascript
function setWorkbenchDock(side, open)
```

Implementation excerpt

~~~javascript
if (side === "left") store.leftPanelOpen = open;
else store.rightDrawerOpen = open;
if (open && matchMedia("(max-width: 900px)").matches) {
  if (side === "left") store.rightDrawerOpen = false;
…
~~~

[Source](../../../../../frontend/js/app.js#L4172-L4194)

## `selectReviewTab`

```javascript
function selectReviewTab(name)
```

Implementation excerpt

~~~javascript
store.reviewTab = name;
for (const tab of document.querySelectorAll("[data-review-tab]")) {
  const selected = tab.dataset.reviewTab === name;
  tab.setAttribute("aria-selected", String(selected));
…
~~~

[Source](../../../../../frontend/js/app.js#L4196-L4205)

## `bindTabKeys`

```javascript
function bindTabKeys(tablist)
```

Implementation excerpt

~~~javascript
const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
tablist.addEventListener("keydown", (event) => {
  const index = tabs.indexOf(event.target);
  if (index < 0) return;
…
~~~

[Source](../../../../../frontend/js/app.js#L4207-L4219)

## `bindToolbarMenu`

```javascript
function bindToolbarMenu(triggerId)
```

Implementation excerpt

~~~javascript
const trigger = document.getElementById(triggerId);
const panel = document.getElementById(trigger.getAttribute("aria-controls"));
const setOpen = (open) => {
  panel.classList.toggle("hidden", !open);
…
~~~

[Source](../../../../../frontend/js/app.js#L4221-L4246)

## `bindToolbarMenu.setOpen`

```javascript
setOpen = (open)
```

Implementation excerpt

~~~javascript
panel.classList.toggle("hidden", !open);
trigger.setAttribute("aria-expanded", String(open));
~~~

[Source](../../../../../frontend/js/app.js#L4224-L4227)

## `initTopbarAndShortcuts`

```javascript
function initTopbarAndShortcuts()
```

Implementation excerpt

~~~javascript
for (const key of ["develop", "edit", "pro"]) {
  document.getElementById(`btn-tab-${key}`).addEventListener("click", () => applyWorkspaceTab(key));
}
bindTabKeys(document.querySelector(".stage-tabs"));
…
~~~

[Source](../../../../../frontend/js/app.js#L4248-L4727)

## `initTopbarAndShortcuts.pushManualStf`

```javascript
pushManualStf = ()
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
if (!doc) return;
const sh = parseFloat(document.getElementById("stf-sl-shadows").value);
const mt = parseFloat(document.getElementById("stf-sl-midtones").value);
…
~~~

[Source](../../../../../frontend/js/app.js#L4489-L4537)

## `initTopbarAndShortcuts.pushGpuAdjust`

```javascript
pushGpuAdjust = ()
```

> WebGL2 Real-Time Display Adjustments (EV / WB Temp / Tint / Contrast)

[Source](../../../../../frontend/js/app.js#L4553-L4568)

## `initTopbarAndShortcuts.updateExportControls`

```javascript
updateExportControls = ()
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
const fmt = expFormat.value;
document.getElementById("export-icc-row").classList.toggle(
  "hidden", fmt === "fits" || fmt === "xisf" || doc?.channels !== 3
…
~~~

[Source](../../../../../frontend/js/app.js#L4630-L4637)

## `initTopbarAndShortcuts.closeExport`

```javascript
closeExport = ()
```

Implementation excerpt

~~~javascript
expModal.classList.add("hidden");
expTrigger.focus();
~~~

[Source](../../../../../frontend/js/app.js#L4638-L4641)

## `bootstrap`

```javascript
async function bootstrap()
```

Implementation excerpt

~~~javascript
viewport = new ViewportController(
  document.getElementById("viewport-canvas"),
  document.getElementById("viewport-container"),
  () => {
…
~~~

[Source](../../../../../frontend/js/app.js#L4729-L4872)
