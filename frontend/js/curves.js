/** Interactive spline Curves Transformation canvas editor. */

import { store } from "./store.js";

export class CurvesEditor {
  constructor(canvas, onChange) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onChange = onChange;
    this.points = [
      [0.0, 0.0],
      [0.25, 0.25],
      [0.65, 0.65],
      [1.0, 1.0],
    ];
    this.dragIdx = -1;
    this.bindEvents();
    this.draw();
  }

  reset() {
    this.points = [
      [0.0, 0.0],
      [0.25, 0.25],
      [0.65, 0.65],
      [1.0, 1.0],
    ];
    this.draw();
    if (this.onChange) this.onChange(this.points);
  }

  setPreset(name) {
    if (name === "s_curve") {
      this.points = [
        [0.0, 0.0],
        [0.18, 0.11],
        [0.5, 0.54],
        [0.82, 0.9],
        [1.0, 1.0],
      ];
    } else if (name === "lift_mid") {
      this.points = [
        [0.0, 0.0],
        [0.12, 0.22],
        [0.45, 0.66],
        [1.0, 1.0],
      ];
    } else {
      this.reset();
      return;
    }
    this.draw();
    if (this.onChange) this.onChange(this.points);
  }

  draw() {
    const ctx = this.ctx;
    const w = this.canvas.width;
    const h = this.canvas.height;
    ctx.clearRect(0, 0, w, h);

    // Subtle background histogram
    const hist = store.histogramData;
    if (hist && hist.channels && hist.channels.L) {
      const arr = hist.channels.L;
      const maxV = Math.max(1, ...arr.map((v) => Math.log10(v + 1)));
      ctx.beginPath();
      ctx.moveTo(0, h);
      for (let i = 0; i < arr.length; i++) {
        const x = (i / (arr.length - 1)) * w;
        const y = h - (Math.log10(arr[i] + 1) / maxV) * (h - 10);
        ctx.lineTo(x, y);
      }
      ctx.lineTo(w, h);
      ctx.closePath();
      ctx.fillStyle = "rgba(218, 216, 212, 0.14)";
      ctx.fill();
    }

    // 4x4 grid + diagonal
    ctx.strokeStyle = "#30343B";
    ctx.lineWidth = 1;
    for (let i = 1; i < 4; i++) {
      ctx.beginPath();
      ctx.moveTo((w * i) / 4, 0);
      ctx.lineTo((w * i) / 4, h);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, (h * i) / 4);
      ctx.lineTo(w, (h * i) / 4);
      ctx.stroke();
    }
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = "#41464E";
    ctx.beginPath();
    ctx.moveTo(0, h);
    ctx.lineTo(w, 0);
    ctx.stroke();
    ctx.setLineDash([]);

    // Monotone piecewise cubic Hermite interpolation preview
    const pts = [...this.points].sort((a, b) => a[0] - b[0]);
    ctx.strokeStyle = "#E1A95F";
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i <= 120; i++) {
      const x = i / 120;
      const y = this._evalMonotone(pts, x);
      const cx = x * w;
      const cy = (1 - y) * h;
      if (i === 0) ctx.moveTo(cx, cy);
      else ctx.lineTo(cx, cy);
    }
    ctx.stroke();

    // Control handles
    for (let i = 0; i < pts.length; i++) {
      const [px, py] = pts[i];
      const cx = px * w;
      const cy = (1 - py) * h;
      ctx.fillStyle = i === this.dragIdx ? "#E1A95F" : "#FFFFFF";
      ctx.strokeStyle = "#0F0E0E";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(cx, cy, 4.8, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
  }

  _evalMonotone(pts, x) {
    if (x <= pts[0][0]) return pts[0][1];
    if (x >= pts[pts.length - 1][0]) return pts[pts.length - 1][1];
    let idx = 0;
    while (idx < pts.length - 2 && x > pts[idx + 1][0]) idx++;
    const x0 = pts[idx][0];
    const y0 = pts[idx][1];
    const x1 = pts[idx + 1][0];
    const y1 = pts[idx + 1][1];
    const dx = Math.max(1e-5, x1 - x0);
    const t = (x - x0) / dx;
    // Smoothstep Hermite blend for responsive preview
    const m0 = idx > 0 ? (pts[idx + 1][1] - pts[idx - 1][1]) / Math.max(1e-5, pts[idx + 1][0] - pts[idx - 1][0]) : (y1 - y0) / dx;
    const m1 = idx < pts.length - 2 ? (pts[idx + 2][1] - pts[idx][1]) / Math.max(1e-5, pts[idx + 2][0] - pts[idx][0]) : (y1 - y0) / dx;
    const t2 = t * t;
    const t3 = t2 * t;
    const h00 = 2 * t3 - 3 * t2 + 1;
    const h10 = t3 - 2 * t2 + t;
    const h01 = -2 * t3 + 3 * t2;
    const h11 = t3 - t2;
    return Math.max(0, Math.min(1, h00 * y0 + h10 * dx * m0 + h01 * y1 + h11 * dx * m1));
  }

  _canvasCoords(e) {
    const rect = this.canvas.getBoundingClientRect();
    const x = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const y = Math.max(0, Math.min(1, 1 - (e.clientY - rect.top) / rect.height));
    return [x, y];
  }

  bindEvents() {
    this.canvas.addEventListener("mousedown", (e) => {
      const [x, y] = this._canvasCoords(e);
      const hit = this.points.findIndex(([px, py]) => Math.hypot(px - x, py - y) < 0.055);
      if (hit >= 0) {
        this.dragIdx = hit;
      } else {
        this.points.push([x, y]);
        this.points.sort((a, b) => a[0] - b[0]);
        this.dragIdx = this.points.findIndex((p) => p[0] === x && p[1] === y);
      }
      this.draw();
    });

    window.addEventListener("mousemove", (e) => {
      if (this.dragIdx < 0) return;
      const [x, y] = this._canvasCoords(e);
      if (this.dragIdx === 0) {
        this.points[0] = [0.0, y];
      } else if (this.dragIdx === this.points.length - 1) {
        this.points[this.dragIdx] = [1.0, y];
      } else {
        const minX = this.points[this.dragIdx - 1][0] + 0.015;
        const maxX = this.points[this.dragIdx + 1][0] - 0.015;
        this.points[this.dragIdx] = [Math.max(minX, Math.min(maxX, x)), y];
      }
      this.draw();
    });

    window.addEventListener("mouseup", () => {
      if (this.dragIdx >= 0) {
        this.dragIdx = -1;
        if (this.onChange) this.onChange(this.points);
      }
    });

    this.canvas.addEventListener("dblclick", (e) => {
      const [x, y] = this._canvasCoords(e);
      const hit = this.points.findIndex(([px, py]) => Math.hypot(px - x, py - y) < 0.055);
      if (hit > 0 && hit < this.points.length - 1 && this.points.length > 2) {
        this.points.splice(hit, 1);
        this.draw();
        if (this.onChange) this.onChange(this.points);
      }
    });
  }
}
