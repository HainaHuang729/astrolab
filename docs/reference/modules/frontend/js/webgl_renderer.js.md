# AstroLab reference for `frontend/js/webgl_renderer.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/webgl_renderer.js)

## `WebGL2PyramidRenderer.constructor`

```javascript
constructor(glCanvas, onRequestRedraw)
```

Implementation excerpt

~~~javascript
this.canvas = glCanvas;
this.onRequestRedraw = onRequestRedraw;
this.gl = null;
this.available = false;
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L97-L125)

## `WebGL2PyramidRenderer._initGL`

```javascript
_initGL()
```

Implementation excerpt

~~~javascript
if (!this.canvas) return;
const gl = this.canvas.getContext("webgl2", {
  alpha: false,
  antialias: false,
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L127-L212)

## `WebGL2PyramidRenderer._initGL.compile`

```javascript
compile = (type, src)
```

Implementation excerpt

~~~javascript
const sh = gl.createShader(type);
gl.shaderSource(sh, src);
gl.compileShader(sh);
if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L142-L152)

## `WebGL2PyramidRenderer.resize`

```javascript
resize(cssWidth, cssHeight, dpr = 1)
```

Implementation excerpt

~~~javascript
if (!this.available || !this.canvas) return;
const pw = Math.max(1, Math.floor(cssWidth * dpr));
const ph = Math.max(1, Math.floor(cssHeight * dpr));
if (this.canvas.width !== pw || this.canvas.height !== ph) {
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L214-L225)

## `WebGL2PyramidRenderer.clearDocCaches`

```javascript
clearDocCaches(docId = null)
```

Implementation excerpt

~~~javascript
if (!this.gl) return;
const gl = this.gl;
for (const [k, entry] of this.baseCache.entries()) {
  if (!docId || k.startsWith(`${docId}:`)) {
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L227-L242)

## `WebGL2PyramidRenderer._createRgba16fTexture`

```javascript
_createRgba16fTexture(u16, width, height, nearest = false)
```

Implementation excerpt

~~~javascript
const gl = this.gl;
const tex = gl.createTexture();
gl.bindTexture(gl.TEXTURE_2D, tex);
gl.pixelStorei(gl.UNPACK_ALIGNMENT, 2);
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L244-L256)

## `WebGL2PyramidRenderer.ensureVersionBase`

```javascript
async ensureVersionBase(doc, version = "current")
```

Implementation excerpt

~~~javascript
if (!this.available || !doc) return false;
const rev = doc.revision || 1;
const mRev = version === "current" && doc.has_active_mask ? (doc.mask_revision || 1) : 0;
const baseKey = `${doc.id}:${rev}:${mRev}:${version}`;
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L258-L304)

## `WebGL2PyramidRenderer.hasReadyBase`

```javascript
hasReadyBase(doc, version = "current")
```

Implementation excerpt

~~~javascript
if (!this.available || !doc) return false;
const rev = doc.revision || 1;
const mRev = version === "current" && doc.has_active_mask ? (doc.mask_revision || 1) : 0;
return this.baseCache.has(`${doc.id}:${rev}:${mRev}:${version}`);
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L306-L311)

## `WebGL2PyramidRenderer._choosePyramidLevel`

```javascript
_choosePyramidLevel(meta, scale)
```

Implementation excerpt

~~~javascript
if (!meta || !Array.isArray(meta.levels) || !meta.levels.length) return 0;
if (scale >= 0.85) return 0;
let chosen = 0;
for (const lv of meta.levels) {
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L313-L325)

## `WebGL2PyramidRenderer._requestTile`

```javascript
_requestTile(doc, version, level, tx, ty)
```

Implementation excerpt

~~~javascript
const rev = doc.revision || 1;
const mRev = version === "current" && doc.has_active_mask ? (doc.mask_revision || 1) : 0;
const key = `${doc.id}:${rev}:${mRev}:${version}:${level}:${tx}:${ty}`;
if (this.tileCache.has(key) || this.inflightTiles.has(key)) return;
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L327-L358)

## `WebGL2PyramidRenderer._setShaderUniforms`

```javascript
_setShaderUniforms(stfEnabled, stfParams, showMask, customAdjust = null)
```

Implementation excerpt

~~~javascript
const gl = this.gl;
const u = this.uniforms;
const adj = customAdjust || this.displayAdjust;
const sh = stfParams?.shadows || [0, 0, 0];
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L360-L377)

## `WebGL2PyramidRenderer._drawVersionPass`

```javascript
_drawVersionPass(doc, version, offsetX, offsetY, scale, clipBoxCss, stfOverride = null, showMask = false)
```

Implementation excerpt

~~~javascript
const gl = this.gl;
const u = this.uniforms;
const rev = doc.revision || 1;
const mRev = version === "current" && doc.has_active_mask ? (doc.mask_revision || 1) : 0;
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L379-L465)

## `WebGL2PyramidRenderer.renderScene`

```javascript
renderScene({ doc, offsetX, offsetY, scale, splitMode = false, splitPos = 0.5, blinkActive = false, compareVersion = "previous", sideBySideSnapId = null, })
```

Implementation excerpt

~~~javascript
if (!this.available || !this.gl) return false;
const gl = this.gl;
gl.viewport(0, 0, this.canvas.width, this.canvas.height);
gl.clearColor(0.102, 0.114, 0.133, 1.0); // --bg-void (#1A1D22)
…
~~~

[Source](../../../../../frontend/js/webgl_renderer.js#L467-L589)
