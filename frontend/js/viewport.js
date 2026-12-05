/**
 * Interactive ViewportController: WebGL2 RGBA16F GPU Pyramid Underlay + 2D Vector HUD Overlay
 * Supports 1:1 / 4:1 lossless pyramid roam, >=60 FPS STF/EV/WB shader updates, Side-by-Side 1:1
 * Virtual Snapshot review, interactive Linear Gradient & Radial local mask handles, WCS, DBE, and PSF probe.
 */

import { api } from "./api.js";
import { store } from "./store.js";
import { WebGL2PyramidRenderer } from "./webgl_renderer.js";

export class ViewportController {
  constructor(
    canvas,
    container,
    onDbeChanged,
    onRoiChanged,
    onCloneChanged,
    onRulerFinished = null,
    onGameChanged = null,
    onStarProbe = null,
    onLocalMaskChanged = null
  ) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.container = container;
    this.onDbeChanged = onDbeChanged;
    this.onRoiChanged = onRoiChanged;
    this.onCloneChanged = onCloneChanged;
    this.onRulerFinished = onRulerFinished;
    this.onGameChanged = onGameChanged;
    this.onStarProbe = onStarProbe;
    this.onLocalMaskChanged = onLocalMaskChanged;

    this.glCanvas = document.getElementById("viewport-webgl-canvas");
    this.webgl = new WebGL2PyramidRenderer(this.glCanvas, () => this.draw());

    this.currentImg = null;
    this.prevImg = null;
    this.livePreviewImg = null;
    this.livePreviewUrl = null;
    this.loadedDocId = null;

    this.scale = 1;
    this.offsetX = 0;
    this.offsetY = 0;
    this.fitMode = true;
    this.canvasSize = null;

    this.isPanning = false;
    this.isDraggingSplit = false;
    this.isDrawingRoi = false;
    this.isDrawingPreviewRoi = false;
    this.isDrawingRuler = false;
    this.isDrawingGame = false;
    this.isDraggingMaskHandle = null; // 'grad_p1' | 'grad_p2' | 'rad_center' | 'rad_rim'
    this.isCloning = false;
    this.cloneAnchor = null;
    this.lastClonePos = null;
    this.roiDragStart = null;
    this.previewRoiDragStart = null;
    this.gameDragStart = null;
    this.panStart = null;
    this.pointerMoved = false;
    this.lastProbeAt = 0;
    this.probeTimer = null;
    this.loupeCursor = null;
    this.lastPanLatencyMs = 0;

    this.resizeObserver = new ResizeObserver(() => this.resizeCanvas());
    this.resizeObserver.observe(this.container);
    this.resizeCanvas();
    this.bindEvents();
  }

  resizeCanvas() {
    const rect = this.container.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const previous = this.canvasSize;
    if (previous?.width === rect.width && previous.height === rect.height && previous.dpr === dpr) return;

    this.canvasSize = { width: rect.width, height: rect.height, dpr };
    this.canvas.width = Math.max(1, Math.floor(rect.width * dpr));
    this.canvas.height = Math.max(1, Math.floor(rect.height * dpr));
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (this.webgl?.available) {
      this.webgl.resize(rect.width, rect.height, dpr);
    }
    if (this.fitMode && store.getActiveDoc()) {
      this.fitToScreen(rect);
      return;
    }
    if (previous) {
      const dx = (rect.width - previous.width) / 2;
      const dy = (rect.height - previous.height) / 2;
      this.offsetX += dx;
      this.offsetY += dy;
      if (this.panStart) {
        this.panStart.offsetX += dx;
        this.panStart.offsetY += dy;
      }
    }
    this.draw();
  }

  updateShaderAdjustments(adjust = null) {
    if (adjust && this.webgl) {
      this.webgl.displayAdjust = { ...this.webgl.displayAdjust, ...adjust };
    }
    this.draw();
  }

  async setLivePreviewBlob(blob) {
    if (this.livePreviewUrl) URL.revokeObjectURL(this.livePreviewUrl);
    const url = URL.createObjectURL(blob);
    this.livePreviewUrl = url;
    const img = await new Promise((resolve, reject) => {
      const i = new Image();
      i.onload = () => resolve(i);
      i.onerror = reject;
      i.src = url;
    });
    this.livePreviewImg = img;
    document.getElementById("live-preview-badge")?.classList.remove("hidden");
    this.draw();
  }

  clearLivePreview() {
    if (this.livePreviewUrl) {
      URL.revokeObjectURL(this.livePreviewUrl);
      this.livePreviewUrl = null;
    }
    this.livePreviewImg = null;
    document.getElementById("live-preview-badge")?.classList.add("hidden");
    this.draw();
  }

  async loadPreview(fitIfNewDoc = false) {
    this.clearLivePreview();
    const doc = store.getActiveDoc();
    if (!doc) {
      this.currentImg = null;
      this.prevImg = null;
      this.loadedDocId = null;
      this.updateZoomHud();
      this.draw();
      return;
    }

    const hadPrevDoc = this.loadedDocId !== null;
    const isNew = this.loadedDocId !== doc.id;
    const resetView = !(store.syncView && hadPrevDoc) && (isNew || fitIfNewDoc);
    this.loadedDocId = doc.id;
    store.previewNonce += 1;
    const nonce = store.previewNonce;

    // Fast path: WebGL2 RGBA16F GPU overview + lazy 1:1 pyramid
    if (this.webgl?.available) {
      try {
        const tasks = [this.webgl.ensureVersionBase(doc, "current")];
        if (doc.history_index > 0) {
          tasks.push(this.webgl.ensureVersionBase(doc, "previous"));
        }
        if (store.compareSnapshotId) {
          tasks.push(this.webgl.ensureVersionBase(doc, `snap:${store.compareSnapshotId}`));
        }
        const results = await Promise.all(tasks);
        if (results[0]) {
          if (resetView || (this.fitMode && !isNew)) {
            this.fitToScreen();
          } else {
            this.draw();
          }
          return;
        }
      } catch (err) {
        console.warn("WebGL2 纹理加载回退 PNG:", err);
      }
    }

    // Fallback: 8-bit PNG over HTTP
    const loadImg = (url) =>
      new Promise((resolve, reject) => {
        const img = new Image();
        img.onload = () => resolve(img);
        img.onerror = reject;
        img.src = url;
      });

    try {
      const curr = await loadImg(api.previewUrl(doc.id, "current", nonce));
      let prev = curr;
      if (doc.history_index > 0) {
        prev = await loadImg(api.previewUrl(doc.id, "previous", nonce));
      }
      this.currentImg = curr;
      this.prevImg = prev;
      if (resetView || (this.fitMode && !isNew)) {
        this.fitToScreen();
      } else {
        this.draw();
      }
    } catch (err) {
      console.error("预览加载失败:", err);
    }
  }

  fitToScreen(rect = this.container.getBoundingClientRect()) {
    const doc = store.getActiveDoc();
    if (!doc) return;
    this.fitMode = true;
    const pad = 28;
    const availW = store.compareSnapshotId ? rect.width * 0.5 - pad : rect.width - pad;
    const sx = Math.max(32, availW) / doc.width;
    const sy = Math.max(32, rect.height - pad) / doc.height;
    this.scale = Math.max(0.04, Math.min(sx, sy, 4.0));
    this.offsetX = (rect.width - doc.width * this.scale) / 2;
    this.offsetY = (rect.height - doc.height * this.scale) / 2;
    this.updateZoomHud();
    this.draw();
  }

  zoom100() {
    const doc = store.getActiveDoc();
    if (!doc) return;
    this.fitMode = false;
    const rect = this.container.getBoundingClientRect();
    this.scale = 1.0;
    this.offsetX = (rect.width - doc.width) / 2;
    this.offsetY = (rect.height - doc.height) / 2;
    this.updateZoomHud();
    this.draw();
  }

  zoom400() {
    const doc = store.getActiveDoc();
    if (!doc) return;
    this.fitMode = false;
    const rect = this.container.getBoundingClientRect();
    this.scale = 4.0;
    this.offsetX = (rect.width - doc.width * 4.0) / 2;
    this.offsetY = (rect.height - doc.height * 4.0) / 2;
    this.updateZoomHud();
    this.draw();
  }

  updateZoomHud() {
    const el = document.getElementById("zoom-readout");
    if (el) el.textContent = `${Math.round(this.scale * 100)}%`;
    const fitButton = document.getElementById("btn-zoom-fit");
    const fitted = Boolean(this.fitMode && store.getActiveDoc());
    fitButton.classList.toggle("active", fitted);
    fitButton.setAttribute("aria-pressed", String(fitted));
  }

  screenToImage(clientX, clientY) {
    const rect = this.container.getBoundingClientRect();
    const sx = clientX - rect.left;
    const sy = clientY - rect.top;
    let effOffX = this.offsetX;
    if (store.compareSnapshotId) {
      effOffX = sx < rect.width * 0.5 ? this.offsetX - rect.width * 0.25 : this.offsetX + rect.width * 0.25;
    }
    const ix = (sx - effOffX) / this.scale;
    const iy = (sy - this.offsetY) / this.scale;
    return { sx, sy, ix, iy, rect };
  }

  draw() {
    const t0 = performance.now();
    const rect = this.container.getBoundingClientRect();
    const ctx = this.ctx;
    ctx.clearRect(0, 0, rect.width, rect.height);

    const doc = store.getActiveDoc();
    if (!doc) {
      if (this.webgl?.available) this.webgl.renderScene({ doc: null });
      return;
    }

    const dw = doc.width * this.scale;
    const dh = doc.height * this.scale;
    const useRoiLive = Boolean(this.livePreviewImg && store.previewRoi);
    const fullLiveOverride = Boolean(this.livePreviewImg && !useRoiLive);

    // 1. Primary GPU WebGL2 render pass (when not overridden by full-frame 2D live preview blob)
    let webglRendered = false;
    if (this.webgl?.available && !fullLiveOverride && this.webgl.hasReadyBase(doc, "current")) {
      webglRendered = this.webgl.renderScene({
        doc,
        offsetX: this.offsetX,
        offsetY: this.offsetY,
        scale: this.scale,
        splitMode: store.splitMode,
        splitPos: store.splitPos,
        blinkActive: store.blinkActive,
        compareVersion: "previous",
        sideBySideSnapId: store.compareSnapshotId,
      });
    }

    // 2. Fallback 2D image pass (or full-frame Live Preview overlay)
    if (!webglRendered) {
      ctx.imageSmoothingEnabled = this.scale < 2.0;
      const activeRightImg = useRoiLive ? this.currentImg : (this.livePreviewImg || this.currentImg);
      const activeLeftImg = this.livePreviewImg ? this.currentImg : this.prevImg;
      if (activeRightImg) {
        if (store.blinkActive && activeLeftImg) {
          ctx.drawImage(activeLeftImg, this.offsetX, this.offsetY, dw, dh);
        } else if (store.splitMode && activeLeftImg) {
          const splitX = rect.width * store.splitPos;
          ctx.save();
          ctx.beginPath();
          ctx.rect(0, 0, splitX, rect.height);
          ctx.clip();
          ctx.drawImage(activeLeftImg, this.offsetX, this.offsetY, dw, dh);
          ctx.restore();

          ctx.save();
          ctx.beginPath();
          ctx.rect(splitX, 0, rect.width - splitX, rect.height);
          ctx.clip();
          ctx.drawImage(activeRightImg, this.offsetX, this.offsetY, dw, dh);
          ctx.restore();
        } else {
          ctx.drawImage(activeRightImg, this.offsetX, this.offsetY, dw, dh);
        }
      }
    }

    // Split-screen divider line & labels
    if (store.splitMode && !store.blinkActive && !store.compareSnapshotId) {
      const splitX = rect.width * store.splitPos;
      ctx.save();
      ctx.strokeStyle = "#E1A95F";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(splitX, 0);
      ctx.lineTo(splitX, rect.height);
      ctx.stroke();

      ctx.fillStyle = "rgba(20, 22, 26, 0.88)";
      ctx.fillRect(splitX - 66, 44, 58, 20);
      ctx.fillRect(splitX + 8, 44, 58, 20);
      ctx.fillStyle = "#DAD8D4";
      ctx.font = "11px -apple-system, sans-serif";
      ctx.fillText("处理前", splitX - 55, 58);
      ctx.fillStyle = "#E1A95F";
      ctx.fillText(this.livePreviewImg ? "预览中" : "处理后", splitX + 19, 58);
      ctx.restore();
    }

    // Side-by-Side 1:1 Synchronized Snapshot Comparison HUD
    if (store.compareSnapshotId) {
      const snapObj = (doc.snapshots || []).find((s) => s.id === store.compareSnapshotId);
      const midX = Math.floor(rect.width * 0.5);
      ctx.save();
      ctx.strokeStyle = "#E1A95F";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(midX, 0);
      ctx.lineTo(midX, rect.height);
      ctx.stroke();

      const leftLbl = `快照 A：${snapObj ? snapObj.name : store.compareSnapshotId}`;
      const rightLbl = "当前工作分支 B (同步缩放)";
      ctx.font = "11px -apple-system, sans-serif";
      const lw = ctx.measureText(leftLbl).width + 16;
      const rw = ctx.measureText(rightLbl).width + 16;
      ctx.fillStyle = "rgba(20, 22, 26, 0.90)";
      ctx.fillRect(12, 12, lw, 22);
      ctx.fillRect(midX + 12, 12, rw, 22);
      ctx.fillStyle = "#8FB0C4";
      ctx.fillText(leftLbl, 20, 27);
      ctx.fillStyle = "#E1A95F";
      ctx.fillText(rightLbl, midX + 20, 27);
      ctx.restore();
    }

    // 1:1 Preview ROI live patch
    if (useRoiLive && store.previewRoi) {
      const rx = this.offsetX + store.previewRoi.x * this.scale;
      const ry = this.offsetY + store.previewRoi.y * this.scale;
      const rw = store.previewRoi.w * this.scale;
      const rh = store.previewRoi.h * this.scale;
      ctx.drawImage(this.livePreviewImg, rx, ry, rw, rh);
    }

    if (store.previewRoi) {
      const pr = store.previewRoi;
      const rx = this.offsetX + pr.x * this.scale;
      const ry = this.offsetY + pr.y * this.scale;
      const rw = pr.w * this.scale;
      const rh = pr.h * this.scale;
      ctx.save();
      ctx.setLineDash([6, 3]);
      ctx.strokeStyle = "#58b882";
      ctx.lineWidth = 1.5;
      ctx.strokeRect(rx, ry, rw, rh);
      ctx.setLineDash([]);
      ctx.fillStyle = "rgba(18, 24, 28, 0.85)";
      ctx.fillRect(rx, ry - 16, 78, 15);
      ctx.fillStyle = "#58b882";
      ctx.font = "10px ui-monospace, Menlo, monospace";
      ctx.fillText("1:1 Preview", rx + 4, ry - 5);
      ctx.restore();
    }

    // Interactive Local Mask Handles (v9.0: Linear Gradient & Radial Ellipse)
    if ((store.activeProcessId === "local_mask" || store.localMaskEditHandles) && !store.compareSnapshotId) {
      this._drawLocalMaskHandles(ctx, doc);
    }

    // DBE interactive sample boxes
    if (store.activeProcessId === "dbe" && store.dbeSamples.length > 0) {
      ctx.save();
      for (const s of store.dbeSamples) {
        const cx = this.offsetX + s.x * this.scale;
        const cy = this.offsetY + s.y * this.scale;
        const r = Math.max(5, (s.radius || store.dbeRadius) * this.scale);
        ctx.strokeStyle = "#58b882";
        ctx.lineWidth = 1.25;
        ctx.strokeRect(cx - r, cy - r, r * 2, r * 2);
        ctx.fillStyle = "rgba(88, 184, 130, 0.14)";
        ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
        ctx.beginPath();
        ctx.moveTo(cx - 3, cy);
        ctx.lineTo(cx + 3, cy);
        ctx.moveTo(cx, cy - 3);
        ctx.lineTo(cx, cy + 3);
        ctx.stroke();
      }
      ctx.restore();
    }

    // ROI background box for SPCC / BackgroundNeutralization
    if (store.roi && (store.activeProcessId === "spcc" || store.activeProcessId === "bg_neutral")) {
      const rx = this.offsetX + store.roi.x * this.scale;
      const ry = this.offsetY + store.roi.y * this.scale;
      const rw = store.roi.w * this.scale;
      const rh = store.roi.h * this.scale;
      ctx.save();
      ctx.setLineDash([5, 4]);
      ctx.strokeStyle = "#5ea8c4";
      ctx.lineWidth = 1.5;
      ctx.strokeRect(rx, ry, rw, rh);
      ctx.fillStyle = "rgba(94, 168, 196, 0.12)";
      ctx.fillRect(rx, ry, rw, rh);
      ctx.restore();
    }

    // CloneStamp source crosshair & pending strokes
    if (store.activeProcessId === "clone_stamp") {
      ctx.save();
      if (store.cloneSource) {
        const sx = this.offsetX + store.cloneSource.x * this.scale;
        const sy = this.offsetY + store.cloneSource.y * this.scale;
        const r = Math.max(4, store.cloneRadius * this.scale);
        ctx.strokeStyle = "#4ec9d4";
        ctx.lineWidth = 1.5;
        ctx.setLineDash([4, 3]);
        ctx.beginPath();
        ctx.arc(sx, sy, r, 0, Math.PI * 2);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.beginPath();
        ctx.moveTo(sx - 8, sy);
        ctx.lineTo(sx + 8, sy);
        ctx.moveTo(sx, sy - 8);
        ctx.lineTo(sx, sy + 8);
        ctx.stroke();
        ctx.fillStyle = "#4ec9d4";
        ctx.font = "11px -apple-system, sans-serif";
        ctx.fillText("源", sx + r + 4, sy + 4);
      }
      ctx.strokeStyle = "rgba(212, 155, 75, 0.85)";
      ctx.fillStyle = "rgba(212, 155, 75, 0.14)";
      ctx.lineWidth = 1.25;
      for (const st of store.cloneStrokes) {
        const dx = this.offsetX + st.dst_x * this.scale;
        const dy = this.offsetY + st.dst_y * this.scale;
        const sr = Math.max(3, st.radius * this.scale);
        ctx.beginPath();
        ctx.arc(dx, dy, sr, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }
      ctx.restore();
    }

    // WCS Astrometric grid & DSO / catalog star vector overlay
    if (store.wcsOverlay && store.wcsAnnotations?.has_wcs) {
      this.drawWcsOverlay(ctx, rect);
    }

    // GAME Interactive Ellipses overlay (also shared with Nightscape subject picker)
    if ((store.activeProcessId === "mask" || store.activeProcessId === "starscape_stack") && store.gameEllipses.length > 0) {
      ctx.save();
      ctx.strokeStyle = "#f0c27b";
      ctx.fillStyle = "rgba(240, 194, 123, 0.14)";
      ctx.lineWidth = 1.5;
      ctx.setLineDash([5, 4]);
      for (const ell of store.gameEllipses) {
        const cx = this.offsetX + ell.cx * this.scale;
        const cy = this.offsetY + ell.cy * this.scale;
        const rx = Math.max(4, ell.rx * this.scale);
        const ry = Math.max(4, ell.ry * this.scale);
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate((-(ell.angle_deg || 0) * Math.PI) / 180);
        ctx.beginPath();
        ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.beginPath();
        ctx.moveTo(-5, 0);
        ctx.lineTo(5, 0);
        ctx.moveTo(0, -5);
        ctx.lineTo(0, 5);
        ctx.stroke();
        ctx.restore();
      }
      ctx.restore();
    }

    // WCS Angular Distance Ruler overlay
    if (store.rulerLine) {
      const { x1, y1, x2, y2 } = store.rulerLine;
      const sx1 = this.offsetX + x1 * this.scale;
      const sy1 = this.offsetY + y1 * this.scale;
      const sx2 = this.offsetX + x2 * this.scale;
      const sy2 = this.offsetY + y2 * this.scale;
      ctx.save();
      ctx.strokeStyle = "#4ec9d4";
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(sx1, sy1);
      ctx.lineTo(sx2, sy2);
      ctx.stroke();
      for (const [px, py] of [[sx1, sy1], [sx2, sy2]]) {
        ctx.beginPath();
        ctx.arc(px, py, 3.5, 0, Math.PI * 2);
        ctx.fillStyle = "#4ec9d4";
        ctx.fill();
      }
      const pxDist = Math.hypot(x2 - x1, y2 - y1);
      let label = `${pxDist.toFixed(1)} px`;
      if (store.rulerResult) {
        const r = store.rulerResult;
        if (r.has_wcs) {
          const angStr = r.arcmin >= 1.0 ? `${r.arcmin.toFixed(2)}′` : `${r.arcsec.toFixed(1)}″`;
          label = `${r.pixel_dist.toFixed(1)} px · ${angStr} · PA ${r.pa_deg.toFixed(1)}°`;
        } else {
          label = `${r.pixel_dist.toFixed(1)} px (Δ${r.dx}, Δ${r.dy})`;
        }
      }
      const mx = (sx1 + sx2) * 0.5 + 8;
      const my = (sy1 + sy2) * 0.5 - 8;
      ctx.font = "11px ui-monospace, SFMono-Regular, Menlo, monospace";
      const tw = ctx.measureText(label).width + 12;
      ctx.fillStyle = "rgba(16, 20, 26, 0.90)";
      ctx.strokeStyle = "rgba(78, 201, 212, 0.65)";
      ctx.lineWidth = 1;
      ctx.fillRect(mx, my - 13, tw, 18);
      ctx.strokeRect(mx, my - 13, tw, 18);
      ctx.fillStyle = "#dff8fb";
      ctx.fillText(label, mx + 6, my);
      ctx.restore();
    }

    // 4x / 8x cursor loupe magnifier overlay
    if (store.loupeZoom > 0 && this.loupeCursor && !store.blinkActive) {
      const { sx, sy, ix, iy } = this.loupeCursor;
      if (ix >= 0 && iy >= 0 && ix < doc.width && iy < doc.height) {
        const radius = 64;
        const margin = 16;
        let lx = sx + radius + margin;
        if (lx + radius > rect.width - 8) lx = sx - radius - margin;
        let ly = sy - radius - margin;
        if (ly - radius < 48) ly = sy + radius + margin;
        ly = Math.max(radius + 8, Math.min(rect.height - radius - 8, ly));
        ctx.save();
        ctx.beginPath();
        ctx.arc(lx, ly, radius, 0, Math.PI * 2);
        ctx.clip();
        ctx.fillStyle = "#0E1013";
        ctx.fillRect(lx - radius, ly - radius, radius * 2, radius * 2);
        ctx.imageSmoothingEnabled = false;

        if (webglRendered && this.glCanvas) {
          const dpr = window.devicePixelRatio || 1;
          const halfCss = Math.max(4, radius / Math.max(1, store.loupeZoom));
          ctx.drawImage(
            this.glCanvas,
            (sx - halfCss) * dpr,
            (sy - halfCss) * dpr,
            halfCss * 2 * dpr,
            halfCss * 2 * dpr,
            lx - radius,
            ly - radius,
            radius * 2,
            radius * 2
          );
        } else if (this.currentImg) {
          const halfSrc = Math.max(8, radius / Math.max(1, store.loupeZoom * this.scale));
          ctx.drawImage(
            this.livePreviewImg || this.currentImg,
            ix - halfSrc,
            iy - halfSrc,
            halfSrc * 2,
            halfSrc * 2,
            lx - radius,
            ly - radius,
            radius * 2,
            radius * 2
          );
        }
        ctx.strokeStyle = "rgba(143, 176, 196, 0.7)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(lx - 10, ly);
        ctx.lineTo(lx + 10, ly);
        ctx.moveTo(lx, ly - 10);
        ctx.lineTo(lx, ly + 10);
        ctx.stroke();
        ctx.restore();

        ctx.save();
        ctx.strokeStyle = "#E1A95F";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(lx, ly, radius, 0, Math.PI * 2);
        ctx.stroke();
        ctx.fillStyle = "rgba(20, 22, 26, 0.90)";
        ctx.fillRect(lx - 26, ly + radius - 17, 52, 14);
        ctx.fillStyle = "#E1A95F";
        ctx.font = "10px ui-monospace, Menlo, monospace";
        ctx.textAlign = "center";
        ctx.fillText(`${store.loupeZoom}×`, lx, ly + radius - 7);
        ctx.restore();
      }
    }

    this.lastPanLatencyMs = Math.round((performance.now() - t0) * 100) / 100;
  }

  _drawLocalMaskHandles(ctx, doc) {
    const mode = store.localMaskMode;
    if (mode === "linear_gradient") {
      const g = store.localGrad;
      const sx1 = this.offsetX + g.x1 * doc.width * this.scale;
      const sy1 = this.offsetY + g.y1 * doc.height * this.scale;
      const sx2 = this.offsetX + g.x2 * doc.width * this.scale;
      const sy2 = this.offsetY + g.y2 * doc.height * this.scale;
      const mx = 0.5 * (sx1 + sx2);
      const my = 0.5 * (sy1 + sy2);
      const vx = sx2 - sx1;
      const vy = sy2 - sy1;
      const len = Math.max(1, Math.hypot(vx, vy));
      const nx = -vy / len;
      const ny = vx / len;

      ctx.save();
      // Orthogonal horizon/transition guide line
      ctx.strokeStyle = "rgba(225, 169, 95, 0.55)";
      ctx.lineWidth = 1.2;
      ctx.setLineDash([6, 4]);
      ctx.beginPath();
      ctx.moveTo(mx - nx * 180, my - ny * 180);
      ctx.lineTo(mx + nx * 180, my + ny * 180);
      ctx.stroke();

      // Gradient direction spine
      ctx.setLineDash([]);
      ctx.strokeStyle = "#E1A95F";
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(sx1, sy1);
      ctx.lineTo(sx2, sy2);
      ctx.stroke();

      // Start handle (100% active) & End handle (0% protected)
      for (const [px, py, col, lbl] of [
        [sx1, sy1, "#68B88A", "作用 100%"],
        [sx2, sy2, "#E8796B", "保护 0%"],
      ]) {
        ctx.beginPath();
        ctx.arc(px, py, 6, 0, Math.PI * 2);
        ctx.fillStyle = col;
        ctx.fill();
        ctx.strokeStyle = "#14161A";
        ctx.lineWidth = 1.5;
        ctx.stroke();
        ctx.font = "10.5px -apple-system, sans-serif";
        ctx.fillStyle = col;
        ctx.fillText(lbl, px + 9, py + 4);
      }
      ctx.restore();
    } else if (mode === "radial") {
      const r = store.localRadial;
      const cx = this.offsetX + r.cx * doc.width * this.scale;
      const cy = this.offsetY + r.cy * doc.height * this.scale;
      const rx = Math.max(8, r.rx * doc.width * this.scale);
      const ry = Math.max(8, r.ry * doc.height * this.scale);
      const rad = ((r.angle_deg || 0) * Math.PI) / 180.0;

      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(rad);
      ctx.strokeStyle = "#E1A95F";
      ctx.lineWidth = 1.6;
      ctx.setLineDash([6, 4]);
      ctx.beginPath();
      ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
      ctx.stroke();

      // Inner feather ring preview
      const fIn = Math.max(0.08, 1.0 - (r.feather ?? 0.4));
      ctx.strokeStyle = "rgba(104, 184, 138, 0.55)";
      ctx.beginPath();
      ctx.ellipse(0, 0, rx * fIn, ry * fIn, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);

      // Center handle & rim handle
      ctx.beginPath();
      ctx.arc(0, 0, 5.5, 0, Math.PI * 2);
      ctx.fillStyle = "#68B88A";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(rx, 0, 5.5, 0, Math.PI * 2);
      ctx.fillStyle = "#E1A95F";
      ctx.fill();
      ctx.restore();
    }
  }

  _hitTestLocalMaskHandle(sx, sy, doc) {
    if (!doc || store.compareSnapshotId) return null;
    if (!(store.activeProcessId === "local_mask" || store.localMaskEditHandles)) return null;
    if (store.localMaskMode === "linear_gradient") {
      const g = store.localGrad;
      const sx1 = this.offsetX + g.x1 * doc.width * this.scale;
      const sy1 = this.offsetY + g.y1 * doc.height * this.scale;
      const sx2 = this.offsetX + g.x2 * doc.width * this.scale;
      const sy2 = this.offsetY + g.y2 * doc.height * this.scale;
      if (Math.hypot(sx - sx1, sy - sy1) <= 12) return "grad_p1";
      if (Math.hypot(sx - sx2, sy - sy2) <= 12) return "grad_p2";
    } else if (store.localMaskMode === "radial") {
      const r = store.localRadial;
      const cx = this.offsetX + r.cx * doc.width * this.scale;
      const cy = this.offsetY + r.cy * doc.height * this.scale;
      const rx = Math.max(8, r.rx * doc.width * this.scale);
      const rad = ((r.angle_deg || 0) * Math.PI) / 180.0;
      const rimX = cx + rx * Math.cos(rad);
      const rimY = cy + rx * Math.sin(rad);
      if (Math.hypot(sx - rimX, sy - rimY) <= 12) return "rad_rim";
      if (Math.hypot(sx - cx, sy - cy) <= 12) return "rad_center";
    }
    return null;
  }

  drawWcsOverlay(ctx, rect) {
    const ann = store.wcsAnnotations;
    const doc = store.getActiveDoc();
    if (!doc) return;
    ctx.save();

    ctx.beginPath();
    ctx.rect(this.offsetX, this.offsetY, doc.width * this.scale, doc.height * this.scale);
    ctx.clip();

    ctx.strokeStyle = "rgba(94, 168, 196, 0.42)";
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 4]);
    ctx.font = "10px ui-monospace, SFMono-Regular, monospace";
    ctx.fillStyle = "rgba(138, 207, 232, 0.9)";

    for (const line of ann.grid_lines || []) {
      const pts = line.points || [];
      if (pts.length < 2) continue;
      ctx.beginPath();
      let labelPt = null;
      pts.forEach(([px, py], i) => {
        const sx = this.offsetX + px * this.scale;
        const sy = this.offsetY + py * this.scale;
        if (i === 0) ctx.moveTo(sx, sy);
        else ctx.lineTo(sx, sy);
        if (!labelPt && sx >= 8 && sx <= rect.width - 70 && sy >= 14 && sy <= rect.height - 10) {
          labelPt = [sx, sy];
        }
      });
      ctx.stroke();
      if (labelPt && line.label) {
        ctx.fillText(line.label, labelPt[0] + 4, labelPt[1] - 3);
      }
    }

    const placedBoxes = [];
    const overlaps = (b) =>
      placedBoxes.some(
        (p) => !(b.x + b.w < p.x || b.x > p.x + p.w || b.y - b.h > p.y || b.y < p.y - p.h)
      );
    const placeLabel = (text, baseX, baseY, color, leaderFrom = null) => {
      const w = ctx.measureText(text).width + 6;
      const h = 13;
      const offsets = [
        [0, 0],
        [0, -15],
        [0, 15],
        [-w - 14, 0],
        [0, -30],
        [0, 30],
        [-w - 14, -15],
        [14, -22],
        [14, 24],
      ];
      let chosen = [baseX, baseY];
      for (const [dx, dy] of offsets) {
        const cand = { x: baseX + dx, y: baseY + dy, w, h };
        if (!overlaps(cand)) {
          chosen = [cand.x, cand.y];
          placedBoxes.push(cand);
          break;
        }
      }
      if (!overlaps({ x: chosen[0], y: chosen[1], w, h })) {
        placedBoxes.push({ x: chosen[0], y: chosen[1], w, h });
      }
      if (leaderFrom && Math.hypot(chosen[0] - baseX, chosen[1] - baseY) > 6) {
        ctx.save();
        ctx.strokeStyle = color;
        ctx.globalAlpha = 0.55;
        ctx.lineWidth = 0.8;
        ctx.beginPath();
        ctx.moveTo(leaderFrom[0], leaderFrom[1]);
        ctx.lineTo(chosen[0] - 2, chosen[1] - 4);
        ctx.stroke();
        ctx.restore();
      }
      ctx.fillStyle = "rgba(14, 18, 24, 0.72)";
      ctx.fillRect(chosen[0] - 2, chosen[1] - 10, w - 2, 13);
      ctx.fillStyle = color;
      ctx.fillText(text, chosen[0], chosen[1]);
    };

    const catColors = {
      messier: "#f7d494",
      caldwell_ngc: "#7bd4f0",
      sharpless: "#f29cb8",
      barnard: "#b4a7d6",
      custom: "#a8e6cf",
    };
    ctx.setLineDash([]);
    ctx.font = "11px -apple-system, sans-serif";
    for (const obj of ann.objects || []) {
      const sx = this.offsetX + obj.x * this.scale;
      const sy = this.offsetY + obj.y * this.scale;
      const rMaj = Math.max(10, Math.min(110, (obj.major_px || obj.radius_px || 18) * this.scale));
      const rMin = Math.max(7, Math.min(rMaj, (obj.minor_px || rMaj) * this.scale));
      const paRad = ((obj.pa_deg || 0) * Math.PI) / 180.0;
      const col = catColors[obj.catalog] || "#f7d494";
      ctx.strokeStyle = col;
      ctx.beginPath();
      ctx.ellipse(sx, sy, rMaj, rMin, paRad, 0, Math.PI * 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(sx - 5, sy);
      ctx.lineTo(sx + 5, sy);
      ctx.moveTo(sx, sy - 5);
      ctx.lineTo(sx, sy + 5);
      ctx.stroke();
      const label = obj.cn_name ? `${obj.id} ${obj.cn_name}` : obj.id;
      placeLabel(label, sx + rMaj + 6, sy + 4, col, [sx + rMaj * 0.7, sy]);
    }

    ctx.strokeStyle = "rgba(88, 184, 130, 0.85)";
    ctx.font = "10.5px ui-monospace, SFMono-Regular, monospace";
    for (const star of ann.stars || []) {
      const sx = this.offsetX + star.x * this.scale;
      const sy = this.offsetY + star.y * this.scale;
      ctx.beginPath();
      ctx.arc(sx, sy, 6, 0, Math.PI * 2);
      ctx.stroke();
      placeLabel(star.name, sx + 9, sy + 3, "#8ce0ae", [sx + 5, sy]);
    }

    if (ann.compass) {
      const c = ann.compass;
      const ox = this.offsetX + c.origin[0] * this.scale;
      const oy = this.offsetY + c.origin[1] * this.scale;
      const nx = this.offsetX + c.north_tip[0] * this.scale;
      const ny = this.offsetY + c.north_tip[1] * this.scale;
      const ex = this.offsetX + c.east_tip[0] * this.scale;
      const ey = this.offsetY + c.east_tip[1] * this.scale;

      ctx.lineWidth = 1.6;
      ctx.strokeStyle = "#f7d494";
      ctx.beginPath();
      ctx.moveTo(ox, oy);
      ctx.lineTo(nx, ny);
      ctx.stroke();
      ctx.fillStyle = "#f7d494";
      ctx.font = "11px ui-monospace, monospace";
      ctx.fillText("N", nx + 3, ny - 3);

      ctx.strokeStyle = "#7bd4f0";
      ctx.beginPath();
      ctx.moveTo(ox, oy);
      ctx.lineTo(ex, ey);
      ctx.stroke();
      ctx.fillStyle = "#7bd4f0";
      ctx.fillText("E", ex - 10, ey - 3);

      const barPx = Math.max(20, (c.scale_bar_px || 40) * this.scale);
      ctx.strokeStyle = "#d8dee8";
      ctx.beginPath();
      ctx.moveTo(ox, oy + 14);
      ctx.lineTo(ox + barPx, oy + 14);
      ctx.stroke();
      ctx.fillStyle = "#d8dee8";
      ctx.fillText(`${c.scale_bar_arcmin}'`, ox, oy + 26);
    }

    ctx.restore();
  }

  bindEvents() {
    this.canvas.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        if (!store.getActiveDoc()) return;
        const { sx, sy, rect } = this.screenToImage(e.clientX, e.clientY);
        const factor = e.deltaY < 0 ? 1.14 : 1 / 1.14;
        const nextScale = Math.max(0.03, Math.min(16.0, this.scale * factor));
        const ratio = nextScale / this.scale;
        const anchorX = store.compareSnapshotId ? rect.width * 0.5 : sx;
        this.offsetX = anchorX - (anchorX - this.offsetX) * ratio;
        this.offsetY = sy - (sy - this.offsetY) * ratio;
        this.scale = nextScale;
        this.fitMode = false;
        this.updateZoomHud();
        this.draw();
      },
      { passive: false }
    );

    this.canvas.addEventListener("mousedown", (e) => {
      if (e.button !== 0) return;
      const doc = store.getActiveDoc();
      const { sx, sy, ix, iy } = this.screenToImage(e.clientX, e.clientY);
      const rect = this.container.getBoundingClientRect();

      const maskHandle = this._hitTestLocalMaskHandle(sx, sy, doc);
      if (maskHandle) {
        this.isDraggingMaskHandle = maskHandle;
        return;
      }
      if (store.splitMode && !store.compareSnapshotId && Math.abs(sx - rect.width * store.splitPos) < 10) {
        this.isDraggingSplit = true;
        return;
      }
      if (store.roiMode && doc) {
        this.isDrawingRoi = true;
        const cx = Math.max(0, Math.min(doc.width - 1, Math.round(ix)));
        const cy = Math.max(0, Math.min(doc.height - 1, Math.round(iy)));
        this.roiDragStart = { x: cx, y: cy };
        store.roi = { x: cx, y: cy, w: 4, h: 4 };
        this.draw();
        return;
      }
      if (store.previewRoiMode && doc) {
        this.isDrawingPreviewRoi = true;
        const cx = Math.max(0, Math.min(doc.width - 1, Math.round(ix)));
        const cy = Math.max(0, Math.min(doc.height - 1, Math.round(iy)));
        this.previewRoiDragStart = { x: cx, y: cy };
        store.previewRoi = { x: cx, y: cy, w: 32, h: 32 };
        this.draw();
        return;
      }
      if (store.rulerMode && doc) {
        this.isDrawingRuler = true;
        const cx = Math.max(0, Math.min(doc.width - 1, ix));
        const cy = Math.max(0, Math.min(doc.height - 1, iy));
        store.rulerResult = null;
        store.rulerLine = { x1: cx, y1: cy, x2: cx, y2: cy };
        this.draw();
        return;
      }
      if (store.psfProbeMode && doc && ix >= 0 && iy >= 0 && ix < doc.width && iy < doc.height) {
        if (this.onStarProbe) this.onStarProbe(Math.round(ix), Math.round(iy));
        return;
      }
      if (store.gameMode && doc) {
        this.isDrawingGame = true;
        const cx = Math.max(0, Math.min(doc.width - 1, ix));
        const cy = Math.max(0, Math.min(doc.height - 1, iy));
        this.gameDragStart = { x: cx, y: cy };
        store.gameEllipses.push({
          cx,
          cy,
          rx: 24,
          ry: 24,
          angle_deg: store.gameAngle || 0,
          feather: store.gameFeather || 0.35,
        });
        this.draw();
        return;
      }
      if (store.activeProcessId === "clone_stamp" && doc && ix >= 0 && iy >= 0 && ix < doc.width && iy < doc.height) {
        const cx = Math.round(ix);
        const cy = Math.round(iy);
        if (e.shiftKey || store.clonePickingSource || !store.cloneSource) {
          store.cloneSource = { x: cx, y: cy };
          store.clonePickingSource = false;
          if (this.onCloneChanged) this.onCloneChanged();
          this.draw();
          return;
        }
        this.isCloning = true;
        this.cloneAnchor = { dstX: cx, dstY: cy, srcX: store.cloneSource.x, srcY: store.cloneSource.y };
        this.lastClonePos = { x: cx, y: cy };
        store.cloneStrokes.push({
          src_x: store.cloneSource.x,
          src_y: store.cloneSource.y,
          dst_x: cx,
          dst_y: cy,
          radius: store.cloneRadius,
          opacity: store.cloneOpacity,
          softness: store.cloneSoftness,
        });
        if (this.onCloneChanged) this.onCloneChanged();
        this.draw();
        return;
      }
      this.isPanning = true;
      this.pointerMoved = false;
      this.panStart = { x: e.clientX, y: e.clientY, offsetX: this.offsetX, offsetY: this.offsetY };
    });

    window.addEventListener("mousemove", (e) => {
      if (this.isDraggingMaskHandle) {
        const doc = store.getActiveDoc();
        if (!doc) return;
        const { ix, iy } = this.screenToImage(e.clientX, e.clientY);
        const nx = Math.max(0, Math.min(1, ix / Math.max(doc.width, 1)));
        const ny = Math.max(0, Math.min(1, iy / Math.max(doc.height, 1)));
        if (this.isDraggingMaskHandle === "grad_p1") {
          store.localGrad.x1 = Number(nx.toFixed(4));
          store.localGrad.y1 = Number(ny.toFixed(4));
        } else if (this.isDraggingMaskHandle === "grad_p2") {
          store.localGrad.x2 = Number(nx.toFixed(4));
          store.localGrad.y2 = Number(ny.toFixed(4));
        } else if (this.isDraggingMaskHandle === "rad_center") {
          store.localRadial.cx = Number(nx.toFixed(4));
          store.localRadial.cy = Number(ny.toFixed(4));
        } else if (this.isDraggingMaskHandle === "rad_rim") {
          const dx = Math.abs(nx - store.localRadial.cx);
          const dy = Math.abs(ny - store.localRadial.cy);
          store.localRadial.rx = Number(Math.max(0.03, Math.min(0.95, Math.hypot(dx, dy))).toFixed(4));
          store.localRadial.ry = Number(Math.max(0.03, Math.min(0.95, store.localRadial.rx * 0.8)).toFixed(4));
        }
        this.draw();
        return;
      }
      if (this.isDraggingSplit) {
        const rect = this.container.getBoundingClientRect();
        store.splitPos = Math.max(0.05, Math.min(0.95, (e.clientX - rect.left) / rect.width));
        this.draw();
        return;
      }
      if (this.isCloning && this.cloneAnchor) {
        const doc = store.getActiveDoc();
        if (!doc) return;
        const { ix, iy } = this.screenToImage(e.clientX, e.clientY);
        const cx = Math.max(0, Math.min(doc.width - 1, Math.round(ix)));
        const cy = Math.max(0, Math.min(doc.height - 1, Math.round(iy)));
        const stepSpacing = Math.max(3, Math.round(store.cloneRadius * 0.45));
        if (!this.lastClonePos || Math.hypot(cx - this.lastClonePos.x, cy - this.lastClonePos.y) >= stepSpacing) {
          const dx = cx - this.cloneAnchor.dstX;
          const dy = cy - this.cloneAnchor.dstY;
          store.cloneStrokes.push({
            src_x: this.cloneAnchor.srcX + dx,
            src_y: this.cloneAnchor.srcY + dy,
            dst_x: cx,
            dst_y: cy,
            radius: store.cloneRadius,
            opacity: store.cloneOpacity,
            softness: store.cloneSoftness,
          });
          this.lastClonePos = { x: cx, y: cy };
          if (this.onCloneChanged) this.onCloneChanged();
          this.draw();
        }
        return;
      }
      if (this.isDrawingRoi && this.roiDragStart) {
        const doc = store.getActiveDoc();
        if (!doc) return;
        const { ix, iy } = this.screenToImage(e.clientX, e.clientY);
        const cx = Math.max(0, Math.min(doc.width, Math.round(ix)));
        const cy = Math.max(0, Math.min(doc.height, Math.round(iy)));
        store.roi = {
          x: Math.min(this.roiDragStart.x, cx),
          y: Math.min(this.roiDragStart.y, cy),
          w: Math.max(4, Math.abs(cx - this.roiDragStart.x)),
          h: Math.max(4, Math.abs(cy - this.roiDragStart.y)),
        };
        if (this.onRoiChanged) this.onRoiChanged();
        this.draw();
        return;
      }
      if (this.isDrawingPreviewRoi && this.previewRoiDragStart) {
        const doc = store.getActiveDoc();
        if (!doc) return;
        const { ix, iy } = this.screenToImage(e.clientX, e.clientY);
        const cx = Math.max(0, Math.min(doc.width, Math.round(ix)));
        const cy = Math.max(0, Math.min(doc.height, Math.round(iy)));
        store.previewRoi = {
          x: Math.min(this.previewRoiDragStart.x, cx),
          y: Math.min(this.previewRoiDragStart.y, cy),
          w: Math.max(32, Math.abs(cx - this.previewRoiDragStart.x)),
          h: Math.max(32, Math.abs(cy - this.previewRoiDragStart.y)),
        };
        this.draw();
        return;
      }
      if (this.isDrawingRuler && store.rulerLine) {
        const doc = store.getActiveDoc();
        if (!doc) return;
        const { ix, iy } = this.screenToImage(e.clientX, e.clientY);
        store.rulerLine.x2 = Math.max(0, Math.min(doc.width - 1, ix));
        store.rulerLine.y2 = Math.max(0, Math.min(doc.height - 1, iy));
        this.draw();
        return;
      }
      if (this.isDrawingGame && this.gameDragStart && store.gameEllipses.length > 0) {
        const doc = store.getActiveDoc();
        if (!doc) return;
        const { ix, iy } = this.screenToImage(e.clientX, e.clientY);
        const ell = store.gameEllipses[store.gameEllipses.length - 1];
        ell.rx = Math.max(10, Math.abs(ix - this.gameDragStart.x));
        ell.ry = Math.max(10, Math.abs(iy - this.gameDragStart.y));
        if (this.onGameChanged) this.onGameChanged();
        this.draw();
        return;
      }
      if (this.isPanning) {
        const dx = e.clientX - this.panStart.x;
        const dy = e.clientY - this.panStart.y;
        if (!this.pointerMoved && Math.hypot(dx, dy) <= 3) return;
        this.pointerMoved = true;
        if (this.fitMode) {
          this.fitMode = false;
          this.updateZoomHud();
        }
        this.offsetX = this.panStart.offsetX + dx;
        this.offsetY = this.panStart.offsetY + dy;
        this.draw();
        return;
      }
      this.handleHoverProbe(e.clientX, e.clientY);
      if (store.loupeZoom > 0) {
        const pos = this.screenToImage(e.clientX, e.clientY);
        this.loupeCursor = pos;
        this.draw();
      }
    });

    this.canvas.addEventListener("mouseleave", () => {
      if (this.loupeCursor) {
        this.loupeCursor = null;
        this.draw();
      }
    });

    window.addEventListener("mouseup", (e) => {
      if (this.isDraggingMaskHandle) {
        this.isDraggingMaskHandle = null;
        if (this.onLocalMaskChanged) this.onLocalMaskChanged();
        return;
      }
      if (this.isDraggingSplit) {
        this.isDraggingSplit = false;
        return;
      }
      if (this.isCloning) {
        this.isCloning = false;
        this.cloneAnchor = null;
        this.lastClonePos = null;
        return;
      }
      if (this.isDrawingRoi) {
        this.isDrawingRoi = false;
        store.roiMode = false;
        if (this.onRoiChanged) this.onRoiChanged();
        this.draw();
        return;
      }
      if (this.isDrawingPreviewRoi) {
        this.isDrawingPreviewRoi = false;
        store.previewRoiMode = false;
        if (this.onRoiChanged) this.onRoiChanged();
        this.draw();
        return;
      }
      if (this.isDrawingRuler) {
        this.isDrawingRuler = false;
        if (this.onRulerFinished && store.rulerLine) this.onRulerFinished(store.rulerLine);
        this.draw();
        return;
      }
      if (this.isDrawingGame) {
        this.isDrawingGame = false;
        if (this.onGameChanged) this.onGameChanged();
        this.draw();
        return;
      }
      if (!this.isPanning) return;
      this.isPanning = false;
      this.panStart = null;

      if (!this.pointerMoved && store.activeProcessId === "dbe") {
        const doc = store.getActiveDoc();
        if (!doc) return;
        const { ix, iy } = this.screenToImage(e.clientX, e.clientY);
        if (ix >= 0 && iy >= 0 && ix < doc.width && iy < doc.height) {
          const hitIdx = store.dbeSamples.findIndex(
            (s) => Math.hypot(s.x - ix, s.y - iy) <= (s.radius || store.dbeRadius) + 4
          );
          if (hitIdx >= 0) {
            store.dbeSamples = store.dbeSamples.filter((_, index) => index !== hitIdx);
          } else {
            store.dbeSamples = [...store.dbeSamples, {
              x: Math.min(doc.width - 1, Math.round(ix)),
              y: Math.min(doc.height - 1, Math.round(iy)),
              radius: store.dbeRadius,
            }];
          }
          if (this.onDbeChanged) this.onDbeChanged();
          this.draw();
        }
      }
    });

    this.canvas.addEventListener("dblclick", () => this.fitToScreen());
  }

  handleHoverProbe(clientX, clientY) {
    const doc = store.getActiveDoc();
    if (!doc) return;
    const rect = this.container.getBoundingClientRect();
    if (
      clientX < rect.left ||
      clientX > rect.right ||
      clientY < rect.top ||
      clientY > rect.bottom
    ) {
      return;
    }
    const { ix, iy } = this.screenToImage(clientX, clientY);
    const px = Math.floor(ix);
    const py = Math.floor(iy);
    const xyEl = document.getElementById("probe-xy");
    const linEl = document.getElementById("probe-linear");
    const aduEl = document.getElementById("probe-adu");
    if (px < 0 || py < 0 || px >= doc.width || py >= doc.height) {
      if (xyEl) xyEl.textContent = "— , —";
      return;
    }
    if (xyEl) xyEl.textContent = `${px}, ${py}`;

    const now = performance.now();
    if (now - this.lastProbeAt < 55) {
      clearTimeout(this.probeTimer);
      this.probeTimer = setTimeout(() => this.fetchProbe(doc.id, px, py, linEl, aduEl), 60);
      return;
    }
    this.lastProbeAt = now;
    this.fetchProbe(doc.id, px, py, linEl, aduEl);
  }

  async fetchProbe(docId, x, y, linEl, aduEl) {
    try {
      const res = await api.probePixel(docId, x, y);
      if (!res.in_bounds) return;
      if (res.channels === 1) {
        if (linEl) linEl.textContent = `L:${res.linear[0].toFixed(4)}`;
        if (aduEl) aduEl.textContent = `${res.adu16[0]}`;
      } else {
        const [r, g, b] = res.linear;
        const [ar, ag, ab] = res.adu16;
        if (linEl) linEl.textContent = `R:${r.toFixed(4)} G:${g.toFixed(4)} B:${b.toFixed(4)}`;
        if (aduEl) aduEl.textContent = `${ar} / ${ag} / ${ab}`;
      }
    } catch (_) {
      // ignore transient probe cancellation
    }
  }
}
