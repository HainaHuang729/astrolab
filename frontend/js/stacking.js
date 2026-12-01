/** WBPP 3.0 Stacking modal workflow controller with v9.0 Async SSE Progress & Cancel. */

import { api } from "./api.js";
import { showToast, store } from "./store.js";

export function initStackingModal(onDocumentsUpdated) {
  const modal = document.getElementById("stacking-modal");
  const openBtn = document.getElementById("btn-open-stacking");
  const emptyOpenBtn = document.getElementById("btn-empty-stack");
  const closeBtn = document.getElementById("btn-close-stacking");
  const runBtn = document.getElementById("btn-run-stacking");
  const demoBtn = document.getElementById("btn-demo-stacking");
  const diagBody = document.getElementById("stack-diag-body");
  const statusEl = document.getElementById("stack-status");

  let opener;
  const openModal = (event) => {
    opener = event.currentTarget;
    modal.classList.remove("hidden");
    document.getElementById("stack-lights").focus();
  };
  const closeModal = () => {
    modal.classList.add("hidden");
    opener?.focus();
  };

  openBtn?.addEventListener("click", openModal);
  emptyOpenBtn?.addEventListener("click", openModal);
  closeBtn?.addEventListener("click", closeModal);
  modal.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeModal();
  });

  let lastRows = [];
  let plottedPoints = [];
  const excludedFiles = new Set();

  function renderScatterPlot(rows) {
    lastRows = rows || [];
    plottedPoints = [];
    const canvas = document.getElementById("stack-scatter-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#0e1116";
    ctx.fillRect(0, 0, w, h);

    const pad = { l: 40, r: 16, t: 14, b: 22 };
    const pw = w - pad.l - pad.r;
    const ph = h - pad.t - pad.b;

    if (!rows || !rows.length) {
      ctx.fillStyle = "#6e7a8c";
      ctx.font = "11px -apple-system, sans-serif";
      ctx.fillText("叠加后可点击散点，剔除或恢复单帧", pad.l + 8, h * 0.55);
      return;
    }

    const fwhms = rows.map((r) => Number(r.fwhm) || 0);
    const eccs = rows.map((r) => Number(r.eccentricity) || 0);
    const maxFwhmLim = parseFloat(document.getElementById("stack-max-fwhm")?.value || "0");
    const maxEccLim = parseFloat(document.getElementById("stack-max-ecc")?.value || "0");

    const xMin = Math.max(0.5, Math.min(...fwhms) * 0.85);
    const xMax = Math.max(xMin + 1.0, Math.max(...fwhms, maxFwhmLim || 0) * 1.15);
    const yMin = 0.0;
    const yMax = Math.max(0.6, Math.max(...eccs, maxEccLim || 0) * 1.15);

    const toX = (v) => pad.l + ((v - xMin) / (xMax - xMin)) * pw;
    const toY = (v) => pad.t + ph - ((v - yMin) / (yMax - yMin)) * ph;

    ctx.strokeStyle = "#2b3340";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(pad.l, pad.t);
    ctx.lineTo(pad.l, pad.t + ph);
    ctx.lineTo(pad.l + pw, pad.t + ph);
    ctx.stroke();

    ctx.fillStyle = "#7f8b9c";
    ctx.font = "10px ui-monospace, monospace";
    const exclNote = excludedFiles.size > 0 ? ` · 已勾选剔除 ${excludedFiles.size} 帧` : "";
    ctx.fillText(`FWHM ${xMin.toFixed(1)}–${xMax.toFixed(1)}px${exclNote}`, pad.l + 4, h - 5);
    ctx.fillText("Ecc", 6, pad.t + 10);

    ctx.save();
    ctx.setLineDash([4, 3]);
    ctx.strokeStyle = "rgba(217, 93, 98, 0.75)";
    if (maxFwhmLim > 0 && maxFwhmLim >= xMin && maxFwhmLim <= xMax) {
      const tx = toX(maxFwhmLim);
      ctx.beginPath();
      ctx.moveTo(tx, pad.t);
      ctx.lineTo(tx, pad.t + ph);
      ctx.stroke();
    }
    if (maxEccLim > 0 && maxEccLim <= yMax) {
      const ty = toY(maxEccLim);
      ctx.beginPath();
      ctx.moveTo(pad.l, ty);
      ctx.lineTo(pad.l + pw, ty);
      ctx.stroke();
    }
    ctx.restore();

    rows.forEach((r, idx) => {
      const cx = toX(Number(r.fwhm) || 0);
      const cy = toY(Number(r.eccentricity) || 0);
      plottedPoints.push({ filename: r.filename, x: cx, y: cy });
      const manuallyExcl = excludedFiles.has(r.filename);
      const ok = r.status === "OK" && !manuallyExcl;
      ctx.beginPath();
      ctx.arc(cx, cy, r.role === "参考帧" ? 5.5 : 4.5, 0, Math.PI * 2);
      ctx.fillStyle = !ok ? "#d95d62" : r.role === "参考帧" ? "#f0c27b" : "#58b882";
      ctx.fill();
      ctx.strokeStyle = manuallyExcl ? "#ffffff" : "#0e1116";
      ctx.lineWidth = manuallyExcl ? 1.5 : 1;
      ctx.stroke();
      ctx.fillStyle = manuallyExcl ? "#d95d62" : "#aeb8c7";
      ctx.fillText(`#${idx + 1}`, cx + 6, cy + 3);
    });
  }

  document.getElementById("stack-scatter-canvas")?.addEventListener("click", (e) => {
    if (!plottedPoints.length) return;
    const canvas = e.target;
    const rect = canvas.getBoundingClientRect();
    const mx = ((e.clientX - rect.left) / rect.width) * canvas.width;
    const my = ((e.clientY - rect.top) / rect.height) * canvas.height;
    let best = null;
    let bestD = 14.0;
    for (const pt of plottedPoints) {
      const d = Math.hypot(pt.x - mx, pt.y - my);
      if (d < bestD) {
        bestD = d;
        best = pt;
      }
    }
    if (best) {
      if (excludedFiles.has(best.filename)) excludedFiles.delete(best.filename);
      else excludedFiles.add(best.filename);
      renderScatterPlot(lastRows);
      showToast(
        excludedFiles.has(best.filename)
          ? `已标记剔除 ${best.filename}（再次点“开始校准并叠加”生效）`
          : `已恢复保留 ${best.filename}`
      );
    }
  });

  ["stack-max-fwhm", "stack-max-ecc"].forEach((id) => {
    document.getElementById(id)?.addEventListener("input", () => renderScatterPlot(lastRows));
  });
  renderScatterPlot([]);

  function renderDiagnostics(rows) {
    renderScatterPlot(rows);
    if (!rows || !rows.length) {
      diagBody.innerHTML = `<tr><td colspan="10" class="muted center-cell">无诊断数据</td></tr>`;
      return;
    }
    diagBody.innerHTML = rows
      .map(
        (r) => `
      <tr>
        <td>${r.filename}</td>
        <td>${r.role}</td>
        <td>${r.stars}</td>
        <td>${r.fwhm}</td>
        <td>${r.eccentricity ?? "—"}</td>
        <td>${r.weight ?? "1.0"}</td>
        <td>${r.dx >= 0 ? "+" : ""}${r.dx}</td>
        <td>${r.dy >= 0 ? "+" : ""}${r.dy}</td>
        <td>${r.angle_deg}°</td>
        <td style="color:${r.status === "OK" ? "var(--accent-green)" : "var(--accent-red)"}">${r.status}</td>
      </tr>`
      )
      .join("");
  }

  runBtn?.addEventListener("click", async () => {
    const lightsInput = document.getElementById("stack-lights");
    if (!lightsInput.files || lightsInput.files.length === 0) {
      showToast("请先选择至少 1 张亮场 (Light) 图像", "warn");
      return;
    }
    const fd = new FormData();
    for (const f of lightsInput.files) fd.append("lights", f);
    for (const [id, key] of [
      ["stack-darks", "darks"],
      ["stack-flats", "flats"],
      ["stack-flat-darks", "flat_darks"],
      ["stack-biases", "biases"],
    ]) {
      const inp = document.getElementById(id);
      if (inp && inp.files) {
        for (const f of inp.files) fd.append(key, f);
      }
    }
    fd.append("debayer_pattern", document.getElementById("stack-debayer").value);
    fd.append("drizzle_scale", document.getElementById("stack-drizzle").value);
    fd.append("integration_method", document.getElementById("stack-method").value);
    fd.append("sigma_low", document.getElementById("stack-sigma-low").value);
    fd.append("sigma_high", document.getElementById("stack-sigma-high").value);
    fd.append("pedestal", document.getElementById("stack-pedestal").value);
    fd.append("max_fwhm", document.getElementById("stack-max-fwhm").value);
    fd.append("max_eccentricity", document.getElementById("stack-max-ecc").value);
    fd.append("do_cosmetic", document.getElementById("stack-cosmetic").checked ? "true" : "false");
    fd.append("do_align", document.getElementById("stack-align").checked ? "true" : "false");
    fd.append("distortion_correction", document.getElementById("stack-tps-distort")?.checked ? "true" : "false");
    fd.append("dark_optimization", document.getElementById("stack-dark-opt").checked ? "true" : "false");
    fd.append("do_local_norm", document.getElementById("stack-local-norm").checked ? "true" : "false");
    fd.append("cfa_drizzle", document.getElementById("stack-cfa-drizzle")?.checked ? "true" : "false");
    fd.append("auto_group_filters", document.getElementById("stack-auto-group")?.checked ? "true" : "false");
    fd.append("use_quality_weights", document.getElementById("stack-weights").checked ? "true" : "false");
    const wf = document.getElementById("stack-weight-formula")?.value?.trim();
    if (wf) fd.append("weight_formula", wf);
    if (excludedFiles.size > 0) {
      fd.append("excluded_filenames", Array.from(excludedFiles).join(","));
    }

    statusEl.textContent = "正在后台校准、筛选、配准并叠加...";
    runBtn.disabled = true;
    try {
      const autoGroup = document.getElementById("stack-auto-group")?.checked;
      const res = autoGroup
        ? await api.runStackingForm(fd)
        : await api.runWithJobHUD(() => api.submitStackingUploadJob(fd), "WBPP 3.0 校准与叠加");
      renderDiagnostics(res.diagnostics);
      if (Array.isArray(res.created_documents)) {
        for (const d of res.created_documents) store.upsertDocument(d);
      } else {
        store.upsertDocument(res.document);
      }
      store.activeDocId = res.document.id;
      const grpTxt = res.filter_groups ? ` · 分组 ${res.filter_groups.join("/")}` : "";
      statusEl.textContent = `完成 (${res.diagnostics.length} 帧${grpTxt})`;
      showToast(`叠加完成，已打开 ${res.document.name}`);
      await onDocumentsUpdated(true);
    } catch (err) {
      if (err?.cancelled) {
        statusEl.textContent = "已取消叠加";
      } else {
        statusEl.textContent = "执行失败";
        showToast(err.message, "error");
      }
    } finally {
      runBtn.disabled = false;
    }
  });

  document.getElementById("btn-pick-local-wbpp-dir")?.addEventListener("click", async () => {
    try {
      const res = await api.pickLocalPath("folder", "选择亮场文件夹");
      if (res.path) {
        const inp = document.getElementById("stack-local-lights-dir");
        if (inp) inp.value = res.path;
      } else if (res.supported === false) {
        showToast("当前系统不支持 macOS Finder 选择器", "warn");
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-run-local-wbpp")?.addEventListener("click", async () => {
    const dir = document.getElementById("stack-local-lights-dir")?.value?.trim();
    if (!dir) return showToast("请输入本地亮场文件夹路径", "warn");
    statusEl.textContent = "正在从本地磁盘直读校准并叠加...";
    try {
      const wf = document.getElementById("stack-weight-formula")?.value?.trim() || null;
      const res = await api.runLocalWbpp({
        lights_dir: dir,
        integration_method: document.getElementById("stack-method").value,
        sigma_low: parseFloat(document.getElementById("stack-sigma-low").value),
        sigma_high: parseFloat(document.getElementById("stack-sigma-high").value),
        drizzle_scale: parseInt(document.getElementById("stack-drizzle").value, 10),
        drop_size: parseFloat(document.getElementById("stack-drop-size")?.value || "0.7"),
        distortion_correction: document.getElementById("stack-tps-distort")?.checked || false,
        dark_optimization: document.getElementById("stack-dark-opt").checked,
        do_local_norm: document.getElementById("stack-local-norm").checked,
        use_quality_weights: document.getElementById("stack-weights").checked,
        weight_formula: wf,
      });
      renderDiagnostics(res.diagnostics);
      store.upsertDocument(res.document);
      store.activeDocId = res.document.id;
      statusEl.textContent = `本地直读完成 (${res.diagnostics.length} 帧)`;
      showToast(`零上传直读叠加完成：${res.document.name}`);
      await onDocumentsUpdated(true);
    } catch (err) {
      statusEl.textContent = "本地直读失败";
      showToast(err.message, "error");
    }
  });

  demoBtn?.addEventListener("click", async () => {
    const params = {
      method: document.getElementById("stack-method").value,
      sigma_low: parseFloat(document.getElementById("stack-sigma-low").value),
      sigma_high: parseFloat(document.getElementById("stack-sigma-high").value),
      dark_optimization: document.getElementById("stack-dark-opt").checked,
      do_local_norm: document.getElementById("stack-local-norm").checked,
      drizzle_scale: parseInt(document.getElementById("stack-drizzle").value, 10),
      use_quality_weights: document.getElementById("stack-weights").checked,
    };
    statusEl.textContent = "正在生成 5 帧含偏移/暗角/卫星拖尾测试集并叠加...";
    demoBtn.disabled = true;
    try {
      const res = await api.runWithJobHUD(
        () => api.submitJob({ kind: "wbpp_demo", params, title: "WBPP 3.0 合成测试集叠加" }),
        "WBPP 3.0 合成测试集叠加"
      );
      renderDiagnostics(res.diagnostics);
      if (res.raw_comparison_doc) store.upsertDocument(res.raw_comparison_doc);
      store.upsertDocument(res.document);
      store.activeDocId = res.document.id;
      statusEl.textContent = "测试集叠加完成 (卫星拖尾已剔除)";
      showToast("已生成并叠加 5 帧测试集，可切换右侧文档对比单帧与叠加结果");
      await onDocumentsUpdated(true);
    } catch (err) {
      if (err?.cancelled) {
        statusEl.textContent = "已取消叠加";
      } else {
        statusEl.textContent = "执行失败";
        showToast(err.message, "error");
      }
    } finally {
      demoBtn.disabled = false;
    }
  });
}
