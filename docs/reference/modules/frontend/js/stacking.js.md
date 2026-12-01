# AstroLab reference for `frontend/js/stacking.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/stacking.js)

## `initStackingModal`

```javascript
function initStackingModal(onDocumentsUpdated)
```

Implementation excerpt

~~~javascript
const modal = document.getElementById("stacking-modal");
const openBtn = document.getElementById("btn-open-stacking");
const emptyOpenBtn = document.getElementById("btn-empty-stack");
const closeBtn = document.getElementById("btn-close-stacking");
…
~~~

[Source](../../../../../frontend/js/stacking.js#L6-L333)

## `initStackingModal.openModal`

```javascript
openModal = (event)
```

Implementation excerpt

~~~javascript
opener = event.currentTarget;
modal.classList.remove("hidden");
document.getElementById("stack-lights").focus();
~~~

[Source](../../../../../frontend/js/stacking.js#L17-L21)

## `initStackingModal.closeModal`

```javascript
closeModal = ()
```

Implementation excerpt

~~~javascript
modal.classList.add("hidden");
opener?.focus();
~~~

[Source](../../../../../frontend/js/stacking.js#L22-L25)

## `initStackingModal.renderScatterPlot`

```javascript
function renderScatterPlot(rows)
```

Implementation excerpt

~~~javascript
lastRows = rows || [];
plottedPoints = [];
const canvas = document.getElementById("stack-scatter-canvas");
if (!canvas) return;
…
~~~

[Source](../../../../../frontend/js/stacking.js#L38-L123)

## `initStackingModal.renderScatterPlot.toX`

```javascript
toX = (v)
```

Implementation excerpt

~~~javascript
pad.l + ((v - xMin) / (xMax - xMin)) * pw
~~~

[Source](../../../../../frontend/js/stacking.js#L71)

## `initStackingModal.renderScatterPlot.toY`

```javascript
toY = (v)
```

Implementation excerpt

~~~javascript
pad.t + ph - ((v - yMin) / (yMax - yMin)) * ph
~~~

[Source](../../../../../frontend/js/stacking.js#L72)

## `initStackingModal.renderDiagnostics`

```javascript
function renderDiagnostics(rows)
```

Implementation excerpt

~~~javascript
renderScatterPlot(rows);
if (!rows || !rows.length) {
  diagBody.innerHTML = `<tr><td colspan="10" class="muted center-cell">无诊断数据</td></tr>`;
  return;
…
~~~

[Source](../../../../../frontend/js/stacking.js#L157-L180)
