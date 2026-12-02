# AstroLab reference for `frontend/js/viewport.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/viewport.js)

## `ViewportController.constructor`

```javascript
constructor( canvas, container, onDbeChanged, onRoiChanged, onCloneChanged, onRulerFinished = null, onGameChanged = null, onStarProbe = null, onLocalMaskChanged = null )
```

Implementation excerpt

~~~javascript
this.canvas = canvas;
this.ctx = canvas.getContext("2d");
this.container = container;
this.onDbeChanged = onDbeChanged;
…
~~~

[Source](../../../../../frontend/js/viewport.js#L12-L71)

## `ViewportController.resizeCanvas`

```javascript
resizeCanvas()
```

Implementation excerpt

~~~javascript
const rect = this.container.getBoundingClientRect();
const dpr = window.devicePixelRatio || 1;
this.canvas.width = Math.max(1, Math.floor(rect.width * dpr));
this.canvas.height = Math.max(1, Math.floor(rect.height * dpr));
…
~~~

[Source](../../../../../frontend/js/viewport.js#L73-L83)

## `ViewportController.updateShaderAdjustments`

```javascript
updateShaderAdjustments(adjust = null)
```

Implementation excerpt

~~~javascript
if (adjust && this.webgl) {
  this.webgl.displayAdjust = { ...this.webgl.displayAdjust, ...adjust };
}
this.draw();
~~~

[Source](../../../../../frontend/js/viewport.js#L85-L90)

## `ViewportController.setLivePreviewBlob`

```javascript
async setLivePreviewBlob(blob)
```

Implementation excerpt

~~~javascript
if (this.livePreviewUrl) URL.revokeObjectURL(this.livePreviewUrl);
const url = URL.createObjectURL(blob);
this.livePreviewUrl = url;
const img = await new Promise((resolve, reject) => {
…
~~~

[Source](../../../../../frontend/js/viewport.js#L92-L105)

## `ViewportController.setLivePreviewBlob.i.onload`

```javascript
i.onload = ()
```

Implementation excerpt

~~~javascript
resolve(i)
~~~

[Source](../../../../../frontend/js/viewport.js#L98)

## `ViewportController.clearLivePreview`

```javascript
clearLivePreview()
```

Implementation excerpt

~~~javascript
if (this.livePreviewUrl) {
  URL.revokeObjectURL(this.livePreviewUrl);
  this.livePreviewUrl = null;
}
…
~~~

[Source](../../../../../frontend/js/viewport.js#L107-L115)

## `ViewportController.loadPreview`

```javascript
async loadPreview(fitIfNewDoc = false)
```

Implementation excerpt

~~~javascript
this.clearLivePreview();
const doc = store.getActiveDoc();
if (!doc) {
  this.currentImg = null;
…
~~~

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

Implementation excerpt

~~~javascript
resolve(img)
~~~

[Source](../../../../../frontend/js/viewport.js#L162)

## `ViewportController.fitToScreen`

```javascript
fitToScreen()
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
if (!doc) return;
const rect = this.container.getBoundingClientRect();
const pad = 28;
…
~~~

[Source](../../../../../frontend/js/viewport.js#L185-L198)

## `ViewportController.zoom100`

```javascript
zoom100()
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
if (!doc) return;
const rect = this.container.getBoundingClientRect();
this.scale = 1.0;
…
~~~

[Source](../../../../../frontend/js/viewport.js#L200-L209)

## `ViewportController.zoom400`

```javascript
zoom400()
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
if (!doc) return;
const rect = this.container.getBoundingClientRect();
this.scale = 4.0;
…
~~~

[Source](../../../../../frontend/js/viewport.js#L211-L220)

## `ViewportController.updateZoomHud`

```javascript
updateZoomHud()
```

Implementation excerpt

~~~javascript
const el = document.getElementById("zoom-readout");
if (el) el.textContent = `${Math.round(this.scale * 100)}%`;
~~~

[Source](../../../../../frontend/js/viewport.js#L222-L225)

## `ViewportController.screenToImage`

```javascript
screenToImage(clientX, clientY)
```

Implementation excerpt

~~~javascript
const rect = this.container.getBoundingClientRect();
const sx = clientX - rect.left;
const sy = clientY - rect.top;
let effOffX = this.offsetX;
…
~~~

[Source](../../../../../frontend/js/viewport.js#L227-L238)

## `ViewportController.draw`

```javascript
draw()
```

Implementation excerpt

~~~javascript
const t0 = performance.now();
const rect = this.container.getBoundingClientRect();
const ctx = this.ctx;
ctx.clearRect(0, 0, rect.width, rect.height);
…
~~~

[Source](../../../../../frontend/js/viewport.js#L240-L617)

## `ViewportController._drawLocalMaskHandles`

```javascript
_drawLocalMaskHandles(ctx, doc)
```

Implementation excerpt

~~~javascript
const mode = store.localMaskMode;
if (mode === "linear_gradient") {
  const g = store.localGrad;
  const sx1 = this.offsetX + g.x1 * doc.width * this.scale;
…
~~~

[Source](../../../../../frontend/js/viewport.js#L619-L708)

## `ViewportController._hitTestLocalMaskHandle`

```javascript
_hitTestLocalMaskHandle(sx, sy, doc)
```

Implementation excerpt

~~~javascript
if (!doc || store.compareSnapshotId) return null;
if (!(store.activeProcessId === "local_mask" || store.localMaskEditHandles)) return null;
if (store.localMaskMode === "linear_gradient") {
  const g = store.localGrad;
…
~~~

[Source](../../../../../frontend/js/viewport.js#L710-L733)

## `ViewportController.drawWcsOverlay`

```javascript
drawWcsOverlay(ctx, rect)
```

Implementation excerpt

~~~javascript
const ann = store.wcsAnnotations;
const doc = store.getActiveDoc();
if (!doc) return;
ctx.save();
…
~~~

[Source](../../../../../frontend/js/viewport.js#L735-L898)

## `ViewportController.drawWcsOverlay.overlaps`

```javascript
overlaps = (b)
```

Implementation excerpt

~~~javascript
placedBoxes.some(
  (p) => !(b.x + b.w < p.x || b.x > p.x + p.w || b.y - b.h > p.y || b.y < p.y - p.h)
)
~~~

[Source](../../../../../frontend/js/viewport.js#L772-L775)

## `ViewportController.drawWcsOverlay.placeLabel`

```javascript
placeLabel = (text, baseX, baseY, color, leaderFrom = null)
```

Implementation excerpt

~~~javascript
const w = ctx.measureText(text).width + 6;
const h = 13;
const offsets = [
  [0, 0],
…
~~~

[Source](../../../../../frontend/js/viewport.js#L776-L817)

## `ViewportController.bindEvents`

```javascript
bindEvents()
```

Implementation excerpt

~~~javascript
this.canvas.addEventListener(
  "wheel",
  (e) => {
    e.preventDefault();
…
~~~

[Source](../../../../../frontend/js/viewport.js#L900-L1215)

## `ViewportController.handleHoverProbe`

```javascript
handleHoverProbe(clientX, clientY)
```

Implementation excerpt

~~~javascript
const doc = store.getActiveDoc();
if (!doc) return;
const rect = this.container.getBoundingClientRect();
if (
…
~~~

[Source](../../../../../frontend/js/viewport.js#L1217-L1249)

## `ViewportController.fetchProbe`

```javascript
async fetchProbe(docId, x, y, linEl, aduEl)
```

Implementation excerpt

~~~javascript
try {
  const res = await api.probePixel(docId, x, y);
  if (!res.in_bounds) return;
  if (res.channels === 1) {
…
~~~

[Source](../../../../../frontend/js/viewport.js#L1251-L1267)
