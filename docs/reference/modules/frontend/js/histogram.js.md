# AstroLab reference for `frontend/js/histogram.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/histogram.js)

## `renderHistogram`

```javascript
function renderHistogram()
```

Implementation excerpt

~~~javascript
const canvas = document.getElementById("histogram-canvas");
const statsEl = document.getElementById("hist-stats");
if (!canvas) return;
const ctx = canvas.getContext("2d");
…
~~~

[Source](../../../../../frontend/js/histogram.js#L5-L99)
