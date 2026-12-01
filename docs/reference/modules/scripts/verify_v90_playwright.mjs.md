# AstroLab reference for `scripts/verify_v90_playwright.mjs`

[Function index](../../README.md) · [Source file](../../../../scripts/verify_v90_playwright.mjs)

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

[Source](../../../../scripts/verify_v90_playwright.mjs#L13-L107)
