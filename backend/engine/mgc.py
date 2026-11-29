"""MultiscaleGradientCorrection (MGC) — survey-reference & local-reference multiscale gradient extraction (PI 1.9.6)."""

from __future__ import annotations

import hashlib
import math
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from backend.engine.astrometry import parse_wcs, wcs_reproject_image
from backend.engine.io_handler import load_image_bytes

MGC_CACHE_DIR = Path(__file__).resolve().parents[2] / ".cache" / "mgc_surveys"

SURVEY_PRESETS: dict[str, dict[str, str]] = {
    "dss2_color": {
        "label": "CDS DSS2 Color 全天彩色巡天",
        "hips": "CDS/P/DSS2/color",
    },
    "panstarrs_color": {
        "label": "Pan-STARRS DR1 彩色巡天 (Dec > -30°)",
        "hips": "CDS/P/PanSTARRS/DR1/color-z-zg-g",
    },
    "dss2_red": {
        "label": "CDS DSS2 Red 红光单色巡天",
        "hips": "CDS/P/DSS2/red",
    },
}


def fetch_hips_reference_survey(
    header: dict[str, Any],
    width: int,
    height: int,
    survey: str = "dss2_color",
    max_dim: int = 512,
    timeout: float = 12.0,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Fetch TAN-projected reference survey FITS cutout matching document WCS from CDS hips2fits."""
    wcs = parse_wcs(header, width, height)
    if wcs is None:
        raise ValueError("使用在线巡天参考底图前，当前图像须已完成 WCS 天体测量解析")

    preset = SURVEY_PRESETS.get(survey, SURVEY_PRESETS["dss2_color"])
    hips_id = preset["hips"]

    # Compute center coordinate & FoV from WCS
    c_sky = wcs.pixel_to_world_values(width * 0.5 - 0.5, height * 0.5 - 0.5)
    ra_c, dec_c = float(c_sky[0]) % 360.0, float(c_sky[1])
    p0 = wcs.pixel_to_world_values(0.0, height * 0.5)
    p1 = wcs.pixel_to_world_values(float(width - 1), height * 0.5)
    cos_d = max(0.1, math.cos(math.radians(dec_c)))
    dra = ((float(p1[0]) - float(p0[0]) + 180.0) % 360.0) - 180.0
    fov_deg = max(0.05, min(20.0, math.hypot(dra * cos_d, float(p1[1]) - float(p0[1])) * 1.04))

    # Extract rotation angle from CD matrix
    cd11 = float(header.get("CD1_1", -1e-4))
    cd12 = float(header.get("CD1_2", 0.0))
    cd21 = float(header.get("CD2_1", 0.0))
    rot_deg = math.degrees(math.atan2(cd21, abs(cd11) if cd11 != 0 else 1e-9)) if (abs(cd12) + abs(cd21)) > 1e-10 else 0.0

    scale = min(1.0, float(max_dim) / float(max(width, height)))
    req_w = max(64, int(round(width * scale)))
    req_h = max(64, int(round(height * scale)))

    key_str = f"{hips_id}|{ra_c:.5f}|{dec_c:.5f}|{fov_deg:.4f}|{rot_deg:.2f}|{req_w}x{req_h}"
    cache_name = hashlib.sha1(key_str.encode("utf-8")).hexdigest()[:16] + ".fits"
    cache_path = MGC_CACHE_DIR / cache_name

    if cache_path.exists():
        raw = cache_path.read_bytes()
        return load_image_bytes(cache_path.name, raw)

    params = urllib.parse.urlencode(
        {
            "hips": hips_id,
            "width": req_w,
            "height": req_h,
            "fov": f"{fov_deg:.5f}",
            "ra": f"{ra_c:.6f}",
            "dec": f"{dec_c:.6f}",
            "rotation_angle": f"{rot_deg:.3f}",
            "projection": "TAN",
            "coordsys": "icrs",
            "format": "fits",
        }
    )
    url = f"https://alasky.cds.unistra.fr/hips-image-services/hips2fits?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AstroLab/8.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except Exception as exc:
        raise RuntimeError(
            f"CDS HiPS 巡天底图下载失败 ({exc})。若无外网连接，可先在本地打开参考底图帧再通过 MGC 选用「工作区参考图像」。"
        ) from exc

    MGC_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path.write_bytes(raw)
    return load_image_bytes(cache_path.name, raw)


def multiscale_gradient_correction(
    target: np.ndarray,
    reference: np.ndarray,
    target_header: dict[str, Any] | None = None,
    ref_header: dict[str, Any] | None = None,
    gradient_scale: float = 0.35,
    structure_separation: float = 0.65,
    amount: float = 1.0,
    edge_protect: bool = True,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """MultiscaleGradientCorrection (MGC): match target astronomical structures to reference plate and extract smooth gradient."""
    work = np.clip(target.astype(np.float32, copy=False), 0.0, 1.0)
    ref_in = np.clip(reference.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = work.shape[:2]

    # Align reference channel dimension to target
    if work.ndim == 3 and ref_in.ndim == 2:
        ref_in = np.repeat(ref_in[..., np.newaxis], work.shape[2], axis=2)
    elif work.ndim == 2 and ref_in.ndim == 3:
        ref_in = (0.2126 * ref_in[..., 0] + 0.7152 * ref_in[..., 1] + 0.0722 * ref_in[..., 2]).astype(np.float32)

    # Spatially match reference onto target grid (WCS reprojection when both have WCS, else resize)
    if (
        target_header
        and ref_header
        and parse_wcs(target_header, w, h) is not None
        and parse_wcs(ref_header, ref_in.shape[1], ref_in.shape[0]) is not None
        and (ref_in.shape[:2] != (h, w) or abs(float(target_header.get("CRVAL1", 0)) - float(ref_header.get("CRVAL1", 0))) > 1e-4)
    ):
        ref_grid = wcs_reproject_image(ref_in, ref_header, target_header, (h, w))
    elif ref_in.shape[:2] != (h, w):
        ref_grid = cv2.resize(ref_in, (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    else:
        ref_grid = ref_in

    # Valid pixel support mask ignoring black mosaic borders / zero-padding
    if edge_protect:
        lum_t = work if work.ndim == 2 else (0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2])
        lum_r = ref_grid if ref_grid.ndim == 2 else (0.2126 * ref_grid[..., 0] + 0.7152 * ref_grid[..., 1] + 0.0722 * ref_grid[..., 2])
        valid = (lum_t > 1e-4) & (lum_r > 1e-4)
        if int(np.sum(valid)) < max(32, int(0.05 * h * w)):
            valid = np.ones((h, w), dtype=bool)
    else:
        valid = np.ones((h, w), dtype=bool)

    amt = float(np.clip(amount, 0.0, 1.5))
    g_scale = float(np.clip(gradient_scale, 0.1, 1.2))
    sep = float(np.clip(structure_separation, 0.1, 1.5))

    sigma_grad = max(10.0, min(float(min(h, w)), min(h, w) * 0.42 * g_scale))
    valid_f = valid.astype(np.float32)

    yy_g, xx_g = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = (xx_g / max(w - 1, 1)) * 2.0 - 1.0
    yn = (yy_g / max(h - 1, 1)) * 2.0 - 1.0
    basis = np.stack([np.ones_like(xn), xn, yn, xn * xn, xn * yn, yn * yn], axis=-1)
    step_s = max(1, min(h, w) // 96)
    basis_sub = basis[::step_s, ::step_s]
    valid_sub = valid[::step_s, ::step_s]

    def _mgc_channel(t_ch: np.ndarray, r_ch: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
        # 2-pass robust Joint OLS: T ≈ a * R + poly2(x, y), immune to mosaic borders and smooth gradients
        t_sub = t_ch[::step_s, ::step_s]
        r_sub = r_ch[::step_s, ::step_s]
        m_fit = valid_sub & (r_sub < 0.85) & (t_sub < 0.85)
        scale_a = 1.0
        if int(np.sum(m_fit)) >= 16 and float(np.std(r_sub[m_fit])) >= 1e-5:
            X = np.column_stack([r_sub[m_fit], basis_sub[m_fit]]).astype(np.float64)
            y = t_sub[m_fit].astype(np.float64)
            coef, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
            res = np.abs(y - X @ coef)
            mad = max(1.4826 * float(np.median(res)), 1e-5)
            inliers = res <= (2.2 + 1.0 * sep) * mad
            if int(np.sum(inliers)) >= 16:
                coef, _, _, _ = np.linalg.lstsq(X[inliers], y[inliers], rcond=None)
            scale_a = float(np.clip(coef[0], 0.05, 20.0))

        # True sky structures (nebula, IFN, stars) cancel in residual; smooth light pollution remains
        diff = t_ch - scale_a * r_ch

        w_map = valid_f.copy()
        grad_est = np.zeros_like(diff, dtype=np.float32)
        for _ in range(3):
            m_sub = w_map[::step_s, ::step_s] > 0.5
            if int(np.sum(m_sub)) >= 12:
                A_sub = basis_sub[m_sub]
                y_sub = diff[::step_s, ::step_s][m_sub]
                coeff, _, _, _ = np.linalg.lstsq(A_sub.astype(np.float64), y_sub.astype(np.float64), rcond=None)
                poly = np.tensordot(basis, coeff.astype(np.float32), axes=([2], [0]))
            else:
                poly = np.full_like(diff, float(np.median(diff[valid])))
            rem = diff - poly
            num = cv2.GaussianBlur(rem * w_map, (0, 0), sigmaX=sigma_grad, sigmaY=sigma_grad)
            den = cv2.GaussianBlur(w_map, (0, 0), sigmaX=sigma_grad, sigmaY=sigma_grad)
            rem_smooth = np.where(den > 1e-5, num / np.maximum(den, 1e-5), 0.0)
            grad_est = poly + rem_smooth
            resid = np.abs(diff - grad_est)
            mad_res = max(1.4826 * float(np.median(resid[valid])), 1e-4)
            w_map = np.where(valid & (resid <= 2.6 * mad_res), 1.0, 0.0).astype(np.float32)

        zero_offset = float(np.median(grad_est[valid]))
        delta_grad = grad_est - zero_offset
        corr = np.where(valid, np.clip(t_ch - delta_grad * amt, 0.0, 1.0), t_ch).astype(np.float32)
        return corr, np.clip(delta_grad + 0.5, 0.0, 1.0).astype(np.float32), scale_a

    if work.ndim == 2:
        out, g_vis, sc0 = _mgc_channel(work, ref_grid)
        scales = [round(sc0, 4)]
        t_lum0, o_lum0 = work, out
    else:
        out = np.empty_like(work, dtype=np.float32)
        g_vis = np.empty_like(work, dtype=np.float32)
        scales = []
        for c in range(work.shape[2]):
            c_out, c_g, sc_c = _mgc_channel(work[..., c], ref_grid[..., c])
            out[..., c] = c_out
            g_vis[..., c] = c_g
            scales.append(round(sc_c, 4))
        t_lum0 = 0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2]
        o_lum0 = 0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]

    # Measure background corner/patch gradient span before & after
    q10_b, q90_b = np.percentile(cv2.GaussianBlur(t_lum0, (0, 0), sigmaX=sigma_grad)[valid], [10, 90])
    q10_a, q90_a = np.percentile(cv2.GaussianBlur(o_lum0, (0, 0), sigmaX=sigma_grad)[valid], [10, 90])
    span_before = max(float(q90_b - q10_b), 1e-6)
    span_after = float(q90_a - q10_a)
    red_pct = round(max(-100.0, min(100.0, (1.0 - span_after / span_before) * 100.0)), 1)

    return out, g_vis, {
        "scale_factors": scales,
        "gradient_span_before": round(span_before, 5),
        "gradient_span_after": round(span_after, 5),
        "gradient_reduction_pct": red_pct,
        "valid_coverage_pct": round(float(np.mean(valid) * 100.0), 1),
    }
