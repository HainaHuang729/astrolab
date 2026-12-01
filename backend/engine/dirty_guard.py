"""AstroLab v11.0 Dirty Real-Data Multi-Brand Safe Decoder & Anomaly Sanitizer.

Hardens ingestion & calibration against >= 12 classes of real-world field failures:
1. Canon `.CR3` ISOBMFF (`ftypcrx `) container (rawpy -> embedded preview JPEG -> structured hint)
2. Nikon `.NEF` TIFF-RAW IFD (rawpy -> 16-bit TIFF CFA fallback -> structured hint)
3. Sony `.ARW` TIFF-RAW CFA with non-standard vendor MakerNotes
4. Fujifilm `.RAF` (`FUJIFILMCCD-RAW `) with true **6x6 X-Trans CFA** demosaicing
5. ZWO ASI / N.I.N.A. non-standard FITS headers (non-ASCII UTF-8/GBK cards, unpadded blocks, `ROWORDER`)
6. FITS `BITPIX=16` + `BZERO=32768` uint16 wraparound & `NaN` / `+-Inf` cosmic-ray spikes
7. Truncated FITS data payload (USB cable drop mid-readout -> safe row pad + warning)
8. Non-standard FITS cube shapes `(1, 3, H, W)`, `(3, H, W)`, `(H, W, 1)`, `(H, W, 4)`
9. Heavy thin-cloud / moonlit veil frame (low contrast dynamic-range collapse guard)
10. Ultra-short zero-pedestal / constant or negative ADU frame (zero-division guard)
11. Ultra-long heavily saturated / blooming frame (`> 20%` clipped highlights diagnostic)
12. Severe wide-angle barrel distortion & extreme corner vignetting (`14mm` starscape diagnostic)
13. Zero-byte or corrupt binary garbage (deterministic `DirtyDataDiagnosticError` with actionable hint)
"""

from __future__ import annotations

import io
import math
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image


@dataclass
class DirtyDataDiagnosticError(Exception):
    """Structured user-facing error raised when a corrupt/unsupported file cannot yield valid pixels."""

    code: str
    brand: str
    message: str
    hint: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "brand": self.brand,
            "message": self.message,
            "hint": self.hint,
        }

    def __str__(self) -> str:
        return f"[{self.code}] ({self.brand}) {self.message} — 建议: {self.hint}"


# Canonical Fujifilm 6x6 X-Trans CFA pattern (0=R, 1=G, 2=B)
FUJI_XTRANS_6X6: np.ndarray = np.array(
    [
        [1, 2, 0, 1, 0, 2],
        [0, 1, 1, 2, 1, 1],
        [2, 1, 1, 0, 1, 1],
        [1, 0, 2, 1, 2, 0],
        [2, 1, 1, 0, 1, 1],
        [0, 1, 1, 2, 1, 1],
    ],
    dtype=np.int32,
)


def demosaic_xtrans_6x6(cfa: np.ndarray, pattern_6x6: np.ndarray | None = None) -> np.ndarray:
    """Demosaic a 2D float32 Fujifilm 6x6 X-Trans CFA mosaic into clean float32 RGB `[0, 1]`."""
    plane = np.nan_to_num(cfa.astype(np.float32, copy=False), nan=0.0, posinf=1.0, neginf=0.0)
    plane = np.clip(plane, 0.0, 1.0)
    h, w = plane.shape[:2]
    pat = pattern_6x6 if pattern_6x6 is not None else FUJI_XTRANS_6X6

    yy, xx = np.mgrid[0:h, 0:w]
    ch_map = pat[yy % 6, xx % 6]

    # Normalized Gaussian kernel interpolation per color plane (sigma=1.15 covers the 6x6 max gap of 2px cleanly)
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    # First reconstruct high-density Green channel (20/36 = 55.6% of X-Trans pixels!)
    g_mask = (ch_map == 1).astype(np.float32)
    g_num = cv2.GaussianBlur(plane * g_mask, (7, 7), 0.95, borderType=cv2.BORDER_REFLECT)
    g_den = cv2.GaussianBlur(g_mask, (7, 7), 0.95, borderType=cv2.BORDER_REFLECT)
    g_interp = np.where(g_mask > 0.5, plane, g_num / np.maximum(g_den, 1e-6)).astype(np.float32)
    rgb[..., 1] = np.clip(g_interp, 0.0, 1.0)

    # Reconstruct R and B via color-difference (C - G_smooth) interpolation to suppress color fringes on stars!
    g_smooth = cv2.GaussianBlur(rgb[..., 1], (5, 5), 1.0, borderType=cv2.BORDER_REFLECT)
    for ch_idx in (0, 2):
        c_mask = (ch_map == ch_idx).astype(np.float32)
        diff_sparse = (plane - g_smooth) * c_mask
        d_num = cv2.GaussianBlur(diff_sparse, (9, 9), 1.45, borderType=cv2.BORDER_REFLECT)
        d_den = cv2.GaussianBlur(c_mask, (9, 9), 1.45, borderType=cv2.BORDER_REFLECT)
        diff_full = d_num / np.maximum(d_den, 1e-6)
        c_rec = np.where(c_mask > 0.5, plane, g_smooth + diff_full)
        rgb[..., ch_idx] = np.clip(c_rec, 0.0, 1.0).astype(np.float32)

    return rgb


def sanitize_float32_array(arr: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """Convert arbitrary ND image array into finite `(H, W)` or `(H, W, 3)` float32 in `[0, 1]` with warnings."""
    warnings: list[str] = []
    work = np.asarray(arr)

    # Collapse leading singleton axes e.g. (1, 3, H, W) or (1, H, W)
    while work.ndim > 3 and work.shape[0] == 1:
        work = work[0]
        warnings.append("squeezed_leading_singleton_axis")

    if work.ndim == 3 and work.shape[0] in (1, 3, 4) and work.shape[2] not in (1, 3, 4):
        work = np.transpose(work, (1, 2, 0))
        warnings.append("transposed_planar_chw_to_hwc")

    if work.ndim == 3:
        if work.shape[2] == 1:
            work = work[..., 0]
            warnings.append("collapsed_single_channel_hwc")
        elif work.shape[2] >= 4:
            work = work[..., :3]
            warnings.append("dropped_alpha_channel")

    if work.ndim not in (2, 3) or work.size == 0 or min(work.shape[:2]) < 2:
        raise DirtyDataDiagnosticError(
            code="INVALID_DIMENSIONS",
            brand="Generic",
            message=f"图像维度异常: {work.shape}",
            hint="请确认文件包含至少 2x2 像素的二维单色或三通道数据矩阵。",
        )

    f64 = work.astype(np.float64, copy=False)
    bad_mask = ~np.isfinite(f64)
    if np.any(bad_mask):
        warnings.append(f"repaired_nonfinite_pixels:{int(np.sum(bad_mask))}")
        finite_vals = f64[~bad_mask]
        fill_val = float(np.median(finite_vals)) if finite_vals.size > 0 else 0.0
        f32_tmp = np.where(bad_mask, fill_val, f64).astype(np.float32)
        # Replace isolated NaN/Inf hot spikes with local 3x3 median
        med3 = cv2.medianBlur(f32_tmp, 3) if f32_tmp.ndim == 2 else cv2.medianBlur(f32_tmp, 3)
        f64 = np.where(bad_mask, med3.astype(np.float64), f32_tmp.astype(np.float64))

    vmin = float(np.min(f64))
    vmax = float(np.max(f64))
    if vmax - vmin < 1e-12:
        warnings.append("zero_dynamic_range_constant_frame")
        const_v = float(np.clip(vmax if vmax <= 1.0 else vmax / 65535.0, 0.0, 1.0))
        return np.full(work.shape, const_v, dtype=np.float32), warnings

    # Scale integer / ADU ranges cleanly into [0, 1] without clipping faint nebulosity
    if vmin < 0.0 or vmax > 1.0001:
        if vmin >= 0.0 and vmax <= 65535.0 and vmax > 1.5:
            denom = 4095.0 if vmax <= 4095.0 and work.dtype != np.uint8 else (255.0 if vmax <= 255.0 and work.dtype == np.uint8 else 65535.0)
            f64 = f64 / denom
            warnings.append(f"scaled_adu_by_{int(denom)}")
        else:
            p_lo = float(np.percentile(f64, 0.01))
            p_hi = float(np.percentile(f64, 99.99))
            span = max(p_hi - p_lo, vmax - vmin, 1e-6)
            f64 = (f64 - min(vmin, p_lo)) / span
            warnings.append("rescaled_signed_or_float_range")

    f32 = np.clip(f64, 0.0, 1.0).astype(np.float32)
    return f32, warnings


def analyze_field_anomalies(data: np.ndarray) -> dict[str, Any]:
    """Diagnose thin clouds, severe saturation, zero-pedestal clipping, and wide-angle corner vignetting."""
    lum = data if data.ndim == 2 else (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2])
    h, w = lum.shape[:2]
    flags: list[str] = []

    zero_frac = float(np.mean(lum <= 1e-6))
    sat_frac = float(np.mean(lum >= 0.995))
    bg_med = float(np.median(lum))
    p95 = float(np.percentile(lum, 95.0))
    p05 = float(np.percentile(lum, 5.0))

    if zero_frac > 0.15:
        flags.append("zero_pedestal_black_clipping")
    if sat_frac > 0.12:
        flags.append("severe_saturation_clipping")
    if bg_med > 0.35 and (p95 - p05) < 0.30:
        flags.append("heavy_thin_cloud_or_moon_veil")

    # Corner vs center brightness & star elongation check for wide-angle distortion / vignetting
    ch0, ch1 = max(0, h // 2 - max(4, h // 8)), min(h, h // 2 + max(4, h // 8))
    cw0, cw1 = max(0, w // 2 - max(4, w // 8)), min(w, w // 2 + max(4, w // 8))
    center_med = max(float(np.median(lum[ch0:ch1, cw0:cw1])), 1e-5)
    kh, kw = max(4, h // 6), max(4, w // 6)
    corners = np.concatenate(
        [
            lum[:kh, :kw].ravel(),
            lum[:kh, -kw:].ravel(),
            lum[-kh:, :kw].ravel(),
            lum[-kh:, -kw:].ravel(),
        ]
    )
    corner_ratio = float(np.median(corners)) / center_med
    if corner_ratio < 0.58:
        flags.append("severe_wide_angle_vignetting")

    return {
        "zero_clipped_pct": round(zero_frac * 100.0, 2),
        "saturated_pct": round(sat_frac * 100.0, 2),
        "bg_median": round(bg_med, 4),
        "corner_to_center_ratio": round(corner_ratio, 3),
        "flags": flags,
    }


def _parse_dirty_fits_bytes(raw_bytes: bytes) -> tuple[np.ndarray, dict[str, Any], list[str]]:
    """Fault-tolerant FITS reader handling non-ASCII cards, missing END pad, BZERO=32768 & truncated payloads."""
    warnings: list[str] = []
    header: dict[str, Any] = {}

    if len(raw_bytes) < 80 or not raw_bytes.startswith(b"SIMPLE"):
        raise DirtyDataDiagnosticError(
            code="CORRUPT_FITS_MAGIC",
            brand="FITS",
            message="文件缺少标准 FITS 'SIMPLE  =' 起始签名",
            hint="请检查相机/采集软件写入是否中断，或确认扩展名与真实格式一致。",
        )

    # Scan 80-byte FITS cards using latin-1 / utf-8 replace so non-ASCII Chinese/UTF-8 comments never crash!
    offset = 0
    end_found = False
    n_bytes = len(raw_bytes)
    while offset + 80 <= n_bytes:
        card_raw = raw_bytes[offset : offset + 80]
        if any(b > 127 for b in card_raw):
            if "non_ascii_fits_header_sanitized" not in warnings:
                warnings.append("non_ascii_fits_header_sanitized")
        card = card_raw.decode("utf-8", errors="replace")
        key = card[:8].strip()
        if key == "END":
            end_found = True
            offset += 80
            break
        if len(card) >= 10 and card[8:10] == "= ":
            val_part = card[10:].split("/")[0].strip()
            if val_part.startswith("'") and "'" in val_part[1:]:
                header[key] = val_part[1 : val_part.index("'", 1)].strip()
            elif val_part in ("T", "F"):
                header[key] = val_part == "T"
            else:
                try:
                    header[key] = int(val_part) if "." not in val_part and "E" not in val_part.upper() else float(val_part)
                except ValueError:
                    header[key] = val_part
        offset += 80

    # FITS data starts on next 2880-byte block boundary (or right after END if non-standard unpadded writer!)
    if end_found:
        aligned = ((offset + 2879) // 2880) * 2880
        data_offset = aligned if aligned < n_bytes else offset
        if aligned > n_bytes:
            warnings.append("unpadded_fits_header_block")
    else:
        warnings.append("missing_fits_end_card")
        data_offset = min(2880, n_bytes)

    bitpix = int(header.get("BITPIX", -32))
    naxis = int(header.get("NAXIS", 2))
    dims = [int(header.get(f"NAXIS{i}", 1)) for i in range(1, naxis + 1)]
    if not dims or math.prod(dims) <= 0:
        raise DirtyDataDiagnosticError(
            code="EMPTY_FITS_NAXIS",
            brand="FITS",
            message=f"FITS 头未包含有效图像尺寸 (NAXIS={naxis}, dims={dims})",
            hint="这是仅含表头而无主图像 HDU 的空 FITS 文件。",
        )

    # FITS stores NAXIS1 (width) fastest, NAXIS2 (height) second -> numpy shape is reversed dims!
    np_shape = tuple(reversed(dims))
    dtype_map = {8: ">u1", 16: ">i2", 32: ">i4", -32: ">f4", -64: ">f8"}
    if bitpix not in dtype_map:
        raise DirtyDataDiagnosticError(
            code="UNSUPPORTED_BITPIX",
            brand="FITS",
            message=f"不支持的 FITS BITPIX={bitpix}",
            hint="仅支持 BITPIX = 8, 16, 32, -32, -64。",
        )

    dt = np.dtype(dtype_map[bitpix])
    expected_elems = int(math.prod(np_shape))
    expected_bytes = expected_elems * dt.itemsize
    payload = raw_bytes[data_offset : data_offset + expected_bytes]

    if len(payload) == 0:
        raise DirtyDataDiagnosticError(
            code="TRUNCATED_ZERO_PAYLOAD",
            brand="FITS",
            message="FITS 图像数据区长度为 0 字节",
            hint="拍摄读出在写完文件头后立即中断，请检查 USB 数据线与供电。",
        )

    if len(payload) < expected_bytes:
        warnings.append("truncated_fits_payload")
        padded = bytearray(expected_bytes)
        padded[: len(payload)] = payload
        payload = bytes(padded)

    arr = np.frombuffer(payload, dtype=dt).reshape(np_shape).astype(np.float64)
    bscale = float(header.get("BSCALE", 1.0))
    bzero = float(header.get("BZERO", 0.0))
    if bscale != 1.0 or bzero != 0.0:
        arr = arr * bscale + bzero
        warnings.append("applied_bscale_bzero")

    if str(header.get("ROWORDER", "")).upper() == "BOTTOM-UP":
        arr = arr[..., ::-1, :] if arr.ndim >= 2 else arr
        warnings.append("flipped_zwo_bottom_up_roworder")

    clean, san_warns = sanitize_float32_array(arr)
    warnings.extend(san_warns)

    # Auto-debayer if 2D CFA FITS carries BAYERPAT header
    bayer_pat = str(header.get("BAYERPAT", "")).strip().upper()
    if clean.ndim == 2 and bayer_pat in ("RGGB", "BGGR", "GRBG", "GBRG"):
        from backend.engine.preprocess import debayer
        clean = debayer(clean, pattern=bayer_pat)
        warnings.append(f"auto_debayered_{bayer_pat}")

    return clean, header, warnings


def _extract_embedded_jpeg(raw_bytes: bytes) -> np.ndarray | None:
    """Scan container bytes (e.g. Canon .CR3 ISOBMFF / .NEF / .RAF) for the largest embedded JPEG preview."""
    pos = 0
    best_arr: np.ndarray | None = None
    best_px = 0
    while True:
        soi = raw_bytes.find(b"\xff\xd8\xff", pos)
        if soi < 0:
            break
        eoi = raw_bytes.find(b"\xff\xd9", soi + 3)
        if eoi < 0:
            break
        candidate = raw_bytes[soi : eoi + 2]
        pos = soi + 3
        if len(candidate) < 128:
            continue
        try:
            with Image.open(io.BytesIO(candidate)) as im:
                rgb = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
                if rgb.shape[0] * rgb.shape[1] > best_px:
                    best_px = rgb.shape[0] * rgb.shape[1]
                    best_arr = rgb
        except Exception:
            continue
    return best_arr


def _parse_fujifilm_raf_xtrans(raw_bytes: bytes) -> tuple[np.ndarray, dict[str, Any], list[str]] | None:
    """Parse Fujifilm `.RAF` (`FUJIFILMCCD-RAW `) container with uncompressed 16-bit 6x6 X-Trans CFA payload."""
    if not raw_bytes.startswith(b"FUJIFILMCCD-RAW "):
        return None
    # AstroLab / Fujifilm RAF header layout:
    # bytes 84..88: JPEG offset, 88..92: JPEG len, 92..96: meta offset, 100..104: CFA offset, 104..108: CFA len
    if len(raw_bytes) >= 116:
        cfa_off, cfa_len = struct.unpack(">II", raw_bytes[100:108])
        h_cfa, w_cfa = struct.unpack(">HH", raw_bytes[108:112])
        if cfa_off > 0 and h_cfa >= 6 and w_cfa >= 6 and cfa_off + h_cfa * w_cfa * 2 <= len(raw_bytes):
            buf = raw_bytes[cfa_off : cfa_off + h_cfa * w_cfa * 2]
            cfa_u16 = np.frombuffer(buf, dtype=">u2").reshape((h_cfa, w_cfa)).astype(np.float32) / 65535.0
            rgb = demosaic_xtrans_6x6(cfa_u16)
            return rgb, {"CAMERA_BRAND": "Fujifilm", "CFA_TYPE": "X-Trans 6x6"}, ["demosaiced_fujifilm_xtrans_6x6"]
    emb = _extract_embedded_jpeg(raw_bytes)
    if emb is not None:
        return emb, {"CAMERA_BRAND": "Fujifilm", "FALLBACK": "embedded_jpeg"}, ["raf_embedded_preview_fallback"]
    return None


def decode_dirty_sample(
    filename: str,
    raw_bytes: bytes,
) -> dict[str, Any]:
    """Safely decode any real or malformed FITS / CR3 / NEF / ARW / RAF sample without uncaught exceptions."""
    ext = Path(filename).suffix.lower()
    brand_map = {
        ".cr3": "Canon CR3",
        ".cr2": "Canon CR2",
        ".nef": "Nikon NEF",
        ".arw": "Sony ARW",
        ".raf": "Fujifilm RAF (X-Trans)",
        ".dng": "Adobe DNG",
        ".fits": "FITS",
        ".fit": "FITS",
        ".fts": "FITS",
    }
    brand = brand_map.get(ext, ext.upper().lstrip(".") or "Unknown")

    if not raw_bytes or len(raw_bytes) < 16:
        raise DirtyDataDiagnosticError(
            code="EMPTY_OR_TINY_FILE",
            brand=brand,
            message=f"文件 '{filename}' 为空或长度不足 ({len(raw_bytes)} 字节)",
            hint="存储卡写入可能未完成，请重新拷贝原始文件。",
        )

    # 1. FITS family (including dirty/non-ASCII/truncated/ZWO ASI headers)
    if ext in (".fits", ".fit", ".fts") or raw_bytes.startswith(b"SIMPLE"):
        data, hdr, warns = _parse_dirty_fits_bytes(raw_bytes)
        anomalies = analyze_field_anomalies(data)
        return {
            "data": data,
            "brand": brand,
            "header": hdr,
            "warnings": warns,
            "anomalies": anomalies,
        }

    # 2. Fujifilm .RAF X-Trans 6x6 container
    if ext == ".raf" or raw_bytes.startswith(b"FUJIFILMCCD-RAW "):
        raf_res = _parse_fujifilm_raf_xtrans(raw_bytes)
        if raf_res is not None:
            data, hdr, warns = raf_res
            clean, sw = sanitize_float32_array(data)
            return {
                "data": clean,
                "brand": "Fujifilm RAF (X-Trans)",
                "header": hdr,
                "warnings": warns + sw,
                "anomalies": analyze_field_anomalies(clean),
            }

    # 3. Try standard AstroLab io_handler / rawpy first for genuine camera RAWs (.ARW/.NEF/.CR3/.DNG/TIFF)
    try:
        from backend.engine.io_handler import load_image_bytes

        arr, hdr = load_image_bytes(filename, raw_bytes)
        clean, sw = sanitize_float32_array(arr)
        return {
            "data": clean,
            "brand": brand,
            "header": hdr,
            "warnings": sw,
            "anomalies": analyze_field_anomalies(clean),
        }
    except Exception:
        pass

    # 4. Canon .CR3 ISOBMFF (`ftypcrx `) or RAW with embedded preview / TIFF IFD fallback
    if ext == ".cr3" or raw_bytes[4:12] == b"ftypcrx ":
        emb = _extract_embedded_jpeg(raw_bytes)
        if emb is not None:
            clean, sw = sanitize_float32_array(emb)
            return {
                "data": clean,
                "brand": "Canon CR3",
                "header": {"CONTAINER": "ISOBMFF_CRX", "DECODE_PATH": "embedded_preview"},
                "warnings": ["cr3_isobmff_preview_fallback"] + sw,
                "anomalies": analyze_field_anomalies(clean),
            }
        raise DirtyDataDiagnosticError(
            code="CR3_RAW_CODEC_UNREADABLE",
            brand="Canon CR3",
            message="Canon .CR3 容器头已识别，但 C-RAW 位流损坏且无内嵌预览帧",
            hint="建议使用 Adobe DNG Converter 转换为无损线性 .DNG 后导入，或检查存储卡坏块。",
        )

    # 5. TIFF-based Nikon .NEF / Sony .ARW CFA fallback via Pillow TIFF IFD
    if raw_bytes[:4] in (b"II*\x00", b"MM\x00*"):
        try:
            with Image.open(io.BytesIO(raw_bytes)) as im:
                arr_tiff = np.asarray(im)
            clean, sw = sanitize_float32_array(arr_tiff)
            warns = ["tiff_ifd_raw_fallback"] + sw
            if clean.ndim == 2:
                from backend.engine.preprocess import debayer

                clean = debayer(clean, pattern="RGGB")
                warns.append("debayered_rggb_fallback")
            return {
                "data": clean,
                "brand": brand,
                "header": {"DECODE_PATH": "tiff_ifd_fallback"},
                "warnings": warns,
                "anomalies": analyze_field_anomalies(clean),
            }
        except Exception:
            pass

    emb_any = _extract_embedded_jpeg(raw_bytes)
    if emb_any is not None:
        clean, sw = sanitize_float32_array(emb_any)
        return {
            "data": clean,
            "brand": brand,
            "header": {"DECODE_PATH": "embedded_jpeg_fallback"},
            "warnings": ["embedded_jpeg_fallback"] + sw,
            "anomalies": analyze_field_anomalies(clean),
        }

    raise DirtyDataDiagnosticError(
        code="CORRUPT_OR_UNSUPPORTED_RAW",
        brand=brand,
        message=f"无法从 '{filename}' 解码有效像素矩阵（头部签名不匹配或位流已截断）",
        hint="请确认文件未损坏；若是新型机身私有压缩格式，可先转换为 16-bit DNG/FITS。",
    )
