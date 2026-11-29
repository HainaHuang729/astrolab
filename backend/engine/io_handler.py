"""Astronomical & standard image I/O (FITS, XISF, TIFF, PNG/JPG, RAW) + synthetic deep-sky data."""

from __future__ import annotations

import io
import os
import struct
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import tifffile
from astropy.io import fits
from PIL import Image, ImageCms

try:
    import rawpy  # type: ignore

    HAS_RAWPY = True
except ImportError:
    rawpy = None
    HAS_RAWPY = False

RAW_EXTS = {
    ".arw", ".srf", ".sr2",          # Sony
    ".cr2", ".cr3", ".crw",          # Canon
    ".nef", ".nrw",                  # Nikon
    ".raf",                          # Fujifilm
    ".orf",                          # Olympus / OM System
    ".rw2", ".raw",                  # Panasonic / Leica
    ".pef",                          # Pentax
    ".dng",                          # Adobe / Leica / DJI / Smartphones / Astro
    ".rwl",                          # Leica
    ".3fr", ".fff",                  # Hasselblad
    ".iiq",                          # Phase One
    ".srw",                          # Samsung
    ".erf",                          # Epson
    ".mrw",                          # Konica Minolta
    ".dcr", ".kdc",                  # Kodak
    ".mef", ".mos",                  # Mamiya / Leaf
    ".x3f",                          # Sigma Foveon
    ".gpr",                          # GoPro RAW
}
FITS_EXTS = {".fit", ".fits", ".fts"}
TIFF_EXTS = {".tif", ".tiff"}
RASTER_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
SUPPORTED_IMAGE_EXTS = FITS_EXTS | {".xisf"} | TIFF_EXTS | RASTER_EXTS | RAW_EXTS
XISF_MAGIC = b"XISF0100"


def _normalize_array_to_float32(arr: np.ndarray) -> np.ndarray:
    """Normalize integer or floating array to float32 in [0.0, 1.0]."""
    if arr.dtype == np.uint8:
        out = arr.astype(np.float32) / 255.0
    elif arr.dtype == np.uint16:
        out = arr.astype(np.float32) / 65535.0
    elif arr.dtype == np.int16:
        out = (arr.astype(np.float32) + 32768.0) / 65535.0
    elif arr.dtype == np.uint32 or arr.dtype == np.int32:
        max_v = float(np.max(arr))
        min_v = float(np.min(arr))
        if max_v > min_v:
            out = (arr.astype(np.float32) - min_v) / (max_v - min_v)
        else:
            out = np.zeros_like(arr, dtype=np.float32)
    else:
        out = arr.astype(np.float32)
        min_v = float(np.nanmin(out))
        max_v = float(np.nanmax(out))
        out = np.nan_to_num(out, nan=0.0, posinf=1.0, neginf=0.0)
        if min_v < 0.0 or max_v > 1.0:
            if 0.0 <= min_v and max_v <= 65535.0 and max_v > 1.5:
                out = out / 65535.0
            elif max_v > min_v:
                out = (out - min_v) / (max_v - min_v)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def _normalize_shape(arr: np.ndarray) -> np.ndarray:
    """Convert FITS/planar shapes to (H, W) or (H, W, 3)."""
    arr = np.squeeze(arr)
    if arr.ndim == 2:
        return arr
    if arr.ndim == 3:
        if arr.shape[0] in (3, 4) and arr.shape[2] not in (3, 4):
            arr = np.transpose(arr, (1, 2, 0))
        if arr.shape[2] > 3:
            arr = arr[..., :3]
        elif arr.shape[2] == 1:
            return arr[..., 0]
        return arr
    raise ValueError(f"不支持的图像维度: {arr.shape}")


def _load_fits(raw_bytes: bytes) -> tuple[np.ndarray, dict[str, Any]]:
    with fits.open(io.BytesIO(raw_bytes), memmap=False) as hdul:
        target_hdu = None
        for hdu in hdul:
            if hdu.data is not None and hdu.data.ndim >= 2:
                target_hdu = hdu
                break
        if target_hdu is None:
            raise ValueError("FITS 文件中未找到二维或三维图像数据")
        data = _normalize_shape(np.asarray(target_hdu.data))
        data = _normalize_array_to_float32(data)
        header = {
            str(k): str(v)
            for k, v in target_hdu.header.items()
            if k and k not in ("COMMENT", "HISTORY", "")
        }
        return data, header


def _load_xisf(raw_bytes: bytes) -> tuple[np.ndarray, dict[str, Any]]:
    if len(raw_bytes) < 16 or raw_bytes[:8] != XISF_MAGIC:
        raise ValueError("无效的 XISF 文件头")
    xml_len = struct.unpack_from("<I", raw_bytes, 8)[0]
    xml_bytes = raw_bytes[16 : 16 + xml_len]
    root = ET.fromstring(xml_bytes.decode("utf-8"))

    # Handle optional XISF XML namespace
    img_el = None
    for el in root.iter():
        if el.tag.endswith("Image"):
            img_el = el
            break
    if img_el is None:
        raise ValueError("XISF 文件中未找到 Image 节点")

    geom_parts = [int(p) for p in img_el.attrib["geometry"].split(":")]
    w, h = geom_parts[0], geom_parts[1]
    c = geom_parts[2] if len(geom_parts) > 2 else 1

    sample_fmt = img_el.attrib.get("sampleFormat", "Float32")
    dtype_map = {
        "UInt8": np.dtype("<u1"),
        "UInt16": np.dtype("<u2"),
        "UInt32": np.dtype("<u4"),
        "Float32": np.dtype("<f4"),
        "Float64": np.dtype("<f8"),
    }
    if sample_fmt not in dtype_map:
        raise ValueError(f"不支持的 XISF sampleFormat: {sample_fmt}")
    dt = dtype_map[sample_fmt]

    loc = img_el.attrib.get("location", "")
    if not loc.startswith("attachment:"):
        raise ValueError(f"暂不支持的 XISF 存储位置: {loc}")
    _, off_s, sz_s = loc.split(":")
    off, sz = int(off_s), int(sz_s)
    payload = raw_bytes[off : off + sz]

    comp = img_el.attrib.get("compression", "")
    if comp:
        algo = comp.split(":")[0].lower()
        if algo == "zlib":
            payload = zlib.decompress(payload)
        else:
            raise ValueError(f"暂不支持的 XISF 压缩格式: {comp}")

    arr = np.frombuffer(payload, dtype=dt)
    pixel_storage = img_el.attrib.get("pixelStorage", "Planar").lower()
    if c == 1:
        arr = arr.reshape((h, w))
    elif pixel_storage == "normal":
        arr = arr.reshape((h, w, c))
    else:
        arr = arr.reshape((c, h, w)).transpose((1, 2, 0))

    header = {"FORMAT": "XISF 1.0", "SAMPLEFMT": sample_fmt}
    for fk in img_el:
        if fk.tag.endswith("FITSKeyword"):
            k = fk.attrib.get("name", "")
            v = fk.attrib.get("value", "")
            if k:
                header[k] = v
    return _normalize_array_to_float32(arr), header


def _ratio_to_float(val: Any) -> float | None:
    """Convert EXIF rational tuple, IFDRational, or scalar into float."""
    if val is None:
        return None
    if isinstance(val, (tuple, list)) and len(val) == 2:
        try:
            den = float(val[1])
            return float(val[0]) / den if den != 0.0 else None
        except Exception:
            return None
    try:
        return float(val)
    except Exception:
        return None


def _apply_exif_fields(meta: dict[str, Any], tags: dict[str, Any]) -> None:
    """Populate standardized FITS-style header fields from TIFF/EXIF tags."""
    make = str(tags.get("Make", "")).strip().rstrip("\x00")
    model = str(tags.get("Model", "")).strip().rstrip("\x00")
    if make:
        meta["MAKE"] = make
    if model:
        meta["MODEL"] = model
    if make or model:
        if make and model.lower().startswith(make.lower()):
            meta["INSTRUME"] = model
        else:
            meta["INSTRUME"] = f"{make} {model}".strip()

    lens = str(tags.get("LensModel", "")).strip().rstrip("\x00")
    if lens:
        meta["LENS"] = lens

    date_obs = str(tags.get("DateTimeOriginal") or tags.get("DateTime") or "").strip().rstrip("\x00")
    if date_obs:
        meta["DATE-OBS"] = date_obs

    focal = _ratio_to_float(tags.get("FocalLength"))
    if focal and focal > 0:
        meta["FOCALLEN"] = round(focal, 2)

    focal35 = _ratio_to_float(tags.get("FocalLengthIn35mmFilm"))
    if focal35 and focal35 > 0:
        meta["FOCAL35"] = int(round(focal35))

    fnum = _ratio_to_float(tags.get("FNumber"))
    if fnum and fnum > 0:
        meta["APERTURE"] = round(fnum, 2)

    exp = _ratio_to_float(tags.get("ExposureTime"))
    if exp and exp > 0:
        meta["EXPTIME"] = round(exp, 6)
        meta["EXPSHUT"] = f"1/{int(round(1.0 / exp))}s" if exp < 0.5 else f"{exp:.2f}s"

    iso_raw = tags.get("ISOSpeedRatings") or tags.get("PhotographicSensitivity")
    if isinstance(iso_raw, (tuple, list)) and iso_raw:
        iso_raw = iso_raw[0]
    iso_val = _ratio_to_float(iso_raw)
    if iso_val and iso_val > 0:
        meta["ISOSPEED"] = int(round(iso_val))


def _extract_raw_metadata(raw_bytes: bytes, raw_obj: Any, ext: str) -> dict[str, Any]:
    """Extract sensor parameters (Bayer pattern, bit depth, WB) and EXIF tags from camera RAW."""
    meta: dict[str, Any] = {
        "FORMAT": f"RAW ({ext})",
        "IS_LINEAR": True,
    }
    if HAS_RAWPY and rawpy is not None:
        try:
            ver = getattr(rawpy, "libraw_version", None)
            if ver is not None:
                meta["RAW_LIB"] = ".".join(str(v) for v in ver) if isinstance(ver, (tuple, list)) else str(ver)
        except Exception:
            pass

    # Sensor layout & levels from LibRaw
    try:
        cdesc = raw_obj.color_desc
        desc_str = cdesc.decode("ascii", errors="ignore") if isinstance(cdesc, (bytes, bytearray)) else str(cdesc or "")
        pat = getattr(raw_obj, "raw_pattern", None)
        if pat is not None and desc_str:
            if pat.shape == (2, 2):
                meta["BAYERPAT"] = "".join(
                    desc_str[int(idx)] if 0 <= int(idx) < len(desc_str) else "?"
                    for idx in pat.flatten()
                )
            elif pat.shape == (6, 6):
                meta["BAYERPAT"] = "X-TRANS"
    except Exception:
        pass

    try:
        bl = getattr(raw_obj, "black_level_per_channel", None)
        if bl is not None and len(bl) > 0:
            meta["BLKLEVEL"] = int(round(float(np.median(bl))))
    except Exception:
        pass

    try:
        wl = int(getattr(raw_obj, "white_level", 0) or 0)
        if wl > 0:
            meta["WHTLEVEL"] = wl
            meta["BITDEPTH"] = int(np.ceil(np.log2(max(wl, 2))))
    except Exception:
        pass

    try:
        wb = getattr(raw_obj, "camera_whitebalance", None)
        if wb is not None and len(wb) >= 3 and float(wb[1]) > 0:
            g = float(wb[1])
            meta["CAMWB"] = f"{float(wb[0]) / g:.3f},{1.0:.3f},{float(wb[2]) / g:.3f}"
    except Exception:
        pass

    # Primary EXIF: TIFF/IFD structure (ARW, CR2, NEF, DNG, ORF, RW2, PEF, 3FR, IIQ, etc.)
    extracted = False
    try:
        with tifffile.TiffFile(io.BytesIO(raw_bytes)) as tf:
            p0 = tf.pages[0]
            flat_tags: dict[str, Any] = {}
            for tag in p0.tags.values():
                if tag.name in ("Make", "Model", "DateTime", "Software"):
                    flat_tags[tag.name] = tag.value
                elif tag.name == "ExifTag" and isinstance(tag.value, dict):
                    flat_tags.update(tag.value)
            if flat_tags:
                _apply_exif_fields(meta, flat_tags)
                extracted = "MAKE" in meta or "MODEL" in meta or "EXPTIME" in meta
    except Exception:
        pass

    # Fallback EXIF: embedded JPEG thumbnail EXIF (e.g. ISOBMFF .CR3, .RAF)
    if not extracted:
        try:
            thumb = raw_obj.extract_thumb()
            if HAS_RAWPY and rawpy is not None and thumb.format == rawpy.ThumbFormat.JPEG:
                from PIL.ExifTags import IFD, TAGS

                with Image.open(io.BytesIO(thumb.data)) as tim:
                    exif = tim.getexif()
                    if exif:
                        flat_tags = {}
                        for k, v in exif.items():
                            flat_tags[TAGS.get(k, str(k))] = v
                        try:
                            exif_ifd = exif.get_ifd(IFD.Exif)
                            for k, v in exif_ifd.items():
                                flat_tags[TAGS.get(k, str(k))] = v
                        except Exception:
                            pass
                        _apply_exif_fields(meta, flat_tags)
        except Exception:
            pass

    return meta


def load_image_bytes(
    filename: str,
    raw_bytes: bytes,
    raw_cfa: bool = False,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Decode FITS, XISF, TIFF, PNG/JPG, or RAW bytes into (float32 array, header dict)."""
    ext = os.path.splitext(filename)[1].lower()
    if ext in FITS_EXTS:
        return _load_fits(raw_bytes)
    if ext == ".xisf":
        return _load_xisf(raw_bytes)
    if ext in TIFF_EXTS:
        arr = tifffile.imread(io.BytesIO(raw_bytes))
        return _normalize_array_to_float32(_normalize_shape(arr)), {"FORMAT": "TIFF"}
    if ext in RAW_EXTS:
        if not HAS_RAWPY:
            raise ValueError("rawpy 未安装，无法直接解码相机 RAW，请先安装 rawpy 或转为 FITS/TIFF")
        with rawpy.imread(io.BytesIO(raw_bytes)) as raw:
            meta = _extract_raw_metadata(raw_bytes, raw, ext)
            if raw_cfa and getattr(raw, "raw_type", None) == rawpy.RawType.Flat:
                wl = max(float(getattr(raw, "white_level", 0) or 65535.0), 1.0)
                cfa = np.clip(raw.raw_image_visible.astype(np.float32) / wl, 0.0, 1.0)
                meta["RAW_MODE"] = "CFA"
                return np.ascontiguousarray(cfa), meta
            rgb = raw.postprocess(
                output_bps=16,
                no_auto_bright=True,
                gamma=(1, 1),
                use_camera_wb=False,
            )
            meta["RAW_MODE"] = "LINEAR_RGB"
        return _normalize_array_to_float32(rgb), meta

    # Fallback: Pillow (PNG, JPEG, BMP, WebP)
    with Image.open(io.BytesIO(raw_bytes)) as img:
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGB")
        elif img.mode not in ("L", "RGB", "I;16"):
            img = img.convert("RGB")
        arr = np.asarray(img)
    return _normalize_array_to_float32(_normalize_shape(arr)), {"FORMAT": ext.lstrip(".").upper()}


def _build_xisf_bytes(data: np.ndarray, header: dict[str, Any]) -> bytes:
    """Serialize float32 image to uncompressed XISF 1.0 monolithic binary."""
    f32 = np.ascontiguousarray(data.astype("<f4"))
    if f32.ndim == 2:
        h, w = f32.shape
        c = 1
        color_space = "Gray"
        payload = f32.tobytes()
    else:
        h, w, c = f32.shape
        color_space = "RGB"
        payload = np.ascontiguousarray(f32.transpose((2, 0, 1))).tobytes()

    fits_xml = "".join(
        f'<FITSKeyword name="{_xml_esc(k)}" value="{_xml_esc(str(v))}" comment=""/>'
        for k, v in list(header.items())[:40]
    )
    header_placeholder_offset = 4096
    xml_template = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xisf version="1.0" xmlns="http://www.pixinsight.com/xisf" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xsi:schemaLocation="http://www.pixinsight.com/xisf http://pixinsight.com/xisf/xisf-1.0.xsd">'
        f'<Image geometry="{w}:{h}:{c}" sampleFormat="Float32" bounds="0:1" '
        f'colorSpace="{color_space}" pixelStorage="Planar" '
        f'location="attachment:{{OFFSET}}:{len(payload)}">'
        f"{fits_xml}</Image></xisf>"
    )
    # Compute exact attachment offset (at least 16 + xml_len aligned to 16 bytes)
    probe_xml = xml_template.replace("{OFFSET}", str(header_placeholder_offset)).encode("utf-8")
    attach_off = max(256, ((16 + len(probe_xml) + 15) // 16) * 16)
    xml_bytes = xml_template.replace("{OFFSET}", str(attach_off)).encode("utf-8")
    attach_off = ((16 + len(xml_bytes) + 15) // 16) * 16
    xml_bytes = xml_template.replace("{OFFSET}", str(attach_off)).encode("utf-8")
    pad_len = attach_off - (16 + len(xml_bytes))
    header_bin = XISF_MAGIC + struct.pack("<II", len(xml_bytes), 0)
    return header_bin + xml_bytes + (b"\x00" * pad_len) + payload


def _xml_esc(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def get_icc_profile_bytes(profile_name: str = "srgb") -> bytes | None:
    """Resolve macOS ColorSync or PIL ICC profile bytes ('srgb', 'display_p3', 'adobergb', 'none')."""
    name = (profile_name or "srgb").lower().strip()
    if name in ("none", "off", ""):
        return None
    colorsync_map = {
        "srgb": Path("/System/Library/ColorSync/Profiles/sRGB Profile.icc"),
        "display_p3": Path("/System/Library/ColorSync/Profiles/Display P3.icc"),
        "p3": Path("/System/Library/ColorSync/Profiles/Display P3.icc"),
        "adobergb": Path("/System/Library/ColorSync/Profiles/AdobeRGB1998.icc"),
    }
    p = colorsync_map.get(name)
    if p is not None and p.exists():
        return p.read_bytes()
    srgb_p = colorsync_map["srgb"]
    if srgb_p.exists():
        return srgb_p.read_bytes()
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def export_image_bytes(
    data: np.ndarray,
    header: dict[str, Any],
    fmt: str,
    stf_enabled: bool = False,
    stf_params: dict[str, list[float]] | None = None,
    icc_profile: str = "srgb",
) -> tuple[bytes, str, str]:
    """Export image to requested format with optional ICC color profile, returning (bytes, media_type, ext)."""
    fmt_l = fmt.lower()
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    icc_bytes = get_icc_profile_bytes(icc_profile)

    if fmt_l == "fits":
        fits_data = work if work.ndim == 2 else np.transpose(work, (2, 0, 1))
        hdu = fits.PrimaryHDU(fits_data.astype(np.float32))
        for k, v in header.items():
            if len(k) <= 8 and k.isascii() and k not in ("SIMPLE", "BITPIX", "NAXIS", "EXTEND"):
                try:
                    hdu.header[k] = str(v)[:68]
                except Exception:
                    pass
        buf = io.BytesIO()
        hdu.writeto(buf, overwrite=True)
        return buf.getvalue(), "application/fits", "fits"

    if fmt_l == "xisf":
        return _build_xisf_bytes(work, header), "application/octet-stream", "xisf"

    extratags = (
        [(34675, "B", len(icc_bytes), icc_bytes, False)]
        if icc_bytes is not None and work.ndim == 3
        else None
    )

    if fmt_l == "tiff32":
        buf = io.BytesIO()
        tifffile.imwrite(
            buf,
            work.astype(np.float32),
            photometric="minisblack" if work.ndim == 2 else "rgb",
            extratags=extratags,
        )
        return buf.getvalue(), "image/tiff", "tiff"

    if fmt_l == "tiff16":
        buf = io.BytesIO()
        u16 = np.clip(work * 65535.0 + 0.5, 0, 65535).astype(np.uint16)
        tifffile.imwrite(
            buf,
            u16,
            photometric="minisblack" if work.ndim == 2 else "rgb",
            extratags=extratags,
        )
        return buf.getvalue(), "image/tiff", "tiff"

    if stf_enabled and stf_params is not None:
        from backend.engine.stf import apply_stf_params

        work = apply_stf_params(work, stf_params)

    u8 = np.clip(work * 255.0 + 0.5, 0, 255).astype(np.uint8)
    mode = "L" if u8.ndim == 2 else "RGB"
    buf = io.BytesIO()
    pil_kwargs: dict[str, Any] = {}
    if icc_bytes is not None and u8.ndim == 3:
        pil_kwargs["icc_profile"] = icc_bytes

    if fmt_l in ("jpg", "jpeg"):
        Image.fromarray(u8, mode=mode).convert("RGB").save(buf, format="JPEG", quality=95, **pil_kwargs)
        return buf.getvalue(), "image/jpeg", "jpg"

    Image.fromarray(u8, mode=mode).save(buf, format="PNG", **pil_kwargs)
    return buf.getvalue(), "image/png", "png"


def generate_synthetic_nebula(width: int = 960, height: int = 640, seed: int = 42) -> tuple[np.ndarray, dict[str, Any]]:
    """Generate a realistic linear 32-bit deep-sky emission nebula frame with gradient, stars, and noise."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = (xx - width * 0.5) / (width * 0.5)
    ny = (yy - height * 0.5) / (height * 0.5)

    # Diagonal skyglow gradient + slight green excess + vignetting
    grad_base = 0.014 + 0.012 * (0.55 * nx + 0.45 * ny + 1.0)
    vignette = 1.0 - 0.18 * (nx * nx + ny * ny)
    bg_r = grad_base * 0.96 * vignette
    bg_g = grad_base * 1.18 * vignette
    bg_b = grad_base * 0.90 * vignette

    # Multi-lobe emission nebula (Ha red/pink outer + OIII cyan-blue core + dark dust lane)
    r1 = ((nx + 0.08) / 0.42) ** 2 + ((ny + 0.03) / 0.34) ** 2
    r2 = ((nx - 0.22) / 0.26) ** 2 + ((ny - 0.14) / 0.22) ** 2
    r_core = ((nx + 0.04) / 0.16) ** 2 + ((ny + 0.02) / 0.14) ** 2

    # Smooth organic filaments via multi-frequency trig + Gaussian blur
    turb = (
        0.55
        + 0.25 * np.sin(5.2 * nx + 2.1 * ny)
        + 0.20 * np.cos(8.7 * nx - 6.3 * ny)
    )
    dust_lane = 1.0 - 0.62 * np.exp(-((ny - 0.18 * nx + 0.05) / 0.065) ** 2) * np.exp(-r1 * 0.8)

    ha_signal = (0.14 * np.exp(-1.5 * r1) + 0.09 * np.exp(-2.1 * r2)) * turb * dust_lane
    oiii_signal = 0.18 * np.exp(-2.8 * r_core) * (0.7 + 0.3 * turb) * dust_lane

    img = np.zeros((height, width, 3), dtype=np.float32)
    img[..., 0] = bg_r + ha_signal * 1.05 + oiii_signal * 0.20
    img[..., 1] = bg_g + ha_signal * 0.22 + oiii_signal * 0.82
    img[..., 2] = bg_b + ha_signal * 0.32 + oiii_signal * 0.96

    # ~220 Moffat-profile stars with realistic B-V color temperatures
    star_colors = np.array(
        [
            [0.72, 0.84, 1.00],  # O/B blue-white
            [0.98, 0.97, 0.95],  # A/F white
            [1.00, 0.90, 0.72],  # G yellow
            [1.00, 0.70, 0.46],  # K/M orange-red
        ],
        dtype=np.float32,
    )
    n_stars = 220
    sx = rng.uniform(16, width - 16, n_stars)
    sy = rng.uniform(16, height - 16, n_stars)
    fluxes = rng.pareto(1.8, n_stars) * 0.05 + 0.015
    fluxes = np.clip(fluxes, 0.015, 1.2)
    alphas = rng.uniform(1.8, 3.0, n_stars)
    c_idx = rng.integers(0, len(star_colors), n_stars)

    for i in range(n_stars):
        cx, cy = sx[i], sy[i]
        rad = int(min(22, max(8, 6 + 6 * fluxes[i])))
        x0, x1 = max(0, int(cx) - rad), min(width, int(cx) + rad + 1)
        y0, y1 = max(0, int(cy) - rad), min(height, int(cy) + rad + 1)
        dx = xx[y0:y1, x0:x1] - cx
        dy = yy[y0:y1, x0:x1] - cy
        prof = fluxes[i] * np.power(1.0 + (dx * dx + dy * dy) / (alphas[i] ** 2), -2.4)
        col = star_colors[c_idx[i]]
        img[y0:y1, x0:x1, 0] += prof * col[0]
        img[y0:y1, x0:x1, 1] += prof * col[1]
        img[y0:y1, x0:x1, 2] += prof * col[2]

    # Read noise + shot noise + sparse hot pixels
    noise_sigma = 0.0022
    img += rng.normal(0.0, noise_sigma, size=img.shape).astype(np.float32)
    hy = rng.integers(0, height, 40)
    hx = rng.integers(0, width, 40)
    img[hy, hx, rng.integers(0, 3, 40)] = rng.uniform(0.6, 0.98, 40)

    from backend.engine.astrometry import build_tan_wcs_header

    header = {
        "OBJECT": "M42",
        "INSTRUME": "AstroLab Virtual OSC",
        "FILTER": "UV/IR Cut",
        "EXPTIME": "300.0",
        "BITPIX": "-32",
    }
    header.update(build_tan_wcs_header(width, height, 83.8221, -5.3911, 2.4, 0.0))
    return np.clip(img, 0.0, 1.0).astype(np.float32), header


def generate_synthetic_stack_dataset(
    width: int = 512,
    height: int = 384,
    n_lights: int = 5,
    seed: int = 7,
) -> dict[str, Any]:
    """Generate synthetic Light/Dark/Flat/Bias frames with shifts, rotation, and a satellite trail."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = (xx - width * 0.5) / (width * 0.5)
    ny = (yy - height * 0.5) / (height * 0.5)

    # True sky signal (clean reference nebula + 90 stars)
    base = np.full((height, width, 3), 0.020, dtype=np.float32)
    r_neb = ((nx) / 0.38) ** 2 + ((ny) / 0.30) ** 2
    neb = 0.16 * np.exp(-2.2 * r_neb)
    base[..., 0] += neb * 0.95
    base[..., 1] += neb * 0.45
    base[..., 2] += neb * 0.75

    n_stars = 90
    sx = rng.uniform(28, width - 28, n_stars)
    sy = rng.uniform(28, height - 28, n_stars)
    fluxes = np.clip(rng.pareto(1.9, n_stars) * 0.08 + 0.03, 0.03, 1.1)
    for i in range(n_stars):
        cx, cy = sx[i], sy[i]
        rad = 10
        x0, x1 = max(0, int(cx) - rad), min(width, int(cx) + rad + 1)
        y0, y1 = max(0, int(cy) - rad), min(height, int(cy) + rad + 1)
        dx = xx[y0:y1, x0:x1] - cx
        dy = yy[y0:y1, x0:x1] - cy
        prof = fluxes[i] * np.exp(-(dx * dx + dy * dy) / (2.0 * 1.6 ** 2))
        base[y0:y1, x0:x1, :] += prof[..., np.newaxis]

    # Instrumental signatures: bias pedestal, dark current + hot pixels, flat vignetting
    bias_pattern = 0.015 + 0.002 * np.sin(xx * 0.04)
    dark_current = np.full((height, width, 3), 0.008, dtype=np.float32)
    hot_y = rng.integers(5, height - 5, 30)
    hot_x = rng.integers(5, width - 5, 30)
    dark_current[hot_y, hot_x, :] += 0.45

    flat_field = np.clip(1.0 - 0.28 * (nx * nx + ny * ny), 0.55, 1.0)[..., np.newaxis].astype(np.float32)

    biases = [
        np.clip(bias_pattern[..., np.newaxis] + rng.normal(0, 0.0015, (height, width, 3)), 0, 1).astype(np.float32)
        for _ in range(3)
    ]
    darks = [
        np.clip(bias_pattern[..., np.newaxis] + dark_current + rng.normal(0, 0.0018, (height, width, 3)), 0, 1).astype(np.float32)
        for _ in range(3)
    ]
    flats = [
        np.clip(bias_pattern[..., np.newaxis] + 0.55 * flat_field + rng.normal(0, 0.002, (height, width, 3)), 0, 1).astype(np.float32)
        for _ in range(3)
    ]

    lights: list[tuple[str, np.ndarray, dict[str, float]]] = []
    shifts = [
        (0.0, 0.0, 0.0),
        (6.4, -4.2, 0.4),
        (-7.8, 5.5, -0.6),
        (4.1, 7.2, 0.8),
        (-5.3, -6.1, -0.5),
    ]
    for idx in range(n_lights):
        dx, dy, ang = shifts[idx % len(shifts)]
        m_inv = cv2.getRotationMatrix2D((width * 0.5, height * 0.5), ang, 1.0)
        m_inv[0, 2] += dx
        m_inv[1, 2] += dy
        warped = cv2.warpAffine(base, m_inv, (width, height), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        # Inject bright satellite trail on frame #3 (idx == 2)
        if idx == 2:
            cv2.line(warped, (20, 40), (width - 25, height - 35), (0.85, 0.88, 0.92), thickness=2)

        raw_light = (
            warped * flat_field
            + bias_pattern[..., np.newaxis]
            + dark_current
            + rng.normal(0, 0.0035, (height, width, 3))
        )
        lights.append(
            (
                f"Light_{idx + 1:02d}.fits",
                np.clip(raw_light, 0.0, 1.0).astype(np.float32),
                {"dx": dx, "dy": dy, "angle": ang},
            )
        )

    return {"lights": lights, "darks": darks, "flats": flats, "biases": biases}
