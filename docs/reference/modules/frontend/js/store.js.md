# AstroLab reference for `frontend/js/store.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/store.js)

## `getActiveDoc`

```javascript
getActiveDoc()
```

Implementation excerpt

~~~javascript
return this.documents.find((d) => d.id === this.activeDocId) || null;
~~~

[Source](../../../../../frontend/js/store.js#L87-L89)

## `upsertDocument`

```javascript
upsertDocument(docSummary)
```

Implementation excerpt

~~~javascript
const idx = this.documents.findIndex((d) => d.id === docSummary.id);
if (idx >= 0) {
  this.documents[idx] = docSummary;
} else {
…
~~~

[Source](../../../../../frontend/js/store.js#L91-L98)

## `showToast`

```javascript
function showToast(message, kind = "info")
```

Implementation excerpt

~~~javascript
const container = document.getElementById("toast-container");
if (!container) return;
const el = document.createElement("div");
el.className = `toast ${kind}`;
…
~~~

[Source](../../../../../frontend/js/store.js#L101-L111)
