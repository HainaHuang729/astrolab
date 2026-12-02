# AstroLab reference for `frontend/js/process_catalog.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/process_catalog.js)

## `findStepForProcess`

```javascript
function findStepForProcess(tab, pid)
```

Implementation excerpt

~~~javascript
const list = tab === "edit" ? EDIT_STEPS : DEVELOP_STEPS;
return list.find((s) => s.tools.some((t) => t.id === pid)) || list[0];
~~~

[Source](../../../../../frontend/js/process_catalog.js#L105-L108)

## `isStepCompleted`

```javascript
function isStepCompleted(step, doc)
```

Implementation excerpt

~~~javascript
if (!doc || !Array.isArray(doc.history) || doc.history_index <= 0) return false;
const activeHist = doc.history.slice(1, doc.history_index + 1).filter((h) => h && h.enabled !== false);
return activeHist.some((h) => {
  const op = String(h.op || "").toLowerCase();
…
~~~

[Source](../../../../../frontend/js/process_catalog.js#L110-L119)

## `getProcessMeta`

```javascript
function getProcessMeta(id)
```

Implementation excerpt

~~~javascript
return processMeta.get(id) || null;
~~~

[Source](../../../../../frontend/js/process_catalog.js#L403-L405)

## `filterProcessCategories`

```javascript
function filterProcessCategories(categoryId, query)
```

Implementation excerpt

~~~javascript
const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
return PROCESS_CATEGORIES
  .filter((category) => categoryId === "all" || category.id === categoryId)
  .map((category) => ({
…
~~~

[Source](../../../../../frontend/js/process_catalog.js#L407-L424)
