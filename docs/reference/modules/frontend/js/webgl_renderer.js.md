# AstroLab reference for `frontend/js/webgl_renderer.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/webgl_renderer.js)

## `WebGL2PyramidRenderer.constructor`

```javascript
constructor(glCanvas, onRequestRedraw)
```

[Source](../../../../../frontend/js/webgl_renderer.js#L97-L125)

## `WebGL2PyramidRenderer._initGL`

```javascript
_initGL()
```

[Source](../../../../../frontend/js/webgl_renderer.js#L127-L212)

## `WebGL2PyramidRenderer._initGL.compile`

```javascript
compile = (type, src)
```

[Source](../../../../../frontend/js/webgl_renderer.js#L142-L152)

## `WebGL2PyramidRenderer.resize`

```javascript
resize(cssWidth, cssHeight, dpr = 1)
```

[Source](../../../../../frontend/js/webgl_renderer.js#L214-L225) · [Call site in test_v45.py](../../../../../backend/tests/test_v45.py#L105)

## `WebGL2PyramidRenderer.clearDocCaches`

```javascript
clearDocCaches(docId = null)
```

[Source](../../../../../frontend/js/webgl_renderer.js#L227-L242)

## `WebGL2PyramidRenderer._createRgba16fTexture`

```javascript
_createRgba16fTexture(u16, width, height, nearest = false)
```

[Source](../../../../../frontend/js/webgl_renderer.js#L244-L256)

## `WebGL2PyramidRenderer.ensureVersionBase`

```javascript
async ensureVersionBase(doc, version = "current")
```

[Source](../../../../../frontend/js/webgl_renderer.js#L258-L304)

## `WebGL2PyramidRenderer.hasReadyBase`

```javascript
hasReadyBase(doc, version = "current")
```

[Source](../../../../../frontend/js/webgl_renderer.js#L306-L311)

## `WebGL2PyramidRenderer._choosePyramidLevel`

```javascript
_choosePyramidLevel(meta, scale)
```

[Source](../../../../../frontend/js/webgl_renderer.js#L313-L325)

## `WebGL2PyramidRenderer._requestTile`

```javascript
_requestTile(doc, version, level, tx, ty)
```

[Source](../../../../../frontend/js/webgl_renderer.js#L327-L358)

## `WebGL2PyramidRenderer._setShaderUniforms`

```javascript
_setShaderUniforms(stfEnabled, stfParams, showMask, customAdjust = null)
```

[Source](../../../../../frontend/js/webgl_renderer.js#L360-L377)

## `WebGL2PyramidRenderer._drawVersionPass`

```javascript
_drawVersionPass(doc, version, offsetX, offsetY, scale, clipBoxCss, stfOverride = null, showMask = false)
```

[Source](../../../../../frontend/js/webgl_renderer.js#L379-L465)

## `WebGL2PyramidRenderer.renderScene`

```javascript
renderScene({ doc, offsetX, offsetY, scale, splitMode = false, splitPos = 0.5, blinkActive = false, compareVersion = "previous", sideBySideSnapId = null, })
```

[Source](../../../../../frontend/js/webgl_renderer.js#L467-L589)
