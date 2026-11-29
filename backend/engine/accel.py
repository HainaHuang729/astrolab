"""Numba-accelerated integration kernels for Apple Silicon multi-core CPUs."""

from __future__ import annotations

import numpy as np

try:
    from numba import njit, prange

    HAS_NUMBA = True
except ImportError:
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
