# AstroLab reference for `frontend/js/viewport.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/viewport.js)

## `ViewportController.constructor`

```javascript
constructor( canvas, container, onDbeChanged, onRoiChanged, onCloneChanged, onRulerFinished = null, onGameChanged = null, onStarProbe = null, onLocalMaskChanged = null )
```

[Source](../../../../../frontend/js/viewport.js#L12-L73)

## `ViewportController.resizeCanvas`

```javascript
resizeCanvas()
```

[Source](../../../../../frontend/js/viewport.js#L75-L103)

## `ViewportController.updateShaderAdjustments`

```javascript
updateShaderAdjustments(adjust = null)
```

[Source](../../../../../frontend/js/viewport.js#L105-L110)

## `ViewportController.setLivePreviewBlob`

```javascript
async setLivePreviewBlob(blob)
```

[Source](../../../../../frontend/js/viewport.js#L112-L125)

## `ViewportController.setLivePreviewBlob.i.onload`

```javascript
i.onload = ()
```

[Source](../../../../../frontend/js/viewport.js#L118)

## `ViewportController.clearLivePreview`

```javascript
clearLivePreview()
```

[Source](../../../../../frontend/js/viewport.js#L127-L135)

## `ViewportController.loadPreview`

```javascript
async loadPreview(fitIfNewDoc = false)
```

[Source](../../../../../frontend/js/viewport.js#L137-L205)

## `ViewportController.loadPreview.loadImg`

```javascript
loadImg = (url)
```

> Fallback: 8-bit PNG over HTTP

[Source](../../../../../frontend/js/viewport.js#L181-L187)

## `ViewportController.loadPreview.loadImg.img.onload`

```javascript
img.onload = ()
```

[Source](../../../../../frontend/js/viewport.js#L184)

## `ViewportController.fitToScreen`

```javascript
fitToScreen(rect = this.container.getBoundingClientRect())
```

[Source](../../../../../frontend/js/viewport.js#L207-L220)

## `ViewportController.zoom100`

```javascript
zoom100()
```

[Source](../../../../../frontend/js/viewport.js#L222-L232)

## `ViewportController.zoom400`

```javascript
zoom400()
```

[Source](../../../../../frontend/js/viewport.js#L234-L244)

## `ViewportController.updateZoomHud`

```javascript
updateZoomHud()
```

[Source](../../../../../frontend/js/viewport.js#L246-L253)

## `ViewportController.screenToImage`

```javascript
screenToImage(clientX, clientY)
```

[Source](../../../../../frontend/js/viewport.js#L255-L266)

## `ViewportController.draw`

```javascript
draw()
```

[Source](../../../../../frontend/js/viewport.js#L268-L645)

## `ViewportController._drawLocalMaskHandles`

```javascript
_drawLocalMaskHandles(ctx, doc)
```

[Source](../../../../../frontend/js/viewport.js#L647-L736)

## `ViewportController._hitTestLocalMaskHandle`

```javascript
_hitTestLocalMaskHandle(sx, sy, doc)
```

[Source](../../../../../frontend/js/viewport.js#L738-L761)

## `ViewportController.drawWcsOverlay`

```javascript
drawWcsOverlay(ctx, rect)
```

[Source](../../../../../frontend/js/viewport.js#L763-L926)

## `ViewportController.drawWcsOverlay.overlaps`

```javascript
overlaps = (b)
```

[Source](../../../../../frontend/js/viewport.js#L800-L803)

## `ViewportController.drawWcsOverlay.placeLabel`

```javascript
placeLabel = (text, baseX, baseY, color, leaderFrom = null)
```

[Source](../../../../../frontend/js/viewport.js#L804-L845)

## `ViewportController.bindEvents`

```javascript
bindEvents()
```

[Source](../../../../../frontend/js/viewport.js#L928-L1248)

## `ViewportController.handleHoverProbe`

```javascript
handleHoverProbe(clientX, clientY)
```

[Source](../../../../../frontend/js/viewport.js#L1250-L1282)

## `ViewportController.fetchProbe`

```javascript
async fetchProbe(docId, x, y, linEl, aduEl)
```

[Source](../../../../../frontend/js/viewport.js#L1284-L1300)
