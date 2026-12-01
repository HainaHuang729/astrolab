"""WCS Astrometry, offline deep-sky/star catalog, plate validation, and vector celestial annotation."""

from __future__ import annotations

import math
import shutil
import subprocess
import tempfile
from itertools import combinations
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from scipy.spatial import cKDTree

from backend.engine.catalog_db import (
    list_bright_stars,
    query_dso_cone,
    query_stars_cone,
)
from backend.engine.catalogs import (
    ALL_DSO,
    DSO_CATALOG,
    PHOTOMETRIC_STARS,
    REF_STARS,
    catalog_summary,
    get_dso_catalog,
    lookup_dso_by_name,
    query_online_gaia_cone,
)


def format_ra(ra_deg: float) -> str:
    ra_h = (ra_deg % 360.0) / 15.0
    h = int(ra_h)
    m = int((ra_h - h) * 60.0)
    return f"{h:02d}h{m:02d}m"


def format_dec(dec_deg: float) -> str:
    sign = "+" if dec_deg >= 0 else "-"
    v = abs(dec_deg)
    d = int(v)
    m = int((v - d) * 60.0)
    return f"{sign}{d:02d}°{m:02d}'"


def lookup_dso(query: str) -> tuple[str, str, float, float, float, str] | None:
    return lookup_dso_by_name(query)


def build_tan_wcs_header(
    width: int,
    height: int,
    ra_deg: float,
    dec_deg: float,
    pixel_scale_arcsec: float = 2.4,
    rotation_deg: float = 0.0,
) -> dict[str, Any]:
    """Build standard FITS TAN-projection WCS header keywords."""
    scale_deg = float(pixel_scale_arcsec) / 3600.0
    th = math.radians(float(rotation_deg))
    cos_t = math.cos(th)
    sin_t = math.sin(th)
    # Standard astronomical orientation: East left (negative CD1_1), North up (positive CD2_2)
    cd1_1 = -scale_deg * cos_t
    cd1_2 = scale_deg * sin_t
    cd2_1 = scale_deg * sin_t
    cd2_2 = scale_deg * cos_t
    fov_w = round(width * float(pixel_scale_arcsec) / 60.0, 2)
    fov_h = round(height * float(pixel_scale_arcsec) / 60.0, 2)
    return {
        "CTYPE1": "RA---TAN",
        "CTYPE2": "DEC--TAN",
        "CUNIT1": "deg",
        "CUNIT2": "deg",
        "EQUINOX": "2000.0",
        "CRPIX1": f"{width * 0.5 + 0.5:.2f}",
        "CRPIX2": f"{height * 0.5 + 0.5:.2f}",
        "CRVAL1": f"{float(ra_deg):.6f}",
        "CRVAL2": f"{float(dec_deg):.6f}",
        "CD1_1": f"{cd1_1:.9e}",
        "CD1_2": f"{cd1_2:.9e}",
        "CD2_1": f"{cd2_1:.9e}",
        "CD2_2": f"{cd2_2:.9e}",
        "PIXSCALE": f"{float(pixel_scale_arcsec):.3f}",
        "FOV_ARCM": f"{fov_w}x{fov_h}",
    }


def parse_wcs(header: dict[str, Any], width: int, height: int) -> WCS | None:
    """Parse an astropy WCS object from a document header dictionary, or return None."""
    if not header or ("CRVAL1" not in header and "CTYPE1" not in header):
        return None
    fh = fits.Header()
    fh["NAXIS"] = 2
    fh["NAXIS1"] = int(width)
    fh["NAXIS2"] = int(height)
    wcs_keys = (
        "CTYPE1", "CTYPE2", "CUNIT1", "CUNIT2", "CRPIX1", "CRPIX2",
        "CRVAL1", "CRVAL2", "CD1_1", "CD1_2", "CD2_1", "CD2_2",
        "PC1_1", "PC1_2", "PC2_1", "PC2_2",
        "CDELT1", "CDELT2", "CROTA2", "EQUINOX", "RADESYS",
        "A_ORDER", "A_2_0", "A_1_1", "A_0_2", "B_ORDER", "B_2_0", "B_1_1", "B_0_2",
        "AP_ORDER", "AP_2_0", "AP_1_1", "AP_0_2", "BP_ORDER", "BP_2_0", "BP_1_1", "BP_0_2",
    )
    for k in wcs_keys:
        if k not in header:
            continue
        raw = header[k]
        if k in ("CTYPE1", "CTYPE2", "CUNIT1", "CUNIT2", "RADESYS"):
            fh[k] = str(raw).strip()
        elif k.endswith("_ORDER"):
            try:
                fh[k] = int(float(raw))
            except (TypeError, ValueError):
                pass
        else:
            try:
                fh[k] = float(raw)
            except (TypeError, ValueError):
                pass
    try:
        w = WCS(fh)
        if w.has_celestial:
            return w
    except Exception:
        return None
    return None


def detect_external_solvers() -> dict[str, str | None]:
    """Detect optional external plate solvers installed locally on macOS."""
    astap = (
        shutil.which("astap_cli")
        or shutil.which("astap")
        or ("/Applications/ASTAP.app/Contents/MacOS/astap" if Path("/Applications/ASTAP.app/Contents/MacOS/astap").exists() else None)
    )
    astrometry_net = shutil.which("solve-field")
    return {"astap": astap, "solve_field": astrometry_net}


def solve_with_astap(
    data: np.ndarray,
    ra_hint_deg: float | None = None,
    dec_hint_deg: float | None = None,
    radius_deg: float = 15.0,
) -> dict[str, Any] | None:
    """Invoke local ASTAP binary if installed to produce a blind/hinted TAN WCS header."""
    solvers = detect_external_solvers()
    astap_bin = solvers.get("astap")
    if not astap_bin:
        return None
    lum = data if data.ndim == 2 else (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2])
    with tempfile.TemporaryDirectory() as tmpdir:
        fits_path = Path(tmpdir) / "solve_input.fits"
        fits.writeto(fits_path, (np.clip(lum, 0.0, 1.0) * 65535.0).astype(np.uint16), overwrite=True)
        cmd = [astap_bin, "-f", str(fits_path), "-r", str(radius_deg)]
        if ra_hint_deg is not None and dec_hint_deg is not None:
            cmd.extend(["-ra", str(ra_hint_deg / 15.0), "-spd", str(dec_hint_deg + 90.0)])
        try:
            subprocess.run(cmd, capture_output=True, timeout=20, check=False)
        except Exception:
            return None
        wcs_path = fits_path.with_suffix(".wcs")
        if not wcs_path.exists():
            return None
        hdr = fits.Header.fromfile(wcs_path, sep="\n", padding=False)
        return {str(k): str(v) for k, v in hdr.items() if k and "CRVAL1" in hdr}


def match_catalog_stars_with_mag(
    data: np.ndarray,
    header: dict[str, Any],
) -> list[dict[str, Any]]:
    """Project SQLite/REF_STARS catalog via WCS and extract local aperture fluxes, mag, and B-V."""
    h, w = data.shape[:2]
    wcs = parse_wcs(header, w, h)
    if wcs is None:
        return []

    cand_stars: list[tuple[str, float, float, float, float]] = [
        (str(name), float(ra_d), float(dec_d), float(mag), float(bv))
        for name, ra_d, dec_d, mag, bv in REF_STARS
    ]
    try:
        sky_c = wcs.pixel_to_world_values(w * 0.5, h * 0.5)
        ra0, dec0 = float(sky_c[0]), float(sky_c[1])
        db_hits = query_stars_cone(ra0, dec0, radius_deg=8.0, max_mag=16.5, limit=300)
        for st in db_hits:
            ra_f, dec_f = float(st["ra_deg"]), float(st["dec_deg"])
            if not any(abs(ra_f - r0) < 0.002 and abs(dec_f - d0) < 0.002 for _, r0, d0, _, _ in cand_stars):
                cand_stars.append(
                    (str(st["name"]), ra_f, dec_f, float(st["mag"]), float(st["bv"]))
                )
    except Exception:
        pass

    is_rgb = data.ndim == 3 and data.shape[2] >= 3
    matches: list[dict[str, Any]] = []
    yy, xx = np.mgrid[0:19, 0:19]
    dist2 = (xx - 9.0) ** 2 + (yy - 9.0) ** 2
    ap = dist2 <= 4.2 ** 2
    ann = (dist2 >= 6.0 ** 2) & (dist2 <= 9.0 ** 2)

    for sname, ra_d, dec_d, mag, bv in cand_stars:
        try:
            px, py = wcs.world_to_pixel_values(ra_d, dec_d)
            fx, fy = float(px), float(py)
        except Exception:
            continue
        if not (math.isfinite(fx) and math.isfinite(fy)):
            continue
        if fx < 12 or fy < 12 or fx >= w - 12 or fy >= h - 12:
            continue
        cx, cy = int(round(fx)), int(round(fy))
        patch = data[cy - 9 : cy + 10, cx - 9 : cx + 10]
        lum_p = (
            (0.2126 * patch[..., 0] + 0.7152 * patch[..., 1] + 0.0722 * patch[..., 2])
            if is_rgb
            else patch
        )
        py_loc, px_loc = np.unravel_index(int(np.argmax(lum_p)), lum_p.shape)
        sx = cx - 9 + int(px_loc)
        sy = cy - 9 + int(py_loc)
        if sx < 10 or sy < 10 or sx >= w - 10 or sy >= h - 10:
            continue
        sub = data[sy - 9 : sy + 10, sx - 9 : sx + 10]
        if float(np.max(sub[5:14, 5:14])) >= 0.92:
            continue

        if is_rgb:
            fluxes = [
                float(np.sum(sub[..., c][ap] - float(np.median(sub[..., c][ann]))))
                for c in range(3)
            ]
            if fluxes[0] > 0.02 and fluxes[1] > 0.02 and fluxes[2] > 0.02:
                flux_l = 0.2126 * fluxes[0] + 0.7152 * fluxes[1] + 0.0722 * fluxes[2]
                matches.append(
                    {
                        "name": sname,
                        "x": float(sx),
                        "y": float(sy),
                        "mag": mag,
                        "bv": bv,
                        "flux_r": fluxes[0],
                        "flux_g": fluxes[1],
                        "flux_b": fluxes[2],
                        "flux_l": flux_l,
                    }
                )
        else:
            flux_l = float(np.sum(sub[ap] - float(np.median(sub[ann]))))
            if flux_l > 0.02:
                matches.append(
                    {
                        "name": sname,
                        "x": float(sx),
                        "y": float(sy),
                        "mag": mag,
                        "bv": bv,
                        "flux_l": flux_l,
                    }
                )
    return matches


def match_catalog_stars_for_spcc(
    data: np.ndarray,
    header: dict[str, Any],
) -> list[dict[str, float]]:
    """Project SQLite/REF_STARS catalog via WCS and extract local aperture RGB fluxes + B-V color index."""
    if data.ndim != 3 or data.shape[2] != 3:
        return []
    return [
        {
            "flux_r": float(m["flux_r"]),
            "flux_g": float(m["flux_g"]),
            "flux_b": float(m["flux_b"]),
            "bv": float(m["bv"]),
        }
        for m in match_catalog_stars_with_mag(data, header)
        if m.get("flux_r", 0.0) > 0.03 and m.get("flux_g", 0.0) > 0.03 and m.get("flux_b", 0.0) > 0.03
    ]


_QUAD_CACHE: tuple[cKDTree, list[dict[str, Any]], np.ndarray] | None = None


def invalidate_quad_cache() -> None:
    """Clear cached sky quad-hash k-d tree after custom catalog updates."""
    global _QUAD_CACHE
    _QUAD_CACHE = None


def _get_dedup_sky_coords() -> np.ndarray:
    """Return deduplicated catalog (ra, dec) sorted brightest-first, skipping pairs < 0.02 deg."""
    merged: list[tuple[str, float, float, float, float, str]] = list(PHOTOMETRIC_STARS)
    try:
        merged.extend(list_bright_stars(limit=400))
    except Exception:
        pass
    ordered = sorted(merged, key=lambda s: float(s[3]))
    kept: list[tuple[float, float]] = []
    for _, ra_d, dec_d, _, _, _ in ordered:
        ra_f, dec_f = float(ra_d), float(dec_d)
        cos_d = max(0.15, math.cos(math.radians(dec_f)))
        duplicate = False
        for kra, kdec in kept:
            dra = ((ra_f - kra + 180.0) % 360.0) - 180.0
            if math.hypot(dra * cos_d, dec_f - kdec) < 0.02:
                duplicate = True
                break
        if not duplicate:
            kept.append((ra_f, dec_f))
    return np.asarray(kept, dtype=np.float64)


def _quad_descriptor(pts4: np.ndarray) -> tuple[np.ndarray, int, int, int, int] | None:
    """Compute canonical 4D geometric hash invariant for a 4-point quad."""
    best_d2 = -1.0
    ia, ib = 0, 1
    for i in range(4):
        for j in range(i + 1, 4):
            d2 = float(np.sum((pts4[j] - pts4[i]) ** 2))
            if d2 > best_d2:
                best_d2 = d2
                ia, ib = i, j
    diag = math.sqrt(max(best_d2, 0.0))
    if diag < 1e-6:
        return None
    others = [k for k in range(4) if k not in (ia, ib)]
    ic, id_ = others[0], others[1]

    def _proj(pa: np.ndarray, pb: np.ndarray, pc: np.ndarray, pd: np.ndarray) -> tuple[float, float, float, float]:
        u = (pb - pa) / diag
        v = np.array([-u[1], u[0]], dtype=np.float64)
        xc = float(np.dot(pc - pa, u)) / diag
        yc = float(np.dot(pc - pa, v)) / diag
        xd = float(np.dot(pd - pa, u)) / diag
        yd = float(np.dot(pd - pa, v)) / diag
        return xc, yc, xd, yd

    xc, yc, xd, yd = _proj(pts4[ia], pts4[ib], pts4[ic], pts4[id_])
    if xc + xd > 1.0:
        ia, ib = ib, ia
        xc, yc, xd, yd = _proj(pts4[ia], pts4[ib], pts4[ic], pts4[id_])
    if xc > xd or (abs(xc - xd) < 1e-6 and yc > yd):
        ic, id_ = id_, ic
        xc, yc, xd, yd = _proj(pts4[ia], pts4[ib], pts4[ic], pts4[id_])

    if not (-0.05 <= xc <= 1.05 and -0.05 <= xd <= 1.05):
        return None
    return np.array([xc, yc, xd, yd], dtype=np.float64), ia, ib, ic, id_


def _get_sky_quad_index() -> tuple[cKDTree | None, list[dict[str, Any]], np.ndarray]:
    global _QUAD_CACHE
    if _QUAD_CACHE is not None:
        return _QUAD_CACHE

    feats: list[np.ndarray] = []
    meta: list[dict[str, Any]] = []
    seen: set[tuple[int, int, int, int]] = set()

    coords = _get_dedup_sky_coords()
    n_tot = len(coords)
    for anc_idx in range(n_tot):
        ra0, dec0 = float(coords[anc_idx, 0]), float(coords[anc_idx, 1])
        cos_d = max(0.15, math.cos(math.radians(dec0)))
        dra = ((coords[:, 0] - ra0 + 180.0) % 360.0) - 180.0
        xi = -dra * cos_d
        eta = coords[:, 1] - dec0
        dist = np.hypot(xi, eta)
        # coords is sorted brightest-first; keep up to 10 brightest within 3.5 deg
        nbrs = [i for i in range(n_tot) if dist[i] <= 3.5][:10]
        if len(nbrs) < 4:
            continue
        for comb in combinations(nbrs, 4):
            key = tuple(sorted(comb))
            if key in seen:
                continue
            pts4 = np.stack([[xi[k], eta[k]] for k in comb], axis=0)
            max_pair = max(
                float(np.hypot(*(pts4[j] - pts4[i])))
                for i in range(4)
                for j in range(i + 1, 4)
            )
            if max_pair < 0.05:
                continue
            res = _quad_descriptor(pts4)
            if res is None:
                continue
            feat, ia, ib, ic, id_ = res
            seen.add(key)
            ordered = [comb[ia], comb[ib], comb[ic], comb[id_]]
            feats.append(feat)
            meta.append(
                {
                    "ra0": ra0,
                    "dec0": dec0,
                    "cos_d": cos_d,
                    "sky_pts": np.array([[xi[k], eta[k]] for k in ordered], dtype=np.float64),
                    "star_indices": ordered,
                }
            )

    if not feats:
        return None, [], coords
    tree = cKDTree(np.vstack(feats))
    _QUAD_CACHE = (tree, meta, coords)
    return _QUAD_CACHE


def _fit_similarity_2d(src: np.ndarray, dst: np.ndarray) -> np.ndarray | None:
    """Closed-form 2D similarity (rotation + uniform scale + translation) from src (N,2) to dst (N,2)."""
    if len(src) < 2:
        return None
    s_mean = np.mean(src, axis=0)
    d_mean = np.mean(dst, axis=0)
    sc = src - s_mean
    dc = dst - d_mean
    denom = float(np.sum(sc * sc))
    if denom <= 1e-12:
        return None
    a = float(np.sum(sc[:, 0] * dc[:, 0] + sc[:, 1] * dc[:, 1])) / denom
    b = float(np.sum(sc[:, 0] * dc[:, 1] - sc[:, 1] * dc[:, 0])) / denom
    tx = float(d_mean[0] - (a * s_mean[0] - b * s_mean[1]))
    ty = float(d_mean[1] - (b * s_mean[0] + a * s_mean[1]))
    return np.array([[a, -b, tx], [b, a, ty]], dtype=np.float64)


def blind_solve_quad_hash(
    stars: list[dict[str, float]],
    width: int,
    height: int,
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Blindly solve sky RA/Dec/scale/rotation from star positions using 4-star geometric quad hashing."""
    if len(stars) < 4:
        return None
    tree, meta, cat_coords = _get_sky_quad_index()
    if tree is None:
        return None

    sorted_stars = sorted(stars, key=lambda s: -float(s.get("flux", 0.0)))
    dedup_stars: list[dict[str, float]] = []
    for st in sorted_stars:
        sx, sy = float(st["x"]), float(st["y"])
        if any(math.hypot(sx - float(k["x"]), sy - float(k["y"])) < 4.0 for k in dedup_stars):
            continue
        dedup_stars.append(st)
    if len(dedup_stars) < 4:
        return None

    use_stars = dedup_stars[: min(14, len(dedup_stars))]
    px_pts = np.array([[s["x"], s["y"]] for s in use_stars], dtype=np.float64)
    all_px = np.array([[s["x"], s["y"]] for s in dedup_stars], dtype=np.float64)

    cx = width * 0.5 - 0.5
    cy = height * 0.5 - 0.5
    tol_px = max(4.0, 0.012 * max(width, height))

    best_score: tuple[int, float] = (0, float("-inf"))
    best_result: tuple[dict[str, Any], dict[str, Any]] | None = None

    for comb in combinations(range(len(use_stars)), 4):
        pts4 = px_pts[list(comb)]
        qres = _quad_descriptor(pts4)
        if qres is None:
            continue
        feat, ia, ib, ic, id_ = qres
        img_q = px_pts[[comb[ia], comb[ib], comb[ic], comb[id_]]].astype(np.float64)

        dists, idxs = tree.query(feat, k=4, distance_upper_bound=0.04)
        for dist, midx in zip(np.atleast_1d(dists), np.atleast_1d(idxs)):
            if not np.isfinite(dist) or midx >= len(meta):
                continue
            m = meta[int(midx)]
            sky_q = m["sky_pts"].astype(np.float64)
            mat = _fit_similarity_2d(img_q, sky_q)
            if mat is None:
                continue
            scale_deg_px = float(math.hypot(mat[0, 0], mat[1, 0]))
            scale_arcsec = scale_deg_px * 3600.0
            if not (0.3 <= scale_arcsec <= 30.0):
                continue
            rot_deg = float(math.degrees(math.atan2(mat[1, 0], mat[0, 0])))

            # Project exact 0-based CRPIX center into tangent plane -> RA/Dec
            xi_c = float(mat[0, 0] * cx + mat[0, 1] * cy + mat[0, 2])
            eta_c = float(mat[1, 0] * cx + mat[1, 1] * cy + mat[1, 2])
            ra_c = (m["ra0"] - xi_c / m["cos_d"]) % 360.0
            dec_c = float(np.clip(m["dec0"] + eta_c, -89.9, 89.9))

            cand_hdr = build_tan_wcs_header(width, height, ra_c, dec_c, scale_arcsec, rot_deg)
            w_cand = parse_wcs(cand_hdr, width, height)
            if w_cand is None:
                continue

            # 1-to-1 field star matching against deduplicated local catalog stars
            near = np.abs(cat_coords[:, 1] - dec_c) <= 8.0
            sub_cat = cat_coords[near]
            if len(sub_cat) < 4:
                continue
            cpx, cpy = w_cand.world_to_pixel_values(sub_cat[:, 0], sub_cat[:, 1])
            c_xy = np.column_stack([cpx, cpy])
            finite = np.isfinite(c_xy[:, 0]) & np.isfinite(c_xy[:, 1])
            in_fov = (
                finite
                & (c_xy[:, 0] >= -tol_px)
                & (c_xy[:, 0] <= width + tol_px)
                & (c_xy[:, 1] >= -tol_px)
                & (c_xy[:, 1] <= height + tol_px)
            )
            c_fov = c_xy[in_fov]
            sky_fov = sub_cat[in_fov]
            if len(c_fov) < 4:
                continue

            match_tree = cKDTree(c_fov)
            mdists, midxs = match_tree.query(all_px, distance_upper_bound=tol_px)
            cat_best: dict[int, tuple[float, int]] = {}
            for si, (md, ci) in enumerate(zip(mdists, midxs)):
                if np.isfinite(md) and ci < len(sky_fov):
                    ci_int = int(ci)
                    md_f = float(md)
                    if ci_int not in cat_best or md_f < cat_best[ci_int][0]:
                        cat_best[ci_int] = (md_f, si)

            n_inliers = len(cat_best)
            if n_inliers < 4:
                continue

            pairs = list(cat_best.items())
            mpx_arr = np.asarray([all_px[si] for _, (_, si) in pairs], dtype=np.float64)
            msky_arr = np.asarray([sky_fov[ci_int] for ci_int, _ in pairs], dtype=np.float64)
            rms_px = float(math.sqrt(float(np.mean([md * md for _, (md, _) in pairs]))))

            # All-inlier closed-form WCS refinement in tangent plane around ra_c, dec_c
            cos_ref = max(0.15, math.cos(math.radians(dec_c)))
            dra_r = ((msky_arr[:, 0] - ra_c + 180.0) % 360.0) - 180.0
            tan_ref = np.column_stack([-dra_r * cos_ref, msky_arr[:, 1] - dec_c])
            mat_ref = _fit_similarity_2d(mpx_arr, tan_ref)
            if mat_ref is not None:
                sc_r = float(math.hypot(mat_ref[0, 0], mat_ref[1, 0])) * 3600.0
                if 0.3 <= sc_r <= 30.0:
                    rot_r = float(math.degrees(math.atan2(mat_ref[1, 0], mat_ref[0, 0])))
                    xi_r = float(mat_ref[0, 0] * cx + mat_ref[0, 1] * cy + mat_ref[0, 2])
                    eta_r = float(mat_ref[1, 0] * cx + mat_ref[1, 1] * cy + mat_ref[1, 2])
                    ra_r = (ra_c - xi_r / cos_ref) % 360.0
                    dec_r = float(np.clip(dec_c + eta_r, -89.9, 89.9))
                    hdr_r = build_tan_wcs_header(width, height, ra_r, dec_r, sc_r, rot_r)
                    w_r = parse_wcs(hdr_r, width, height)
                    if w_r is not None:
                        rpx, rpy = w_r.world_to_pixel_values(msky_arr[:, 0], msky_arr[:, 1])
                        r_errs = np.hypot(mpx_arr[:, 0] - rpx, mpx_arr[:, 1] - rpy)
                        rms_r = float(math.sqrt(float(np.mean(r_errs * r_errs))))
                        if rms_r <= rms_px + 0.5:
                            ra_c, dec_c = ra_r, dec_r
                            scale_arcsec, rot_deg = sc_r, rot_r
                            cand_hdr = hdr_r
                            rms_px = rms_r

            score = (n_inliers, -rms_px)
            if score > best_score:
                best_score = score
                best_result = (
                    cand_hdr,
                    {
                        "ra_deg": ra_c,
                        "dec_deg": dec_c,
                        "pixel_scale_arcsec": scale_arcsec,
                        "rotation_deg": rot_deg,
                        "inliers": n_inliers,
                        "rms_px": round(rms_px, 3),
                        "matched_px": mpx_arr,
                        "matched_sky": msky_arr,
                    },
                )
            if best_score[0] >= max(7, len(use_stars) // 2) and (-best_score[1]) < 1.5:
                return best_result

    return best_result


def fit_sip_distortion(
    header: dict[str, Any],
    width: int,
    height: int,
    matched_px: np.ndarray,
    matched_sky: np.ndarray,
) -> tuple[dict[str, Any], float]:
    """Fit 2nd-order TAN-SIP distortion polynomial coefficients from matched star pairs."""
    if len(matched_px) < 6:
        return dict(header), 0.0
    base_hdr = {k: v for k, v in header.items() if not k.startswith(("A_", "B_", "AP_", "BP_"))}
    base_hdr["CTYPE1"] = "RA---TAN"
    base_hdr["CTYPE2"] = "DEC--TAN"
    wcs = parse_wcs(base_hdr, width, height)
    if wcs is None:
        return dict(header), 0.0

    # Ideal TAN pixel coordinates predicted from linear WCS without SIP
    px_id, py_id = wcs.world_to_pixel_values(matched_sky[:, 0], matched_sky[:, 1])
    crpix1 = float(base_hdr.get("CRPIX1", width * 0.5 + 0.5))
    crpix2 = float(base_hdr.get("CRPIX2", height * 0.5 + 0.5))
    u = matched_px[:, 0] + 1.0 - crpix1
    v = matched_px[:, 1] + 1.0 - crpix2
    du = (px_id + 1.0 - crpix1) - u
    dv = (py_id + 1.0 - crpix2) - v

    design = np.column_stack([u * u, u * v, v * v])
    coeff_a, _, _, _ = np.linalg.lstsq(design, du, rcond=None)
    coeff_b, _, _, _ = np.linalg.lstsq(design, dv, rcond=None)

    sip_hdr = dict(base_hdr)
    sip_hdr.update(
        {
            "CTYPE1": "RA---TAN-SIP",
            "CTYPE2": "DEC--TAN-SIP",
            "A_ORDER": "2",
            "A_2_0": f"{float(coeff_a[0]):.9e}",
            "A_1_1": f"{float(coeff_a[1]):.9e}",
            "A_0_2": f"{float(coeff_a[2]):.9e}",
            "B_ORDER": "2",
            "B_2_0": f"{float(coeff_b[0]):.9e}",
            "B_1_1": f"{float(coeff_b[1]):.9e}",
            "B_0_2": f"{float(coeff_b[2]):.9e}",
            "AP_ORDER": "2",
            "AP_2_0": f"{-float(coeff_a[0]):.9e}",
            "AP_1_1": f"{-float(coeff_a[1]):.9e}",
            "AP_0_2": f"{-float(coeff_a[2]):.9e}",
            "BP_ORDER": "2",
            "BP_2_0": f"{-float(coeff_b[0]):.9e}",
            "BP_1_1": f"{-float(coeff_b[1]):.9e}",
            "BP_0_2": f"{-float(coeff_b[2]):.9e}",
        }
    )
    w_sip = parse_wcs(sip_hdr, width, height)
    if w_sip is not None:
        sx, sy = w_sip.world_to_pixel_values(matched_sky[:, 0], matched_sky[:, 1])
        rms = float(np.sqrt(np.mean((sx - matched_px[:, 0]) ** 2 + (sy - matched_px[:, 1]) ** 2)))
    else:
        rms = 0.0
    return sip_hdr, round(rms, 3)


def wcs_reproject_image(
    src_data: np.ndarray,
    src_header: dict[str, Any],
    dst_header: dict[str, Any],
    dst_shape: tuple[int, int],
) -> np.ndarray:
    """Reproject src_data from src_header WCS grid onto dst_header WCS grid (cross-FOV registration)."""
    src_h, src_w = src_data.shape[:2]
    dst_h, dst_w = dst_shape
    w_src = parse_wcs(src_header, src_w, src_h)
    w_dst = parse_wcs(dst_header, dst_w, dst_h)
    if w_src is None or w_dst is None:
        raise ValueError("源图像与目标图像均须包含有效 WCS 坐标头方可重投影")

    gy, gx = np.mgrid[0:dst_h, 0:dst_w]
    ras, decs = w_dst.pixel_to_world_values(gx.astype(np.float64), gy.astype(np.float64))
    sx, sy = w_src.world_to_pixel_values(ras, decs)
    map_x = sx.astype(np.float32)
    map_y = sy.astype(np.float32)
    out = cv2.remap(
        src_data.astype(np.float32, copy=False),
        map_x,
        map_y,
        interpolation=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0.0,
    )
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def solve_astrometry(
    data: np.ndarray,
    header: dict[str, Any],
    object_hint: str | None = None,
    ra_deg: float | None = None,
    dec_deg: float | None = None,
    focal_mm: float | None = None,
    pixel_um: float | None = None,
    pixel_scale_arcsec: float | None = None,
    rotation_deg: float = 0.0,
    use_external: bool = False,
    blind: bool = False,
    fit_sip: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Solve TAN/TAN-SIP WCS via ASTAP, quad-hash blind solver, or optical center hint."""
    from backend.engine.preprocess import detect_stars

    h, w = data.shape[:2]
    stars = detect_stars(data, threshold_sigma=5.0, max_stars=80)
    solvers = detect_external_solvers()

    if use_external and solvers.get("astap"):
        ext_hdr = solve_with_astap(data, ra_hint_deg=ra_deg, dec_hint_deg=dec_deg)
        if ext_hdr:
            merged_hdr = dict(header)
            merged_hdr.update(ext_hdr)
            ann = compute_annotations(merged_hdr, w, h)
            return merged_hdr, {
                "solved": True,
                "solver_engine": "astap",
                "external_solvers": solvers,
                "ra_deg": round(float(merged_hdr["CRVAL1"]), 5),
                "dec_deg": round(float(merged_hdr["CRVAL2"]), 5),
                "ra_hms": format_ra(float(merged_hdr["CRVAL1"])),
                "dec_dms": format_dec(float(merged_hdr["CRVAL2"])),
                "pixel_scale_arcsec": 2.4,
                "fov_arcmin": [round(w * 2.4 / 60.0, 2), round(h * 2.4 / 60.0, 2)],
                "detected_stars": len(stars),
                "matched_target": str(merged_hdr.get("OBJECT", object_hint or "")),
                "catalog_objects_in_fov": len(ann["objects"]),
            }

    # Try Quad-Hash blind solve if explicitly requested or no RA/Dec/object hint provided
    has_manual = (ra_deg is not None and dec_deg is not None) or bool(object_hint)
    if blind or (not has_manual and "CRVAL1" not in header):
        bres = blind_solve_quad_hash(stars, w, h)
        if bres is not None:
            wcs_dict, binfo = bres
            new_header = dict(header)
            new_header.update(wcs_dict)
            sip_rms = 0.0
            if fit_sip and len(binfo["matched_px"]) >= 6:
                new_header, sip_rms = fit_sip_distortion(
                    new_header, w, h, binfo["matched_px"], binfo["matched_sky"]
                )
            ann = compute_annotations(new_header, w, h)
            return new_header, {
                "solved": True,
                "solver_engine": "blind_quad",
                "external_solvers": solvers,
                "ra_deg": round(float(binfo["ra_deg"]), 5),
                "dec_deg": round(float(binfo["dec_deg"]), 5),
                "ra_hms": format_ra(float(binfo["ra_deg"])),
                "dec_dms": format_dec(float(binfo["dec_deg"])),
                "pixel_scale_arcsec": round(float(binfo["pixel_scale_arcsec"]), 3),
                "fov_arcmin": [
                    round(w * float(binfo["pixel_scale_arcsec"]) / 60.0, 2),
                    round(h * float(binfo["pixel_scale_arcsec"]) / 60.0, 2),
                ],
                "detected_stars": len(stars),
                "quad_inliers": int(binfo["inliers"]),
                "sip_rms_px": sip_rms,
                "matched_target": str(ann["objects"][0]["id"] if ann["objects"] else "Blind Match"),
                "catalog_objects_in_fov": len(ann["objects"]),
            }

    # 1. Resolve focal length & pixel pitch from EXIF/FITS header when not manually overridden
    eff_focal = focal_mm
    if eff_focal is None or eff_focal <= 0:
        if "FOCALLEN" in header:
            try:
                eff_focal = float(header["FOCALLEN"])
            except (TypeError, ValueError):
                eff_focal = None

    eff_pixel = pixel_um
    if eff_pixel is None or eff_pixel <= 0:
        for pk in ("XPIXSZ", "PIXSIZE1", "PIXEL_UM"):
            if pk in header:
                try:
                    eff_pixel = float(header[pk])
                    break
                except (TypeError, ValueError):
                    pass

    # Resolve pixel scale (arcsec/px)
    scale = pixel_scale_arcsec
    if (scale is None or scale <= 0) and eff_focal and eff_pixel and eff_focal > 0 and eff_pixel > 0:
        scale = 206.265 * float(eff_pixel) / float(eff_focal)
    if (scale is None or scale <= 0) and "PIXSCALE" in header:
        try:
            scale = float(header["PIXSCALE"])
        except (TypeError, ValueError):
            scale = None
    if (scale is None or scale <= 0) and "EXIF_SCALE" in header:
        try:
            scale = float(header["EXIF_SCALE"])
        except (TypeError, ValueError):
            scale = None
    if scale is None or scale <= 0:
        scale = 2.4

    # 2. Resolve sky center RA/Dec
    resolved_ra = ra_deg
    resolved_dec = dec_deg
    matched_name = ""
    if resolved_ra is None or resolved_dec is None:
        hint = object_hint or str(header.get("OBJECT", ""))
        dso = lookup_dso(hint) if hint else None
        if dso is not None:
            resolved_ra, resolved_dec = dso[2], dso[3]
            matched_name = f"{dso[0]} {dso[1]}"
        elif "CRVAL1" in header and "CRVAL2" in header:
            try:
                resolved_ra = float(header["CRVAL1"])
                resolved_dec = float(header["CRVAL2"])
            except (TypeError, ValueError):
                pass

    if resolved_ra is None or resolved_dec is None:
        raise ValueError("无提示盲解星未命中；请指定目标天体名称（如 M42/M31/NGC7000）或手动输入中心赤经 RA / 赤纬 Dec")

    wcs_dict = build_tan_wcs_header(
        w, h, float(resolved_ra), float(resolved_dec), float(scale), float(rotation_deg)
    )
    new_header = dict(header)
    new_header.update(wcs_dict)
    if eff_focal and eff_focal > 0:
        new_header["FOCALLEN"] = eff_focal
    if eff_pixel and eff_pixel > 0:
        new_header["XPIXSZ"] = eff_pixel
    if object_hint:
        new_header["OBJECT"] = object_hint

    ann = compute_annotations(new_header, w, h)
    solve_info = {
        "solved": True,
        "solver_engine": "tan_optical",
        "external_solvers": solvers,
        "ra_deg": round(float(resolved_ra), 5),
        "dec_deg": round(float(resolved_dec), 5),
        "ra_hms": format_ra(float(resolved_ra)),
        "dec_dms": format_dec(float(resolved_dec)),
        "focal_mm_used": eff_focal,
        "pixel_um_used": eff_pixel,
        "pixel_scale_arcsec": round(float(scale), 3),
        "fov_arcmin": [round(w * float(scale) / 60.0, 2), round(h * float(scale) / 60.0, 2)],
        "detected_stars": len(stars),
        "matched_target": matched_name or str(new_header.get("OBJECT", "")),
        "catalog_objects_in_fov": len(ann["objects"]),
    }
    return new_header, solve_info


def compute_annotations(
    header: dict[str, Any],
    width: int,
    height: int,
    show_grid: bool = True,
    show_dso: bool = True,
    show_stars: bool = True,
    catalogs: list[str] | None = None,
    show_compass: bool = True,
) -> dict[str, Any]:
    """Project RA/Dec grid, multi-catalog DSO ellipses, photometric stars, and N-E compass to pixel coords."""
    wcs = parse_wcs(header, width, height)
    if wcs is None:
        return {"has_wcs": False, "grid_lines": [], "objects": [], "stars": [], "compass": None}

    try:
        cd = wcs.pixel_scale_matrix
        scale_deg = float(math.hypot(cd[0, 0], cd[1, 0]))
        pix_arcsec = max(0.05, scale_deg * 3600.0)
    except Exception:
        pix_arcsec = 2.4

    corners_px = np.array([[0, 0], [width, 0], [width, height], [0, height], [width * 0.5, height * 0.5]])
    corners_sky = wcs.pixel_to_world_values(corners_px[:, 0], corners_px[:, 1])
    ras = np.asarray(corners_sky[0], dtype=np.float64)
    decs = np.asarray(corners_sky[1], dtype=np.float64)
    ra_center = float(ras[4])
    dec_center = float(decs[4])

    # Unwrap RA around center so fields crossing 0h work seamlessly
    ra_diffs = ((ras - ra_center + 180.0) % 360.0) - 180.0
    ra_min_off, ra_max_off = float(np.min(ra_diffs)), float(np.max(ra_diffs))
    dec_min, dec_max = float(np.min(decs)), float(np.max(decs))

    grid_lines: list[dict[str, Any]] = []
    if show_grid and (ra_max_off - ra_min_off) < 60.0:
        ra_span = max(0.05, ra_max_off - ra_min_off)
        dec_span = max(0.05, dec_max - dec_min)
        step_ra = 0.25 if ra_span > 1.2 else (0.125 if ra_span > 0.4 else 0.05)
        step_dec = 0.25 if dec_span > 1.2 else (0.10 if dec_span > 0.4 else 0.05)

        ra_start = math.floor((ra_center + ra_min_off - step_ra) / step_ra) * step_ra
        ra_end = math.ceil((ra_center + ra_max_off + step_ra) / step_ra) * step_ra
        dec_vals = np.linspace(dec_min - step_dec, dec_max + step_dec, 24)
        r = ra_start
        while r <= ra_end + 1e-6:
            pts_sky_ra = np.full_like(dec_vals, r % 360.0)
            px_x, px_y = wcs.world_to_pixel_values(pts_sky_ra, dec_vals)
            pts = [
                [round(float(x), 1), round(float(y), 1)]
                for x, y in zip(px_x, px_y)
                if -40 <= x <= width + 40 and -40 <= y <= height + 40
            ]
            if len(pts) >= 2:
                grid_lines.append({"kind": "ra", "label": format_ra(r % 360.0), "points": pts})
            r += step_ra

        dec_start = math.floor((dec_min - step_dec) / step_dec) * step_dec
        dec_end = math.ceil((dec_max + step_dec) / step_dec) * step_dec
        ra_vals = (ra_center + np.linspace(ra_min_off - step_ra, ra_max_off + step_ra, 24)) % 360.0
        d = dec_start
        while d <= dec_end + 1e-6:
            pts_sky_dec = np.full_like(ra_vals, d)
            px_x, px_y = wcs.world_to_pixel_values(ra_vals, pts_sky_dec)
            pts = [
                [round(float(x), 1), round(float(y), 1)]
                for x, y in zip(px_x, px_y)
                if -40 <= x <= width + 40 and -40 <= y <= height + 40
            ]
            if len(pts) >= 2:
                grid_lines.append({"kind": "dec", "label": format_dec(d), "points": pts})
            d += step_dec

    wanted_cats = {c.strip().lower() for c in catalogs} if catalogs is not None else None
    objects: list[dict[str, Any]] = []
    if show_dso:
        seen_dso: set[tuple[str, str]] = set()
        for oid, cat, cn_name, ra_d, dec_d, maj_am, min_am, pa_d, mag, otype in ALL_DSO:
            if wanted_cats is not None and cat not in wanted_cats:
                continue
            if abs(dec_d - dec_center) > 15.0:
                continue
            px, py = wcs.world_to_pixel_values(ra_d, dec_d)
            fx, fy = float(px), float(py)
            if math.isfinite(fx) and math.isfinite(fy) and -35 <= fx <= width + 35 and -35 <= fy <= height + 35:
                maj_px = max(14.0, min(min(width, height) * 0.45, (maj_am * 60.0) / pix_arcsec))
                min_px = max(10.0, min(maj_px, (min_am * 60.0) / pix_arcsec))
                seen_dso.add((oid, cat))
                objects.append(
                    {
                        "id": oid,
                        "catalog": cat,
                        "cn_name": cn_name,
                        "type": otype,
                        "x": round(fx, 1),
                        "y": round(fy, 1),
                        "radius_px": round(maj_px, 1),
                        "major_px": round(maj_px, 1),
                        "minor_px": round(min_px, 1),
                        "pa_deg": pa_d,
                        "mag": mag,
                        "ra_deg": ra_d,
                        "dec_deg": dec_d,
                    }
                )
        try:
            fov_deg = max(3.0, min(25.0, max(width, height) * pix_arcsec / 3600.0 * 1.4))
            for d_db in query_dso_cone(ra_center, dec_center, radius_deg=fov_deg):
                d_cat = str(d_db["catalog"]).lower()
                if d_cat in ("messier", "caldwell_ngc", "sharpless", "barnard"):
                    continue
                if wanted_cats is not None and d_cat not in wanted_cats and "custom" not in wanted_cats:
                    continue
                if (d_db["id"], d_db["catalog"]) in seen_dso:
                    continue
                px, py = wcs.world_to_pixel_values(d_db["ra_deg"], d_db["dec_deg"])
                fx, fy = float(px), float(py)
                if math.isfinite(fx) and math.isfinite(fy) and -35 <= fx <= width + 35 and -35 <= fy <= height + 35:
                    maj_px = max(14.0, min(min(width, height) * 0.45, (d_db["major_arcmin"] * 60.0) / pix_arcsec))
                    min_px = max(10.0, min(maj_px, (d_db["minor_arcmin"] * 60.0) / pix_arcsec))
                    seen_dso.add((d_db["id"], d_db["catalog"]))
                    objects.append(
                        {
                            "id": d_db["id"],
                            "catalog": d_db["catalog"],
                            "cn_name": d_db["cn_name"],
                            "type": d_db["type"],
                            "x": round(fx, 1),
                            "y": round(fy, 1),
                            "radius_px": round(maj_px, 1),
                            "major_px": round(maj_px, 1),
                            "minor_px": round(min_px, 1),
                            "pa_deg": d_db["pa_deg"],
                            "mag": d_db["mag"],
                            "ra_deg": d_db["ra_deg"],
                            "dec_deg": d_db["dec_deg"],
                        }
                    )
        except Exception:
            pass

    stars: list[dict[str, Any]] = []
    if show_stars:
        seen_stars: set[str] = set()
        for sname, ra_d, dec_d, mag, bv, sp in PHOTOMETRIC_STARS:
            if abs(dec_d - dec_center) > 15.0:
                continue
            px, py = wcs.world_to_pixel_values(ra_d, dec_d)
            fx, fy = float(px), float(py)
            if math.isfinite(fx) and math.isfinite(fy) and 0 <= fx <= width and 0 <= fy <= height:
                seen_stars.add(sname)
                stars.append(
                    {
                        "name": sname,
                        "x": round(fx, 1),
                        "y": round(fy, 1),
                        "mag": mag,
                        "bv": bv,
                        "spectral_type": sp,
                    }
                )
        try:
            fov_deg = max(2.0, min(20.0, max(width, height) * pix_arcsec / 3600.0 * 1.4))
            for st in query_stars_cone(ra_center, dec_center, radius_deg=fov_deg, max_mag=16.5, limit=120):
                if st["source"] == "builtin" or st["name"] in seen_stars:
                    continue
                px, py = wcs.world_to_pixel_values(st["ra_deg"], st["dec_deg"])
                fx, fy = float(px), float(py)
                if math.isfinite(fx) and math.isfinite(fy) and 0 <= fx <= width and 0 <= fy <= height:
                    seen_stars.add(st["name"])
                    stars.append(
                        {
                            "name": st["name"],
                            "x": round(fx, 1),
                            "y": round(fy, 1),
                            "mag": st["mag"],
                            "bv": st["bv"],
                            "spectral_type": st["spectral_type"],
                            "source": st["source"],
                        }
                    )
        except Exception:
            pass

    compass: dict[str, Any] | None = None
    if show_compass:
        ox, oy = width * 0.5, height * 0.5
        sky_o = wcs.pixel_to_world_values(ox, oy)
        r0, d0 = float(sky_o[0]), float(sky_o[1])
        step_deg = max(0.02, min(0.5, (pix_arcsec * min(width, height) * 0.08) / 3600.0))
        nx, ny = wcs.world_to_pixel_values(r0, min(89.9, d0 + step_deg))
        ex, ey = wcs.world_to_pixel_values((r0 + step_deg / max(0.2, math.cos(math.radians(d0)))) % 360.0, d0)
        n_vec = np.array([float(nx) - ox, float(ny) - oy], dtype=np.float64)
        e_vec = np.array([float(ex) - ox, float(ey) - oy], dtype=np.float64)
        n_len = max(float(np.linalg.norm(n_vec)), 1e-6)
        e_len = max(float(np.linalg.norm(e_vec)), 1e-6)
        arm = 28.0
        n_unit = n_vec / n_len * arm
        e_unit = e_vec / e_len * arm
        anchor_x = max(54.0, width * 0.07)
        anchor_y = min(height - 42.0, height * 0.90)
        bar_arcmin = 10.0 if (width * pix_arcsec / 60.0) > 25 else 5.0
        bar_px = round(min(width * 0.25, (bar_arcmin * 60.0) / pix_arcsec), 1)
        compass = {
            "origin": [round(anchor_x, 1), round(anchor_y, 1)],
            "north_tip": [round(anchor_x + float(n_unit[0]), 1), round(anchor_y + float(n_unit[1]), 1)],
            "east_tip": [round(anchor_x + float(e_unit[0]), 1), round(anchor_y + float(e_unit[1]), 1)],
            "scale_bar_arcmin": bar_arcmin,
            "scale_bar_px": bar_px,
        }

    return {
        "has_wcs": True,
        "grid_lines": grid_lines,
        "objects": objects,
        "stars": stars,
        "compass": compass,
        "catalog_counts": catalog_summary(),
    }


def render_annotated_png(
    data: np.ndarray,
    header: dict[str, Any],
    stf_enabled: bool = True,
    stf_params: dict[str, list[float]] | None = None,
    catalogs: list[str] | None = None,
    show_grid: bool = True,
    show_stars: bool = True,
    show_compass: bool = True,
    nameplate: bool = False,
    title: str | None = None,
    subtitle: str | None = None,
) -> bytes:
    """Burn-in vector WCS grid, multi-catalog ellipses, decluttered labels, N-E compass, and optional observatory nameplate."""
    import io

    from PIL import Image, ImageDraw

    from backend.engine.stf import compute_auto_stf, render_preview_png

    h, w = data.shape[:2]
    eff_stf = stf_params or (compute_auto_stf(data) if stf_enabled else None)
    base_png = render_preview_png(data, stf_enabled=stf_enabled, stf_params=eff_stf, max_dim=max(w, h))
    img = Image.open(io.BytesIO(base_png)).convert("RGB")
    rw, rh = img.size
    sx_f, sy_f = rw / float(w), rh / float(h)

    ann = compute_annotations(
        header,
        w,
        h,
        show_grid=show_grid,
        show_dso=True,
        show_stars=show_stars,
        catalogs=catalogs,
        show_compass=show_compass,
    )
    if ann["has_wcs"]:
        draw = ImageDraw.Draw(img, "RGBA")
        # 1. RA/Dec grid
        for line in ann["grid_lines"]:
            pts = [(x * sx_f, y * sy_f) for x, y in line["points"]]
            if len(pts) >= 2:
                draw.line(pts, fill=(94, 168, 196, 120), width=1)
                if line.get("label"):
                    draw.text((pts[0][0] + 4, pts[0][1] - 12), line["label"], fill=(138, 207, 232, 220))

        cat_colors = {
            "messier": (247, 212, 148, 235),
            "caldwell_ngc": (123, 212, 240, 235),
            "sharpless": (242, 156, 184, 235),
            "barnard": (180, 167, 214, 235),
            "custom": (168, 230, 207, 235),
        }
        # 2. DSO circles/ellipses & labels
        for obj in ann["objects"]:
            cx, cy = obj["x"] * sx_f, obj["y"] * sy_f
            rmaj = max(8.0, obj["major_px"] * sx_f)
            rmin = max(6.0, obj["minor_px"] * sx_f)
            col = cat_colors.get(obj.get("catalog", "messier").lower(), (168, 230, 207, 235))
            draw.ellipse([cx - rmaj, cy - rmin, cx + rmaj, cy + rmin], outline=col, width=2)
            draw.line([(cx - 5, cy), (cx + 5, cy)], fill=col, width=1)
            draw.line([(cx, cy - 5), (cx, cy + 5)], fill=col, width=1)
            label = f"{obj['id']} {obj['cn_name']}" if obj.get("cn_name") else obj["id"]
            draw.rectangle([cx + rmaj + 4, cy - 8, cx + rmaj + 10 + len(label) * 7, cy + 8], fill=(14, 18, 24, 185))
            draw.text((cx + rmaj + 6, cy - 6), label, fill=col)

        # 3. Reference stars
        for st in ann["stars"]:
            cx, cy = st["x"] * sx_f, st["y"] * sy_f
            draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], outline=(140, 224, 174, 220), width=1)
            draw.text((cx + 7, cy - 5), st["name"], fill=(140, 224, 174, 225))

        # 4. N-E Compass & Scale bar
        comp = ann.get("compass")
        if comp:
            ox, oy = comp["origin"][0] * sx_f, comp["origin"][1] * sy_f
            nx, ny = comp["north_tip"][0] * sx_f, comp["north_tip"][1] * sy_f
            ex, ey = comp["east_tip"][0] * sx_f, comp["east_tip"][1] * sy_f
            draw.line([(ox, oy), (nx, ny)], fill=(247, 212, 148, 240), width=2)
            draw.text((nx + 2, ny - 10), "N", fill=(247, 212, 148, 250))
            draw.line([(ox, oy), (ex, ey)], fill=(123, 212, 240, 240), width=2)
            draw.text((ex - 10, ey - 10), "E", fill=(123, 212, 240, 250))
            bar_px = comp["scale_bar_px"] * sx_f
            draw.line([(ox, oy + 14), (ox + bar_px, oy + 14)], fill=(216, 222, 232, 230), width=2)
            draw.text((ox, oy + 18), f"{comp['scale_bar_arcmin']}'", fill=(216, 222, 232, 230))

    if nameplate:
        pad_side = 24
        pad_top = 24
        pad_bottom = 72
        cw, ch = rw + 2 * pad_side, rh + pad_top + pad_bottom
        framed = Image.new("RGB", (cw, ch), (13, 16, 22))
        framed.paste(img, (pad_side, pad_top))
        fdraw = ImageDraw.Draw(framed)
        fdraw.rectangle((pad_side - 1, pad_top - 1, pad_side + rw, pad_top + rh), outline=(58, 66, 82), width=1)
        obj_title = (title or str(header.get("OBJECT") or "AstroLab Deep-Sky")).strip()
        if subtitle:
            sub_txt = subtitle.strip()
        else:
            parts = []
            if "CRVAL1" in header and "CRVAL2" in header:
                try:
                    parts.append(f"RA {format_ra(float(header['CRVAL1']))}  Dec {format_dec(float(header['CRVAL2']))}")
                except Exception:
                    pass
            if "PIXSCALE" in header:
                parts.append(f"{header['PIXSCALE']}\"/px")
            if "FILTER" in header:
                parts.append(f"Filter {header['FILTER']}")
            if "EXPTIME" in header:
                parts.append(f"Exp {header['EXPTIME']}s")
            parts.append("AstroLab v7.0")
            sub_txt = "  ·  ".join(parts)
        fdraw.text((pad_side, pad_top + rh + 16), obj_title, fill=(242, 200, 114))
        fdraw.text((pad_side, pad_top + rh + 38), sub_txt, fill=(162, 174, 194))
        img = framed

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
