# AstroLab reference for `frontend/js/blink.js`

[Function index](../../../README.md) · [Source file](../../../../../frontend/js/blink.js)

## `initBlinkModal`

```javascript
function initBlinkModal()
```

Implementation excerpt

~~~javascript
const modal = document.getElementById("blink-modal");
const openBtn = document.getElementById("btn-open-blink");
const closeBtn = document.getElementById("btn-close-blink");
const filesInput = document.getElementById("blink-files-input");
…
~~~

[Source](../../../../../frontend/js/blink.js#L6-L218)

## `initBlinkModal.stopPlay`

```javascript
stopPlay = ()
```

Implementation excerpt

~~~javascript
if (timer) {
  clearInterval(timer);
  timer = null;
}
…
~~~

[Source](../../../../../frontend/js/blink.js#L31-L37)

## `initBlinkModal.renderList`

```javascript
function renderList()
```

Implementation excerpt

~~~javascript
if (!frames.length) {
  listEl.innerHTML = `<div class="empty-hint">暂无图像帧</div>`;
  nameEl.textContent = "未选择帧";
  metricsEl.textContent = "FWHM: — · 拉线: — · 星点: —";
…
~~~

[Source](../../../../../frontend/js/blink.js#L45-L68)

## `initBlinkModal.selectFrame`

```javascript
function selectFrame(idx)
```

Implementation excerpt

~~~javascript
if (!frames.length) return;
activeIdx = ((idx % frames.length) + frames.length) % frames.length;
const f = frames[activeIdx];
nameEl.textContent = `[${activeIdx + 1}/${frames.length}] ${f.filename}`;
…
~~~

[Source](../../../../../frontend/js/blink.js#L70-L86)
