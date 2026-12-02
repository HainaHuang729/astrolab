# AstroLab reference for `scripts/verify_v10_playwright.mjs`

[Function index](../../README.md) · [Source file](../../../../scripts/verify_v10_playwright.mjs)

## `main`

```javascript
async function main()
```

Implementation excerpt

~~~javascript
let chromium;
try {
  ({ chromium } = await import("playwright"));
} catch (_) {
…
~~~

[Source](../../../../scripts/verify_v10_playwright.mjs#L20-L204)

## `main.top`

```javascript
top = (selector)
```

Implementation excerpt

~~~javascript
document.querySelector(selector).getBoundingClientRect().top
~~~

[Source](../../../../scripts/verify_v10_playwright.mjs#L186)
