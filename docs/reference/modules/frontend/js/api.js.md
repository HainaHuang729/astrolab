# AstroLab reference for `frontend/js/api.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/api.js)

## `requestJSON`

```javascript
async function requestJSON(url, options = {})
```

[Source](../../../../../frontend/js/api.js#L3-L22)

## `listDocuments`

```javascript
listDocuments: ()
```

[Source](../../../../../frontend/js/api.js#L25)

## `uploadDocument`

```javascript
uploadDocument: (file, rawMode = "astro_linear")
```

[Source](../../../../../frontend/js/api.js#L27-L32)

## `switchRawMode`

```javascript
switchRawMode: (docId, rawMode)
```

[Source](../../../../../frontend/js/api.js#L34-L39)

## `createDemoDocument`

```javascript
createDemoDocument: (sample = "nebula")
```

[Source](../../../../../frontend/js/api.js#L41-L42)

## `getDocument`

```javascript
getDocument: (docId)
```

[Source](../../../../../frontend/js/api.js#L44)

## `getDocumentQuality`

```javascript
getDocumentQuality: (docId)
```

[Source](../../../../../frontend/js/api.js#L46)

## `getDocumentRecipe`

```javascript
getDocumentRecipe: (docId)
```

[Source](../../../../../frontend/js/api.js#L48)

## `getRecipe`

```javascript
getRecipe: (docId)
```

[Source](../../../../../frontend/js/api.js#L50)

## `deleteDocument`

```javascript
deleteDocument: (docId)
```

[Source](../../../../../frontend/js/api.js#L52-L53)

## `duplicateDocument`

```javascript
duplicateDocument: (docId)
```

[Source](../../../../../frontend/js/api.js#L55-L56)

## `undo`

```javascript
undo: (docId)
```

[Source](../../../../../frontend/js/api.js#L58-L59) · [Call site in test_v55.py](../../../../../backend/tests/test_v55.py#L123)

## `redo`

```javascript
redo: (docId)
```

[Source](../../../../../frontend/js/api.js#L61-L62)

## `jumpHistory`

```javascript
jumpHistory: (docId, idx)
```

[Source](../../../../../frontend/js/api.js#L64-L65)

## `toggleHistoryStep`

```javascript
toggleHistoryStep: (docId, idx)
```

[Source](../../../../../frontend/js/api.js#L67-L68)

## `editHistoryStep`

```javascript
editHistoryStep: (docId, idx, params)
```

[Source](../../../../../frontend/js/api.js#L70-L75)

## `deleteHistoryStep`

```javascript
deleteHistoryStep: (docId, idx)
```

[Source](../../../../../frontend/js/api.js#L77-L78)

## `getHistogram`

```javascript
getHistogram: (docId, xMin = 0, xMax = 1)
```

[Source](../../../../../frontend/js/api.js#L80-L81)

## `probePixel`

```javascript
probePixel: (docId, x, y)
```

[Source](../../../../../frontend/js/api.js#L83-L84)

## `updateSTF`

```javascript
updateSTF: (docId, payload)
```

[Source](../../../../../frontend/js/api.js#L86-L91)

## `bakeSTF`

```javascript
bakeSTF: (docId)
```

[Source](../../../../../frontend/js/api.js#L93-L94)

## `previewUrl`

```javascript
previewUrl: (docId, version = "current", nonce = Date.now())
```

[Source](../../../../../frontend/js/api.js#L96-L97)

## `exportUrl`

```javascript
exportUrl: (docId, fmt, applyStf, iccProfile = "srgb")
```

[Source](../../../../../frontend/js/api.js#L99-L100)

## `listSnapshots`

```javascript
listSnapshots: (docId)
```

[Source](../../../../../frontend/js/api.js#L104)

## `createSnapshot`

```javascript
createSnapshot: (docId, name, viewportAdjust = null)
```

[Source](../../../../../frontend/js/api.js#L106-L111)

## `restoreSnapshot`

```javascript
restoreSnapshot: (docId, snapId)
```

[Source](../../../../../frontend/js/api.js#L113-L116)

## `forkSnapshot`

```javascript
forkSnapshot: (docId, snapId)
```

[Source](../../../../../frontend/js/api.js#L118-L121)

## `deleteSnapshot`

```javascript
deleteSnapshot: (docId, snapId)
```

[Source](../../../../../frontend/js/api.js#L123-L126)

## `batchExportSnapshotsBlob`

```javascript
batchExportSnapshotsBlob: async (docId, payload)
```

[Source](../../../../../frontend/js/api.js#L128-L143)

## `submitJob`

```javascript
submitJob: (payload)
```

[Source](../../../../../frontend/js/api.js#L147-L152)

## `submitStackingUploadJob`

```javascript
submitStackingUploadJob: (formData)
```

[Source](../../../../../frontend/js/api.js#L154-L158)

## `getJob`

```javascript
getJob: (jobId)
```

[Source](../../../../../frontend/js/api.js#L160)

## `cancelJob`

```javascript
cancelJob: (jobId)
```

[Source](../../../../../frontend/js/api.js#L162-L165)

## `jobDownloadUrl`

```javascript
jobDownloadUrl: (jobId)
```

[Source](../../../../../frontend/js/api.js#L167)

## `watchJobSSE`

```javascript
watchJobSSE: (jobId, onUpdate)
```

[Source](../../../../../frontend/js/api.js#L169-L216)

## `watchJobSSE.finish`

```javascript
finish = (fn, arg)
```

[Source](../../../../../frontend/js/api.js#L173-L178)

## `watchJobSSE.handlePayload`

```javascript
handlePayload = (e)
```

[Source](../../../../../frontend/js/api.js#L180-L194)

## `watchJobSSE.es.onerror`

```javascript
es.onerror = async ()
```

[Source](../../../../../frontend/js/api.js#L199-L215)

## `runWithJobHUD`

```javascript
runWithJobHUD: async (submitFn, fallbackTitle = "后台任务")
```

[Source](../../../../../frontend/js/api.js#L218-L275)

## `runWithJobHUD.syncHud`

```javascript
syncHud = (data)
```

[Source](../../../../../frontend/js/api.js#L231-L245)

## `runWithJobHUD.cancelBtn.onclick`

```javascript
cancelBtn.onclick = async ()
```

[Source](../../../../../frontend/js/api.js#L251-L257)

## `attachLocalMask`

```javascript
attachLocalMask: (docId, spec, inverted = false, showOverlay = true, enabled = true)
```

[Source](../../../../../frontend/js/api.js#L279-L290)

## `runProcess`

```javascript
runProcess: (endpoint, payload)
```

[Source](../../../../../frontend/js/api.js#L292-L297)

## `getCatalog`

```javascript
getCatalog: ()
```

[Source](../../../../../frontend/js/api.js#L299)

## `runGenericProcess`

```javascript
runGenericProcess: (docId, op, params)
```

[Source](../../../../../frontend/js/api.js#L301-L306)

## `previewGenericProcess`

```javascript
previewGenericProcess: async (docId, op, params, maxDim = 900, previewRoi = null)
```

[Source](../../../../../frontend/js/api.js#L308-L318)

## `getDynamicPsf`

```javascript
getDynamicPsf: (docId)
```

[Source](../../../../../frontend/js/api.js#L320-L325)

## `runBenchmark`

```javascript
runBenchmark: ()
```

[Source](../../../../../frontend/js/api.js#L327)

## `blinkInspect`

```javascript
blinkInspect: (files)
```

[Source](../../../../../frontend/js/api.js#L329-L333)

## `getAstrometryCatalog`

```javascript
getAstrometryCatalog: ()
```

[Source](../../../../../frontend/js/api.js#L335)

## `solveAstrometry`

```javascript
solveAstrometry: (payload)
```

[Source](../../../../../frontend/js/api.js#L337-L342)

## `getAnnotations`

```javascript
getAnnotations: (docId, layers = null)
```

[Source](../../../../../frontend/js/api.js#L344-L354)

## `queryGaia`

```javascript
queryGaia: (docId, radiusDeg = 0.8)
```

[Source](../../../../../frontend/js/api.js#L356-L357)

## `getCatalogDbStats`

```javascript
getCatalogDbStats: ()
```

[Source](../../../../../frontend/js/api.js#L359)

## `importCatalogCsv`

```javascript
importCatalogCsv: (file, catalogName = "custom", kind = "stars")
```

[Source](../../../../../frontend/js/api.js#L361-L367)

## `clearCustomCatalog`

```javascript
clearCustomCatalog: (catalogName = "custom")
```

[Source](../../../../../frontend/js/api.js#L369-L370)

## `exportAnnotatedUrl`

```javascript
exportAnnotatedUrl: (docId, layers = null, nameplate = false)
```

[Source](../../../../../frontend/js/api.js#L372-L384)

## `stitchMosaicForm`

```javascript
stitchMosaicForm: (formData)
```

[Source](../../../../../frontend/js/api.js#L386-L387)

## `hdrCompose`

```javascript
hdrCompose: (payload)
```

[Source](../../../../../frontend/js/api.js#L389-L394)

## `hdrDemo`

```javascript
hdrDemo: ()
```

[Source](../../../../../frontend/js/api.js#L396)

## `cometAlign`

```javascript
cometAlign: (payload)
```

[Source](../../../../../frontend/js/api.js#L398-L403)

## `cometDemo`

```javascript
cometDemo: ()
```

[Source](../../../../../frontend/js/api.js#L405)

## `dynamicAlign`

```javascript
dynamicAlign: (payload)
```

[Source](../../../../../frontend/js/api.js#L407-L412)

## `measureDistance`

```javascript
measureDistance: (payload)
```

[Source](../../../../../frontend/js/api.js#L414-L419)

## `cacheStats`

```javascript
cacheStats: ()
```

[Source](../../../../../frontend/js/api.js#L421)

## `aberrationInspector`

```javascript
aberrationInspector: (docId, tileSize = 128)
```

[Source](../../../../../frontend/js/api.js#L423-L424)

## `tiltHeatmapUrl`

```javascript
tiltHeatmapUrl: (docId, nonce = Date.now())
```

[Source](../../../../../frontend/js/api.js#L426-L427)

## `smartAdvisor`

```javascript
smartAdvisor: (docId)
```

[Source](../../../../../frontend/js/api.js#L429)

## `aiStatus`

```javascript
aiStatus: ()
```

[Source](../../../../../frontend/js/api.js#L431)

## `aiUploadModel`

```javascript
aiUploadModel: (file)
```

[Source](../../../../../frontend/js/api.js#L433-L437)

## `aiDeleteModel`

```javascript
aiDeleteModel: (name)
```

[Source](../../../../../frontend/js/api.js#L439-L440)

## `aiRun`

```javascript
aiRun: (payload)
```

[Source](../../../../../frontend/js/api.js#L442-L447)

## `getAccelStatus`

```javascript
getAccelStatus: ()
```

[Source](../../../../../frontend/js/api.js#L449)

## `pickLocalPath`

```javascript
pickLocalPath: (mode = "file", prompt = "选择天文图像")
```

[Source](../../../../../frontend/js/api.js#L451-L456)

## `buildMacApp`

```javascript
buildMacApp: (outputDir = null)
```

[Source](../../../../../frontend/js/api.js#L458-L463)

## `blinkInspectLocal`

```javascript
blinkInspectLocal: (directory)
```

[Source](../../../../../frontend/js/api.js#L465-L470)

## `blinkTimelapseBlob`

```javascript
blinkTimelapseBlob: async (payload)
```

[Source](../../../../../frontend/js/api.js#L472-L483)

## `starAlign`

```javascript
starAlign: (payload)
```

[Source](../../../../../frontend/js/api.js#L485-L490)

## `nsgNormalize`

```javascript
nsgNormalize: (payload)
```

[Source](../../../../../frontend/js/api.js#L492-L497)

## `updateHeader`

```javascript
updateHeader: (docId, payload)
```

[Source](../../../../../frontend/js/api.js#L499-L504)

## `openLocalFile`

```javascript
openLocalFile: (path, rawMode = "astro_linear")
```

[Source](../../../../../frontend/js/api.js#L506-L511)

## `scanLocalDir`

```javascript
scanLocalDir: (directory)
```

[Source](../../../../../frontend/js/api.js#L513-L518)

## `runLocalWbpp`

```javascript
runLocalWbpp: (payload)
```

[Source](../../../../../frontend/js/api.js#L520-L525)

## `runMosaicDemo`

```javascript
runMosaicDemo: (featherPx = 48, matchGradients = true, blendMode = "feather")
```

[Source](../../../../../frontend/js/api.js#L527-L531)

## `projectSaveUrl`

```javascript
projectSaveUrl: (docId)
```

[Source](../../../../../frontend/js/api.js#L533)

## `loadProjectFile`

```javascript
loadProjectFile: (file)
```

[Source](../../../../../frontend/js/api.js#L535-L539)

## `runBatchApply`

```javascript
runBatchApply: (docIds, steps)
```

[Source](../../../../../frontend/js/api.js#L541-L546)

## `getMgcSurveys`

```javascript
getMgcSurveys: ()
```

[Source](../../../../../frontend/js/api.js#L548)

## `runMgc`

```javascript
runMgc: (payload)
```

[Source](../../../../../frontend/js/api.js#L550-L555)

## `runSpfc`

```javascript
runSpfc: (payload)
```

[Source](../../../../../frontend/js/api.js#L557-L562)

## `runContinuumBlend`

```javascript
runContinuumBlend: (payload)
```

[Source](../../../../../frontend/js/api.js#L564-L569)

## `runImageBlend`

```javascript
runImageBlend: (payload)
```

[Source](../../../../../frontend/js/api.js#L571-L576)

## `starProbe`

```javascript
starProbe: (docId, x, y, boxRadius = 15)
```

[Source](../../../../../frontend/js/api.js#L578-L583)

## `aiHub`

```javascript
aiHub: ()
```

[Source](../../../../../frontend/js/api.js#L585)

## `aiDownloadModel`

```javascript
aiDownloadModel: (payload)
```

[Source](../../../../../frontend/js/api.js#L587-L592)

## `luckyStackUpload`

```javascript
luckyStackUpload: (formData)
```

[Source](../../../../../frontend/js/api.js#L594-L595)

## `luckyStackDemo`

```javascript
luckyStackDemo: (keepFraction = 0.30, apSize = 40)
```

[Source](../../../../../frontend/js/api.js#L597-L598)

## `starscapeStackUpload`

```javascript
starscapeStackUpload: (formData)
```

[Source](../../../../../frontend/js/api.js#L600-L601)

## `starscapeStackDocs`

```javascript
starscapeStackDocs: (payload)
```

[Source](../../../../../frontend/js/api.js#L603-L608)

## `starscapeStackDemo`

```javascript
starscapeStackDemo: ()
```

[Source](../../../../../frontend/js/api.js#L610-L611)

## `nightscapeComposite`

```javascript
nightscapeComposite: (payload)
```

[Source](../../../../../frontend/js/api.js#L613-L618)

## `listGaiaPacks`

```javascript
listGaiaPacks: ()
```

[Source](../../../../../frontend/js/api.js#L620)

## `installGaiaPack`

```javascript
installGaiaPack: (packId, starCount = 1200)
```

[Source](../../../../../frontend/js/api.js#L622-L627)

## `getGpuV10Info`

```javascript
getGpuV10Info: ()
```

[Source](../../../../../frontend/js/api.js#L629)

## `runStackingForm`

```javascript
runStackingForm: (formData)
```

[Source](../../../../../frontend/js/api.js#L631-L632)

## `runStackingDemo`

```javascript
runStackingDemo: (params = {})
```

[Source](../../../../../frontend/js/api.js#L634-L645)
