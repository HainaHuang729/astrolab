# AstroLab reference for `frontend/js/viewport.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/viewport.js)

## `ViewportController.constructor`

```javascript
constructor( canvas, container, onDbeChanged, onRoiChanged, onCloneChanged, onRulerFinished = null, onGameChanged = null, onStarProbe = null, onLocalMaskChanged = null )
```

[Source](../../../../../frontend/js/viewport.js#L12-L71)

## `ViewportController.resizeCanvas`

```javascript
resizeCanvas()
```

[Source](../../../../../frontend/js/viewport.js#L73-L83)

## `ViewportController.updateShaderAdjustments`

```javascript
updateShaderAdjustments(adjust = null)
```

[Source](../../../../../frontend/js/viewport.js#L85-L90)

## `ViewportController.setLivePreviewBlob`

```javascript
async setLivePreviewBlob(blob)
```

[Source](../../../../../frontend/js/viewport.js#L92-L105)

## `ViewportController.setLivePreviewBlob.i.onload`

```javascript
i.onload = ()
```

[Source](../../../../../frontend/js/viewport.js#L98)

## `ViewportController.clearLivePreview`

```javascript
clearLivePreview()
```

[Source](../../../../../frontend/js/viewport.js#L107-L115)

## `ViewportController.loadPreview`

```javascript
async loadPreview(fitIfNewDoc = false)
```

[Source](../../../../../frontend/js/viewport.js#L117-L183)

## `ViewportController.loadPreview.loadImg`

```javascript
loadImg = (url)
```

> Fallback: 8-bit PNG over HTTP

[Source](../../../../../frontend/js/viewport.js#L159-L165)

## `ViewportController.loadPreview.loadImg.img.onload`

```javascript
img.onload = ()
```

[Source](../../../../../frontend/js/viewport.js#L162)

## `ViewportController.fitToScreen`

```javascript
fitToScreen()
```

[Source](../../../../../frontend/js/viewport.js#L185-L198)

## `ViewportController.zoom100`

```javascript
zoom100()
```

[Source](../../../../../frontend/js/viewport.js#L200-L209)

## `ViewportController.zoom400`

```javascript
zoom400()
```

[Source](../../../../../frontend/js/viewport.js#L211-L220)

## `ViewportController.updateZoomHud`

```javascript
updateZoomHud()
```

[Source](../../../../../frontend/js/viewport.js#L222-L225)

## `ViewportController.screenToImage`

```javascript
screenToImage(clientX, clientY)
```

[Source](../../../../../frontend/js/viewport.js#L227-L238)

## `ViewportController.draw`

```javascript
draw()
```

[Source](../../../../../frontend/js/viewport.js#L240-L617)

## `ViewportController._drawLocalMaskHandles`

```javascript
_drawLocalMaskHandles(ctx, doc)
```

[Source](../../../../../frontend/js/viewport.js#L619-L708)

## `ViewportController._hitTestLocalMaskHandle`

```javascript
_hitTestLocalMaskHandle(sx, sy, doc)
```

[Source](../../../../../frontend/js/viewport.js#L710-L733)

## `ViewportController.drawWcsOverlay`

```javascript
drawWcsOverlay(ctx, rect)
```

[Source](../../../../../frontend/js/viewport.js#L735-L898)

## `ViewportController.drawWcsOverlay.overlaps`

```javascript
overlaps = (b)
```

[Source](../../../../../frontend/js/viewport.js#L772-L775)

## `ViewportController.drawWcsOverlay.placeLabel`

```javascript
placeLabel = (text, baseX, baseY, color, leaderFrom = null)
```

[Source](../../../../../frontend/js/viewport.js#L776-L817)

## `ViewportController.bindEvents`

```javascript
bindEvents()
```

[Source](../../../../../frontend/js/viewport.js#L900-L1215)

## `ViewportController.handleHoverProbe`

```javascript
handleHoverProbe(clientX, clientY)
```

[Source](../../../../../frontend/js/viewport.js#L1217-L1249)

## `ViewportController.fetchProbe`

```javascript
async fetchProbe(docId, x, y, linEl, aduEl)
```

[Source](../../../../../frontend/js/viewport.js#L1251-L1267)
