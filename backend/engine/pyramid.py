"""Half-float (FP16) WebGL2 base overview & lazy multi-resolution 1:1 tile pyramid engine."""

from __future__ import annotations

import math
import threading
from collections import OrderedDict
from typing import Any

import cv2
import numpy as np

TILE_SIZE = 512


def _pack_rgba16f_bytes(arr: np.ndarray, mask: np.ndarray | None = None) -> bytes:
    """Pack mono (H, W) or RGB (H, W, 3) float32 [0,1] + optional mask into little-endian RGBA16F bytes."""
    h, w = arr.shape[:2]
    out = np.empty((h, w, 4), dtype="<f2")
    if arr.ndim == 3 and arr.shape[-1] == 1:
        arr = arr[..., 0]
    if arr.ndim == 2:
        mono = out[..., 0]
        np.clip(arr, 0.0, 1.0, out=mono)
        out[..., 1] = mono
        out[..., 2] = mono
    else:
        # Pack the channels directly into the output, including for strided tile views.
        for channel in range(3):
            np.clip(arr[..., channel], 0.0, 1.0, out=out[..., channel])

    if mask is not None and mask.shape[:2] == (h, w):
        np.clip(mask, 0.0, 1.0, out=out[..., 3])
    else:
        out[..., 3] = 1.0
    return out.tobytes()


class PyramidCache:
    """Bounded LRU cache for downsampled pyramid levels and WebGL2 FP16 base textures."""

    def __init__(self, max_entries: int = 24) -> None:
        self._lock = threading.Lock()
        self._levels: OrderedDict[tuple[str, int, str], list[np.ndarray]] = OrderedDict()
        self._base_tex: OrderedDict[tuple[str, int, str, int, int], tuple[bytes, int, int]] = OrderedDict()
        self._max_entries = max_entries

    def invalidate_doc(self, doc_id: str) -> None:
        with self._lock:
            for k in [k for k in self._levels if k[0] == doc_id]:
                self._levels.pop(k, None)
            for k in [k for k in self._base_tex if k[0] == doc_id]:
                self._base_tex.pop(k, None)

    def _get_or_build_levels(
        self,
        doc_id: str,
        revision: int,
        version: str,
        full_data: np.ndarray,
    ) -> list[np.ndarray]:
        key = (doc_id, int(revision), str(version))
        with self._lock:
            cached = self._levels.get(key)
            if cached is not None:
                self._levels.move_to_end(key)
                return cached

        # Level 0 is a zero-copy reference to full_data; coarser levels built lazily/fast via INTER_AREA
        levels: list[np.ndarray] = [full_data]
        cur = full_data
        while max(cur.shape[0], cur.shape[1]) > TILE_SIZE:
            nh = max(1, (cur.shape[0] + 1) // 2)
            nw = max(1, (cur.shape[1] + 1) // 2)
            cur = cv2.resize(cur, (nw, nh), interpolation=cv2.INTER_AREA).astype(np.float32, copy=False)
            levels.append(cur)

        with self._lock:
            self._levels[key] = levels
            self._levels.move_to_end(key)
            while len(self._levels) > self._max_entries:
                self._levels.popitem(last=False)
        return levels

    def get_pyramid_metadata(
        self,
        doc_id: str,
        revision: int,
        version: str,
        full_data: np.ndarray,
    ) -> dict[str, Any]:
        h, w = int(full_data.shape[0]), int(full_data.shape[1])
        levels_meta: list[dict[str, Any]] = []
        cw, ch = w, h
        lvl = 0
        while True:
            levels_meta.append(
                {
                    "level": lvl,
                    "width": cw,
                    "height": ch,
                    "scale": round(cw / float(max(w, 1)), 6),
                    "tiles_x": math.ceil(cw / TILE_SIZE),
                    "tiles_y": math.ceil(ch / TILE_SIZE),
                }
            )
            if max(cw, ch) <= TILE_SIZE:
                break
            cw = max(1, (cw + 1) // 2)
            ch = max(1, (ch + 1) // 2)
            lvl += 1

        return {
            "doc_id": doc_id,
            "revision": revision,
            "version": version,
            "tile_size": TILE_SIZE,
            "width": w,
            "height": h,
            "channels": 1 if full_data.ndim == 2 else int(full_data.shape[2]),
            "num_levels": len(levels_meta),
            "levels": levels_meta,
        }

    def get_base_rgba16f(
        self,
        doc_id: str,
        revision: int,
        version: str,
        full_data: np.ndarray,
        mask: np.ndarray | None = None,
        mask_revision: int = 0,
        max_dim: int = 2048,
    ) -> tuple[bytes, int, int]:
        key = (doc_id, int(revision), str(version), int(max_dim), int(mask_revision))
        with self._lock:
            hit = self._base_tex.get(key)
            if hit is not None:
                self._base_tex.move_to_end(key)
                return hit

        h, w = full_data.shape[:2]
        work = full_data
        m_work = mask
        if max(h, w) > max_dim:
            scale = float(max_dim) / float(max(h, w))
            nw = max(1, int(round(w * scale)))
            nh = max(1, int(round(h * scale)))
            # Fast decimation pre-step on huge (>16MP) arrays before INTER_AREA keeps 42MP under 35ms
            stride = max(1, int(min(h / nh, w / nw)) // 2)
            src_sub = work[::stride, ::stride] if stride > 1 else work
            work = cv2.resize(src_sub, (nw, nh), interpolation=cv2.INTER_AREA)
            if m_work is not None:
                m_sub = m_work[::stride, ::stride] if stride > 1 else m_work
                m_work = cv2.resize(m_sub, (nw, nh), interpolation=cv2.INTER_AREA)

        tw, th = int(work.shape[1]), int(work.shape[0])
        raw = _pack_rgba16f_bytes(work, m_work)
        res = (raw, tw, th)
        with self._lock:
            self._base_tex[key] = res
            self._base_tex.move_to_end(key)
            while len(self._base_tex) > self._max_entries:
                self._base_tex.popitem(last=False)
        return res

    def get_tile_rgba16f(
        self,
        doc_id: str,
        revision: int,
        version: str,
        full_data: np.ndarray,
        level: int,
        tx: int,
        ty: int,
        mask: np.ndarray | None = None,
    ) -> tuple[bytes, int, int, int, int]:
        """Return (rgba16f_bytes, tile_w, tile_h, level_w, level_h) for (level, tx, ty)."""
        if level == 0:
            plane = full_data
        else:
            levels = self._get_or_build_levels(doc_id, revision, version, full_data)
            if level < 0 or level >= len(levels):
                raise ValueError(f"无效的金字塔层级: {level}")
            plane = levels[level]

        lh, lw = plane.shape[:2]
        x0 = int(tx) * TILE_SIZE
        y0 = int(ty) * TILE_SIZE
        if x0 < 0 or y0 < 0 or x0 >= lw or y0 >= lh:
            raise ValueError(f"瓦片坐标越界: level={level}, tx={tx}, ty={ty}")

        x1 = min(lw, x0 + TILE_SIZE)
        y1 = min(lh, y0 + TILE_SIZE)
        sub = plane[y0:y1, x0:x1]

        m_sub: np.ndarray | None = None
        if mask is not None:
            mh, mw = mask.shape[:2]
            if (mh, mw) == (lh, lw):
                m_sub = mask[y0:y1, x0:x1]
            else:
                sx = mw / float(max(lw, 1))
                sy = mh / float(max(lh, 1))
                mx0 = min(mw - 1, int(round(x0 * sx)))
                my0 = min(mh - 1, int(round(y0 * sy)))
                mx1 = max(mx0 + 1, min(mw, int(round(x1 * sx))))
                my1 = max(my0 + 1, min(mh, int(round(y1 * sy))))
                m_crop = mask[my0:my1, mx0:mx1]
                m_sub = cv2.resize(m_crop, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)

        raw = _pack_rgba16f_bytes(sub, m_sub)
        return raw, int(x1 - x0), int(y1 - y0), int(lw), int(lh)


pyramid_cache = PyramidCache()
