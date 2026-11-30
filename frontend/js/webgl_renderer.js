/**
 * WebGL2 Half-Float (RGBA16F) Real-Time Darkroom Shader Viewport + Multi-Resolution 1:1 Tile Pyramid.
 *
 * Evaluates PixInsight MTF(m, x) STF, Exposure (EV), White Balance (Temp/Tint), Contrast,
 * Mask Crimson Overlay, and Side-by-Side / Split-Screen Snapshot Comparison directly on GPU
 * at >= 60 FPS with zero backend round-trip latency.
 */

const VERT_SRC = `#version 300 es
precision highp float;
in vec2 a_pos;
in vec2 a_uv;
uniform vec2 u_canvasSize;
uniform vec4 u_dstRect; // x, y, w, h in CSS pixels
out vec2 v_uv;
void main() {
  vec2 px = u_dstRect.xy + a_pos * u_dstRect.zw;
  vec2 ndc = vec2(
    (px.x / max(u_canvasSize.x, 1.0)) * 2.0 - 1.0,
    1.0 - (px.y / max(u_canvasSize.y, 1.0)) * 2.0
  );
  gl_Position = vec4(ndc, 0.0, 1.0);
  v_uv = a_uv;
}
`;

const FRAG_SRC = `#version 300 es
precision highp float;
in vec2 v_uv;
uniform sampler2D u_tex;
uniform int u_stfEnabled;
uniform vec3 u_shadows;
uniform vec3 u_midtones;
uniform vec3 u_highlights;
uniform float u_ev;
uniform float u_wbTemp;
uniform float u_wbTint;
uniform float u_contrast;
uniform int u_showMask;
out vec4 outColor;

float mtf1(float m, float x) {
  if (x <= 0.0) return 0.0;
  if (x >= 1.0) return 1.0;
  if (abs(m - 0.5) < 1e-6) return clamp(x, 0.0, 1.0);
  float denom = (2.0 * m - 1.0) * x - m;
  if (abs(denom) < 1e-9) return 0.5;
  return clamp(((m - 1.0) * x) / denom, 0.0, 1.0);
}

vec3 applyStf(vec3 c) {
  vec3 span = max(u_highlights - u_shadows, vec3(1e-6));
  vec3 n = clamp((c - u_shadows) / span, 0.0, 1.0);
  return vec3(
    mtf1(u_midtones.r, n.r),
    mtf1(u_midtones.g, n.g),
    mtf1(u_midtones.b, n.b)
  );
}

void main() {
  vec4 texel = texture(u_tex, v_uv);
  vec3 col = clamp(texel.rgb, 0.0, 1.0);

  // Real-time linear White Balance (Temp / Tint) & Exposure EV in float32 shader space
  vec3 wbGain = vec3(
    1.0 + 0.35 * u_wbTemp + 0.12 * u_wbTint,
    1.0 - 0.18 * u_wbTint,
    1.0 - 0.35 * u_wbTemp + 0.12 * u_wbTint
  );
  col *= max(wbGain, vec3(0.2));
  if (abs(u_ev) > 1e-4) {
    col *= exp2(u_ev);
  }
  col = clamp(col, 0.0, 1.0);

  if (u_stfEnabled == 1) {
    col = applyStf(col);
  }

  if (abs(u_contrast) > 1e-4) {
    float k = 1.0 + u_contrast;
    col = clamp((col - 0.5) * k + 0.5, 0.0, 1.0);
  }

  if (u_showMask == 1) {
    float maskW = clamp(texel.a, 0.0, 1.0);
    float prot = (1.0 - maskW) * 0.52;
    col = mix(col, vec3(0.86, 0.16, 0.22), prot);
  }

  outColor = vec4(col, 1.0);
}
`;

export class WebGL2PyramidRenderer {
  constructor(glCanvas, onRequestRedraw) {
    this.canvas = glCanvas;
    this.onRequestRedraw = onRequestRedraw;
    this.gl = null;
    this.available = false;

    this.program = null;
    this.vao = null;
    this.uniforms = {};

    // Cached base textures keyed by `${docId}:${revision}:${maskRev}:${version}`
    this.baseCache = new Map();
    // LRU pyramid tile cache keyed by `${docId}:${revision}:${maskRev}:${version}:${level}:${tx}:${ty}`
    this.tileCache = new Map();
    this.inflightTiles = new Set();
    this.maxCachedTiles = 96;
    this.pyramidMeta = new Map(); // key `${docId}:${revision}:${version}` -> pyramid-info

    this.displayAdjust = {
      ev: 0.0,
      wbTemp: 0.0,
      wbTint: 0.0,
      contrast: 0.0,
    };
    this.lastFrameFps = 60;
    this._frameTimes = [];

    this._initGL();
  }

  _initGL() {
    if (!this.canvas) return;
    const gl = this.canvas.getContext("webgl2", {
      alpha: false,
      antialias: false,
      depth: false,
      stencil: false,
      preserveDrawingBuffer: true,
      powerPreference: "high-performance",
    });
    if (!gl) {
      this.available = false;
      return;
    }

    const compile = (type, src) => {
      const sh = gl.createShader(type);
      gl.shaderSource(sh, src);
      gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
        const log = gl.getShaderInfoLog(sh);
        gl.deleteShader(sh);
        throw new Error(`Shader compile error: ${log}`);
      }
      return sh;
    };

    try {
      const vs = compile(gl.VERTEX_SHADER, VERT_SRC);
      const fs = compile(gl.FRAGMENT_SHADER, FRAG_SRC);
      const prog = gl.createProgram();
      gl.attachShader(prog, vs);
      gl.attachShader(prog, fs);
      gl.linkProgram(prog);
      gl.deleteShader(vs);
      gl.deleteShader(fs);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
        throw new Error(gl.getProgramInfoLog(prog) || "Program link failed");
      }

      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      const quad = new Float32Array([
        // posX, posY, u, v
        0, 0, 0, 0,
        1, 0, 1, 0,
        0, 1, 0, 1,
        0, 1, 0, 1,
        1, 0, 1, 0,
        1, 1, 1, 1,
      ]);
      const vbo = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
      gl.bufferData(gl.ARRAY_BUFFER, quad, gl.STATIC_DRAW);

      const posLoc = gl.getAttribLocation(prog, "a_pos");
      const uvLoc = gl.getAttribLocation(prog, "a_uv");
      gl.enableVertexAttribArray(posLoc);
      gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 16, 0);
      gl.enableVertexAttribArray(uvLoc);
      gl.vertexAttribPointer(uvLoc, 2, gl.FLOAT, false, 16, 8);
      gl.bindVertexArray(null);

      this.gl = gl;
      this.program = prog;
      this.vao = vao;
      this.uniforms = {
        u_canvasSize: gl.getUniformLocation(prog, "u_canvasSize"),
        u_dstRect: gl.getUniformLocation(prog, "u_dstRect"),
        u_tex: gl.getUniformLocation(prog, "u_tex"),
        u_stfEnabled: gl.getUniformLocation(prog, "u_stfEnabled"),
        u_shadows: gl.getUniformLocation(prog, "u_shadows"),
        u_midtones: gl.getUniformLocation(prog, "u_midtones"),
        u_highlights: gl.getUniformLocation(prog, "u_highlights"),
        u_ev: gl.getUniformLocation(prog, "u_ev"),
        u_wbTemp: gl.getUniformLocation(prog, "u_wbTemp"),
        u_wbTint: gl.getUniformLocation(prog, "u_wbTint"),
        u_contrast: gl.getUniformLocation(prog, "u_contrast"),
        u_showMask: gl.getUniformLocation(prog, "u_showMask"),
      };
      this.available = true;
    } catch (err) {
      console.warn("WebGL2 初始化回退至 Canvas2D:", err);
      this.available = false;
    }
  }

  resize(cssWidth, cssHeight, dpr = 1) {
    if (!this.available || !this.canvas) return;
    const pw = Math.max(1, Math.floor(cssWidth * dpr));
    const ph = Math.max(1, Math.floor(cssHeight * dpr));
    if (this.canvas.width !== pw || this.canvas.height !== ph) {
      this.canvas.width = pw;
      this.canvas.height = ph;
    }
    this.cssWidth = cssWidth;
    this.cssHeight = cssHeight;
    this.dpr = dpr;
  }

  clearDocCaches(docId = null) {
    if (!this.gl) return;
    const gl = this.gl;
    for (const [k, entry] of this.baseCache.entries()) {
      if (!docId || k.startsWith(`${docId}:`)) {
        gl.deleteTexture(entry.tex);
        this.baseCache.delete(k);
      }
    }
    for (const [k, entry] of this.tileCache.entries()) {
      if (!docId || k.startsWith(`${docId}:`)) {
        gl.deleteTexture(entry.tex);
        this.tileCache.delete(k);
      }
    }
  }

  _createRgba16fTexture(u16, width, height, nearest = false) {
    const gl = this.gl;
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 2);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, nearest ? gl.NEAREST : gl.LINEAR);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, width, height, 0, gl.RGBA, gl.HALF_FLOAT, u16);
    gl.bindTexture(gl.TEXTURE_2D, null);
    return tex;
  }

  async ensureVersionBase(doc, version = "current") {
    if (!this.available || !doc) return false;
    const rev = doc.revision || 1;
    const mRev = version === "current" && doc.has_active_mask ? (doc.mask_revision || 1) : 0;
    const baseKey = `${doc.id}:${rev}:${mRev}:${version}`;
    if (this.baseCache.has(baseKey)) {
      return true;
    }

    // Evict stale revisions of same doc+version
    for (const [k, v] of this.baseCache.entries()) {
      if (k.startsWith(`${doc.id}:`) && k.endsWith(`:${version}`)) {
        this.gl.deleteTexture(v.tex);
        this.baseCache.delete(k);
      }
    }

    const pKey = `${doc.id}:${rev}:${version}`;
    const metaPromise = this.pyramidMeta.has(pKey)
      ? Promise.resolve(this.pyramidMeta.get(pKey))
      : fetch(`/api/documents/${doc.id}/pyramid-info?version=${encodeURIComponent(version)}`).then((r) =>
          r.ok ? r.json() : null
        );

    const baseRes = await fetch(
      `/api/documents/${doc.id}/webgl-base?version=${encodeURIComponent(version)}&max_dim=2048&include_mask=1`
    );
    if (!baseRes.ok) return false;

    const [buf, meta] = await Promise.all([baseRes.arrayBuffer(), metaPromise]);
    if (meta) this.pyramidMeta.set(pKey, meta);

    const tw = parseInt(baseRes.headers.get("X-Width") || "0", 10);
    const th = parseInt(baseRes.headers.get("X-Height") || "0", 10);
    if (!tw || !th || buf.byteLength < tw * th * 8) return false;

    const u16 = new Uint16Array(buf);
    const tex = this._createRgba16fTexture(u16, tw, th, false);
    this.baseCache.set(baseKey, {
      tex,
      width: tw,
      height: th,
      stfEnabled: meta ? Boolean(meta.stf_enabled) : Boolean(doc.stf_enabled),
      stfParams: meta?.stf_params || doc.stf_params,
    });
    return true;
  }

  hasReadyBase(doc, version = "current") {
    if (!this.available || !doc) return false;
    const rev = doc.revision || 1;
    const mRev = version === "current" && doc.has_active_mask ? (doc.mask_revision || 1) : 0;
    return this.baseCache.has(`${doc.id}:${rev}:${mRev}:${version}`);
  }

  _choosePyramidLevel(meta, scale) {
    if (!meta || !Array.isArray(meta.levels) || !meta.levels.length) return 0;
    if (scale >= 0.85) return 0;
    let chosen = 0;
    for (const lv of meta.levels) {
      if (lv.scale >= scale * 0.92) {
        chosen = lv.level;
      } else {
        break;
      }
    }
    return chosen;
  }

  _requestTile(doc, version, level, tx, ty) {
    const rev = doc.revision || 1;
    const mRev = version === "current" && doc.has_active_mask ? (doc.mask_revision || 1) : 0;
    const key = `${doc.id}:${rev}:${mRev}:${version}:${level}:${tx}:${ty}`;
    if (this.tileCache.has(key) || this.inflightTiles.has(key)) return;
    this.inflightTiles.add(key);

    fetch(
      `/api/documents/${doc.id}/tile/${level}/${tx}/${ty}?version=${encodeURIComponent(version)}&include_mask=1`
    )
      .then(async (res) => {
        if (!res.ok) return;
        const tw = parseInt(res.headers.get("X-Tile-Width") || "0", 10);
        const th = parseInt(res.headers.get("X-Tile-Height") || "0", 10);
        const buf = await res.arrayBuffer();
        if (!tw || !th || buf.byteLength < tw * th * 8 || !this.gl) return;
        const u16 = new Uint16Array(buf);
        const tex = this._createRgba16fTexture(u16, tw, th, level === 0);
        this.tileCache.set(key, { tex, width: tw, height: th });
        while (this.tileCache.size > this.maxCachedTiles) {
          const oldestKey = this.tileCache.keys().next().value;
          const oldest = this.tileCache.get(oldestKey);
          if (oldest) this.gl.deleteTexture(oldest.tex);
          this.tileCache.delete(oldestKey);
        }
        if (this.onRequestRedraw) this.onRequestRedraw();
      })
      .catch(() => {})
      .finally(() => {
        this.inflightTiles.delete(key);
      });
  }

  _setShaderUniforms(stfEnabled, stfParams, showMask, customAdjust = null) {
    const gl = this.gl;
    const u = this.uniforms;
    const adj = customAdjust || this.displayAdjust;
    const sh = stfParams?.shadows || [0, 0, 0];
    const mt = stfParams?.midtones || [0.5, 0.5, 0.5];
    const hi = stfParams?.highlights || [1, 1, 1];

    gl.uniform1i(u.u_stfEnabled, stfEnabled ? 1 : 0);
    gl.uniform3f(u.u_shadows, sh[0] ?? 0, sh[1] ?? sh[0] ?? 0, sh[2] ?? sh[0] ?? 0);
    gl.uniform3f(u.u_midtones, mt[0] ?? 0.5, mt[1] ?? mt[0] ?? 0.5, mt[2] ?? mt[0] ?? 0.5);
    gl.uniform3f(u.u_highlights, hi[0] ?? 1, hi[1] ?? hi[0] ?? 1, hi[2] ?? hi[0] ?? 1);
    gl.uniform1f(u.u_ev, Number(adj.ev || 0));
    gl.uniform1f(u.u_wbTemp, Number(adj.wbTemp || 0));
    gl.uniform1f(u.u_wbTint, Number(adj.wbTint || 0));
    gl.uniform1f(u.u_contrast, Number(adj.contrast || 0));
    gl.uniform1i(u.u_showMask, showMask ? 1 : 0);
  }

  _drawVersionPass(doc, version, offsetX, offsetY, scale, clipBoxCss, stfOverride = null, showMask = false) {
    const gl = this.gl;
    const u = this.uniforms;
    const rev = doc.revision || 1;
    const mRev = version === "current" && doc.has_active_mask ? (doc.mask_revision || 1) : 0;
    const baseKey = `${doc.id}:${rev}:${mRev}:${version}`;
    const baseEntry = this.baseCache.get(baseKey);
    if (!baseEntry) return false;

    const dpr = this.dpr || 1;
    const sx = Math.max(0, Math.floor(clipBoxCss.x * dpr));
    const sw = Math.max(1, Math.floor(clipBoxCss.w * dpr));
    const sy = Math.max(0, Math.floor((this.cssHeight - (clipBoxCss.y + clipBoxCss.h)) * dpr));
    const sh = Math.max(1, Math.floor(clipBoxCss.h * dpr));
    gl.enable(gl.SCISSOR_TEST);
    gl.scissor(sx, sy, sw, sh);

    const stfEn = stfOverride ? stfOverride.enabled : baseEntry.stfEnabled;
    const stfP = stfOverride ? stfOverride.params : baseEntry.stfParams;
    this._setShaderUniforms(stfEn, stfP, showMask);

    const dw = doc.width * scale;
    const dh = doc.height * scale;

    // 1. Draw seamless FP16 overview base texture immediately (zero flicker during pan/zoom)
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, baseEntry.tex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, scale >= 2.0 ? gl.NEAREST : gl.LINEAR);
    gl.uniform1i(u.u_tex, 0);
    gl.uniform4f(u.u_dstRect, offsetX, offsetY, dw, dh);
    gl.drawArrays(gl.TRIANGLES, 0, 6);

    // 2. When zoomed in (or image > 2048px and scale >= 0.42), overlay sharp pyramid tiles
    const pMeta = this.pyramidMeta.get(`${doc.id}:${rev}:${version}`);
    const needTiles = pMeta && (scale >= 0.85 || Math.max(doc.width, doc.height) * scale > 2048);
    if (needTiles) {
      const level = this._choosePyramidLevel(pMeta, scale);
      const lvInfo = pMeta.levels[level];
      if (lvInfo) {
        const tileSize = pMeta.tile_size || 512;
        const invLvScale = 1.0 / Math.max(lvInfo.scale, 1e-6);
        const visLeftImg = Math.max(0, (clipBoxCss.x - offsetX) / scale);
        const visTopImg = Math.max(0, (clipBoxCss.y - offsetY) / scale);
        const visRightImg = Math.min(doc.width, (clipBoxCss.x + clipBoxCss.w - offsetX) / scale);
        const visBotImg = Math.min(doc.height, (clipBoxCss.y + clipBoxCss.h - offsetY) / scale);

        if (visRightImg > visLeftImg && visBotImg > visTopImg) {
          const tx0 = Math.max(0, Math.floor((visLeftImg * lvInfo.scale) / tileSize));
          const ty0 = Math.max(0, Math.floor((visTopImg * lvInfo.scale) / tileSize));
          const tx1 = Math.min(lvInfo.tiles_x - 1, Math.floor(((visRightImg - 1e-3) * lvInfo.scale) / tileSize));
          const ty1 = Math.min(lvInfo.tiles_y - 1, Math.floor(((visBotImg - 1e-3) * lvInfo.scale) / tileSize));

          const magFilter = scale >= 2.0 && level === 0 ? gl.NEAREST : gl.LINEAR;
          for (let ty = ty0; ty <= ty1; ty++) {
            for (let tx = tx0; tx <= tx1; tx++) {
              const tKey = `${doc.id}:${rev}:${mRev}:${version}:${level}:${tx}:${ty}`;
              const tile = this.tileCache.get(tKey);
              if (tile) {
                // Touch LRU
                this.tileCache.delete(tKey);
                this.tileCache.set(tKey, tile);
                const imgX = tx * tileSize * invLvScale;
                const imgY = ty * tileSize * invLvScale;
                const imgW = tile.width * invLvScale;
                const imgH = tile.height * invLvScale;
                gl.bindTexture(gl.TEXTURE_2D, tile.tex);
                gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, magFilter);
                gl.uniform4f(
                  u.u_dstRect,
                  offsetX + imgX * scale,
                  offsetY + imgY * scale,
                  imgW * scale,
                  imgH * scale
                );
                gl.drawArrays(gl.TRIANGLES, 0, 6);
              } else {
                this._requestTile(doc, version, level, tx, ty);
              }
            }
          }
        }
      }
    }

    gl.disable(gl.SCISSOR_TEST);
    return true;
  }

  renderScene({
    doc,
    offsetX,
    offsetY,
    scale,
    splitMode = false,
    splitPos = 0.5,
    blinkActive = false,
    compareVersion = "previous",
    sideBySideSnapId = null,
  }) {
    if (!this.available || !this.gl) return false;
    const gl = this.gl;
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.clearColor(0.102, 0.114, 0.133, 1.0); // --bg-void (#1A1D22)
    gl.clear(gl.COLOR_BUFFER_BIT);

    if (!doc) return true;

    const now = performance.now();
    this._frameTimes.push(now);
    while (this._frameTimes.length > 1 && now - this._frameTimes[0] > 1000) {
      this._frameTimes.shift();
    }
    if (this._frameTimes.length >= 2) {
      const span = (now - this._frameTimes[0]) / 1000.0;
      if (span > 0.02) this.lastFrameFps = Math.round((this._frameTimes.length - 1) / span);
    }

    gl.useProgram(this.program);
    gl.bindVertexArray(this.vao);
    gl.uniform2f(this.uniforms.u_canvasSize, this.cssWidth || 1, this.cssHeight || 1);

    const w = this.cssWidth || 1;
    const h = this.cssHeight || 1;
    const curStf = { enabled: Boolean(doc.stf_enabled), params: doc.stf_params };
    const showMask = Boolean(doc.has_active_mask && doc.mask_show_overlay);

    // Side-by-side 1:1 synchronized virtual snapshot comparison mode
    if (sideBySideSnapId) {
      const snapVer = `snap:${sideBySideSnapId}`;
      const halfW = Math.floor(w * 0.5);
      // Center each pane around the same image center offset
      const leftOffX = offsetX - w * 0.25;
      const rightOffX = offsetX + w * 0.25;
      const okL = this._drawVersionPass(
        doc,
        snapVer,
        leftOffX,
        offsetY,
        scale,
        { x: 0, y: 0, w: halfW, h },
        null,
        false
      );
      const okR = this._drawVersionPass(
        doc,
        "current",
        rightOffX,
        offsetY,
        scale,
        { x: halfW, y: 0, w: w - halfW, h },
        curStf,
        showMask
      );
      gl.bindVertexArray(null);
      return okL && okR;
    }

    if (blinkActive) {
      const ok = this._drawVersionPass(
        doc,
        compareVersion,
        offsetX,
        offsetY,
        scale,
        { x: 0, y: 0, w, h },
        null,
        false
      );
      gl.bindVertexArray(null);
      return ok;
    }

    if (splitMode) {
      const splitX = Math.round(w * splitPos);
      const okL = this._drawVersionPass(
        doc,
        compareVersion,
        offsetX,
        offsetY,
        scale,
        { x: 0, y: 0, w: splitX, h },
        null,
        false
      );
      const okR = this._drawVersionPass(
        doc,
        "current",
        offsetX,
        offsetY,
        scale,
        { x: splitX, y: 0, w: w - splitX, h },
        curStf,
        showMask
      );
      gl.bindVertexArray(null);
      return okL && okR;
    }

    const ok = this._drawVersionPass(
      doc,
      "current",
      offsetX,
      offsetY,
      scale,
      { x: 0, y: 0, w, h },
      curStf,
      showMask
    );
    gl.bindVertexArray(null);
    return ok;
  }
}
