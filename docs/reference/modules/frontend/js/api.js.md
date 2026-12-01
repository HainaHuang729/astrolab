# AstroLab reference for `frontend/js/api.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/api.js)

## `requestJSON`

```javascript
async function requestJSON(url, options = {})
```

Implementation excerpt

~~~javascript
const res = await fetch(url, options);
if (!res.ok) {
  let msg = `请求失败 (${res.status})`;
  try {
…
~~~

[Source](../../../../../frontend/js/api.js#L3-L22)

## `listDocuments`

```javascript
listDocuments: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/documents")
~~~

[Source](../../../../../frontend/js/api.js#L25)

## `uploadDocument`

```javascript
uploadDocument: (file, rawMode = "astro_linear")
```

Implementation excerpt

~~~javascript
const fd = new FormData();
fd.append("file", file);
fd.append("raw_mode", rawMode);
return requestJSON("/api/documents/upload", { method: "POST", body: fd });
~~~

[Source](../../../../../frontend/js/api.js#L27-L32)

## `switchRawMode`

```javascript
switchRawMode: (docId, rawMode)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/raw-mode`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ raw_mode: rawMode }),
…
~~~

[Source](../../../../../frontend/js/api.js#L34-L39)

## `createDemoDocument`

```javascript
createDemoDocument: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/documents/demo", { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L41-L42)

## `getDocument`

```javascript
getDocument: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}`)
~~~

[Source](../../../../../frontend/js/api.js#L44)

## `getDocumentQuality`

```javascript
getDocumentQuality: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/quality`)
~~~

[Source](../../../../../frontend/js/api.js#L46)

## `getDocumentRecipe`

```javascript
getDocumentRecipe: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/recipe`)
~~~

[Source](../../../../../frontend/js/api.js#L48)

## `getRecipe`

```javascript
getRecipe: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/recipe`)
~~~

[Source](../../../../../frontend/js/api.js#L50)

## `deleteDocument`

```javascript
deleteDocument: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}`, { method: "DELETE" })
~~~

[Source](../../../../../frontend/js/api.js#L52-L53)

## `duplicateDocument`

```javascript
duplicateDocument: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/duplicate`, { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L55-L56)

## `undo`

```javascript
undo: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/undo`, { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L58-L59)

## `redo`

```javascript
redo: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/redo`, { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L61-L62)

## `jumpHistory`

```javascript
jumpHistory: (docId, idx)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/history/${idx}`, { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L64-L65)

## `toggleHistoryStep`

```javascript
toggleHistoryStep: (docId, idx)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/history/${idx}/toggle`, { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L67-L68)

## `editHistoryStep`

```javascript
editHistoryStep: (docId, idx, params)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/history/${idx}/edit`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ params }),
…
~~~

[Source](../../../../../frontend/js/api.js#L70-L75)

## `deleteHistoryStep`

```javascript
deleteHistoryStep: (docId, idx)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/history/${idx}`, { method: "DELETE" })
~~~

[Source](../../../../../frontend/js/api.js#L77-L78)

## `getHistogram`

```javascript
getHistogram: (docId, xMin = 0, xMax = 1)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/histogram?x_min=${encodeURIComponent(xMin)}&x_max=${encodeURIComponent(xMax)}`)
~~~

[Source](../../../../../frontend/js/api.js#L80-L81)

## `probePixel`

```javascript
probePixel: (docId, x, y)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/probe?x=${x}&y=${y}`)
~~~

[Source](../../../../../frontend/js/api.js#L83-L84)

## `updateSTF`

```javascript
updateSTF: (docId, payload)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/stf`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L86-L91)

## `bakeSTF`

```javascript
bakeSTF: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/stf/apply`, { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L93-L94)

## `previewUrl`

```javascript
previewUrl: (docId, version = "current", nonce = Date.now())
```

Implementation excerpt

~~~javascript
`/api/documents/${docId}/preview?version=${encodeURIComponent(version)}&t=${nonce}`
~~~

[Source](../../../../../frontend/js/api.js#L96-L97)

## `exportUrl`

```javascript
exportUrl: (docId, fmt, applyStf, iccProfile = "srgb")
```

Implementation excerpt

~~~javascript
`/api/documents/${docId}/export?fmt=${encodeURIComponent(fmt)}&apply_stf=${applyStf ? "true" : "false"}&icc_profile=${encodeURIComponent(iccProfile)}`
~~~

[Source](../../../../../frontend/js/api.js#L99-L100)

## `listSnapshots`

```javascript
listSnapshots: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/snapshots`)
~~~

[Source](../../../../../frontend/js/api.js#L104)

## `createSnapshot`

```javascript
createSnapshot: (docId, name, viewportAdjust = null)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/snapshots`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ name, viewport_adjust: viewportAdjust }),
…
~~~

[Source](../../../../../frontend/js/api.js#L106-L111)

## `restoreSnapshot`

```javascript
restoreSnapshot: (docId, snapId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/snapshots/${encodeURIComponent(snapId)}/restore`, {
  method: "POST",
})
~~~

[Source](../../../../../frontend/js/api.js#L113-L116)

## `forkSnapshot`

```javascript
forkSnapshot: (docId, snapId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/snapshots/${encodeURIComponent(snapId)}/fork`, {
  method: "POST",
})
~~~

[Source](../../../../../frontend/js/api.js#L118-L121)

## `deleteSnapshot`

```javascript
deleteSnapshot: (docId, snapId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/snapshots/${encodeURIComponent(snapId)}`, {
  method: "DELETE",
})
~~~

[Source](../../../../../frontend/js/api.js#L123-L126)

## `batchExportSnapshotsBlob`

```javascript
batchExportSnapshotsBlob: async (docId, payload)
```

Implementation excerpt

~~~javascript
const res = await fetch(`/api/documents/${docId}/snapshots/batch-export`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L128-L143)

## `submitJob`

```javascript
submitJob: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/jobs/submit", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L147-L152)

## `submitStackingUploadJob`

```javascript
submitStackingUploadJob: (formData)
```

Implementation excerpt

~~~javascript
requestJSON("/api/jobs/stacking-upload", {
  method: "POST",
  body: formData,
})
~~~

[Source](../../../../../frontend/js/api.js#L154-L158)

## `getJob`

```javascript
getJob: (jobId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/jobs/${encodeURIComponent(jobId)}`)
~~~

[Source](../../../../../frontend/js/api.js#L160)

## `cancelJob`

```javascript
cancelJob: (jobId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/jobs/${encodeURIComponent(jobId)}/cancel`, {
  method: "POST",
})
~~~

[Source](../../../../../frontend/js/api.js#L162-L165)

## `jobDownloadUrl`

```javascript
jobDownloadUrl: (jobId)
```

Implementation excerpt

~~~javascript
`/api/jobs/${encodeURIComponent(jobId)}/download`
~~~

[Source](../../../../../frontend/js/api.js#L167)

## `watchJobSSE`

```javascript
watchJobSSE: (jobId, onUpdate)
```

Implementation excerpt

~~~javascript
new Promise((resolve, reject) => {
  const es = new EventSource(`/api/jobs/${encodeURIComponent(jobId)}/events`);
  let settled = false;
  const finish = (fn, arg) => {
…
~~~

[Source](../../../../../frontend/js/api.js#L169-L216)

## `watchJobSSE.finish`

```javascript
finish = (fn, arg)
```

Implementation excerpt

~~~javascript
if (settled) return;
settled = true;
es.close();
fn(arg);
~~~

[Source](../../../../../frontend/js/api.js#L173-L178)

## `watchJobSSE.handlePayload`

```javascript
handlePayload = (e)
```

Implementation excerpt

~~~javascript
try {
  const data = JSON.parse(e.data);
  if (onUpdate) onUpdate(data);
  if (data.status === "completed") {
…
~~~

[Source](../../../../../frontend/js/api.js#L180-L194)

## `watchJobSSE.es.onerror`

```javascript
es.onerror = async ()
```

Implementation excerpt

~~~javascript
if (settled) return;
try {
  const st = await requestJSON(`/api/jobs/${encodeURIComponent(jobId)}`);
  if (onUpdate) onUpdate(st);
…
~~~

[Source](../../../../../frontend/js/api.js#L199-L215)

## `runWithJobHUD`

```javascript
runWithJobHUD: async (submitFn, fallbackTitle = "后台任务")
```

Implementation excerpt

~~~javascript
const bar = document.getElementById("job-progress-bar");
const titleEl = document.getElementById("job-title-text");
const stageEl = document.getElementById("job-stage-text");
const pctEl = document.getElementById("job-pct-text");
…
~~~

[Source](../../../../../frontend/js/api.js#L218-L275)

## `runWithJobHUD.syncHud`

```javascript
syncHud = (data)
```

Implementation excerpt

~~~javascript
if (!bar) return;
bar.classList.remove("hidden");
const pct = Math.max(0, Math.min(100, Math.round((Number(data.progress) || 0) * 100)));
if (titleEl) titleEl.textContent = data.title || fallbackTitle;
…
~~~

[Source](../../../../../frontend/js/api.js#L231-L245)

## `runWithJobHUD.cancelBtn.onclick`

```javascript
cancelBtn.onclick = async ()
```

Implementation excerpt

~~~javascript
cancelBtn.disabled = true;
cancelBtn.textContent = "取消中...";
try {
  await requestJSON(`/api/jobs/${encodeURIComponent(jobId)}/cancel`, { method: "POST" });
…
~~~

[Source](../../../../../frontend/js/api.js#L251-L257)

## `attachLocalMask`

```javascript
attachLocalMask: (docId, spec, inverted = false, showOverlay = true, enabled = true)
```

Implementation excerpt

~~~javascript
requestJSON("/api/processes/mask/local", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
…
~~~

[Source](../../../../../frontend/js/api.js#L279-L290)

## `runProcess`

```javascript
runProcess: (endpoint, payload)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/processes/${endpoint}`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L292-L297)

## `getCatalog`

```javascript
getCatalog: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/processes/catalog")
~~~

[Source](../../../../../frontend/js/api.js#L299)

## `runGenericProcess`

```javascript
runGenericProcess: (docId, op, params)
```

Implementation excerpt

~~~javascript
requestJSON("/api/processes/run", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ doc_id: docId, op, params }),
…
~~~

[Source](../../../../../frontend/js/api.js#L301-L306)

## `previewGenericProcess`

```javascript
previewGenericProcess: async (docId, op, params, maxDim = 900, previewRoi = null)
```

Implementation excerpt

~~~javascript
const body = { doc_id: docId, op, params, max_dim: maxDim };
if (previewRoi) body.preview_roi = previewRoi;
const res = await fetch("/api/processes/preview", {
  method: "POST",
…
~~~

[Source](../../../../../frontend/js/api.js#L308-L318)

## `getDynamicPsf`

```javascript
getDynamicPsf: (docId)
```

Implementation excerpt

~~~javascript
requestJSON("/api/processes/dynamic-psf", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ doc_id: docId }),
…
~~~

[Source](../../../../../frontend/js/api.js#L320-L325)

## `runBenchmark`

```javascript
runBenchmark: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/benchmark/run", { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L327)

## `blinkInspect`

```javascript
blinkInspect: (files)
```

Implementation excerpt

~~~javascript
const fd = new FormData();
for (const f of files) fd.append("files", f);
return requestJSON("/api/blink/inspect", { method: "POST", body: fd });
~~~

[Source](../../../../../frontend/js/api.js#L329-L333)

## `getAstrometryCatalog`

```javascript
getAstrometryCatalog: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/astrometry/catalog")
~~~

[Source](../../../../../frontend/js/api.js#L335)

## `solveAstrometry`

```javascript
solveAstrometry: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/astrometry/solve", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L337-L342)

## `getAnnotations`

```javascript
getAnnotations: (docId, layers = null)
```

Implementation excerpt

~~~javascript
if (!layers) return requestJSON(`/api/astrometry/annotations/${docId}`);
const cats = ["messier", "caldwell_ngc", "sharpless", "barnard", "custom"].filter((k) => layers[k] !== false).join(",");
const q = new URLSearchParams({
  grid: layers.grid !== false ? "true" : "false",
…
~~~

[Source](../../../../../frontend/js/api.js#L344-L354)

## `queryGaia`

```javascript
queryGaia: (docId, radiusDeg = 0.8)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/astrometry/gaia-query/${docId}?radius_deg=${radiusDeg}`, { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L356-L357)

## `getCatalogDbStats`

```javascript
getCatalogDbStats: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/catalog/db/stats")
~~~

[Source](../../../../../frontend/js/api.js#L359)

## `importCatalogCsv`

```javascript
importCatalogCsv: (file, catalogName = "custom", kind = "stars")
```

Implementation excerpt

~~~javascript
const fd = new FormData();
fd.append("file", file);
fd.append("catalog_name", catalogName);
fd.append("kind", kind);
…
~~~

[Source](../../../../../frontend/js/api.js#L361-L367)

## `clearCustomCatalog`

```javascript
clearCustomCatalog: (catalogName = "custom")
```

Implementation excerpt

~~~javascript
requestJSON(`/api/catalog/db/custom?catalog_name=${encodeURIComponent(catalogName)}`, { method: "DELETE" })
~~~

[Source](../../../../../frontend/js/api.js#L369-L370)

## `exportAnnotatedUrl`

```javascript
exportAnnotatedUrl: (docId, layers = null, nameplate = false)
```

Implementation excerpt

~~~javascript
const cats = layers
  ? ["messier", "caldwell_ngc", "sharpless", "barnard", "custom"].filter((k) => layers[k] !== false).join(",")
  : "messier,caldwell_ngc,sharpless,barnard,custom";
const q = new URLSearchParams({
…
~~~

[Source](../../../../../frontend/js/api.js#L372-L384)

## `stitchMosaicForm`

```javascript
stitchMosaicForm: (formData)
```

Implementation excerpt

~~~javascript
requestJSON("/api/mosaic/stitch", { method: "POST", body: formData })
~~~

[Source](../../../../../frontend/js/api.js#L386-L387)

## `hdrCompose`

```javascript
hdrCompose: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/hdr/compose", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L389-L394)

## `hdrDemo`

```javascript
hdrDemo: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/hdr/demo", { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L396)

## `cometAlign`

```javascript
cometAlign: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/comet/align", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L398-L403)

## `cometDemo`

```javascript
cometDemo: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/comet/demo", { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L405)

## `dynamicAlign`

```javascript
dynamicAlign: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/align/dynamic", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L407-L412)

## `measureDistance`

```javascript
measureDistance: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/astrometry/measure", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L414-L419)

## `cacheStats`

```javascript
cacheStats: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/system/cache")
~~~

[Source](../../../../../frontend/js/api.js#L421)

## `aberrationInspector`

```javascript
aberrationInspector: (docId, tileSize = 128)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/diagnostics/aberration/${docId}?tile_size=${tileSize}`, { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L423-L424)

## `tiltHeatmapUrl`

```javascript
tiltHeatmapUrl: (docId, nonce = Date.now())
```

Implementation excerpt

~~~javascript
`/api/diagnostics/tilt-heatmap/${docId}?t=${nonce}`
~~~

[Source](../../../../../frontend/js/api.js#L426-L427)

## `smartAdvisor`

```javascript
smartAdvisor: (docId)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/diagnostics/advisor/${docId}`)
~~~

[Source](../../../../../frontend/js/api.js#L429)

## `aiStatus`

```javascript
aiStatus: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/ai/status")
~~~

[Source](../../../../../frontend/js/api.js#L431)

## `aiUploadModel`

```javascript
aiUploadModel: (file)
```

Implementation excerpt

~~~javascript
const fd = new FormData();
fd.append("file", file);
return requestJSON("/api/ai/models/upload", { method: "POST", body: fd });
~~~

[Source](../../../../../frontend/js/api.js#L433-L437)

## `aiDeleteModel`

```javascript
aiDeleteModel: (name)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/ai/models/${encodeURIComponent(name)}`, { method: "DELETE" })
~~~

[Source](../../../../../frontend/js/api.js#L439-L440)

## `aiRun`

```javascript
aiRun: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/ai/run", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L442-L447)

## `getAccelStatus`

```javascript
getAccelStatus: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/system/accel")
~~~

[Source](../../../../../frontend/js/api.js#L449)

## `pickLocalPath`

```javascript
pickLocalPath: (mode = "file", prompt = "选择天文图像")
```

Implementation excerpt

~~~javascript
requestJSON("/api/system/pick-path", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ mode, prompt }),
…
~~~

[Source](../../../../../frontend/js/api.js#L451-L456)

## `buildMacApp`

```javascript
buildMacApp: (outputDir = null)
```

Implementation excerpt

~~~javascript
requestJSON("/api/system/build-app", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ output_dir: outputDir }),
…
~~~

[Source](../../../../../frontend/js/api.js#L458-L463)

## `blinkInspectLocal`

```javascript
blinkInspectLocal: (directory)
```

Implementation excerpt

~~~javascript
requestJSON("/api/blink/inspect-local", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ directory }),
…
~~~

[Source](../../../../../frontend/js/api.js#L465-L470)

## `blinkTimelapseBlob`

```javascript
blinkTimelapseBlob: async (payload)
```

Implementation excerpt

~~~javascript
const res = await fetch("/api/blink/timelapse", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L472-L483)

## `starAlign`

```javascript
starAlign: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/align/star", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L485-L490)

## `nsgNormalize`

```javascript
nsgNormalize: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/align/nsg", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L492-L497)

## `updateHeader`

```javascript
updateHeader: (docId, payload)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/documents/${docId}/header`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L499-L504)

## `openLocalFile`

```javascript
openLocalFile: (path, rawMode = "astro_linear")
```

Implementation excerpt

~~~javascript
requestJSON("/api/documents/open-local", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ path, raw_mode: rawMode }),
…
~~~

[Source](../../../../../frontend/js/api.js#L506-L511)

## `scanLocalDir`

```javascript
scanLocalDir: (directory)
```

Implementation excerpt

~~~javascript
requestJSON("/api/documents/scan-local-dir", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ directory }),
…
~~~

[Source](../../../../../frontend/js/api.js#L513-L518)

## `runLocalWbpp`

```javascript
runLocalWbpp: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/stacking/wbpp-local", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L520-L525)

## `runMosaicDemo`

```javascript
runMosaicDemo: (featherPx = 48, matchGradients = true, blendMode = "feather")
```

Implementation excerpt

~~~javascript
requestJSON(
  `/api/mosaic/demo?feather_px=${featherPx}&match_gradients=${matchGradients ? "true" : "false"}&blend_mode=${encodeURIComponent(blendMode)}`,
  { method: "POST" }
)
~~~

[Source](../../../../../frontend/js/api.js#L527-L531)

## `projectSaveUrl`

```javascript
projectSaveUrl: (docId)
```

Implementation excerpt

~~~javascript
`/api/documents/${docId}/project/save`
~~~

[Source](../../../../../frontend/js/api.js#L533)

## `loadProjectFile`

```javascript
loadProjectFile: (file)
```

Implementation excerpt

~~~javascript
const fd = new FormData();
fd.append("file", file);
return requestJSON("/api/documents/project/load", { method: "POST", body: fd });
~~~

[Source](../../../../../frontend/js/api.js#L535-L539)

## `runBatchApply`

```javascript
runBatchApply: (docIds, steps)
```

Implementation excerpt

~~~javascript
requestJSON("/api/batch/apply", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ doc_ids: docIds, steps }),
…
~~~

[Source](../../../../../frontend/js/api.js#L541-L546)

## `getMgcSurveys`

```javascript
getMgcSurveys: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/mgc/surveys")
~~~

[Source](../../../../../frontend/js/api.js#L548)

## `runMgc`

```javascript
runMgc: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/processes/mgc", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L550-L555)

## `runSpfc`

```javascript
runSpfc: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/processes/spfc", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L557-L562)

## `runContinuumBlend`

```javascript
runContinuumBlend: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/processes/continuum-blend", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L564-L569)

## `runImageBlend`

```javascript
runImageBlend: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/processes/image-blend", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L571-L576)

## `starProbe`

```javascript
starProbe: (docId, x, y, boxRadius = 15)
```

Implementation excerpt

~~~javascript
requestJSON("/api/diagnostics/star-probe", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ doc_id: docId, x, y, box_radius: boxRadius }),
…
~~~

[Source](../../../../../frontend/js/api.js#L578-L583)

## `aiHub`

```javascript
aiHub: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/ai/hub")
~~~

[Source](../../../../../frontend/js/api.js#L585)

## `aiDownloadModel`

```javascript
aiDownloadModel: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/ai/models/download", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L587-L592)

## `luckyStackUpload`

```javascript
luckyStackUpload: (formData)
```

Implementation excerpt

~~~javascript
requestJSON("/api/v95/lucky/stack", { method: "POST", body: formData })
~~~

[Source](../../../../../frontend/js/api.js#L594-L595)

## `luckyStackDemo`

```javascript
luckyStackDemo: (keepFraction = 0.30, apSize = 40)
```

Implementation excerpt

~~~javascript
requestJSON(`/api/v95/lucky/demo?keep_fraction=${keepFraction}&ap_size=${apSize}`, { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L597-L598)

## `starscapeStackUpload`

```javascript
starscapeStackUpload: (formData)
```

Implementation excerpt

~~~javascript
requestJSON("/api/v95/starscape/dual-stack", { method: "POST", body: formData })
~~~

[Source](../../../../../frontend/js/api.js#L600-L601)

## `starscapeStackDocs`

```javascript
starscapeStackDocs: (payload)
```

Implementation excerpt

~~~javascript
requestJSON("/api/v95/starscape/from-docs", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
…
~~~

[Source](../../../../../frontend/js/api.js#L603-L608)

## `starscapeStackDemo`

```javascript
starscapeStackDemo: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/v95/starscape/demo", { method: "POST" })
~~~

[Source](../../../../../frontend/js/api.js#L610-L611)

## `listGaiaPacks`

```javascript
listGaiaPacks: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/v95/gaia-packs")
~~~

[Source](../../../../../frontend/js/api.js#L613)

## `installGaiaPack`

```javascript
installGaiaPack: (packId, starCount = 1200)
```

Implementation excerpt

~~~javascript
requestJSON("/api/v95/gaia-packs/install", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ pack_id: packId, star_count: starCount }),
…
~~~

[Source](../../../../../frontend/js/api.js#L615-L620)

## `getGpuV10Info`

```javascript
getGpuV10Info: ()
```

Implementation excerpt

~~~javascript
requestJSON("/api/v10/gpu/info")
~~~

[Source](../../../../../frontend/js/api.js#L622)

## `runStackingForm`

```javascript
runStackingForm: (formData)
```

Implementation excerpt

~~~javascript
requestJSON("/api/stacking/run", { method: "POST", body: formData })
~~~

[Source](../../../../../frontend/js/api.js#L624-L625)

## `runStackingDemo`

```javascript
runStackingDemo: (params = {})
```

Implementation excerpt

~~~javascript
const q = new URLSearchParams({
  integration_method: params.method || "winsorized_sigma",
  sigma_low: String(params.sigma_low ?? 2.8),
  sigma_high: String(params.sigma_high ?? 2.8),
…
~~~

[Source](../../../../../frontend/js/api.js#L627-L638)
