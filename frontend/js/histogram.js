/** Real-time RGB/Luminance histogram canvas renderer and stats table. */

import { store } from "./store.js";

export function renderHistogram() {
  const canvas = document.getElementById("histogram-canvas");
  const statsEl = document.getElementById("hist-stats");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  // Grid lines
  ctx.strokeStyle = "rgba(255, 255, 255, 0.055)";
  ctx.lineWidth = 1;
  for (let i = 1; i < 4; i++) {
    const gx = (w * i) / 4;
    ctx.beginPath();
    ctx.moveTo(gx, 0);
    ctx.lineTo(gx, h);
    ctx.stroke();
  }

  const hist = store.histogramData;
  if (!hist || !hist.channels) {
    if (statsEl) statsEl.innerHTML = "";
    return;
  }

  const order = hist.channels.R
    ? [
        ["R", "rgba(229, 98, 98, 0.85)", "rgba(229, 98, 98, 0.16)"],
        ["G", "rgba(96, 198, 137, 0.85)", "rgba(96, 198, 137, 0.16)"],
        ["B", "rgba(94, 168, 224, 0.85)", "rgba(94, 168, 224, 0.16)"],
      ]
    : [["L", "rgba(216, 222, 232, 0.9)", "rgba(216, 222, 232, 0.18)"]];

  let maxVal = 1;
  for (const [key] of order) {
    const arr = hist.channels[key] || [];
    for (let i = 0; i < arr.length; i++) {
      const v = store.histLogScale ? Math.log10(arr[i] + 1) : arr[i];
      if (v > maxVal) maxVal = v;
    }
  }

  for (const [key, stroke, fill] of order) {
    const arr = hist.channels[key] || [];
    if (!arr.length) continue;
    ctx.beginPath();
    ctx.moveTo(0, h);
    for (let i = 0; i < arr.length; i++) {
      const v = store.histLogScale ? Math.log10(arr[i] + 1) : arr[i];
      const x = (i / (arr.length - 1)) * w;
      const y = h - (v / maxVal) * (h - 6);
      ctx.lineTo(x, y);
    }
    ctx.lineTo(w, h);
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();

    ctx.beginPath();
    for (let i = 0; i < arr.length; i++) {
      const v = store.histLogScale ? Math.log10(arr[i] + 1) : arr[i];
      const x = (i / (arr.length - 1)) * w;
      const y = h - (v / maxVal) * (h - 6);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 1.2;
    ctx.stroke();
  }

  if (hist.x_max !== undefined && (hist.x_min > 0 || hist.x_max < 0.999)) {
    ctx.save();
    ctx.font = "10px ui-monospace, SFMono-Regular, Menlo, monospace";
    const lbl = `区间 [${Number(hist.x_min).toFixed(3)}–${Number(hist.x_max).toFixed(3)}]`;
    const tw = ctx.measureText(lbl).width + 10;
    ctx.fillStyle = "rgba(18, 22, 29, 0.84)";
    ctx.fillRect(w - tw - 4, 4, tw, 15);
    ctx.fillStyle = "#5ea8c4";
    ctx.fillText(lbl, w - tw + 1, 14);
    ctx.restore();
  }

  if (statsEl && hist.stats) {
    const ref = hist.stats.L || hist.stats.R;
    if (ref) {
      statsEl.innerHTML = `
        <span>中位: ${ref.median.toFixed(4)}</span>
        <span>MAD: ${ref.mad.toFixed(4)}</span>
        <span>峰值: ${ref.max.toFixed(4)}</span>
      `;
    }
  }
}
