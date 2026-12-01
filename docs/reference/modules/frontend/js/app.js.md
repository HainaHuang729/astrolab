# AstroLab reference for `frontend/js/app.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/app.js)

## `docSelectOptions`

```javascript
function docSelectOptions(allowNone = false)
```

[Source](../../../../../frontend/js/app.js#L44-L50)

## `sliderField`

```javascript
function sliderField(id, label, min, max, step, value, fmt = (v) => v)
```

[Source](../../../../../frontend/js/app.js#L52-L62)

## `tipBox`

```javascript
function tipBox(stage, text)
```

[Source](../../../../../frontend/js/app.js#L64-L66)

## `bindSliderReadout`

```javascript
function bindSliderReadout(id, fmt = (v) => v)
```

[Source](../../../../../frontend/js/app.js#L68-L75)

## `buildCurrentLocalMaskSpec`

```javascript
function buildCurrentLocalMaskSpec()
```

[Source](../../../../../frontend/js/app.js#L77-L107)

## `applyCurrentLocalMask`

```javascript
async function applyCurrentLocalMask(showOverlayOverride = null)
```

[Source](../../../../../frontend/js/app.js#L109-L131)

## `syncDocLocalMaskToStore`

```javascript
function syncDocLocalMaskToStore(doc)
```

[Source](../../../../../frontend/js/app.js#L133-L164)

## `refreshWorkspace`

```javascript
async function refreshWorkspace(fitIfNewDoc = false)
```

[Source](../../../../../frontend/js/app.js#L166-L220)

## `renderExifCard`

```javascript
function renderExifCard()
```

[Source](../../../../../frontend/js/app.js#L222-L330)

## `renderSnapshots`

```javascript
function renderSnapshots()
```

[Source](../../../../../frontend/js/app.js#L332-L416)

## `syncManualStfControls`

```javascript
function syncManualStfControls()
```

[Source](../../../../../frontend/js/app.js#L418-L444)

## `syncGpuAdjustControls`

```javascript
function syncGpuAdjustControls()
```

[Source](../../../../../frontend/js/app.js#L446-L463)

## `updateTopbarControls`

```javascript
function updateTopbarControls()
```

[Source](../../../../../frontend/js/app.js#L465-L572)

## `selectProcess`

```javascript
function selectProcess(pid)
```

[Source](../../../../../frontend/js/app.js#L574-L586)

## `renderPresetCards`

```javascript
function renderPresetCards()
```

[Source](../../../../../frontend/js/app.js#L588-L645)

## `_renderStepGroup`

```javascript
function _renderStepGroup(stepList, stepperId, subtoolsId)
```

[Source](../../../../../frontend/js/app.js#L647-L689)

## `renderWorkflowStepBar`

```javascript
function renderWorkflowStepBar()
```

[Source](../../../../../frontend/js/app.js#L691-L730)

## `applyWorkspaceTab`

```javascript
function applyWorkspaceTab(tab, persist = true)
```

[Source](../../../../../frontend/js/app.js#L732-L776)

## `openQualityModal`

```javascript
async function openQualityModal(docId)
```

[Source](../../../../../frontend/js/app.js#L778-L834)

## `renderCanvasDocTabs`

```javascript
function renderCanvasDocTabs()
```

[Source](../../../../../frontend/js/app.js#L836-L877)

## `renderDocuments`

```javascript
function renderDocuments()
```

[Source](../../../../../frontend/js/app.js#L879-L940)

## `openEditStepModal`

```javascript
function openEditStepModal(doc, entry)
```

[Source](../../../../../frontend/js/app.js#L942-L1005)

## `renderHistory`

```javascript
function renderHistory()
```

[Source](../../../../../frontend/js/app.js#L1007-L1083)

## `renderProcessExplorer`

```javascript
function renderProcessExplorer()
```

[Source](../../../../../frontend/js/app.js#L1085-L1141)

## `execProcess`

```javascript
async function execProcess(btnEl, endpoint, payload, postCb)
```

[Source](../../../../../frontend/js/app.js#L1143-L1176)

## `roiSelectorBlock`

```javascript
function roiSelectorBlock()
```

[Source](../../../../../frontend/js/app.js#L1178-L1191)

## `bindRoiButtons`

```javascript
function bindRoiButtons()
```

[Source](../../../../../frontend/js/app.js#L1193-L1207)

## `renderInspector`

```javascript
function renderInspector()
```

[Source](../../../../../frontend/js/app.js#L1209-L3611)

## `renderInspector.drawSpfcChart`

```javascript
drawSpfcChart = (info)
```

[Source](../../../../../frontend/js/app.js#L1528-L1563)

## `renderInspector.drawSpfcChart.sx`

```javascript
sx = (v)
```

[Source](../../../../../frontend/js/app.js#L1549)

## `renderInspector.drawSpfcChart.sy`

```javascript
sy = (v)
```

[Source](../../../../../frontend/js/app.js#L1550)

## `renderInspector.refreshDbStats`

```javascript
refreshDbStats = async ()
```

[Source](../../../../../frontend/js/app.js#L2317-L2323)

## `renderInspector.parsePair`

```javascript
parsePair = (txt)
```

[Source](../../../../../frontend/js/app.js#L2929-L2934)

## `renderInspector.refreshAiStatus`

```javascript
refreshAiStatus = async ()
```

[Source](../../../../../frontend/js/app.js#L3503-L3528)

## `renderSchemaInspector`

```javascript
function renderSchemaInspector(spec, titleEl, body, doc)
```

[Source](../../../../../frontend/js/app.js#L3613-L3748)

## `renderSchemaInspector.readParams`

```javascript
readParams = ()
```

[Source](../../../../../frontend/js/app.js#L3663-L3674)

## `renderSchemaInspector.triggerPreview`

```javascript
triggerPreview = ()
```

[Source](../../../../../frontend/js/app.js#L3676-L3688)

## `loadDemoNebula`

```javascript
async function loadDemoNebula()
```

[Source](../../../../../frontend/js/app.js#L3750-L3757)

## `handleFileUploads`

```javascript
async function handleFileUploads(files)
```

[Source](../../../../../frontend/js/app.js#L3759-L3772)

## `initWorkflowAndRecipes`

```javascript
function initWorkflowAndRecipes()
```

[Source](../../../../../frontend/js/app.js#L3774-L4102)

## `initTopbarAndShortcuts`

```javascript
function initTopbarAndShortcuts()
```

[Source](../../../../../frontend/js/app.js#L4104-L4584)

## `initTopbarAndShortcuts.pushManualStf`

```javascript
pushManualStf = ()
```

[Source](../../../../../frontend/js/app.js#L4375-L4422)

## `initTopbarAndShortcuts.pushGpuAdjust`

```javascript
pushGpuAdjust = ()
```

> WebGL2 Real-Time Display Adjustments (EV / WB Temp / Tint / Contrast)

[Source](../../../../../frontend/js/app.js#L4437-L4452)

## `bootstrap`

```javascript
async function bootstrap()
```

[Source](../../../../../frontend/js/app.js#L4586-L4727)
