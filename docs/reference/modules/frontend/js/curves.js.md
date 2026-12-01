# AstroLab reference for `frontend/js/curves.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/curves.js)

## `CurvesEditor.constructor`

```javascript
constructor(canvas, onChange)
```

Implementation excerpt

~~~javascript
this.canvas = canvas;
this.ctx = canvas.getContext("2d");
this.onChange = onChange;
this.points = [
…
~~~

[Source](../../../../../frontend/js/curves.js#L6-L19)

## `CurvesEditor.reset`

```javascript
reset()
```

Implementation excerpt

~~~javascript
this.points = [
  [0.0, 0.0],
  [0.25, 0.25],
  [0.65, 0.65],
…
~~~

[Source](../../../../../frontend/js/curves.js#L21-L30)

## `CurvesEditor.setPreset`

```javascript
setPreset(name)
```

Implementation excerpt

~~~javascript
if (name === "s_curve") {
  this.points = [
    [0.0, 0.0],
    [0.18, 0.11],
…
~~~

[Source](../../../../../frontend/js/curves.js#L32-L54)

## `CurvesEditor.draw`

```javascript
draw()
```

Implementation excerpt

~~~javascript
const ctx = this.ctx;
const w = this.canvas.width;
const h = this.canvas.height;
ctx.clearRect(0, 0, w, h);
…
~~~

[Source](../../../../../frontend/js/curves.js#L56-L129)

## `CurvesEditor._evalMonotone`

```javascript
_evalMonotone(pts, x)
```

Implementation excerpt

~~~javascript
if (x <= pts[0][0]) return pts[0][1];
if (x >= pts[pts.length - 1][0]) return pts[pts.length - 1][1];
let idx = 0;
while (idx < pts.length - 2 && x > pts[idx + 1][0]) idx++;
…
~~~

[Source](../../../../../frontend/js/curves.js#L131-L152)

## `CurvesEditor._canvasCoords`

```javascript
_canvasCoords(e)
```

Implementation excerpt

~~~javascript
const rect = this.canvas.getBoundingClientRect();
const x = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
const y = Math.max(0, Math.min(1, 1 - (e.clientY - rect.top) / rect.height));
return [x, y];
~~~

[Source](../../../../../frontend/js/curves.js#L154-L159)

## `CurvesEditor.bindEvents`

```javascript
bindEvents()
```

Implementation excerpt

~~~javascript
this.canvas.addEventListener("mousedown", (e) => {
  const [x, y] = this._canvasCoords(e);
  const hit = this.points.findIndex(([px, py]) => Math.hypot(px - x, py - y) < 0.055);
  if (hit >= 0) {
…
~~~

[Source](../../../../../frontend/js/curves.js#L161-L206)
