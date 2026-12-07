# AstroLab reference for `frontend/js/app.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/app.js)

## `docSelectOptions`

```javascript
function docSelectOptions(allowNone = false)
```

[Source](../../../../../frontend/js/app.js#L43-L49)

## `sliderField`

```javascript
function sliderField(id, label, min, max, step, value, fmt = (v) => v)
```

[Source](../../../../../frontend/js/app.js#L51-L61)

## `bindSliderReadout`

```javascript
function bindSliderReadout(id, fmt = (v) => v)
```

[Source](../../../../../frontend/js/app.js#L63-L70)

## `buildCurrentLocalMaskSpec`

```javascript
function buildCurrentLocalMaskSpec()
```

[Source](../../../../../frontend/js/app.js#L72-L103)

## `applyCurrentLocalMask`

```javascript
async function applyCurrentLocalMask(showOverlayOverride = null)
```

[Source](../../../../../frontend/js/app.js#L105-L127)

## `syncDocLocalMaskToStore`

```javascript
function syncDocLocalMaskToStore(doc)
```

[Source](../../../../../frontend/js/app.js#L129-L161)

## `refreshWorkspace`

```javascript
async function refreshWorkspace(fitIfNewDoc = false)
```

[Source](../../../../../frontend/js/app.js#L165-L232)

## `renderExifCard`

```javascript
function renderExifCard()
```

[Source](../../../../../frontend/js/app.js#L234-L342)

## `renderSnapshots`

```javascript
function renderSnapshots()
```

[Source](../../../../../frontend/js/app.js#L344-L428)

## `syncManualStfControls`

```javascript
function syncManualStfControls()
```

[Source](../../../../../frontend/js/app.js#L430-L456)

## `syncGpuAdjustControls`

```javascript
function syncGpuAdjustControls()
```

[Source](../../../../../frontend/js/app.js#L458-L475)

## `renderDbeSampleCount`

```javascript
function renderDbeSampleCount()
```

[Source](../../../../../frontend/js/app.js#L477-L484)

## `updateTopbarControls`

```javascript
function updateTopbarControls()
```

[Source](../../../../../frontend/js/app.js#L486-L598)

## `selectProcess`

```javascript
function selectProcess(pid)
```

[Source](../../../../../frontend/js/app.js#L600-L616)

## `renderPresetCards`

```javascript
function renderPresetCards()
```

[Source](../../../../../frontend/js/app.js#L618-L675)

## `renderStepGroup`

```javascript
function renderStepGroup(tab, stepList)
```

[Source](../../../../../frontend/js/app.js#L677-L724)

## `renderWorkflowStepBar`

```javascript
function renderWorkflowStepBar()
```

[Source](../../../../../frontend/js/app.js#L726-L767)

## `currentPipelineStep`

```javascript
function currentPipelineStep()
```

[Source](../../../../../frontend/js/app.js#L784-L789)

## `renderPipelineRail`

```javascript
function renderPipelineRail()
```

[Source](../../../../../frontend/js/app.js#L791-L820)

## `renderPipelineRail.center`

```javascript
center = (b)
```

[Source](../../../../../frontend/js/app.js#L807)

## `categoryForTool`

```javascript
function categoryForTool(pid)
```

[Source](../../../../../frontend/js/app.js#L822-L824)

## `syncSheetHeader`

```javascript
function syncSheetHeader()
```

> Sheet header: which pipeline step this is, a way to the alternatives, and the next step.

[Source](../../../../../frontend/js/app.js#L827-L851)

## `currentSheetMask`

```javascript
function currentSheetMask(doc)
```

[Source](../../../../../frontend/js/app.js#L864-L870)

## `syncSheetMaskBar`

```javascript
function syncSheetMaskBar()
```

[Source](../../../../../frontend/js/app.js#L872-L895)

## `runSheetMask`

```javascript
async function runSheetMask(task)
```

[Source](../../../../../frontend/js/app.js#L897-L914)

## `chooseSheetMask`

```javascript
function chooseSheetMask(id)
```

[Source](../../../../../frontend/js/app.js#L916-L942)

## `setSheetMaskOption`

```javascript
function setSheetMaskOption(option, value)
```

[Source](../../../../../frontend/js/app.js#L944-L951)

## `openAlternatives`

```javascript
function openAlternatives()
```

[Source](../../../../../frontend/js/app.js#L953-L961)

## `setSheetOpen`

```javascript
function setSheetOpen(open)
```

[Source](../../../../../frontend/js/app.js#L963-L965)

## `openPipelineStep`

```javascript
function openPipelineStep(id)
```

[Source](../../../../../frontend/js/app.js#L967-L986)

## `openToolFromAnywhere`

```javascript
function openToolFromAnywhere(pid)
```

[Source](../../../../../frontend/js/app.js#L988-L1000)

## `setLibraryOpen`

```javascript
function setLibraryOpen(open)
```

[Source](../../../../../frontend/js/app.js#L1002-L1016)

## `setFocusMode`

```javascript
function setFocusMode(on)
```

[Source](../../../../../frontend/js/app.js#L1018-L1035)

## `syncShellMetrics`

```javascript
function syncShellMetrics()
```

[Source](../../../../../frontend/js/app.js#L1037-L1047)

## `paletteCommands`

```javascript
function paletteCommands()
```

[Source](../../../../../frontend/js/app.js#L1049-L1105)

## `paletteCommands.run`

```javascript
run: ()
```

[Source](../../../../../frontend/js/app.js#L1058) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L40) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L42) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L195)

## `paletteCommands.run`

```javascript
run: ()
```

[Source](../../../../../frontend/js/app.js#L1069-L1076) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L40) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L42) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L195)

## `paletteCommands.click`

```javascript
click = (id)
```

[Source](../../../../../frontend/js/app.js#L1081)

## `paletteCommands.run`

```javascript
run: ()
```

[Source](../../../../../frontend/js/app.js#L1089) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L40) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L42) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L195)

## `paletteCommands.run`

```javascript
run: ()
```

[Source](../../../../../frontend/js/app.js#L1090) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L40) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L42) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L195)

## `paletteCommands.run`

```javascript
run: ()
```

[Source](../../../../../frontend/js/app.js#L1091) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L40) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L42) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L195)

## `paletteCommands.run`

```javascript
run: ()
```

[Source](../../../../../frontend/js/app.js#L1100) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L40) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L42) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L195)

## `paletteCommands.run`

```javascript
run: ()
```

[Source](../../../../../frontend/js/app.js#L1101) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L40) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L42) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L195)

## `paletteCommands.run`

```javascript
run: ()
```

[Source](../../../../../frontend/js/app.js#L1102) · [Call site in test_fits_regressions.py](../../../../../backend/tests/test_fits_regressions.py#L40) · [Call site in test_v115.py](../../../../../backend/tests/test_v115.py#L42) · [Call site in test_v2.py](../../../../../backend/tests/test_v2.py#L195)

## `initCanvasShell`

```javascript
function initCanvasShell()
```

[Source](../../../../../frontend/js/app.js#L1107-L1179)

## `initCanvasShell.onRun`

```javascript
onRun: (cmd)
```

[Source](../../../../../frontend/js/app.js#L1108)

## `applyWorkspaceTab`

```javascript
function applyWorkspaceTab(tab, persist = true)
```

[Source](../../../../../frontend/js/app.js#L1181-L1216)

## `openQualityModal`

```javascript
async function openQualityModal(docId)
```

[Source](../../../../../frontend/js/app.js#L1218-L1274)

## `selectWorkspaceDocument`

```javascript
async function selectWorkspaceDocument(id)
```

[Source](../../../../../frontend/js/app.js#L1276-L1285)

## `closeWorkspaceDocument`

```javascript
async function closeWorkspaceDocument(id)
```

[Source](../../../../../frontend/js/app.js#L1287-L1293)

## `renderCanvasDocTabs`

```javascript
function renderCanvasDocTabs()
```

[Source](../../../../../frontend/js/app.js#L1295-L1339)

## `renderDocuments`

```javascript
function renderDocuments()
```

[Source](../../../../../frontend/js/app.js#L1341-L1345)

## `renderReviewImages`

```javascript
function renderReviewImages()
```

[Source](../../../../../frontend/js/app.js#L1347-L1378)

## `initReviewImages`

```javascript
function initReviewImages()
```

[Source](../../../../../frontend/js/app.js#L1380-L1403)

## `openEditStepModal`

```javascript
function openEditStepModal(doc, entry)
```

[Source](../../../../../frontend/js/app.js#L1405-L1468)

## `renderHistory`

```javascript
function renderHistory()
```

[Source](../../../../../frontend/js/app.js#L1470-L1547)

## `renderProcessExplorer`

```javascript
function renderProcessExplorer(resetScroll = false)
```

[Source](../../../../../frontend/js/app.js#L1549-L1653)

## `renderProcessExplorer.renderItems`

```javascript
renderItems = (section, title, items)
```

[Source](../../../../../frontend/js/app.js#L1581-L1619)

## `initProcessLibrary`

```javascript
function initProcessLibrary()
```

[Source](../../../../../frontend/js/app.js#L1655-L1692)

## `execProcess`

```javascript
async function execProcess(btnEl, endpoint, payload, postCb)
```

[Source](../../../../../frontend/js/app.js#L1694-L1727)

## `roiSelectorBlock`

```javascript
function roiSelectorBlock()
```

[Source](../../../../../frontend/js/app.js#L1729-L1742)

## `bindRoiButtons`

```javascript
function bindRoiButtons()
```

[Source](../../../../../frontend/js/app.js#L1744-L1758)

## `renderInspector`

```javascript
function renderInspector()
```

[Source](../../../../../frontend/js/app.js#L1760-L4268)

## `renderInspector.drawSpfcChart`

```javascript
drawSpfcChart = (info)
```

[Source](../../../../../frontend/js/app.js#L2086-L2121)

## `renderInspector.drawSpfcChart.sx`

```javascript
sx = (v)
```

[Source](../../../../../frontend/js/app.js#L2107)

## `renderInspector.drawSpfcChart.sy`

```javascript
sy = (v)
```

[Source](../../../../../frontend/js/app.js#L2108)

## `renderInspector.refreshDbStats`

```javascript
refreshDbStats = async ()
```

[Source](../../../../../frontend/js/app.js#L2879-L2885)

## `renderInspector.parsePair`

```javascript
parsePair = (txt)
```

[Source](../../../../../frontend/js/app.js#L3594-L3599)

## `renderInspector.refreshAiStatus`

```javascript
refreshAiStatus = async ()
```

[Source](../../../../../frontend/js/app.js#L4160-L4185)

## `renderSchemaInspector`

```javascript
function renderSchemaInspector(spec, titleEl, body, doc)
```

[Source](../../../../../frontend/js/app.js#L4270-L4403)

## `renderSchemaInspector.readParams`

```javascript
readParams = ()
```

[Source](../../../../../frontend/js/app.js#L4318-L4329)

## `renderSchemaInspector.triggerPreview`

```javascript
triggerPreview = ()
```

[Source](../../../../../frontend/js/app.js#L4331-L4343)

## `initWorkflowDemo`

```javascript
function initWorkflowDemo()
```

[Source](../../../../../frontend/js/app.js#L4405-L4490)

## `initWorkflowDemo.showStep`

```javascript
showStep = (index)
```

[Source](../../../../../frontend/js/app.js#L4420-L4435)

## `initWorkflowDemo.loadDemo`

```javascript
loadDemo = async ()
```

[Source](../../../../../frontend/js/app.js#L4472-L4488)

## `handleFileUploads`

```javascript
async function handleFileUploads(files)
```

[Source](../../../../../frontend/js/app.js#L4492-L4504)

## `initWorkflowAndRecipes`

```javascript
function initWorkflowAndRecipes()
```

[Source](../../../../../frontend/js/app.js#L4506-L4842)

## `setWorkbenchDock`

```javascript
function setWorkbenchDock(side, open)
```

[Source](../../../../../frontend/js/app.js#L4844-L4867)

## `showDbeCanvas`

```javascript
function showDbeCanvas()
```

[Source](../../../../../frontend/js/app.js#L4869-L4872)

## `selectReviewTab`

```javascript
function selectReviewTab(name)
```

[Source](../../../../../frontend/js/app.js#L4874-L4883)

## `bindTabKeys`

```javascript
function bindTabKeys(tablist)
```

[Source](../../../../../frontend/js/app.js#L4885-L4897)

## `bindToolbarMenu`

```javascript
function bindToolbarMenu(triggerId)
```

[Source](../../../../../frontend/js/app.js#L4899-L4924)

## `bindToolbarMenu.setOpen`

```javascript
setOpen = (open)
```

[Source](../../../../../frontend/js/app.js#L4902-L4905)

## `initTopbarAndShortcuts`

```javascript
function initTopbarAndShortcuts()
```

[Source](../../../../../frontend/js/app.js#L4926-L5409)

## `initTopbarAndShortcuts.pushManualStf`

```javascript
pushManualStf = ()
```

[Source](../../../../../frontend/js/app.js#L5172-L5220)

## `initTopbarAndShortcuts.pushGpuAdjust`

```javascript
pushGpuAdjust = ()
```

> WebGL2 Real-Time Display Adjustments (EV / WB Temp / Tint / Contrast)

[Source](../../../../../frontend/js/app.js#L5236-L5251)

## `initTopbarAndShortcuts.updateExportControls`

```javascript
updateExportControls = ()
```

[Source](../../../../../frontend/js/app.js#L5313-L5320)

## `initTopbarAndShortcuts.closeExport`

```javascript
closeExport = ()
```

[Source](../../../../../frontend/js/app.js#L5321-L5324)

## `bootstrap`

```javascript
async function bootstrap()
```

[Source](../../../../../frontend/js/app.js#L5411-L5568)
