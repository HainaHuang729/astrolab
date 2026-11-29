/** Blink interactive multi-frame inspection & culling modal controller. */

import { api } from "./api.js";
import { showToast, store } from "./store.js";

export function initBlinkModal() {
  const modal = document.getElementById("blink-modal");
  const openBtn = document.getElementById("btn-open-blink");
  const closeBtn = document.getElementById("btn-close-blink");
  const filesInput = document.getElementById("blink-files-input");
  const fromDocsBtn = document.getElementById("btn-blink-from-docs");
  const prevBtn = document.getElementById("btn-blink-prev");
  const nextBtn = document.getElementById("btn-blink-next");
  const playBtn = document.getElementById("btn-blink-play");
  const speedInput = document.getElementById("blink-speed");
  const speedVal = document.getElementById("blink-speed-val");
  const listEl = document.getElementById("blink-list");
  const nameEl = document.getElementById("blink-frame-name");
  const metricsEl = document.getElementById("blink-frame-metrics");
  const keepBtn = document.getElementById("btn-blink-toggle-keep");
  const exportBtn = document.getElementById("btn-blink-export-list");
  const imgEl = document.getElementById("blink-preview-img");
  const emptyEl = document.getElementById("blink-preview-empty");

  let frames = []; // { filename, preview_data_url, quality, keep }
  let activeIdx = -1;
  let timer = null;

  const stopPlay = () => {
    if (timer) {
      clearInterval(timer);
      timer = null;
    }
    if (playBtn) playBtn.textContent = "▶ 自动轮播";
  };

  openBtn?.addEventListener("click", () => modal.classList.remove("hidden"));
  closeBtn?.addEventListener("click", () => {
    stopPlay();
    modal.classList.add("hidden");
  });

  function renderList() {
    if (!frames.length) {
      listEl.innerHTML = `<div class="empty-hint">请加载本地多张亮场或从当前文档导入</div>`;
      nameEl.textContent = "未选择帧";
      metricsEl.textContent = "FWHM: — · 拉线: — · 星点: —";
      imgEl.classList.add("hidden");
      emptyEl.classList.remove("hidden");
      return;
    }

    listEl.innerHTML = frames
      .map(
        (f, i) => `
      <div class="blink-item ${i === activeIdx ? "active" : ""} ${f.keep ? "" : "rejected"}" data-idx="${i}">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${f.filename}</span>
        <span class="mono muted">${f.quality ? `${f.quality.median_fwhm}px` : ""} ${f.keep ? "✓" : "✕"}</span>
      </div>`
      )
      .join("");

    listEl.querySelectorAll(".blink-item").forEach((el) => {
      el.addEventListener("click", () => selectFrame(parseInt(el.dataset.idx, 10)));
    });
  }

  function selectFrame(idx) {
    if (!frames.length) return;
    activeIdx = ((idx % frames.length) + frames.length) % frames.length;
    const f = frames[activeIdx];
    nameEl.textContent = `[${activeIdx + 1}/${frames.length}] ${f.filename}`;
    if (f.quality) {
      metricsEl.textContent = `FWHM: ${f.quality.median_fwhm}px · 拉线: ${f.quality.median_eccentricity} · 星点: ${f.quality.star_count}`;
    } else {
      metricsEl.textContent = "工作区打开文档";
    }
    keepBtn.textContent = f.keep ? "保留 ✓" : "已剔除 ✕";
    keepBtn.classList.toggle("active", f.keep);
    imgEl.src = f.preview_data_url;
    imgEl.classList.remove("hidden");
    emptyEl.classList.add("hidden");
    renderList();
  }

  filesInput?.addEventListener("change", async (e) => {
    const fl = e.target.files;
    if (!fl || !fl.length) return;
    stopPlay();
    nameEl.textContent = "正在解码帧与评估质量...";
    try {
      const res = await api.blinkInspect(fl);
      frames = (res.frames || []).map((f) => ({ ...f, keep: true }));
      if (frames.length) selectFrame(0);
      else renderList();
      showToast(`Blink 已加载 ${frames.length} 帧`);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      e.target.value = "";
    }
  });

  fromDocsBtn?.addEventListener("click", async () => {
    if (!store.documents.length) return showToast("工作区暂无打开的图像", "warn");
    stopPlay();
    frames = await Promise.all(
      store.documents.map(async (d) => {
        let q = null;
        try {
          q = (await api.getDocumentQuality(d.id)).quality;
        } catch (_) {
          // ignore
        }
        return {
          filename: d.name,
          quality: q,
          preview_data_url: api.previewUrl(d.id, "current", Date.now()),
          keep: true,
        };
      })
    );
    if (frames.length) selectFrame(0);
  });

  prevBtn?.addEventListener("click", () => selectFrame(activeIdx - 1));
  nextBtn?.addEventListener("click", () => selectFrame(activeIdx + 1));

  playBtn?.addEventListener("click", () => {
    if (timer) {
      stopPlay();
      return;
    }
    if (frames.length < 2) return showToast("至少需要 2 帧才可轮播", "warn");
    const ms = parseInt(speedInput.value, 10) || 500;
    timer = setInterval(() => selectFrame(activeIdx + 1), ms);
    playBtn.textContent = "⏸ 暂停";
  });

  speedInput?.addEventListener("input", () => {
    speedVal.textContent = speedInput.value;
    if (timer) {
      stopPlay();
      playBtn.click();
    }
  });

  keepBtn?.addEventListener("click", () => {
    if (activeIdx < 0 || activeIdx >= frames.length) return;
    frames[activeIdx].keep = !frames[activeIdx].keep;
    selectFrame(activeIdx);
  });

  exportBtn?.addEventListener("click", () => {
    const kept = frames.filter((f) => f.keep).map((f) => f.filename);
    if (!kept.length) return showToast("没有标记保留的帧", "warn");
    const blob = new Blob([kept.join("\n") + "\n"], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "blink_kept_frames.txt";
    a.click();
    URL.revokeObjectURL(url);
    showToast(`已导出 ${kept.length} 条保留帧清单`);
  });

  window.addEventListener("keydown", (e) => {
    if (modal.classList.contains("hidden")) return;
    if (e.key === "ArrowLeft") selectFrame(activeIdx - 1);
    else if (e.key === "ArrowRight") selectFrame(activeIdx + 1);
  });
}
