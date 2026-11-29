"""Numba-accelerated integration & processing kernels for Apple Silicon multi-core CPUs."""

from __future__ import annotations

import os
from typing import Any

import numpy as np

try:
    import numba
    from numba import njit, prange

    HAS_NUMBA = True
except ImportError:
    numba = None  # type: ignore[assignment]
    HAS_NUMBA = False


if HAS_NUMBA:

    @njit(parallel=True, cache=True)
    def _winsorized_sigma_clip_numba(
        flat_stack: np.ndarray,  # shape (N, P)
        weights: np.ndarray,     # shape (N,)
        sigma_low: float,
        sigma_high: float,
        max_iters: int,
    ) -> np.ndarray:
        n_frames, n_pix = flat_stack.shape
        out = np.empty(n_pix, dtype=np.float32)

        for p in prange(n_pix):
            vals = np.empty(n_frames, dtype=np.float64)
            valid = np.ones(n_frames, dtype=np.uint8)
            tmp = np.empty(n_frames, dtype=np.float64)

            for i in range(n_frames):
                vals[i] = flat_stack[i, p]

            for _ in range(max_iters):
                cnt = 0
                for i in range(n_frames):
                    if valid[i]:
                        tmp[cnt] = vals[i]
                        cnt += 1
                if cnt <= 2:
                    break

                # Insertion sort on small N (typical 3..200 frames)
                for a in range(1, cnt):
                    key = tmp[a]
                    b = a - 1
                    while b >= 0 and tmp[b] > key:
                        tmp[b + 1] = tmp[b]
                        b -= 1
                    tmp[b + 1] = key

                mid = cnt // 2
                med = tmp[mid] if (cnt % 2 == 1) else 0.5 * (tmp[mid - 1] + tmp[mid])

                # MAD
                abs_dev = np.empty(cnt, dtype=np.float64)
                for a in range(cnt):
                    abs_dev[a] = abs(tmp[a] - med)
                for a in range(1, cnt):
                    key = abs_dev[a]
                    b = a - 1
                    while b >= 0 and abs_dev[b] > key:
                        abs_dev[b + 1] = abs_dev[b]
                        b -= 1
                    abs_dev[b + 1] = key
                mad = (abs_dev[mid] if (cnt % 2 == 1) else 0.5 * (abs_dev[mid - 1] + abs_dev[mid])) * 1.4826
                if mad < 1e-6:
                    mad = 1e-6

                # Winsorize to +/- 1.5 sigma and compute 1.134 * std
                bound = 1.5 * mad
                lo_w = med - bound
                hi_w = med + bound
                w_sum = 0.0
                for a in range(cnt):
                    v = tmp[a]
                    if v < lo_w:
                        v = lo_w
                    elif v > hi_w:
                        v = hi_w
                    tmp[a] = v
                    w_sum += v
                w_mean = w_sum / cnt
                var_sum = 0.0
                for a in range(cnt):
                    d = tmp[a] - w_mean
                    var_sum += d * d
                sigma = 1.134 * np.sqrt(var_sum / cnt)
                if sigma < 1e-6:
                    sigma = 1e-6

                lo_cut = med - sigma_low * sigma
                hi_cut = med + sigma_high * sigma
                changed = False
                new_cnt = 0
                for i in range(n_frames):
                    keep = 1 if (vals[i] >= lo_cut and vals[i] <= hi_cut) else 0
                    if keep:
                        new_cnt += 1
                    if keep != valid[i]:
                        changed = True
                if new_cnt == 0 or not changed:
                    break
                for i in range(n_frames):
                    valid[i] = 1 if (vals[i] >= lo_cut and vals[i] <= hi_cut) else 0

            ws = 0.0
            wt = 0.0
            for i in range(n_frames):
                if valid[i]:
                    ws += vals[i] * weights[i]
                    wt += weights[i]
            if wt > 1e-9:
                v_out = ws / wt
            else:
                v_out = vals[0]
            if v_out < 0.0:
                v_out = 0.0
            elif v_out > 1.0:
                v_out = 1.0
            out[p] = v_out

        return out


    @njit(parallel=True, cache=True)
    def _esd_clip_numba(
        flat_stack: np.ndarray,  # (N, P)
        weights: np.ndarray,     # (N,)
        max_out: int,
        lambdas: np.ndarray,     # (max_out,)
    ) -> np.ndarray:
        n_frames, n_pix = flat_stack.shape
        out = np.empty(n_pix, dtype=np.float32)

        for p in prange(n_pix):
            vals = np.empty(n_frames, dtype=np.float64)
            valid = np.ones(n_frames, dtype=np.uint8)
            step_ord = np.full(n_frames, n_frames + 1, dtype=np.int32)
            for i in range(n_frames):
                vals[i] = flat_stack[i, p]

            last_sig = 0
            for k in range(max_out):
                cnt = 0
                vsum = 0.0
                for i in range(n_frames):
                    if valid[i]:
                        vsum += vals[i]
                        cnt += 1
                if cnt <= 2:
                    break
                mu = vsum / cnt
                var_s = 0.0
                for i in range(n_frames):
                    if valid[i]:
                        d = vals[i] - mu
                        var_s += d * d
                sd = np.sqrt(max(var_s / max(cnt - 1, 1), 1e-12))

                best_i = -1
                best_z = -1.0
                for i in range(n_frames):
                    if valid[i]:
                        z = abs(vals[i] - mu) / sd
                        if z > best_z:
                            best_z = z
                            best_i = i
                if best_i < 0:
                    break
                step_ord[best_i] = k + 1
                if best_z > lambdas[k]:
                    last_sig = k + 1
                valid[best_i] = 0

            ws = 0.0
            wt = 0.0
            for i in range(n_frames):
                if step_ord[i] > last_sig:
                    ws += vals[i] * weights[i]
                    wt += weights[i]
            if wt > 1e-7:
                v_out = ws / wt
            else:
                # Fallback median
                for a in range(1, n_frames):
                    key = vals[a]
                    b = a - 1
                    while b >= 0 and vals[b] > key:
                        vals[b + 1] = vals[b]
                        b -= 1
                    vals[b + 1] = key
                mid = n_frames // 2
                v_out = vals[mid] if (n_frames % 2 == 1) else 0.5 * (vals[mid - 1] + vals[mid])

            if v_out < 0.0:
                v_out = 0.0
            elif v_out > 1.0:
                v_out = 1.0
            out[p] = v_out

        return out

    @njit(parallel=True, cache=True)
    def _linear_fit_clip_numba(
        flat_stack: np.ndarray,  # (N, P)
        weights: np.ndarray,     # (N,)
        sigma_low: float,
        sigma_high: float,
    ) -> np.ndarray:
        n_frames, n_pix = flat_stack.shape
        out = np.empty(n_pix, dtype=np.float32)

        t_axis = np.empty(n_frames, dtype=np.float64)
        if n_frames > 1:
            for i in range(n_frames):
                t_axis[i] = -1.0 + 2.0 * float(i) / float(n_frames - 1)
        else:
            t_axis[0] = 0.0

        lo_i = max(1, n_frames // 5) if n_frames >= 6 else 0
        hi_i = min(n_frames - 1, n_frames - max(1, n_frames // 4)) if n_frames >= 6 else n_frames
        if hi_i - lo_i < 2:
            lo_i = 0
            hi_i = n_frames
        n_core = hi_i - lo_i

        ct_sum = 0.0
        for i in range(lo_i, hi_i):
            ct_sum += t_axis[i]
        ct_mean = ct_sum / n_core
        denom = 0.0
        for i in range(lo_i, hi_i):
            d = t_axis[i] - ct_mean
            denom += d * d
        if denom < 1e-6:
            denom = 1e-6

        for p in prange(n_pix):
            svals = np.empty(n_frames, dtype=np.float64)
            swts = np.empty(n_frames, dtype=np.float64)
            for i in range(n_frames):
                svals[i] = flat_stack[i, p]
                swts[i] = weights[i]

            # Insertion sort carrying weights along
            for a in range(1, n_frames):
                kv = svals[a]
                kw = swts[a]
                b = a - 1
                while b >= 0 and svals[b] > kv:
                    svals[b + 1] = svals[b]
                    swts[b + 1] = swts[b]
                    b -= 1
                svals[b + 1] = kv
                swts[b + 1] = kw

            cs_sum = 0.0
            for i in range(lo_i, hi_i):
                cs_sum += svals[i]
            b_core = cs_sum / n_core

            num = 0.0
            for i in range(lo_i, hi_i):
                num += (svals[i] - b_core) * (t_axis[i] - ct_mean)
            m_fit = num / denom

            resid = np.empty(n_frames, dtype=np.float64)
            abs_c = np.empty(n_core, dtype=np.float64)
            for i in range(n_frames):
                resid[i] = svals[i] - (b_core + m_fit * (t_axis[i] - ct_mean))
            for i in range(n_core):
                abs_c[i] = abs(resid[lo_i + i])

            for a in range(1, n_core):
                k_a = abs_c[a]
                b = a - 1
                while b >= 0 and abs_c[b] > k_a:
                    abs_c[b + 1] = abs_c[b]
                    b -= 1
                abs_c[b + 1] = k_a
            cmid = n_core // 2
            core_med = abs_c[cmid] if (n_core % 2 == 1) else 0.5 * (abs_c[cmid - 1] + abs_c[cmid])
            core_mad = core_med * 1.4826
            if core_mad < 1e-4:
                core_mad = 1e-4

            lo_r = -sigma_low * core_mad
            hi_r = sigma_high * core_mad
            ws = 0.0
            wt = 0.0
            any_ok = False
            for i in range(n_frames):
                if resid[i] >= lo_r and resid[i] <= hi_r:
                    ws += svals[i] * swts[i]
                    wt += swts[i]
                    any_ok = True
            if not any_ok:
                ws = 0.0
                wt = 0.0
                for i in range(n_frames):
                    ws += svals[i] * swts[i]
                    wt += swts[i]

            v_out = ws / max(wt, 1e-7)
            if v_out < 0.0:
                v_out = 0.0
            elif v_out > 1.0:
                v_out = 1.0
            out[p] = v_out

        return out

    @njit(inline="always")
    def _reflect_idx(idx: int, n: int) -> int:
        if n <= 1:
            return 0
        while idx < 0 or idx >= n:
            if idx < 0:
                idx = -idx - 1
            else:
                idx = 2 * n - 1 - idx
        return idx

    @njit(parallel=True, cache=True)
    def _atrous_b3_smooth_numba(plane: np.ndarray, step: int) -> np.ndarray:
        h, w = plane.shape
        horiz = np.empty((h, w), dtype=np.float32)
        out = np.empty((h, w), dtype=np.float32)
        s2 = 2 * step

        for y in prange(h):
            for x in range(w):
                xm2 = _reflect_idx(x - s2, w)
                xm1 = _reflect_idx(x - step, w)
                xp1 = _reflect_idx(x + step, w)
                xp2 = _reflect_idx(x + s2, w)
                horiz[y, x] = (
                    0.0625 * plane[y, xm2]
                    + 0.25 * plane[y, xm1]
                    + 0.375 * plane[y, x]
                    + 0.25 * plane[y, xp1]
                    + 0.0625 * plane[y, xp2]
                )

        for y in prange(h):
            ym2 = _reflect_idx(y - s2, h)
            ym1 = _reflect_idx(y - step, h)
            yp1 = _reflect_idx(y + step, h)
            yp2 = _reflect_idx(y + s2, h)
            for x in range(w):
                out[y, x] = (
                    0.0625 * horiz[ym2, x]
                    + 0.25 * horiz[ym1, x]
                    + 0.375 * horiz[y, x]
                    + 0.25 * horiz[yp1, x]
                    + 0.0625 * horiz[yp2, x]
                )

        return out

    @njit(parallel=True, cache=True)
    def _tv_chambolle_numba(plane: np.ndarray, weight: float, max_iter: int) -> np.ndarray:
        h, w = plane.shape
        py = np.zeros((h, w), dtype=np.float64)
        px = np.zeros((h, w), dtype=np.float64)
        div = np.zeros((h, w), dtype=np.float64)
        u = np.empty((h, w), dtype=np.float64)
        tau = 0.25
        inv_w = 1.0 / max(weight, 1e-8)

        for _ in range(max_iter):
            for y in prange(h):
                for x in range(w):
                    dy = (py[y, x] if y < h - 1 else 0.0) - (py[y - 1, x] if y > 0 else 0.0)
                    dx = (px[y, x] if x < w - 1 else 0.0) - (px[y, x - 1] if x > 0 else 0.0)
                    div[y, x] = dy + dx
                    u[y, x] = div[y, x] + float(plane[y, x]) * inv_w

            for y in prange(h):
                for x in range(w):
                    gy = (u[y + 1, x] - u[y, x]) if y < h - 1 else 0.0
                    gx = (u[y, x + 1] - u[y, x]) if x < w - 1 else 0.0
                    norm = 1.0 + tau * np.sqrt(gy * gy + gx * gx)
                    py[y, x] = (py[y, x] + tau * gy) / norm
                    px[y, x] = (px[y, x] + tau * gx) / norm

        out = np.empty((h, w), dtype=np.float32)
        for y in prange(h):
            for x in range(w):
                dy = (py[y, x] if y < h - 1 else 0.0) - (py[y - 1, x] if y > 0 else 0.0)
                dx = (px[y, x] if x < w - 1 else 0.0) - (px[y, x - 1] if x > 0 else 0.0)
                val = float(plane[y, x]) + weight * (dy + dx)
                if val < 0.0:
                    val = 0.0
                elif val > 1.0:
                    val = 1.0
                out[y, x] = val
        return out


def winsorized_sigma_clip_fast(
    stack: np.ndarray,
    weights: np.ndarray,
    sigma_low: float = 2.8,
    sigma_high: float = 2.8,
    max_iters: int = 5,
) -> np.ndarray | None:
    """Run Numba parallel Winsorized Sigma Clipping if numba is available, else return None."""
    if not HAS_NUMBA:
        return None
    n_frames = stack.shape[0]
    rest_shape = stack.shape[1:]
    flat = np.ascontiguousarray(stack.reshape(n_frames, -1), dtype=np.float32)
    w_arr = np.ascontiguousarray(weights, dtype=np.float64)
    res_flat = _winsorized_sigma_clip_numba(
        flat, w_arr, float(sigma_low), float(sigma_high), int(max_iters)
    )
    return res_flat.reshape(rest_shape)


def esd_clip_fast(
    stack: np.ndarray,
    weights: np.ndarray,
    max_out: int,
    lambdas: np.ndarray,
) -> np.ndarray | None:
    """Run Numba parallel Rosner ESD outlier clipping across pixels."""
    if not HAS_NUMBA:
        return None
    n_frames = stack.shape[0]
    rest_shape = stack.shape[1:]
    flat = np.ascontiguousarray(stack.reshape(n_frames, -1), dtype=np.float32)
    w_arr = np.ascontiguousarray(weights, dtype=np.float64)
    lam_arr = np.ascontiguousarray(lambdas, dtype=np.float64)
    res_flat = _esd_clip_numba(flat, w_arr, int(max_out), lam_arr)
    return res_flat.reshape(rest_shape)


def linear_fit_clip_fast(
    stack: np.ndarray,
    weights: np.ndarray,
    sigma_low: float = 2.8,
    sigma_high: float = 2.8,
) -> np.ndarray | None:
    """Run Numba parallel LinearFit clipping across pixels."""
    if not HAS_NUMBA:
        return None
    n_frames = stack.shape[0]
    rest_shape = stack.shape[1:]
    flat = np.ascontiguousarray(stack.reshape(n_frames, -1), dtype=np.float32)
    w_arr = np.ascontiguousarray(weights, dtype=np.float64)
    res_flat = _linear_fit_clip_numba(flat, w_arr, float(sigma_low), float(sigma_high))
    return res_flat.reshape(rest_shape)


def atrous_b3_smooth_fast(plane: np.ndarray, scale_idx: int) -> np.ndarray | None:
    """Run Numba parallel separable B3-spline a trous smooth step."""
    if not HAS_NUMBA or plane.ndim != 2:
        return None
    arr = np.ascontiguousarray(plane, dtype=np.float32)
    return _atrous_b3_smooth_numba(arr, int(1 << int(scale_idx)))


def tv_chambolle_numba_fast(
    plane: np.ndarray,
    weight: float,
    max_iter: int = 40,
) -> np.ndarray | None:
    """Run Numba parallel Chambolle Total Variation denoising."""
    if not HAS_NUMBA or plane.ndim != 2:
        return None
    arr = np.ascontiguousarray(plane, dtype=np.float32)
    return _tv_chambolle_numba(arr, float(weight), int(max_iter))


def get_accel_info() -> dict[str, Any]:
    """Return Apple Silicon multi-core Numba + CoreML hardware acceleration diagnostics."""
    coreml_avail = False
    try:
        from backend.engine.ai_onnx import get_onnx_runtime_info

        coreml_avail = bool(get_onnx_runtime_info().get("coreml_available"))
    except Exception:
        pass
    return {
        "numba_available": HAS_NUMBA,
        "numba_version": str(getattr(numba, "__version__", "")) if HAS_NUMBA else None,
        "numba_threads": int(numba.get_num_threads()) if HAS_NUMBA else 0,
        "cpu_count": int(os.cpu_count() or 1),
        "coreml_available": coreml_avail,
        "kernels": [
            "winsorized_sigma_clip",
            "esd_clip",
            "linear_fit_clip",
            "atrous_b3_smooth",
            "tv_chambolle",
        ]
        if HAS_NUMBA
        else [],
    }
